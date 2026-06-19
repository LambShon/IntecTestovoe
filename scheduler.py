import logging
import database
import google_api
from datetime import datetime, timezone
from aiogram import Bot

logger = logging.getLogger(__name__)

def parse_iso_datetime(iso_str: str) -> datetime:
    return datetime.fromisoformat(iso_str)

async def check_reminders(bot: Bot):
    users = await database.get_all_authenticated_users()
    now = datetime.now(timezone.utc)
    logger.debug("Проверка напоминаний: %d авторизованных пользователей", len(users))
    
    for user in users:
        telegram_id = user["telegram_id"]
        reminder_minutes = user["reminder_minutes"]
        creds = user["credentials"]
        calendar_id = user.get("calendar_id", "primary")
        
        try:
            events = google_api.get_upcoming_events(creds, max_results=15, calendar_id=calendar_id)
        except Exception as e:
            logger.error("Ошибка получения событий для пользователя %s: %s", telegram_id, e)
            continue
            
        for event in events:
            event_id = event["id"]
            start_info = event['start']
            
            start_str = start_info.get('dateTime')
            if not start_str:
                logger.debug("Событие '%s' пропущено (событие на весь день)", event.get("summary", "Без названия"))
                continue
                
            start_time = parse_iso_datetime(start_str)
            time_diff = start_time - now
            minutes_until_start = int(time_diff.total_seconds() / 60)
            
            if minutes_until_start < 0:
                continue
                
            logger.debug("Событие '%s', осталось минут: %d (настройка: %d)", event.get("summary", "Без названия"), minutes_until_start, reminder_minutes)
            
            if 0 <= minutes_until_start <= reminder_minutes:
                if not await database.is_event_notified(telegram_id, event_id):
                    title = event.get("summary", "Без названия")
                    link = event.get("htmlLink", "")
                    meet_link = event.get("hangoutLink", "")
                    
                    if meet_link:
                        link_str = f"Ссылка на видеоконференцию: {meet_link}\nСсылка на календарь: {link}"
                    else:
                        link_str = f"Ссылка: {link}"
                    
                    formatted_start = start_time.astimezone().strftime("%d.%m.%Y %H:%M")
                    
                    msg = (
                        f"⏰ Напоминание!\n"
                        f"Встреча: \"{title}\"\n"
                        f"Время: {formatted_start}\n"
                        f"{link_str}"
                    )
                    
                    try:
                        await bot.send_message(telegram_id, msg)
                        await database.mark_event_notified(telegram_id, event_id)
                        logger.info("Напоминание отправлено пользователю %s: %s", telegram_id, title)
                    except Exception as e:
                        logger.error("Ошибка отправки сообщения пользователю %s: %s", telegram_id, e)
