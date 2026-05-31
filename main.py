import asyncio
import logging
import json
import urllib.request
from aiogram import Bot, Dispatcher
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web
from config import BOT_TOKEN
from handlers import common
from utils.logger import setup_logger
from services.mcp_http_server import create_mcp_app

setup_logger()

WEBHOOK_PORT = 8080
MCP_PORT = 8081

async def get_ngrok_url() -> str:
    await asyncio.sleep(2)
    try:
        with urllib.request.urlopen("http://localhost:4040/api/tunnels") as r:
            data = json.loads(r.read())
            url = data["tunnels"][0]["public_url"]
            if url.startswith("http://"):
                url = url.replace("http://", "https://")
            return url
    except Exception as e:
        logging.error(f"Не удалось получить ngrok URL: {e}")
        return None

async def on_startup(bot: Bot, webhook_url: str):
    await bot.set_webhook(webhook_url)
    logging.info(f"Webhook установлен: {webhook_url}")

async def on_shutdown(bot: Bot):
    await bot.delete_webhook()
    logging.info("Webhook удалён")

async def main():
    # Инициализируем бота с поддержкой HTML/Markdown по умолчанию (удобно для плашек)
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    
    # Регистрируем роутер из common.py
    dp.include_router(common.router)

    logging.info("Получаем ngrok URL...")
    webhook_url = await get_ngrok_url()

    # Запускаем MCP HTTP сервер
    mcp_app = create_mcp_app()
    mcp_runner = web.AppRunner(mcp_app)
    await mcp_runner.setup()
    mcp_site = web.TCPSite(mcp_runner, "0.0.0.0", MCP_PORT)
    await mcp_site.start()
    logging.info(f"MCP HTTP сервер запущен на порту {MCP_PORT}")

    if not webhook_url:
        logging.warning("ngrok недоступен — запускаем в режиме polling")
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
        return

    webhook_path = "/webhook"
    full_url = f"{webhook_url}{webhook_path}"

    async def startup():
        await on_startup(bot, full_url)

    async def shutdown():
        await on_shutdown(bot)

    dp.startup.register(startup)
    dp.shutdown.register(shutdown)

    app = web.Application()
    
    # Передаем bot в хэндлер вебхука
    handler = SimpleRequestHandler(dispatcher=dp, bot=bot)
    handler.register(app, path=webhook_path)
    setup_application(app, dp, bot=bot)

    logging.info(f"Запускаем webhook сервер на порту {WEBHOOK_PORT}")
    logging.info(f"Публичный URL: {full_url}")

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", WEBHOOK_PORT)
    await site.start()

    # Держим приложение запущенным
    await asyncio.Event().wait()

if __name__ == "__main__":
    asyncio.run(main())