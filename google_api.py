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

def get_auth_url(telegram_id: int) -> str:
    state = str(telegram_id)
    flow = get_oauth_flow(state=state)
    auth_url, _ = flow.authorization_url(prompt='consent', access_type='offline')
    flows_cache[state] = flow
    logger.info("Сгенерирована ссылка авторизации для пользователя %s", telegram_id)
    return auth_url

def exchange_code(code: str, state: str) -> dict:
    flow = flows_cache.pop(state, None)
    if not flow:
        logger.warning("Flow не найден в кэше для state=%s, создаём новый", state)
        flow = get_oauth_flow(state=state)
    flow.fetch_token(code=code)
    creds = flow.credentials
    logger.info("Токены успешно получены для пользователя (state=%s)", state)
    return {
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

def get_upcoming_events(creds_dict: dict, max_results=10):
    service = get_calendar_service(creds_dict)
    if not service:
        return []
    now = datetime.datetime.utcnow().isoformat() + 'Z'
    events_result = service.events().list(
        calendarId='primary', timeMin=now,
        maxResults=max_results, singleEvents=True,
        orderBy='startTime').execute()
    events = events_result.get('items', [])
    logger.debug("Получено %d предстоящих событий", len(events))
    return events

def get_past_events(creds_dict: dict, max_results=10):
    service = get_calendar_service(creds_dict)
    if not service:
        return []
    now = datetime.datetime.utcnow()
    # Fetch events from the last 30 days to find recent past events
    time_min = (now - datetime.timedelta(days=30)).isoformat() + 'Z'
    now_iso = now.isoformat() + 'Z'
    events_result = service.events().list(
        calendarId='primary', timeMin=time_min, timeMax=now_iso,
        singleEvents=True, orderBy='startTime').execute()
    events = events_result.get('items', [])
    logger.debug("Получено %d прошедших событий", len(events))
    # Sort descending by start time and take max_results
    return sorted(events, key=lambda x: x['start'].get('dateTime', x['start'].get('date')), reverse=True)[:max_results]
