import logging
from aiohttp import web
import database
import google_api

logger = logging.getLogger(__name__)

async def oauth2callback(request: web.Request):
    code = request.query.get('code')
    state = request.query.get('state')
    
    if not code or not state:
        logger.warning("OAuth callback вызван без code или state")
        return web.Response(text="Missing code or state", status=400)
    
    try:
        telegram_id = int(state)
        creds_dict = google_api.exchange_code(code, state)
        await database.save_credentials(telegram_id, creds_dict)
        logger.info("Пользователь %s успешно авторизован через OAuth", telegram_id)
        return web.Response(text="Успешная авторизация! Можете вернуться в Telegram бота и пользоваться им. Окно можно закрыть.")
    except Exception as e:
        logger.error("Ошибка OAuth для state=%s: %s", state, e, exc_info=True)
        return web.Response(text=f"Ошибка авторизации: {e}", status=500)

def create_app():
    app = web.Application()
    app.router.add_get('/oauth2callback', oauth2callback)
    return app
