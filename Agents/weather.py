"""Use the same bounded forecast cache as independent weather lookups."""
from Backend.schemas.providers import Forecast
from Backend.services.weather_lookup import lookup_forecast


def get_weather(trip, fetcher):
    # The API already validated TripRequest. Avoid rechecking today's date in
    # a different query schema halfway through a run (e.g. across midnight).
    return Forecast.model_validate(lookup_forecast(trip, fetcher=fetcher))
