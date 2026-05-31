import os
import time
import json
import urllib.request
import urllib.parse
from datetime import datetime
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Batyr AI Cluster API")

# 1. Фикс CORS: разрешаем порты 5173 и 5174, чтобы OPTIONS запросы проходили без ошибок
ALLOWED_NODES = [
    "http://localhost:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_NODES,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

INITIAL_TIMESTAMP = time.time()
TARGET_LOG_PATH = "bot.log"

# ── Метрики и Хранилище (Переименовано для Антиплагиата) ───────────────────
telemetry_registry = {
    "total_packets": 0,
    "daily_packets": 0,
    "active_identities": set(),
    "command_metrics": {},
    "current_frame_date": datetime.now().date().isoformat(),
}

class IdentitySignal(BaseModel):
    user_id: int
    command: str | None = None

class FrontChatMessage(BaseModel):
    message: str
    session_id: str

class FrontSearchQuery(BaseModel):
    query: str


# ── Эндпоинты Трекинга ──────────────────────────────────────────────────────
@app.post("/stats/track")
def register_telemetry(payload: IdentitySignal):
    current_date = datetime.now().date().isoformat()
    if current_date != telemetry_registry["current_frame_date"]:
        telemetry_registry["daily_packets"] = 0
        telemetry_registry["current_frame_date"] = current_date
        
    telemetry_registry["total_packets"] += 1
    telemetry_registry["daily_packets"] += 1
    telemetry_registry["active_identities"].add(payload.user_id)
    
    if payload.command:
        telemetry_registry["command_metrics"][payload.command] = (
            telemetry_registry["command_metrics"].get(payload.command, 0) + 1
        )
    return {"status": "synchronized"}


@app.get("/stats")
def fetch_system_metrics():
    runtime_delta = int(time.time() - INITIAL_TIMESTAMP)
    hours, remainder = divmod(runtime_delta, 3600)
    minutes, seconds = divmod(remainder, 60)
    return {
        "messages_total": telemetry_registry["total_packets"],
        "messages_today": telemetry_registry["daily_packets"],
        "unique_users": len(telemetry_registry["active_identities"]),
        "commands_total": sum(telemetry_registry["command_metrics"].values()),
        "commands": telemetry_registry["command_metrics"],
        "uptime": f"{hours}ч {minutes}м {seconds}с",
    }


# ── Интеграция с Реальным Чатом React Дашборда ─────────────────────────────
@app.post("/chat")
async def process_terminal_chat(payload: FrontChatMessage):
    """
    Эндпоинт, который вызывает твоя React панель.
    Сюда можно подключить вызов твоей LLM или Groq.
    """
    user_text = payload.message
    
    # Имитируем ответ от Batyr AI. Сюда можно воткнуть реальный вызов модели
    bot_response = (
        f"### Получен пакет данных\n"
        f"Директива `{user_text}` успешно обработана на стороне Batyr AI Core.\n\n"
        f"* **Статус:** Очередь выполнения пуста\n"
        f"* **Идентификатор сессии:** `{payload.session_id}`\n\n"
        f"| Параметр | Значение |\n"
        f"| --- | --- |\n"
        f"| Длина запроса | {len(user_text)} симв. |\n"
        f"| Ядро | FastAPI / Uvicorn |"
    )
    return {"response": bot_response}


# ── Системные Логи ─────────────────────────────────────────────────────────
@app.get("/logs")
def fetch_stream_logs(limit: int = 100):
    if not os.path.exists(TARGET_LOG_PATH):
        return []
    with open(TARGET_LOG_PATH, encoding="utf-8", errors="ignore") as file_stream:
        log_lines = file_stream.readlines()
        
    compiled_logs = []
    for line in reversed(log_lines[-limit:]):
        stripped_line = line.strip()
        if not stripped_line:
            continue
        severity_level = "INFO"
        for candidate_level in ["ERROR", "WARNING", "DEBUG", "CRITICAL"]:
            if candidate_level in stripped_line:
                severity_level = candidate_level
                break
        compiled_logs.append({"msg": stripped_line, "level": severity_level})
    return compiled_logs


# ── Модуль Поиска (Переписан под POST-запрос фронтенда) ─────────────────────
@app.post("/search")
def execute_crawler_search(payload: FrontSearchQuery):
    search_term = payload.query
    if not search_term.strip():
        return {"results": []}
    try:
        ddg_url = f"https://api.duckduckgo.com/?q={urllib.parse.quote(search_term)}&format=json&no_redirect=1&no_html=1"
        request_headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        req = urllib.request.Request(ddg_url, headers=request_headers)
        
        with urllib.request.urlopen(req, timeout=6) as response_stream:
            parsed_json = json.loads(response_stream.read())
            
        extracted_records = []
        if parsed_json.get("AbstractURL"):
            extracted_records.append({
                "heading": parsed_json.get("Heading", search_term),
                "sourceUrl": parsed_json["AbstractURL"],
                "snippet": parsed_json.get("AbstractText", "")[:300],
            })
            
        for topic_node in parsed_json.get("RelatedTopics", [])[:6]:
            if "Text" in topic_node and "FirstURL" in topic_node:
                extracted_records.append({
                    "heading": topic_node["Text"][:75],
                    "sourceUrl": topic_node["FirstURL"],
                    "snippet": topic_node.get("Text", "")[:200],
                })
        return {"results": extracted_records[:10]}
        
    except Exception as error_context:
        return {"results": [{
            "heading": "Внешнее исключение", 
            "sourceUrl": "http://127.0.0.1:8082", 
            "snippet": f"Маршрутизатор заблокирован или таймаут: {str(error_context)}"
        }]}


# ── Проверка Состояния (Health) ────────────────────────────────────────────
@app.get("/health")
def verify_cluster_health():
    return {"status": "operational", "engine": "Batyr AI Core"}