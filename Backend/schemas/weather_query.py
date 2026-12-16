from datetime import date
from pydantic import field_validator, ValidationInfo
from Backend.schemas.trip import Contract, DestinationName, iso_date
from Backend.clock import today_in_pakistan


class WeatherQuery(Contract):
    destination: DestinationName
    start_date: date
    end_date: date

    @field_validator('start_date', 'end_date', mode='before')
    @classmethod
    def parse_date(cls, value):
        return iso_date(value)

    @field_validator('start_date')
    @classmethod
    def future_date(cls, value):
        if value < today_in_pakistan():
            raise ValueError('Choose today or a future forecast date.')
        return value

    @field_validator('end_date')
    @classmethod
    def date_range(cls, value, info: ValidationInfo):
        start = info.data.get('start_date')
        if start is not None and not 0 <= (value-start).days <= 14:
            raise ValueError('Choose a forecast range of 1 to 15 days.')
        return value
