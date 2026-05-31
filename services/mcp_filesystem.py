import asyncio
import logging
import shutil
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

logger = logging.getLogger(__name__)

ALLOWED_DIR = "C:/Users/Lenovo/OneDrive/Desktop/praktika"

async def get_files_list() -> str:
    """Получить список файлов через MCP filesystem сервер"""

    if not shutil.which("npx"):
        logger.error("npx не найден в PATH — установи Node.js")
        return "❌ Ошибка: npx не найден. Установи Node.js."

    try:
        server_params = StdioServerParameters(
            command="npx",
            args=["-y", "@modelcontextprotocol/server-filesystem", ALLOWED_DIR]
        )

        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(
                    "list_directory",
                    arguments={"path": ALLOWED_DIR}
                )
                return result.content[0].text

    except ExceptionGroup as eg:
        for i, exc in enumerate(eg.exceptions):
            logger.error(f"MCP sub-exception [{i+1}/{len(eg.exceptions)}]: {type(exc).__name__}: {exc}")
        return f"❌ Ошибка MCP: {eg.exceptions[0]}"

    except Exception as e:
        logger.error(f"MCP ошибка: {type(e).__name__}: {e}")
        return f"❌ Ошибка MCP: {e}"
