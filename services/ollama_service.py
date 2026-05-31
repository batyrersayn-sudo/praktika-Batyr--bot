import logging
import os
import shutil
import time
import json
import math
import httpx
import psutil
import pandas as pd
 
logger = logging.getLogger(__name__)
 
OLLAMA_MODEL = "llama3.2:3b"
OLLAMA_URL = "http://localhost:11434"
 
os.makedirs("logs", exist_ok=True)
os.makedirs("reports", exist_ok=True)
 
 
async def get_ollama_response(user_message: str, history: list = []) -> str:
    try:
        messages = [{"role": "system", "content": "Ты — ИИ-ассистент Ilyas. Отвечаешь чётко. Сейчас 2026 год."}]
        messages.extend(history)
        messages.append({"role": "user", "content": user_message})
 
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(
                f"{OLLAMA_URL}/api/chat",
                json={"model": OLLAMA_MODEL, "messages": messages, "stream": False}
            )
            r.raise_for_status()
            reply = r.json()["message"]["content"]
 
        return f"{reply}\n\n🔒 *[Ollama — Локальный приватный режим]*"
    except Exception as e:
        logger.error(f"Ollama ошибка: {e}")
        return f"Ошибка локальной модели: {e}"
 
 
async def get_ollama_embedding(text: str, model_name: str = "nomic-embed-text") -> list:
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{OLLAMA_URL}/api/embeddings",
                json={"model": model_name, "prompt": text}
            )
            r.raise_for_status()
            return r.json()["embedding"]
    except Exception as e:
        logger.error(f"Ошибка эмбеддинга Ollama: {e}")
        raise e
 
 
def calculate_percentile(data, percentile):
    if not data:
        return 0
    sorted_data = sorted(data)
    k = (len(sorted_data) - 1) * (percentile / 100)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_data[int(k)]
    return sorted_data[f] * (c - k) + sorted_data[c] * (k - f)
 
 
async def run_speed_benchmark(groq_client_func) -> str:
    bench_questions = [
        "Что такое модульная архитектура?", "Объясни принцип Dependency Injection.",
        "Как работает Docker?", "Что такое асинхронность в Python?",
        "Зачем нужен Redis?", "Как устроен Token Bucket алгоритм?",
        "Что такое векторная база данных?", "Напиши быструю сортировку на Python.",
        "В чем разница между SQL и NoSQL?", "Как работает Git?",
        "Что делает FastAPI под капотом?", "Что такое REST API?",
        "Зачем нужны индексы в PostgreSQL?", "Как устроена модель Llama 3?",
        "Что такое RAG пайплайн?", "Как поймать циклический импорт?",
        "Что такое декораторы в Python?", "Как оптимизировать SQL запросы?",
        "Что такое JWT токены?", "Расскажи про паттерн Singleton."
    ]
 
    results = []
    ollama_latencies = []
    groq_latencies = []
 
    for idx, q in enumerate(bench_questions, 1):
        # Groq
        t0 = time.perf_counter()
        groq_reply = await groq_client_func(user_prompt=q)
        t_groq = time.perf_counter() - t0
        groq_latencies.append(t_groq)
        groq_tps = len(groq_reply.split()) * 1.3 / t_groq
 
        # Ollama — асинхронно через httpx
        ram_before = psutil.virtual_memory().used / (1024 ** 3)
        t0 = time.perf_counter()
 
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                r = await client.post(
                    f"{OLLAMA_URL}/api/chat",
                    json={
                        "model": OLLAMA_MODEL,
                        "messages": [{"role": "user", "content": q}],
                        "stream": False
                    }
                )
                r.raise_for_status()
                ollama_reply = r.json()["message"]["content"]
        except Exception as e:
            logger.error(f"Ollama benchmark ошибка на вопросе {idx}: {e}")
            ollama_reply = ""
 
        t_ollama = time.perf_counter() - t0
        ollama_latencies.append(t_ollama)
        ram_after = psutil.virtual_memory().used / (1024 ** 3)
        ollama_tps = len(ollama_reply.split()) * 1.3 / t_ollama if t_ollama > 0 else 0
        ram_usage = max(0.0, ram_after - ram_before)
 
        results.append({
            "ID": idx,
            "Вопрос": q,
            "Groq Latency (s)": round(t_groq, 3),
            "Groq Tokens/sec": round(groq_tps, 1),
            "Groq Cost ($)": 0.00015,
            "Ollama Latency (s)": round(t_ollama, 3),
            "Ollama Tokens/sec": round(ollama_tps, 1),
            "Ollama RAM (GB)": round(ram_usage, 2)
        })
 
    df = pd.DataFrame(results)
    report_path = "reports/benchmark_report.xlsx"
    df.to_excel(report_path, index=False)
 
    summary_text = (
        "📊 *Результаты бенчмарка (20 вопросов):*\n\n"
        f"⚡ *Groq (Облако):*\n"
        f"• p50 Latency: {calculate_percentile(groq_latencies, 50):.2f}s\n"
        f"• p95 Latency: {calculate_percentile(groq_latencies, 95):.2f}s\n"
        f"• p99 Latency: {calculate_percentile(groq_latencies, 99):.2f}s\n\n"
        f"🔒 *Ollama ({OLLAMA_MODEL}):*\n"
        f"• p50 Latency: {calculate_percentile(ollama_latencies, 50):.2f}s\n"
        f"• p95 Latency: {calculate_percentile(ollama_latencies, 95):.2f}s\n"
        f"• p99 Latency: {calculate_percentile(ollama_latencies, 99):.2f}s\n"
    )
    return summary_text
 
 
async def call_ollama_with_tools(user_message: str, tools_schema: list, model_name: str = "qwen2.5:7b") -> tuple:
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(
                f"{OLLAMA_URL}/api/chat",
                json={
                    "model": model_name,
                    "messages": [{"role": "user", "content": user_message}],
                    "tools": tools_schema,
                    "stream": False
                }
            )
            r.raise_for_status()
            message = r.json()["message"]
 
        tool_calls = message.get("tool_calls")
        if tool_calls:
            for tool in tool_calls:
                args = tool["function"].get("arguments", {})
                if isinstance(args, str):
                    json.loads(args)
            return "success", tool_calls
        return "text_reply", message.get("content", "")
 
    except json.JSONDecodeError as je:
        error_info = f"Кривой JSON: {je.doc} (Ошибка: {je.msg})"
        with open("logs/ollama_json_errors.txt", "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Модель: {model_name} | Ошибка: {error_info}\n")
        return "json_error", error_info
    except Exception as e:
        return "error", str(e)
 
 
async def pull_ollama_model_stream(model_name: str, message_to_edit, bot):
    _, _, free_space = shutil.disk_usage("/")
    free_gb = free_space / (1024 ** 3)
 
    if free_gb < 5.0:
        await bot.edit_message_text(
            f"❌ Недостаточно места! Доступно: {free_gb:.2f} GB, нужно минимум 5 GB.",
            chat_id=message_to_edit.chat.id,
            message_id=message_to_edit.message_id
        )
        return False
 
    url = f"{OLLAMA_URL}/api/pull"
    payload = {"name": model_name, "stream": True}
    last_update = time.time()
 
    try:
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream("POST", url, json=payload) as response:
                if response.status_code != 200:
                    await bot.edit_message_text(
                        f"❌ Модель `{model_name}` не найдена в реестре Ollama.",
                        chat_id=message_to_edit.chat.id,
                        message_id=message_to_edit.message_id
                    )
                    return False
 
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    data = json.loads(line)
                    status = data.get("status", "")
                    total = data.get("total", 0)
                    completed = data.get("completed", 0)
 
                    if total > 0:
                        percent = (completed / total) * 100
                        text = f"📥 Скачивание `{model_name}`...\nПрогресс: *{percent:.2f}%*\nСтатус: _{status}_"
                    else:
                        text = f"🔄 Статус: _{status}_"
 
                    if time.time() - last_update > 5.0:
                        try:
                            await bot.edit_message_text(
                                text,
                                chat_id=message_to_edit.chat.id,
                                message_id=message_to_edit.message_id,
                                parse_mode="Markdown"
                            )
                            last_update = time.time()
                        except Exception:
                            pass
 
        await bot.edit_message_text(
            f"🔥 Модель `{model_name}` скачана. Прогрев...",
            chat_id=message_to_edit.chat.id,
            message_id=message_to_edit.message_id
        )
 
        async with httpx.AsyncClient(timeout=60) as client:
            await client.post(
                f"{OLLAMA_URL}/api/generate",
                json={"model": model_name, "prompt": "hot-up", "stream": False}
            )
 
        global OLLAMA_MODEL
        OLLAMA_MODEL = model_name
 
        await bot.edit_message_text(
            f"✅ Модель `{model_name}` загружена и активна!",
            chat_id=message_to_edit.chat.id,
            message_id=message_to_edit.message_id
        )
        return True
 
    except httpx.NetworkError:
        await bot.edit_message_text(
            "❌ Ошибка сети: Ollama недоступен.",
            chat_id=message_to_edit.chat.id,
            message_id=message_to_edit.message_id
        )
    except Exception as e:
        await bot.edit_message_text(
            f"❌ Сбой загрузки: {e}",
            chat_id=message_to_edit.chat.id,
            message_id=message_to_edit.message_id
        )
    return False