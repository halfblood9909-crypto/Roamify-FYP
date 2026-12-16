from typing import Annotated
import re
from pydantic import Field, field_validator
from Backend.schemas.trip import Contract

ResourceId = Annotated[str, Field(pattern=r'^[a-f0-9]{32}$')]
Revision = Annotated[str, Field(pattern=r'^[a-f0-9]{64}$')]


class SaveRequest(Contract):
    result_id: ResourceId
    expected_revision: Revision
    title: Annotated[str, Field(min_length=1,max_length=80)] | None = None

    @field_validator('title')
    @classmethod
    def clean_title(cls, value):
        if value is None: return value
        if any(ord(char) < 32 for char in value): raise ValueError('Use a plain trip title.')
        value = re.sub(r'\s+', ' ', value).strip()
        if not value: raise ValueError('Enter a trip title.')
        return value
