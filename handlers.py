import logging
from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message
from datetime import datetime
import database
import google_api

logger = logging.getLogger(__name__)

router = Router()

@router.message(CommandStart())
async def cmd_start(message: Message):
    await database.add_or_update_user(message.from_user.id)
    user = await database.get_user(message.from_user.id)
    
    if user and user.get("credentials"):
        logger.info("/start от пользователя %s — уже авторизован", message.from_user.id)
        await message.answer("Вы уже авторизованы! Можете использовать команды /set_reminder и /history.")
    else:
        try:
            auth_url = google_api.get_auth_url(message.from_user.id)
            logger.info("/start от пользователя %s — отправлена ссылка авторизации", message.from_user.id)
            await message.answer(
                "Привет! Я бот для напоминаний из Google Calendar.\n"
                "Для начала работы, пожалуйста, авторизуйтесь в Google:\n\n"
                f"{auth_url}\n\n"
                "После успешной авторизации возвращайтесь сюда!"
            )
        except FileNotFoundError:
            logger.error("Файл credentials.json не найден!")
            await message.answer("Бот пока не настроен (отсутствует credentials.json). Следуйте инструкциям в google_cloud_instruction.md.")

@router.message(Command("set_reminder"))
async def cmd_set_reminder(message: Message):
    args = message.text.split()
    if len(args) < 2 or not args[1].isdigit():
        await message.answer("Пожалуйста, укажите количество минут. Пример: /set_reminder 15")
        return
    
    minutes = int(args[1])
    if minutes < 1:
        await message.answer("Количество минут должно быть больше 0.")
        return
    
    await database.update_reminder_minutes(message.from_user.id, minutes)
    logger.info("Пользователь %s: /set_reminder %d", message.from_user.id, minutes)
    await message.answer(f"Отлично! Теперь я буду напоминать о событиях за {minutes} минут(ы).")

def format_datetime(iso_str: str) -> str:
    if not iso_str:
        return "Неизвестно"
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return iso_str

@router.message(Command("history"))
async def cmd_history(message: Message):
    user = await database.get_user(message.from_user.id)
    if not user or not user.get("credentials"):
        await message.answer("Вы не авторизованы. Используйте /start.")
        return
    
    events = google_api.get_past_events(user["credentials"], max_results=10)
    if not events:
        await message.answer("История встреч пуста.")
        return
    
    logger.info("Пользователь %s запросил /history, найдено %d событий", message.from_user.id, len(events))
    
    text = "Последние прошедшие встречи:\n"
    for i, event in enumerate(events, 1):
        title = event.get("summary", "Без названия")
        start = event['start'].get('dateTime', event['start'].get('date'))
        formatted_start = format_datetime(start)
        text += f"{i}. [{formatted_start}] {title}\n"
    
    await message.answer(text)
