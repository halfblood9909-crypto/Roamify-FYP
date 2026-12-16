from typing import Annotated, Literal
from urllib.parse import urlsplit
from pydantic import Field, field_validator, model_validator
from Backend.schemas.trip import Contract, Money, PositiveInt, DestinationName, iso_date

CatalogId = Annotated[str, Field(pattern=r'^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$', max_length=100)]
Name = Annotated[str, Field(min_length=1, max_length=200)]


class Provenance(Contract):
    source_type: Literal['sample', 'curated', 'provider']
    source: Name
    recorded_on: str
    availability: Literal['unverified', 'available', 'unavailable']
    currency: Literal['PKR']
    price_unit: Literal['room_night', 'person_return', 'person_visit']

    @field_validator('recorded_on')
    @classmethod
    def check_date(cls, value):
        iso_date(value)
        return value


class CatalogRecord(Contract):
    id: CatalogId
    name: Name
    provenance: Provenance


class Stay(CatalogRecord):
    nightly_price: Money
    room_capacity: PositiveInt

    @model_validator(mode='after')
    def unit(self):
        if self.provenance.price_unit != 'room_night':
            raise ValueError('Stay must use room-night pricing.')
        return self


class Transport(CatalogRecord):
    return_price: Money

    @model_validator(mode='after')
    def unit(self):
        if self.provenance.price_unit != 'person_return':
            raise ValueError('Transport must use per-person return pricing.')
        return self


class Activity(CatalogRecord):
    price: Money
    category: Literal['culture', 'outdoor', 'food', 'unspecified'] = 'unspecified'
    weather_suitability: Literal['unreviewed', 'indoor', 'outdoor', 'mixed'] = 'unreviewed'
    suitability_basis: Annotated[str, Field(max_length=200)] | None = None

    @model_validator(mode='after')
    def unit(self):
        if self.provenance.price_unit != 'person_visit':
            raise ValueError('Activity must use per-person visit pricing.')
        return self


class ReviewedProvenance(Contract):
    source_type: Literal['curated'] = 'curated'
    source_url: Annotated[str, Field(max_length=500)]
    source_title: Name
    recorded_on: str
    review_status: Literal['public_source_reviewed'] = 'public_source_reviewed'
    availability: Literal['unverified'] = 'unverified'
    currency: Literal['PKR'] = 'PKR'
    price_unit: Literal['room_night', 'room_day', 'room_quote', 'vehicle_one_way', 'vehicle_back_to_back', 'person_visit', 'person_one_way', 'not_listed']
    price_basis: Annotated[str, Field(min_length=1, max_length=500)]
    limitations: Annotated[list[Name], Field(min_length=1, max_length=8)]

    @field_validator('source_url')
    @classmethod
    def public_url(cls, value):
        parsed = urlsplit(value)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError('Reviewed evidence requires a public HTTPS source URL.')
        return value

    @field_validator('recorded_on')
    @classmethod
    def date(cls, value):
        iso_date(value)
        return value


class ReviewedListing(Contract):
    id: CatalogId
    name: Name
    kind: Literal['stay', 'transport', 'activity']
    advertised_price: Money | None
    capacity: PositiveInt | None
    planning_eligible: Literal[False] = False
    area: Annotated[str, Field(max_length=200)] | None = None
    category: Literal['culture', 'outdoor', 'food', 'unspecified'] = 'unspecified'
    weather_suitability: Literal['unreviewed', 'indoor', 'outdoor', 'mixed'] = 'unreviewed'
    suitability_basis: Annotated[str, Field(max_length=200)] | None = None
    provenance: ReviewedProvenance

    @model_validator(mode='after')
    def quote_basis(self):
        unit = self.provenance.price_unit
        if self.kind == 'stay' and unit not in {'room_night', 'room_day', 'room_quote', 'not_listed'}:
            raise ValueError('Hotel review has an incompatible price basis.')
        if self.kind == 'transport' and unit not in {'vehicle_one_way', 'vehicle_back_to_back', 'person_one_way', 'not_listed'}:
            raise ValueError('Transport review must retain its actual vehicle price basis.')
        if self.kind == 'activity' and unit not in {'person_visit','not_listed'}:
            raise ValueError('Activity review must retain person-visit price basis.')
        if self.kind != 'activity' and self.weather_suitability != 'unreviewed':
            raise ValueError('Only activities have suitability labels.')
        if self.weather_suitability != 'unreviewed' and not self.suitability_basis:
            raise ValueError('Reviewed suitability needs an explicit basis.')
        if (unit == 'not_listed') != (self.advertised_price is None):
            raise ValueError('Unknown price must be null with a not-listed basis.')
        return self


class Destination(Contract):
    id: CatalogId
    name: DestinationName
    region: Name
    tagline: Name
    hotel: Stay
    transport: Transport
    activities: Annotated[list[Activity], Field(min_length=1, max_length=60)]
    activity_options: Annotated[list[Activity], Field(max_length=30)] = Field(default_factory=list)
    stay_options: Annotated[list[Stay], Field(max_length=30)] = Field(default_factory=list)
    transport_options: Annotated[list[Transport], Field(max_length=20)] = Field(default_factory=list)
    reviewed_stays: Annotated[list[ReviewedListing], Field(max_length=30)] = Field(default_factory=list)
    reviewed_transport: Annotated[list[ReviewedListing], Field(max_length=20)] = Field(default_factory=list)

    reviewed_activities: Annotated[list[ReviewedListing], Field(max_length=60)] = Field(default_factory=list)

    @model_validator(mode='after')
    def references(self):
        if self.id != self.name.lower():
            raise ValueError('Destination ID and name do not match.')
        records = [self.hotel, self.transport, *self.activities, *self.activity_options, *self.stay_options, *self.transport_options,
                   *self.reviewed_stays, *self.reviewed_transport, *self.reviewed_activities]
        ids = [record.id for record in records]
        if len(ids) != len(set(ids)) or any(not value.startswith(self.id + '-') for value in ids):
            raise ValueError('Catalog records must have unique destination-owned IDs.')
        if any(record.kind != 'activity' for record in self.reviewed_activities):
            raise ValueError('Reviewed activities must have activity kind.')
        if any(record.kind != 'stay' for record in self.reviewed_stays) or any(record.kind != 'transport' for record in self.reviewed_transport):
            raise ValueError('Reviewed records must belong to their matching collection.')
        return self
