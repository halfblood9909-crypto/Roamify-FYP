"""Bounded 15-minute forecast cache; no itinerary or Gemini calls."""
from collections import OrderedDict
from copy import deepcopy
from threading import Lock
from time import monotonic
from Backend.weather import forecast
from Backend.settings import weather_enabled
from Backend.schemas.providers import Forecast

_cache = OrderedDict()
_lock = Lock()


def lookup_forecast(query, *, fetcher=None):
    provider = fetcher or forecast
    key = (query.destination, query.start_date, query.end_date, weather_enabled(), provider)
    with _lock:
        cached = _cache.get(key)
        if cached and cached[0] > monotonic():
            _cache.move_to_end(key)
            return deepcopy(cached[1])
    result = Forecast.model_validate(provider(query.destination, query.start_date, query.end_date)).model_dump(mode='json')
    if result['status'] in {'available', 'partial'}:
        with _lock:
            _cache[key] = (monotonic()+900, deepcopy(result))
            _cache.move_to_end(key)
            while len(_cache) > 64:
                _cache.popitem(last=False)
    return result
