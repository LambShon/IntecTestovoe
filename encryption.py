"""
Модуль шифрования пользовательских данных.

Используется библиотека cryptography (Fernet — симметричное шифрование AES-128-CBC).
Ключ шифрования генерируется автоматически при первом запуске и сохраняется
в файл .encryption_key рядом с проектом. Этот файл НЕЛЬЗЯ терять — без него
расшифровать данные в БД будет невозможно.

Зачем это нужно:
- OAuth-токены пользователей (access_token, refresh_token) — это чувствительные данные.
- Если БД утечёт (например, через бэкап или доступ к серверу), злоумышленник
  НЕ сможет использовать токены без ключа шифрования.
"""
import os
import logging
from cryptography.fernet import Fernet

logger = logging.getLogger(__name__)

KEY_FILE = os.path.join(os.path.dirname(__file__), ".encryption_key")

def _load_or_create_key() -> bytes:
    """Загружает ключ шифрования из файла или генерирует новый."""
    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, "rb") as f:
            key = f.read().strip()
            logger.debug("Ключ шифрования загружен из файла")
            return key
    else:
        key = Fernet.generate_key()
        with open(KEY_FILE, "wb") as f:
            f.write(key)
        logger.info("Сгенерирован новый ключ шифрования и сохранён в %s", KEY_FILE)
        return key

_fernet = Fernet(_load_or_create_key())

def encrypt(data: str) -> str:
    """Шифрует строку и возвращает base64-encoded результат."""
    return _fernet.encrypt(data.encode("utf-8")).decode("utf-8")

def decrypt(data: str) -> str:
    """Расшифровывает base64-encoded строку обратно в исходный текст."""
    return _fernet.decrypt(data.encode("utf-8")).decode("utf-8")
