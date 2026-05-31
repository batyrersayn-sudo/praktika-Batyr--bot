import asyncio
from utils.telemetry import trace_request, response_time, error_counter
import time
import io
import time
from aiogram import Router, types, F
from aiogram.filters import Command
from aiogram.types import FSInputFile
from utils.context_manager import trim_history, history_stats
from services.image_service import generate_image, analyze_image
from services.groq_service import GroqService
from services.mcp_filesystem import get_files_list
from services.mcp_postgres import query_users, get_user_stats, export_to_csv, upsert_user
from services.mcp_aggregator import list_all_tools, route_tool
from services.voice_service import transcribe_voice
from services.search_service import search_web, format_results
from utils.rate_limiter import rate_limiter
from utils.logger import get_logger
import config
import os

from services.ollama_service import (
    get_ollama_response,
    get_ollama_embedding,
    run_speed_benchmark,
    pull_ollama_model_stream
)

router = Router()
groq_service = GroqService()
logger = get_logger(__name__)

dialog_history = {}
MAX_HISTORY = 10
private_mode = set()

ADMIN_ID = 8520286247


@router.message(Command("start"))
async def cmd_start(message: types.Message):
    dialog_history[message.from_user.id] = []
    await upsert_user(message.from_user.id, message.from_user.username or "", message.from_user.full_name)
    logger.info("start_command", user_id=message.from_user.id, username=message.from_user.username)
    await message.answer(
        f"Привет, {message.from_user.full_name}! Batyr AI — твой умный ассистент. "
        f"Задавай любые вопросы!"
    )


@router.message(Command("imagine"))
async def cmd_imagine(message: types.Message):
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /imagine <описание>\nПример: /imagine закат над Алматы")
        return
    sent = await message.answer("🎨 Генерирую изображение...")
    url = await generate_image(parts[1])
    if url:
        await message.answer_photo(url, caption=f"🎨 {parts[1]}")
        await sent.delete()
    else:
        await sent.edit_text("Ошибка генерации. Попробуйте позже.")

async def handle_ai_request(message: types.Message):
    if not message.text:
        return
    
    t_start = time.perf_counter()
    span, request_id = trace_request(message.from_user.id, message.text)
    
    try:
        # ... весь существующий код ...
        
        response_time.record(
            time.perf_counter() - t_start,
            {"model": "groq"}
        )
    except Exception as e:
        error_counter.add(1)
        raise
    finally:
        span.end()
        
@router.message(F.photo)
async def handle_photo(message: types.Message):
    sent = await message.answer("🔍 Анализирую изображение...")
    photo = message.photo[-1]
    file = await message.bot.get_file(photo.file_id)
    url = f"https://api.telegram.org/file/bot{config.BOT_TOKEN}/{file.file_path}"
    result = await analyze_image(url)
    await sent.edit_text(f"🖼 {result}")


@router.message(Command("reset"))
async def cmd_reset(message: types.Message):
    dialog_history[message.from_user.id] = []
    logger.info("reset_command", user_id=message.from_user.id, username=message.from_user.username)
    await message.answer("История очищена. Начнём заново!")


@router.message(Command("files"))
async def cmd_files(message: types.Message):
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    logger.info("files_command", user_id=message.from_user.id)
    result = await get_files_list()
    await message.answer(f"📁 Файлы в проекте:\n\n{result}")

@router.message(Command("tooltest"))
async def cmd_tooltest(message: types.Message):
    from services.ollama_service import call_ollama_with_tools
    
    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Получить погоду в городе",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "city": {"type": "string", "description": "Название города"}
                    },
                    "required": ["city"]
                }
            }
        }
    ]
    
    sent = await message.answer("🔧 Тестирую function calling...")
    status, result = await call_ollama_with_tools(
        "Какая погода в Алматы?",
        tools_schema=tools
    )
    await sent.edit_text(f"Статус: `{status}`\nРезультат: `{str(result)[:500]}`", parse_mode="Markdown")
@router.message(Command("tools"))
async def cmd_tools(message: types.Message):
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    result = await list_all_tools()
    await message.answer(result)


@router.message(Command("resources"))
async def cmd_resources(message: types.Message):
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    text = (
        "📦 Доступные ресурсы:\n\n"
        "• batyr://templates/welcome — шаблон приветствия\n"
        "• batyr://templates/help — шаблон помощи\n\n"
        "Используй /getresource <uri> для получения содержимого"
    )
    await message.answer(text)


@router.message(Command("prompts"))
async def cmd_prompts(message: types.Message):
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    text = (
        "💬 Доступные промпты:\n\n"
        "• analyze_user — анализ активности пользователя\n"
        "• daily_report — ежедневный отчёт\n"
    )
    await message.answer(text)


@router.message(Command("users"))
async def cmd_users(message: types.Message):
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    result = await query_users(message.from_user.id)
    await message.answer(result)


@router.message(Command("mystats"))
async def cmd_mystats(message: types.Message):
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    result = await get_user_stats(message.from_user.id)
    await message.answer(result)


@router.message(Command("export"))
async def cmd_export(message: types.Message):
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    csv_data = await export_to_csv(message.from_user.id)
    if csv_data.startswith("⛔"):
        await message.answer(csv_data)
        return
    file = io.BytesIO(csv_data.encode("utf-8"))
    await message.answer_document(types.BufferedInputFile(file.read(), filename="users.csv"))


@router.message(Command("search"))
async def cmd_search(message: types.Message):
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /search <запрос>\nПример: /search погода Алматы")
        return
    query = parts[1]
    user_id = message.from_user.id
    sent = await message.answer(f"🔍 Ищу: {query}...")
    results = search_web(query)
    raw_text = format_results(results)
    if not results:
        await sent.edit_text("Ничего не найдено.")
        return
    await sent.edit_text("🤔 Анализирую...")
    if user_id not in dialog_history:
        dialog_history[user_id] = []
    full_response = ""
    async for chunk in groq_service.get_response_stream(
        f"На основе этих данных из интернета ответь на вопрос «{query}»:\n\n{raw_text}",
        history=dialog_history[user_id]
    ):
        full_response += chunk
    dialog_history[user_id].append({"role": "user", "content": query})
    dialog_history[user_id].append({"role": "assistant", "content": full_response})
    await sent.edit_text(f"🔍 {full_response}"[:4000])


@router.message(F.voice)
async def handle_voice(message: types.Message):
    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    user_id = message.from_user.id
    username = message.from_user.username or "unknown"

    if message.voice.file_size > 25 * 1024 * 1024:
        await message.answer("⛔ Голосовое сообщение слишком длинное (макс. 25MB)")
        return

    sent = await message.answer("🎤 Распознаю речь...")
    file = await message.bot.get_file(message.voice.file_id)
    tmp_path = f"temp_voice_{user_id}.ogg"
    await message.bot.download_file(file.file_path, tmp_path)

    text = await transcribe_voice(tmp_path)

    hallucinations = ["продолжение следует", "спасибо за просмотр", "подписывайтесь", "субтитры", "ошибка распознавания"]
    if any(phrase in text.lower() for phrase in hallucinations) or len(text.strip()) <= 1:
        logger.warning(f"Whisper сгаллюцинировал тишину: '{text}'")
        await sent.edit_text("🎤 Кажется, в голосовом сообщении была тишина или шум. Попробуй сказать громче!")
        if os.path.exists(tmp_path): os.remove(tmp_path)
        return

    await sent.edit_text(f"🎤 Вы сказали: {text}")

    if user_id not in dialog_history:
        dialog_history[user_id] = []

    dialog_history[user_id].append({"role": "user", "content": text})

    sent2 = await message.answer("⏳")
    full_response = ""
    async for chunk in groq_service.get_response_stream(text, history=dialog_history[user_id][:-1]):
        full_response += chunk

    await sent2.edit_text(full_response)
    dialog_history[user_id].append({"role": "assistant", "content": full_response})

    await upsert_user(user_id, username, message.from_user.full_name)
    logger.info("voice_message", user_id=user_id, username=username, transcribed=text, response_len=len(full_response))

    if os.path.exists(tmp_path): os.remove(tmp_path)
    wav_path = tmp_path.replace(".ogg", ".wav")
    if os.path.exists(wav_path): os.remove(wav_path)


@router.message(Command("private"))
async def cmd_private(message: types.Message):
    user_id = message.from_user.id
    if user_id in private_mode:
        private_mode.remove(user_id)
        await message.answer("🔓 Обычный режим — запросы идут в Groq облако.")
    else:
        private_mode.add(user_id)
        await message.answer("🔒 Приватный режим — все запросы обрабатываются локально на Ollama, данные не покидают твой компьютер.")


@router.message(Command("ask"))
async def cmd_ask(message: types.Message):
    question = message.text.replace("/ask", "").strip()
    if not question:
        await message.answer("⚠️ Пример: `/ask Что такое Batyr AI?`")
        return

    from services.rag_store import get_rag_context, count_documents, setup_pgvector
    import time

    status = await message.answer("🔍 Ищу в базе знаний...")
    t_start = time.perf_counter()

    try:
        await setup_pgvector()
        doc_count = await count_documents()
        context = await get_rag_context(question, top_k=5)
        t_search = time.perf_counter() - t_start

        if context:
            prompt = f"{context}\n\nОтветь на вопрос опираясь на документы выше:\n{question}"
        else:
            prompt = question

        full_reply = ""
        async for chunk in groq_service.get_response_stream(prompt, history=[]):
            full_reply += chunk

        t_total = time.perf_counter() - t_start
        metrics = (
            f"\n\n⏱ *RAG метрики:*\n"
            f"Документов в базе: {doc_count}\n"
            f"Поиск pgvector: {t_search:.3f}с\n"
            f"Всего: {t_total:.2f}с"
        )
        await status.edit_text(full_reply + metrics, parse_mode="Markdown")

    except Exception as e:
        await status.edit_text(f"❌ Ошибка RAG: {e}")


@router.message(Command("benchmark"))
async def cmd_benchmark(message: types.Message):
    status = await message.answer("🏋️‍♂️ Запускаю бенчмарк инференса Groq vs Ollama (20 тестов). Пожалуйста, подождите...")

    async def groq_wrapper(user_prompt):
        res = ""
        async for chunk in groq_service.get_response_stream(user_prompt, history=[]):
            res += chunk
        return res

    try:
        summary = await run_speed_benchmark(groq_client_func=groq_wrapper)
        await status.delete()
        excel_file = FSInputFile("reports/benchmark_report.xlsx", filename="benchmark_report.xlsx")
        await message.answer_document(document=excel_file, caption=summary, parse_mode="Markdown")
    except Exception as e:
        await status.edit_text(f"❌ Сбой бенчмарка: {e}")

@router.message(Command("addoc"))
async def cmd_addoc(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ Только для админа")
        return
    from services.rag_store import add_document, setup_pgvector
    await setup_pgvector()
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Использование: /addoc <текст документа>")
        return
    doc_id = await add_document(parts[1], source="telegram")
    await message.answer(f"✅ Документ добавлен, id={doc_id}")
    
    
@router.message(Command("model"))
async def cmd_model(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ Ошибка доступа. Данная команда зарезервирована за администратором.")
        return

    args = message.text.split()
    if len(args) < 3 or args[1] != "pull":
        await message.answer("💡 Формат команды: `/model pull <имя_модели>`", parse_mode="Markdown")
        return

    model_name = args[2]
    status = await message.answer(f"⏳ Связываюсь с реестром Ollama для скачивания `{model_name}`...")
    await pull_ollama_model_stream(model_name, status, message.bot)

@router.message(Command("context"))
async def cmd_context(message: types.Message):
    user_id = message.from_user.id
    history = dialog_history.get(user_id, [])
    stats = history_stats(history)
    await message.answer(
        f"📊 Контекст диалога:\n"
        f"Сообщений: {stats['messages']}\n"
        f"Токенов использовано: {stats['tokens_used']}\n"
        f"Токенов доступно: {stats['tokens_available']}\n"
        f"Лимит: {stats['limit']}"
    )
    
@router.message()
async def handle_ai_request(message: types.Message):
    if not message.text:
        return
    
    t_start = time.perf_counter()
    span, request_id = trace_request(message.from_user.id, message.text)
    
    try:
        user_id = message.from_user.id
        chat_id = message.chat.id
        username = message.from_user.username or "unknown"

        allowed, reason = rate_limiter.is_allowed(user_id, chat_id)
        if not allowed:
            await message.answer(reason)
            return

        await upsert_user(user_id, username, message.from_user.full_name)
        await message.bot.send_chat_action(chat_id=chat_id, action="typing")

        if user_id not in dialog_history:
            dialog_history[user_id] = []

        dialog_history[user_id].append({"role": "user", "content": message.text})
        dialog_history[user_id] = trim_history(dialog_history[user_id])

        sent_message = await message.answer("⏳")

        if user_id in private_mode:
            full_response = await get_ollama_response(message.text, history=dialog_history[user_id][:-1])
            await sent_message.edit_text(full_response, parse_mode="Markdown")
            dialog_history[user_id].append({"role": "assistant", "content": full_response})
            logger.info("private_response", user_id=user_id, username=username, response_len=len(full_response))
            return

        full_response = ""
        last_update = ""
        last_update_time = asyncio.get_event_loop().time()

        async for chunk in groq_service.get_response_stream(message.text, history=dialog_history[user_id][:-1]):
            full_response += chunk
            now = asyncio.get_event_loop().time()
            if now - last_update_time >= 1.5 and full_response != last_update:
                try:
                    await sent_message.edit_text(full_response)
                    last_update = full_response
                    last_update_time = now
                except Exception:
                    pass

        if full_response != last_update:
            try:
                await sent_message.edit_text(full_response)
            except Exception:
                pass

        dialog_history[user_id].append({"role": "assistant", "content": full_response})
        logger.info("ai_response", user_id=user_id, username=username, message=message.text, response_len=len(full_response))

        response_time.record(time.perf_counter() - t_start, {"model": "groq"})

    except Exception as e:
        error_counter.add(1)
        raise
    finally:
        span.end()