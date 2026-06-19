import os
import datetime
import logging
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from google.auth.transport.requests import Request
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

SCOPES = ['https://www.googleapis.com/auth/calendar.readonly']
CREDENTIALS_FILE = os.path.join(os.path.dirname(__file__), 'credentials.json')

def get_oauth_flow(state=None):
    if not os.path.exists(CREDENTIALS_FILE):
        raise FileNotFoundError(f"Missing {CREDENTIALS_FILE}")
    
    redirect_uri = os.getenv("OAUTH_REDIRECT_URL", "http://127.0.0.1:8080") + "/oauth2callback"
    flow = Flow.from_client_secrets_file(
        CREDENTIALS_FILE,
        scopes=SCOPES,
        state=state
    )
    flow.redirect_uri = redirect_uri
    return flow

# Кэш для хранения объектов Flow между генерацией ссылки и коллбеком (для PKCE verifier)
flows_cache = {}
# Кэш для привязки случайного state к telegram_id (защита от CSRF)
auth_sessions = {}

def get_auth_url(telegram_id: int) -> str:
    import uuid
    state = str(uuid.uuid4())
    flow = get_oauth_flow(state=state)
    auth_url, _ = flow.authorization_url(prompt='consent', access_type='offline')
    flows_cache[state] = flow
    auth_sessions[state] = telegram_id
    logger.info("Сгенерирована ссылка авторизации для пользователя %s (state=%s)", telegram_id, state)
    return auth_url

def exchange_code(code: str, state: str) -> tuple[int, dict]:
    flow = flows_cache.pop(state, None)
    telegram_id = auth_sessions.pop(state, None)
    
    if not telegram_id:
        raise ValueError("Недействительный или устаревший state (CSRF токен)")
        
    if not flow:
        logger.warning("Flow не найден в кэше для state=%s, создаём новый", state)
        flow = get_oauth_flow(state=state)
        
    flow.fetch_token(code=code)
    creds = flow.credentials
    logger.info("Токены успешно получены для пользователя %s", telegram_id)
    return telegram_id, {
        'token': creds.token,
        'refresh_token': creds.refresh_token,
        'token_uri': creds.token_uri,
        'client_id': creds.client_id,
        'client_secret': creds.client_secret,
        'scopes': creds.scopes
    }

def get_calendar_service(creds_dict: dict):
    creds = Credentials(
        token=creds_dict.get('token'),
        refresh_token=creds_dict.get('refresh_token'),
        token_uri=creds_dict.get('token_uri'),
        client_id=creds_dict.get('client_id'),
        client_secret=creds_dict.get('client_secret'),
        scopes=creds_dict.get('scopes')
    )
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            logger.debug("Токен обновлён через refresh_token")
        except Exception as e:
            logger.error("Ошибка обновления токена: %s", e)
            return None
    return build('calendar', 'v3', credentials=creds)

def get_upcoming_events(creds_dict: dict, max_results=10, calendar_id='primary'):
    service = get_calendar_service(creds_dict)
    if not service:
        return []
    now = datetime.datetime.utcnow().isoformat() + 'Z'
    try:
        events_result = service.events().list(
            calendarId=calendar_id, timeMin=now,
            maxResults=max_results, singleEvents=True,
            orderBy='startTime').execute()
        events = events_result.get('items', [])
    except Exception as e:
        logger.error("Ошибка получения предстоящих событий: %s", e)
        events = []
    logger.debug("Получено %d предстоящих событий", len(events))
    return events

def get_past_events(creds_dict: dict, max_results=10, calendar_id='primary'):
    service = get_calendar_service(creds_dict)
    if not service:
        return []
    now = datetime.datetime.utcnow()
    time_min = (now - datetime.timedelta(days=30)).isoformat() + 'Z'
    now_iso = now.isoformat() + 'Z'
    try:
        events_result = service.events().list(
            calendarId=calendar_id, timeMin=time_min, timeMax=now_iso,
            singleEvents=True, orderBy='startTime').execute()
        events = events_result.get('items', [])
    except Exception as e:
        logger.error("Ошибка получения прошедших событий: %s", e)
        events = []
    logger.debug("Получено %d прошедших событий", len(events))
    return sorted(events, key=lambda x: x['start'].get('dateTime', x['start'].get('date')), reverse=True)[:max_results]

def get_calendar_list(creds_dict: dict):
    service = get_calendar_service(creds_dict)
    if not service:
        return []
    try:
        calendars_result = service.calendarList().list().execute()
        return calendars_result.get('items', [])
    except Exception as e:
        logger.error("Ошибка получения списка календарей: %s", e)
        return []
