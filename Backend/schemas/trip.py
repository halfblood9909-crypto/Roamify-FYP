from datetime import date
from typing import Annotated, Literal
import re
from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator
from Backend.clock import today_in_pakistan

DestinationName = Literal['Hunza', 'Skardu', 'Murree', 'Swat', 'Lahore']
Money = Annotated[int, Field(strict=True, ge=0)]
PositiveInt = Annotated[int, Field(strict=True, gt=0)]


class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, allow_inf_nan=False)


def iso_date(value):
    if type(value) is date:
        return value
    if isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise ValueError('Use a valid date in YYYY-MM-DD format.')


class TripRequest(Contract):
    destination: DestinationName
    start_date: date
    end_date: date
    budget: Annotated[int, Field(strict=True, gt=0, le=10_000_000)]
    people: Annotated[int, Field(strict=True, ge=1, le=20)]
    stay_id: Annotated[str, Field(pattern=r'^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$', max_length=100)] | None = None
    transport_id: Annotated[str, Field(pattern=r'^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$', max_length=100)] | None = None

    @field_validator('start_date', 'end_date', mode='before')
    @classmethod
    def parse_date(cls, value):
        return iso_date(value)

    @field_validator('start_date')
    @classmethod
    def check_departure(cls, value):
        if value < today_in_pakistan():
            raise ValueError('Choose today or a future departure date.')
        return value

    @field_validator('end_date')
    @classmethod
    def check_duration(cls, value, info: ValidationInfo):
        start = info.data.get('start_date')
        if start is not None and not 1 <= (value - start).days <= 14:
            raise ValueError('Choose a trip between 1 and 14 nights.')
        return value
