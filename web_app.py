import logging
from aiohttp import web
import database
import google_api

logger = logging.getLogger(__name__)

async def oauth2callback(request: web.Request):
    code = request.query.get('code')
    state = request.query.get('state')
    bot = request.app['bot']
    
    if not code or not state:
        logger.warning("OAuth callback вызван без code или state")
        return web.Response(text="Missing code or state", status=400)
    
    try:
        telegram_id, creds_dict = google_api.exchange_code(code, state)
        await database.save_credentials(telegram_id, creds_dict)
        logger.info("Пользователь %s успешно авторизован через OAuth", telegram_id)
        
        try:
            await bot.send_message(telegram_id, "✅ Календарь успешно подключен! Теперь вы будете получать напоминания.")
        except Exception as msg_e:
            logger.error("Ошибка при отправке сообщения в Telegram: %s", msg_e)
            
        return web.Response(text="Успешная авторизация! Можете вернуться в Telegram бота и пользоваться им. Окно можно закрыть.")
    except Exception as e:
        logger.error("Ошибка OAuth для state=%s: %s", state, e, exc_info=True)
        return web.Response(text=f"Ошибка авторизации: {e}", status=500)

def create_app(bot):
    app = web.Application()
    app['bot'] = bot
    app.router.add_get('/oauth2callback', oauth2callback)
    return app
