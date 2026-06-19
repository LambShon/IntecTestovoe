import asyncio
import os
import sys
import logging
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiohttp import web

import database
from handlers import router
from web_app import create_app
from scheduler import check_reminders

load_dotenv()

LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)-18s | %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

log_file = os.path.join(os.path.dirname(__file__), "bot.log")

logging.basicConfig(
    level=logging.DEBUG,
    format=LOG_FORMAT,
    datefmt=LOG_DATE_FORMAT,
    handlers=[
        logging.FileHandler(log_file, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ]
)

logging.getLogger("aiogram").setLevel(logging.WARNING)
logging.getLogger("aiohttp").setLevel(logging.WARNING)
logging.getLogger("apscheduler").setLevel(logging.WARNING)
logging.getLogger("googleapiclient").setLevel(logging.WARNING)
logging.getLogger("google.auth").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

async def main():
    await database.init_db()

    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not bot_token or bot_token == "your_telegram_bot_token_here":
        logger.critical("Токен бота не задан в .env! Завершение.")
        sys.exit(1)

    bot = Bot(token=bot_token)
    
    await bot.set_my_commands([
        BotCommand(command="start", description="Авторизация и начало работы"),
        BotCommand(command="calendars", description="Выбрать активный календарь"),
        BotCommand(command="set_reminder", description="Настроить время напоминаний"),
        BotCommand(command="history", description="История прошедших встреч")
    ])
    dp = Dispatcher()
    dp.include_router(router)

    scheduler = AsyncIOScheduler()
    scheduler.add_job(check_reminders, 'interval', minutes=1, args=[bot])
    scheduler.start()
    logger.info("Планировщик напоминаний запущен (интервал: 1 мин)")

    port = int(os.getenv("OAUTH_PORT", "8080"))
    app = create_app(bot)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
    logger.info("Веб-сервер OAuth запущен на порту %d", port)

    logger.info("Бот запущен и готов к работе!")
    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await runner.cleanup()
        await bot.session.close()
        logger.info("Бот остановлен")

if __name__ == "__main__":
    asyncio.run(main())
