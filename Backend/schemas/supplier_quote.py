"""Reviewed, exact-group supplier quotes. All arithmetic is integer PKR paise."""
from datetime import datetime, timedelta
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from Backend.schemas.trip import Contract, DestinationName, iso_date
from Backend.schemas.catalog import CatalogId, Name

Minor = Annotated[int, Field(ge=0, le=1_000_000_000)]


def timestamp(value):
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if result.utcoffset() is None:
            raise ValueError()
        return result
    except (ValueError, TypeError):
        raise ValueError('Quote timestamps require an explicit timezone.') from None


class Charge(Contract):
    name: Name
    amount_minor: Minor
    treatment: Literal['included', 'additional']


class Breakdown(Contract):
    # display amount already contains all charges marked included.
    display_amount_minor: Minor
    mandatory_charges: Annotated[list[Charge], Field(max_length=20)]
    total_minor: Minor
    mandatory_charges_complete: Literal[True]
    charges_statement: Annotated[str, Field(min_length=10, max_length=2000)]

    @model_validator(mode='after')
    def reconcile(self):
        names = [c.name.casefold() for c in self.mandatory_charges]
        if len(names) != len(set(names)):
            raise ValueError('Duplicate mandatory charge.')
        included = sum(c.amount_minor for c in self.mandatory_charges if c.treatment == 'included')
        extra = sum(c.amount_minor for c in self.mandatory_charges if c.treatment == 'additional')
        if included > self.display_amount_minor or self.total_minor != self.display_amount_minor + extra:
            raise ValueError('All-in amount must reconcile without adding included taxes twice.')
        return self


class Leg(Contract):
    origin: Name
    destination: Name
    service_date: str
    service_class: Name
    passengers: Annotated[int, Field(ge=1, le=20)]
    pricing: Breakdown

    @field_validator('service_date')
    @classmethod
    def valid_date(cls, value):
        return str(iso_date(value))


class SupplierQuote(Contract):
    id: CatalogId
    listing_id: CatalogId
    kind: Literal['stay', 'transport']
    destination: DestinationName
    name: Name
    supplier: Name
    currency: Literal['PKR']
    start_date: str
    end_date: str
    people: Annotated[int, Field(ge=1, le=20)]
    visitor_category: Literal['domestic', 'student', 'foreign']
    # Current trip contract has no ages: adult-only quotes require explicit consent.
    party_basis: Literal['adults_only']
    rooms: Annotated[int, Field(ge=1, le=20)] | None = None
    room_type: Name | None = None
    origin: Name | None = None
    hotel_pricing: Breakdown | None = None
    legs: Annotated[list[Leg], Field(max_length=2)] = Field(default_factory=list)
    total_minor: Minor
    source_url: str
    observed_at: str
    valid_until: str
    reviewed_by: Name
    evidence_file: Annotated[str, Field(pattern=r'^[a-z0-9][a-z0-9-]*\.(?:txt|json)$', max_length=120)]
    evidence_sha256: Annotated[str, Field(pattern=r'^[0-9a-f]{64}$')]
    inclusions: Annotated[list[Name], Field(max_length=30)]
    exclusions: Annotated[list[Name], Field(max_length=30)]

    @field_validator('start_date', 'end_date')
    @classmethod
    def valid_date(cls, value):
        return str(iso_date(value))

    @field_validator('source_url')
    @classmethod
    def safe_source(cls, value):
        parsed = urlsplit(value)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError('Quote source must be a public HTTPS URL without credentials.')
        return value

    @model_validator(mode='after')
    def exact_scope(self):
        observed, expiry = timestamp(self.observed_at), timestamp(self.valid_until)
        if expiry <= observed or expiry - observed > timedelta(hours=24):
            raise ValueError('Recheck quotes within 24 hours or earlier supplier expiry.')
        if not 1 <= (iso_date(self.end_date) - iso_date(self.start_date)).days <= 14:
            raise ValueError('Quote must cover the entire trip stay.')
        if self.kind == 'stay':
            if not self.rooms or not self.room_type or not self.hotel_pricing or self.legs or self.origin:
                raise ValueError('Hotel quote needs room type, quantity and full charges; no transport legs.')
            if self.total_minor != self.hotel_pricing.total_minor:
                raise ValueError('Hotel quote total does not reconcile.')
        else:
            if not self.origin or len(self.legs) != 2 or self.hotel_pricing or self.rooms or self.room_type:
                raise ValueError('Transport needs independently quoted outward and return legs.')
            outward, inbound = self.legs
            if (outward.origin != self.origin or outward.destination != self.destination
                    or inbound.origin != self.destination or inbound.destination != self.origin
                    or outward.service_date != self.start_date or inbound.service_date != self.end_date
                    or any(leg.passengers != self.people for leg in self.legs)):
                raise ValueError('Both legs must match the exact route, dates and party.')
            if self.total_minor != sum(leg.pricing.total_minor for leg in self.legs):
                raise ValueError('Return fare must sum both independent legs, not double one fare.')
        return self


class QuoteFile(Contract):
    schema_version: Literal[1]
    quotes: Annotated[list[SupplierQuote], Field(max_length=500)]

    @model_validator(mode='after')
    def unique_ids(self):
        ids = [q.id for q in self.quotes]
        if len(ids) != len(set(ids)):
            raise ValueError('Duplicate quote ID.')
        return self
