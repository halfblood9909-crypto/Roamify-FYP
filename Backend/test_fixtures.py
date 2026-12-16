"""Complete provider-contract fixtures for service/API tests (no network)."""
from datetime import timedelta
from Backend.weather import LOCATIONS


def unavailable_forecast(destination, start, end):
    label, latitude, longitude = LOCATIONS[destination]
    return {'status': 'unavailable', 'source': 'Open-Meteo', 'source_url': 'https://open-meteo.com/',
            'location': label, 'latitude': latitude, 'longitude': longitude, 'timezone': 'Asia/Karachi',
            'fetched_at': None, 'days': [],
            'missing_dates': [str(start + timedelta(days=i)) for i in range((end-start).days + 1)],
            'message': 'Forecast unavailable.', 'code': 'WEATHER_UNAVAILABLE'}


SAMPLE_GENERATION = {'method': 'deterministic', 'status': 'not_configured',
                     'message': 'Sample planning rules.', 'catalog_validated': True,
                     'code': 'GEMINI_NOT_CONFIGURED'}
