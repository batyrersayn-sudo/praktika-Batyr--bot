from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types
import asyncpg
import config
import logging

logger = logging.getLogger(__name__)

app = Server("batyr-mcp")

# --- TOOLS ---
@app.list_tools()
async def list_tools():
    return [
        types.Tool(
            name="search_users",
            description="Поиск пользователей в базе данных",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Имя или username для поиска"}
                },
                "required": ["query"]
            }
        )
    ]

@app.call_tool()
async def call_tool(name: str, arguments: dict):
    if name == "search_users":
        query = arguments.get("query", "")
        try:
            conn = await asyncpg.connect(config.DB_URL)
            rows = await conn.fetch(
                "SELECT username, full_name, role, message_count FROM users WHERE username ILIKE $1 OR full_name ILIKE $1",
                f"%{query}%"
            )
            await conn.close()
            if not rows:
                return [types.TextContent(type="text", text="Никого не найдено.")]
            result = "\n".join(
                f"{r['full_name']} (@{r['username']}) [{r['role']}] — {r['message_count']} сообщений"
                for r in rows
            )
            return [types.TextContent(type="text", text=result)]
        except Exception as e:
            return [types.TextContent(type="text", text=f"Ошибка: {e}")]
    return [types.TextContent(type="text", text="Инструмент не найден")]

# --- RESOURCES ---
@app.list_resources()
async def list_resources():
    return [
        types.Resource(
            uri="batyr://templates/welcome",
            name="Шаблон приветствия",
            description="Шаблон приветственного сообщения для новых пользователей",
            mimeType="text/plain"
        ),
        types.Resource(
            uri="batyr://templates/help",
            name="Шаблон помощи",
            description="Шаблон сообщения со списком команд",
            mimeType="text/plain"
        )
    ]

@app.read_resource()
async def read_resource(uri: str):
    if str(uri) == "batyr://templates/welcome":
        return "Привет! Я Batyr AI — умный ассистент. Задавай любые вопросы!"
    elif str(uri) == "batyr://templates/help":
        return (
            "Доступные команды:\n"
            "/start — начать\n"
            "/reset — сбросить историю\n"
            "/files — файлы проекта\n"
            "/tools — список MCP инструментов\n"
            "/users — список пользователей\n"
            "/mystats — моя статистика\n"
            "/export — экспорт в CSV"
        )
    raise ValueError(f"Ресурс не найден: {uri}")

# --- PROMPTS ---
@app.list_prompts()
async def list_prompts():
    return [
        types.Prompt(
            name="analyze_user",
            description="Промпт для анализа активности пользователя",
            arguments=[
                types.PromptArgument(name="username", description="Username пользователя", required=True)
            ]
        ),
        types.Prompt(
            name="daily_report",
            description="Промпт для генерации ежедневного отчёта",
            arguments=[]
        )
    ]

@app.get_prompt()
async def get_prompt(name: str, arguments: dict):
    if name == "analyze_user":
        username = arguments.get("username", "unknown")
        return types.GetPromptResult(
            description="Анализ пользователя",
            messages=[
                types.PromptMessage(
                    role="user",
                    content=types.TextContent(
                        type="text",
                        text=f"Проанализируй активность пользователя @{username} в Telegram-боте Batyr AI. Дай рекомендации."
                    )
                )
            ]
        )
    elif name == "daily_report":
        return types.GetPromptResult(
            description="Ежедневный отчёт",
            messages=[
                types.PromptMessage(
                    role="user",
                    content=types.TextContent(
                        type="text",
                        text="Сгенерируй краткий ежедневный отчёт по активности пользователей бота Batyr AI."
                    )
                )
            ]
        )
    raise ValueError(f"Промпт не найден: {name}")

async def run():
    async with stdio_server() as (read, write):
        await app.run(read, write, app.create_initialization_options())

if __name__ == "__main__":
    import asyncio
    asyncio.run(run())
