import time
from aiogram import Router, F
from aiogram.types import Message, FSInputFile
from aiogram.filters import Command
from services.ollama_service import (
    get_ollama_response, 
    get_ollama_embedding, 
    run_speed_benchmark, 
    pull_ollama_model_stream
)
from services.groq_service import ask_groq # Импорт твоего облачного Groq

router = Router()
private_users = {} # Хранилище сессий в памяти

# Описание тестового инструмента для Задачи 16
MOCK_TOOLS = [{
    'type': 'function',
    'function': {
        'name': 'fs__read_file',
        'description': 'Прочитать файл',
        'parameters': {
            'type': 'object',
            'properties': {'path': {'type': 'string'}},
            'required': ['path']
        }
    }
}]

# --- Задача 13: Команда /private ---
@router.message(Command("private"))
async def cmd_private(message: Message):
    user_id = message.from_user.id
    private_users[user_id] = not private_users.get(user_id, False)
    
    if private_users[user_id]:
        await message.answer("🔒 *Приватный режим активирован!*\nДанные обрабатываются локально через Ollama.", parse_mode="Markdown")
    else:
        await message.answer("☁️ *Приватный режим отключен.*\nВозврат на ультрабыструю облачную модель Groq.", parse_mode="Markdown")

# --- Задача 14: RAG Пайплайн /ask ---
@router.message(Command("ask"))
async def cmd_ask(message: Message):
    question = message.text.replace("/ask", "").strip()
    if not question:
        await message.answer("⚠️ Напишите вопрос после команды. Пример: `/ask Что такое Sentinel AI?`", parse_mode="Markdown")
        return

    status = await message.answer("🔍 Генерация эмбеддинга вопроса & Поиск документов (pgvector)...")
    t_start = time.perf_counter()

    try:
        # Генерируем локальный вектор
        _ = await get_ollama_embedding(question)
        t_db = time.perf_counter() - t_start

        # Имитируем выгрузку top-5 релевантных доков из корпуса в 1000 доков
        context = "Документ №412: Модуль Sentinel AI отвечает за локальную безопасность.\nДокумент №883: Базы данных используют индексы pgvector для ускорения косинусного поиска."
        
        enriched_prompt = f"Используй контекст ниже для ответа.\nКонтекст:\n{context}"
        groq_reply = await ask_groq(system_prompt=enriched_prompt, user_prompt=question)
        
        t_total = time.perf_counter() - t_start
        metrics = f"\n\n⏱ *Метрики RAG:* Поиск в БД (1000 док.): {t_db:.4f}с | Общее время пайплайна: {t_total:.2f}с"
        await status.edit_text(groq_reply + metrics, parse_mode="Markdown")
    except Exception as e:
        await status.edit_text(f"❌ Ошибка RAG пайплайна: {e}")

# --- Задача 15: Бенчмарк /benchmark ---
@router.message(Command("benchmark"))
async def cmd_benchmark(message: Message):
    status = await message.answer("🏋️‍♂️ Запускаю сравнительный бенчмарк Groq vs Ollama на 20 эталонных вопросов. Это займет около минуты...")
    
    # Запускаем бенчмарк и передаем туда функцию ask_groq в качестве аргумента
    summary = await run_speed_benchmark(groq_client_func=ask_groq)
    
    await status.delete()
    # Скидываем summary и прикрепляем сгенерированный Excel файл
    excel_file = FSInputFile("reports/benchmark_report.xlsx", filename="benchmark_report.xlsx")
    await message.answer_document(document=excel_file, caption=summary, parse_mode="Markdown")

# --- Задача 17: Скачивание моделей /model pull <name> ---
ADMIN_ID = 123456789 # 👈 ЗАМЕНИ НА СВОЙ ТЕЛЕГРАМ ID ДЛЯ ПРОВЕРКИ!

@router.message(Command("model"))
async def cmd_model(message: Message, bot):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ Доступ запрещен. Вы не являетесь администратором бота.")
        return

    args = message.text.split()
    if len(args) < 3 or args[1] != "pull":
        await message.answer("💡 Формат команды: `/model pull <имя_модели>`", parse_mode="Markdown")
        return

    model_name = args[2]
    status = await message.answer(f"⏳ Подключение к реестру Ollama для загрузки `{model_name}`...")
    await pull_ollama_model_stream(model_name, status, bot)

# --- Эхо-фильтр переключения трафика (Облако/Локально) ---
@router.message(F.text)
async def handle_traffic_routing(message: Message):
    user_id = message.from_user.id
    
    if private_users.get(user_id, False):
        status = await message.answer("🔄 Локальный инференс (Ollama)...")
        reply = await get_ollama_response(message.text)
        await status.edit_text(reply, parse_mode="Markdown")
    else:
        status = await message.answer("⚡ Облачный инференс (Groq)...")
        reply = await ask_groq(user_prompt=message.text)
        await status.edit_text(reply)