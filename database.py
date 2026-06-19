import aiosqlite
import json
import os
import logging
from encryption import encrypt, decrypt

logger = logging.getLogger(__name__)

DB_PATH = os.path.join(os.path.dirname(__file__), "database.sqlite")

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS users (
                telegram_id INTEGER PRIMARY KEY,
                reminder_minutes INTEGER DEFAULT 15,
                credentials TEXT,
                calendar_id TEXT DEFAULT 'primary'
            )
        ''')
        await db.execute('''
            CREATE TABLE IF NOT EXISTS reminders (
                event_id TEXT,
                telegram_id INTEGER,
                notified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (event_id, telegram_id)
            )
        ''')
        await db.commit()

        try:
            await db.execute("ALTER TABLE users ADD COLUMN calendar_id TEXT DEFAULT 'primary'")
            await db.commit()
        except aiosqlite.OperationalError:
            pass
    logger.info("База данных инициализирована")

async def get_user(telegram_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT reminder_minutes, credentials, calendar_id FROM users WHERE telegram_id = ?", (telegram_id,)) as cursor:
            row = await cursor.fetchone()
            if row:
                creds = None
                if row[1]:
                    try:
                        creds = json.loads(decrypt(row[1]))
                    except Exception:
                        logger.warning("Не удалось расшифровать токены пользователя %s (возможно, старый формат)", telegram_id)
                        creds = json.loads(row[1])
                return {"reminder_minutes": row[0], "credentials": creds, "calendar_id": row[2] if len(row) > 2 else 'primary'}
            return None

async def add_or_update_user(telegram_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute('''
            INSERT INTO users (telegram_id, reminder_minutes)
            VALUES (?, 15)
            ON CONFLICT(telegram_id) DO NOTHING
        ''', (telegram_id,))
        await db.commit()
    logger.info("Пользователь %s зарегистрирован или уже существует", telegram_id)

async def update_reminder_minutes(telegram_id: int, minutes: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET reminder_minutes = ? WHERE telegram_id = ?", (minutes, telegram_id))
        await db.commit()
    logger.info("Пользователь %s установил напоминание за %d мин.", telegram_id, minutes)

async def save_credentials(telegram_id: int, creds_dict: dict):
    encrypted = encrypt(json.dumps(creds_dict))
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET credentials = ? WHERE telegram_id = ?", (encrypted, telegram_id))
        await db.commit()
    logger.info("Токены пользователя %s зашифрованы и сохранены", telegram_id)

async def get_all_authenticated_users():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT telegram_id, reminder_minutes, credentials, calendar_id FROM users WHERE credentials IS NOT NULL") as cursor:
            rows = await cursor.fetchall()
            result = []
            for r in rows:
                try:
                    creds = json.loads(decrypt(r[2]))
                except Exception:
                    logger.warning("Не удалось расшифровать токены пользователя %s, пропуск", r[0])
                    continue
                result.append({"telegram_id": r[0], "reminder_minutes": r[1], "credentials": creds, "calendar_id": r[3] if len(r) > 3 else 'primary'})
            return result

async def is_event_notified(telegram_id: int, event_id: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT 1 FROM reminders WHERE telegram_id = ? AND event_id = ?", (telegram_id, event_id)) as cursor:
            row = await cursor.fetchone()
            return row is not None

async def mark_event_notified(telegram_id: int, event_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO reminders (event_id, telegram_id) VALUES (?, ?)", (event_id, telegram_id))
        await db.commit()
    logger.debug("Событие %s для пользователя %s помечено как отправленное", event_id, telegram_id)

async def set_calendar_id(telegram_id: int, calendar_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET calendar_id = ? WHERE telegram_id = ?", (calendar_id, telegram_id))
        await db.commit()
    logger.info("Пользователь %s выбрал календарь %s", telegram_id, calendar_id)
