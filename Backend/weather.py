"""Date-specific Open-Meteo forecasts; missing data never becomes a sunny day."""
from datetime import datetime, date, timedelta, timezone
import math
import httpx
from Backend.settings import weather_enabled
from Backend.provider_errors import weather_failure_code
from Backend.schemas.providers import Forecast

# Representative town centres, not a forecast for an entire valley or road.
LOCATIONS = {
    'Hunza': ('Karimabad / Hunza', 36.32692, 74.66141),
    'Skardu': ('Skardu town', 35.29787, 75.63372),
    'Murree': ('Murree town', 33.90836, 73.3903),
    'Swat': ('Mingora / Swat', 34.7795, 72.36265),
    'Lahore': ('Lahore city', 31.558, 74.35071),
}
VALID_CODES = {0, 1, 2, 3, 45, 48, 51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 71, 73, 75, 77, 80, 81, 82, 85, 86, 95, 96, 97, 99}


def condition(code):
    if code == 0: return 'Clear sky'
    if code in {1, 2, 3}: return 'Partly cloudy' if code != 3 else 'Overcast'
    if code in {45, 48}: return 'Fog'
    if code in {51, 53, 55, 56, 57}: return 'Drizzle / freezing drizzle'
    if code in {61, 63, 65, 66, 67, 80, 81, 82}: return 'Rain / showers'
    if code in {71, 73, 75, 77, 85, 86}: return 'Snow / snow showers'
    return 'Thunderstorm'


def forecast(destination, start, end, *, client=None, today=None):
    today = today or datetime.now(timezone(timedelta(hours=5))).date()
    label, latitude, longitude = LOCATIONS[destination]
    dates = [str(start + timedelta(days=i)) for i in range((end - start).days + 1)]
    result = {'status': 'unavailable', 'source': 'Open-Meteo', 'source_url': 'https://open-meteo.com/',
              'location': label, 'latitude': latitude, 'longitude': longitude,
              'timezone': 'Asia/Karachi', 'fetched_at': None, 'days': [], 'missing_dates': dates,
              'message': 'Forecast unavailable. Check conditions before travelling.'}
    if start > today + timedelta(days=15):
        return result | {'status': 'outside_forecast_range', 'code': 'WEATHER_OUTSIDE_RANGE', 'message': 'These dates are beyond the 16-day forecast window. Check again closer to departure.'}
    if not weather_enabled():
        return result | {'code': 'WEATHER_DISABLED', 'message': 'Live weather is disabled on this server.'}
    params = {'latitude': latitude, 'longitude': longitude, 'timezone': 'Asia/Karachi', 'forecast_days': 16,
              'daily': 'weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max'}
    try:
        if client is None:
            with httpx.Client(timeout=httpx.Timeout(5, connect=3), follow_redirects=False) as owned:
                response = owned.get('https://api.open-meteo.com/v1/forecast', params=params)
        else:
            response = client.get('https://api.open-meteo.com/v1/forecast', params=params)
        response.raise_for_status()
        data = response.json()
        units = data['daily_units']
        if units['temperature_2m_max'] != '°C' or units['temperature_2m_min'] != '°C' or units['precipitation_probability_max'] != '%':
            raise ValueError('Unexpected weather units')
        daily = data['daily']
        seen = set()
        for index, day in enumerate(daily['time']):
            if day not in dates or day in seen: continue
            seen.add(day)
            low, high = daily['temperature_2m_min'][index], daily['temperature_2m_max'][index]
            code = daily['weather_code'][index]
            rain = daily['precipitation_probability_max'][index]
            numeric = lambda value: type(value) in (int, float) and math.isfinite(value)
            if not numeric(low) or not numeric(high) or not -100 <= low <= high <= 70 or type(code) is not int or code not in VALID_CODES: continue
            if rain is not None and (not numeric(rain) or not 0 <= rain <= 100): continue
            result['days'].append({'date': day, 'code': code, 'condition': condition(code), 'low_c': low, 'high_c': high, 'precipitation_probability': rain})
        result['days'].sort(key=lambda item: item['date'])
        available = {item['date'] for item in result['days']}
        result['missing_dates'] = [day for day in dates if day not in available]
        result['fetched_at'] = datetime.now(timezone.utc).isoformat()
        if result['days']:
            result['status'] = 'partial' if result['missing_dates'] else 'available'
            result['message'] = 'Forecast available for some trip dates only.' if result['missing_dates'] else 'Daily forecast for your trip dates.'
        else:
            result['code'] = 'WEATHER_INVALID_OUTPUT'
        Forecast.model_validate(result)
        return result
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
        return result | {'status': 'unavailable', 'days': [], 'missing_dates': dates, 'fetched_at': None,
                         'message': 'Forecast unavailable. Check conditions before travelling.',
                         'code': weather_failure_code(error)}
