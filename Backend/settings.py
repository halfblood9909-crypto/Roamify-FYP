"""Provider secrets stay on the server; existing environment wins over .env."""
import os
from pathlib import Path
import re
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError

load_dotenv(Path(__file__).with_name('.env'), override=False)

# Google SDKs treat even an empty emulator variable as an emulator endpoint.
# Empty entries in the documented .env template mean cloud mode, not dns:///.
for _emulator_key in ('FIRESTORE_EMULATOR_HOST', 'FIREBASE_AUTH_EMULATOR_HOST'):
    if os.environ.get(_emulator_key) == '':
        os.environ.pop(_emulator_key, None)


class ConfigurationError(ValueError):
    """Safe startup error: never include environment values or credentials."""


class Settings(BaseModel):
    model_config = ConfigDict(extra='forbid')
    gemini_api_key: SecretStr = SecretStr('')
    gemini_model: str = Field(default='gemini-3.5-flash-lite', pattern=r'^[a-zA-Z0-9][a-zA-Z0-9.\-]{0,99}$')
    weather_enabled: bool = True
    catalog_backend: str = 'json'
    firestore_project_id: str = ''
    firestore_database: str = '(default)'
    firestore_emulator_host: str = ''
    saved_trips_enabled: bool = False
    firebase_auth_emulator_host: str = ''
    firebase_web_api_key: str = ''


def get_settings() -> Settings:
    enabled = os.getenv('WEATHER_ENABLED', 'true').strip().lower()
    if enabled not in {'true', 'false'}:
        raise ConfigurationError('Invalid server configuration: WEATHER_ENABLED must be true or false.')
    backend = os.getenv('CATALOG_BACKEND', 'json').strip()
    project = os.getenv('FIRESTORE_PROJECT_ID', '').strip()
    database = os.getenv('FIRESTORE_DATABASE', '(default)').strip()
    emulator = os.getenv('FIRESTORE_EMULATOR_HOST', '').strip()
    saving = os.getenv('SAVED_TRIPS_ENABLED', 'false').strip().lower()
    auth_emulator = os.getenv('FIREBASE_AUTH_EMULATOR_HOST', '').strip()
    web_key = os.getenv('FIREBASE_WEB_API_KEY', '').strip()
    if os.getenv('FIRESTORE_EMULATOR_HOST','')!=emulator or os.getenv('FIREBASE_AUTH_EMULATOR_HOST','')!=auth_emulator:
        raise ConfigurationError('Emulator host settings must not contain surrounding whitespace.')
    if saving not in {'true', 'false'}:
        raise ConfigurationError('SAVED_TRIPS_ENABLED must be true or false.')
    if backend not in {'json', 'firestore'}:
        raise ConfigurationError('CATALOG_BACKEND must be json or firestore.')
    if backend == 'firestore' and not re.fullmatch(r'[a-z][a-z0-9-]{4,62}', project):
        raise ConfigurationError('Firestore requires a valid FIRESTORE_PROJECT_ID.')
    if not re.fullmatch(r'\(default\)|[a-z][a-z0-9-]{2,62}', database):
        raise ConfigurationError('Invalid FIRESTORE_DATABASE.')
    if emulator and (not re.fullmatch(r'(127\.0\.0\.1|localhost):[0-9]{1,5}', emulator)
                     or not 1 <= int(emulator.rsplit(':', 1)[1]) <= 65535
                     or not project.startswith('demo-')):
        raise ConfigurationError('Local emulator requires a loopback host:port and demo- project ID.')
    if auth_emulator and (not re.fullmatch(r'(127\.0\.0\.1|localhost):[0-9]{1,5}', auth_emulator)
                         or not 1 <= int(auth_emulator.rsplit(':',1)[1]) <= 65535 or not project.startswith('demo-')):
        raise ConfigurationError('Auth emulator requires a loopback host:port and demo- project ID.')
    if saving == 'true':
        if not re.fullmatch(r'[a-z][a-z0-9-]{4,62}', project):
            raise ConfigurationError('Saved trips require FIRESTORE_PROJECT_ID.')
        if bool(emulator) != bool(auth_emulator):
            raise ConfigurationError('Local saving requires both Auth and Firestore emulators; do not mix local and cloud identity.')
        if not auth_emulator and (not web_key or project.startswith('demo-')):
            raise ConfigurationError('Cloud saving requires a real Firebase project and public web API configuration.')
    try:
        return Settings(gemini_api_key=os.getenv('GEMINI_API_KEY', '').strip(),
                        gemini_model=os.getenv('GEMINI_MODEL', 'gemini-3.5-flash-lite').strip(),
                        weather_enabled=enabled == 'true', catalog_backend=backend,
                        firestore_project_id=project, firestore_database=database,
                        firestore_emulator_host=emulator, saved_trips_enabled=saving == 'true',
                        firebase_auth_emulator_host=auth_emulator, firebase_web_api_key=web_key)
    except ValidationError:
        raise ConfigurationError('Invalid server configuration: check GEMINI_MODEL format.') from None


def weather_enabled():
    return get_settings().weather_enabled


def gemini_key():
    return get_settings().gemini_api_key.get_secret_value()


def gemini_model():
    return get_settings().gemini_model
