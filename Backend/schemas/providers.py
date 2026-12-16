from datetime import datetime
from typing import Annotated, Literal
from pydantic import Field, field_validator, model_validator
from Backend.schemas.trip import Contract, iso_date

ProviderCode = Literal[
    'PLAN_BUDGET_BASELINE',
    'PLAN_TIER_POLICY',
    'GEMINI_NOT_CONFIGURED', 'GEMINI_INVALID_CONFIG', 'GEMINI_TIMEOUT',
    'GEMINI_RATE_LIMIT', 'GEMINI_AUTH_ERROR', 'GEMINI_MODEL_NOT_FOUND',
    'GEMINI_UNAVAILABLE', 'GEMINI_INVALID_OUTPUT', 'GEMINI_CONNECTION_ERROR',
    'WEATHER_DISABLED', 'WEATHER_OUTSIDE_RANGE', 'WEATHER_TIMEOUT',
    'WEATHER_RATE_LIMIT', 'WEATHER_UNAVAILABLE', 'WEATHER_INVALID_OUTPUT',
]


class Generation(Contract):
    method: Literal['deterministic', 'gemini']
    status: Literal['not_configured', 'fallback', 'assisted']
    catalog_validated: Literal[True]
    message: str
    model: str | None = None
    code: ProviderCode | None = None

    @field_validator('catalog_validated', mode='before')
    @classmethod
    def boolean_only(cls, value):
        if value is not True:
            raise ValueError('Catalog validation must be true.')
        return value

    @model_validator(mode='after')
    def method_matches_status(self):
        if (self.method == 'gemini') != (self.status == 'assisted'):
            raise ValueError('Generation method and status do not agree.')
        if self.method == 'gemini' and (not self.model or self.code is not None):
            raise ValueError('Assisted generation requires a model and no failure code.')
        return self


class ForecastDay(Contract):
    date: str
    code: Annotated[int, Field(strict=True)]
    condition: str
    low_c: Annotated[float, Field(ge=-100, le=70)]
    high_c: Annotated[float, Field(ge=-100, le=70)]
    precipitation_probability: Annotated[float, Field(ge=0, le=100)] | None

    @field_validator('date')
    @classmethod
    def valid_date(cls, value):
        iso_date(value)
        return value

    @field_validator('code')
    @classmethod
    def valid_code(cls, value):
        if value not in {0, 1, 2, 3, 45, 48, 51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 71, 73, 75, 77, 80, 81, 82, 85, 86, 95, 96, 97, 99}:
            raise ValueError('Unknown WMO weather code.')
        return value

    @model_validator(mode='after')
    def temperature_order(self):
        if self.low_c > self.high_c:
            raise ValueError('Weather minimum exceeds maximum.')
        return self


class Forecast(Contract):
    status: Literal['available', 'partial', 'unavailable', 'outside_forecast_range']
    source: Literal['Open-Meteo']
    source_url: Literal['https://open-meteo.com/']
    location: str
    latitude: Annotated[float, Field(ge=-90, le=90)]
    longitude: Annotated[float, Field(ge=-180, le=180)]
    timezone: Literal['Asia/Karachi']
    fetched_at: str | None
    days: list[ForecastDay]
    missing_dates: list[str]
    message: str
    code: ProviderCode | None = None

    @field_validator('fetched_at')
    @classmethod
    def timestamp(cls, value):
        if value is not None:
            parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
            if parsed.tzinfo is None:
                raise ValueError('Forecast timestamp must include timezone.')
        return value

    @model_validator(mode='after')
    def coverage(self):
        dates = [day.date for day in self.days]
        for value in self.missing_dates:
            iso_date(value)
        all_dates = dates + self.missing_dates
        if len(set(all_dates)) != len(all_dates) or dates != sorted(dates):
            raise ValueError('Forecast dates overlap, repeat or are unsorted.')
        if self.days and not self.fetched_at:
            raise ValueError('Forecast data requires a fetch timestamp.')
        if self.status == 'available' and (not self.days or self.missing_dates):
            raise ValueError('Available forecast must cover every date.')
        if self.status == 'partial' and (not self.days or not self.missing_dates):
            raise ValueError('Partial forecast requires available and missing dates.')
        if self.status in {'unavailable', 'outside_forecast_range'} and self.days:
            raise ValueError('Unavailable forecast cannot contain forecast days.')
        return self
