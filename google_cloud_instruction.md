# Инструкция по развертыванию и запуску бота

В этом руководстве описано, как склонировать репозиторий, настроить ключи Google API и запустить бота на локальной машине.

## 1. Подготовка окружения

1. **Склонируйте репозиторий:**
   ```
   git clone https://github.com/LambShon/IntecTestovoe.git
   cd IntecTestovoe
   ```

2. **Создайте и активируйте виртуальное окружение:**
   - На Windows:
     ```
     python -m venv .venv
     .venv\Scripts\activate
     ```
   - На Linux/Mac:
     ```
     python3 -m venv .venv
     source .venv/bin/activate
     ```

3. **Установите зависимости:**
   ```
   pip install -r requirements.txt
   ```

## 2. Настройка переменных окружения (.env)

В корневой директории проекта создайте файл `.env` со следующим содержимым:

```env
# Токен вашего Telegram-бота (получите у @BotFather)
TELEGRAM_BOT_TOKEN=ваш_токен_здесь

# Порт, на котором запустится локальный OAuth-сервер (по умолчанию 8080)
OAUTH_PORT=8080

# URL для возврата после авторизации (должен совпадать с тем, что указан в Google Console)
OAUTH_REDIRECT_URL=http://127.0.0.1:8080
```

## 3. Настройка Google Cloud и получение `credentials.json`

Бот работает с Google Calendar API, поэтому необходимо получить авторизационные ключи:

1. Перейдите в [Google Cloud Console](https://console.cloud.google.com/).
2. Создайте новый проект (или выберите существующий).
3. Перейдите в раздел **APIs & Services -> Library** и найдите **Google Calendar API**. Нажмите **Enable** (Включить).
4. Перейдите в раздел **OAuth consent screen** (Экран согласия OAuth):
   - Выберите тип `External` (Внешний).
   - Заполните обязательные поля (название приложения, email).
   - На шаге Scopes добавьте область видимости: `.../auth/calendar.readonly`.
   - На шаге Test users добавьте свой Google-аккаунт (email), с которого будете тестировать бота.
5. Перейдите в раздел **Credentials** (Учетные данные):
   - Нажмите **Create Credentials** -> **OAuth client ID**.
   - Application type: **Web application**.
   - В разделе **Authorized redirect URIs** обязательно добавьте: `http://127.0.0.1:8080/oauth2callback`.
   - Нажмите Create.
6. Скачайте полученный JSON-файл клиента.
7. Переименуйте скачанный файл в `credentials.json` и положите его **в корень вашего проекта** (рядом с `main.py`).

## 4. Запуск бота

После того как файл `.env` заполнен, а `credentials.json` находится в папке с проектом, можно запускать бота:

```
python main.py
```

В консоли должны появиться сообщения об успешном старте планировщика и веб-сервера. После этого вы можете написать `/start` вашему боту в Telegram!

> **Примечание по безопасности:** При первом запуске бот автоматически сгенерирует файл `.encryption_key`. Он используется для надежного шифрования токенов пользователей в базе данных. Не добавляйте `.env`, `credentials.json`, `database.sqlite` и `.encryption_key` в открытые коммиты! (Они уже добавлены в `.gitignore`).
