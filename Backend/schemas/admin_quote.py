"""Human-reviewed exact-scope quotes; unknown amounts remain null."""
from datetime import datetime,timezone,timedelta
from typing import Annotated,Literal
from urllib.parse import urlsplit
from pydantic import Field,field_validator,model_validator
from Backend.schemas.trip import Contract,DestinationName,iso_date
from Backend.schemas.supplier_quote import timestamp,Breakdown

Text=Annotated[str,Field(max_length=200)]
Amount=Annotated[int,Field(ge=0,le=1_000_000_000)]
class DraftCharge(Contract):
    name: Annotated[str,Field(min_length=1,max_length=100)]
    amount_minor:Amount|None=None
    treatment:Literal['included','additional']='additional'

class DraftPricing(Contract):
    display_amount_minor:Amount|None=None
    mandatory_charges:Annotated[list[DraftCharge],Field(max_length=20)]=Field(default_factory=list)
    mandatory_charges_complete:bool=False
    charges_statement:Annotated[str,Field(max_length=2000)]=''

    def complete(self):
        if self.display_amount_minor is None or not self.mandatory_charges_complete or any(c.amount_minor is None for c in self.mandatory_charges):
            raise ValueError('Confirm all mandatory taxes/fees and their amounts; unknown is not zero.')
        return Breakdown.model_validate({**self.model_dump(),
            'total_minor':self.display_amount_minor+sum(c.amount_minor for c in self.mandatory_charges if c.treatment=='additional')})

class AdminQuoteDraft(Contract):
    category:Literal['stay','transport','activity','meal','transfer']
    destination:DestinationName
    listing_id:Annotated[str,Field(pattern=r'^[a-z0-9][a-z0-9-]{0,99}$')]
    supplier:Annotated[str,Field(min_length=1,max_length=200)]
    supplier_reference:Text=''
    start_date:str
    end_date:str
    people:Annotated[int,Field(ge=1,le=20)]
    party_basis:Literal['adults_only']='adults_only'
    visitor_category:Literal['domestic','student','foreign']='domestic'
    currency:Literal['PKR']='PKR'
    availability:Literal['unknown','available','request_only','unavailable']='unknown'
    rooms:Annotated[int,Field(ge=1,le=20)]|None=None
    room_type:Text=''
    origin:Text=''
    pricing:DraftPricing=Field(default_factory=DraftPricing)
    return_pricing:DraftPricing|None=None
    observed_at:str|None=None
    valid_until:str|None=None
    source_url:Annotated[str,Field(max_length=2000)]=''
    evidence:Annotated[str,Field(max_length=12000)]=''
    inclusions:Annotated[str,Field(max_length=2000)]=''
    exclusions:Annotated[str,Field(max_length=2000)]=''
    supplier_terms:Annotated[str,Field(max_length=4000)]=''
    payment_terms:Annotated[str,Field(max_length=4000)]=''
    cancellation_terms:Annotated[str,Field(max_length=4000)]=''
    booking_terms_confirmed:bool=False
    covers_meals:bool=False
    covers_local_transfers:bool=False
    covers_activities:bool=False
    full_service_confirmed:bool=False
    covered_activity_ids:Annotated[list[Annotated[str,Field(pattern=r'^[a-z0-9][a-z0-9-]{0,99}$')]],Field(max_length=30)]=Field(default_factory=list)

    @field_validator('start_date','end_date')
    @classmethod
    def date(cls,v):return str(iso_date(v))
    @field_validator('observed_at','valid_until')
    @classmethod
    def instant(cls,v):return timestamp(v).isoformat() if v else None
    @field_validator('source_url')
    @classmethod
    def url(cls,v):
        if v:
            u=urlsplit(v)
            if u.scheme!='https' or not u.hostname or u.username or u.password or u.fragment:
                raise ValueError('Use an HTTPS source URL without credentials or fragment.')
        return v
    @model_validator(mode='after')
    def scope(self):
        nights=(iso_date(self.end_date)-iso_date(self.start_date)).days
        if nights<0 or nights>14 or (self.category!='activity' and nights<1):raise ValueError('Hotel/transport scope is 1–14 nights; activity scope may be one day.')
        if self.category!='transport' and self.return_pricing is not None:raise ValueError('Return fare applies only to transport.')
        if self.category!='stay' and (self.rooms is not None or self.room_type):raise ValueError('Rooms apply only to stays.')
        if self.category not in ('stay','transport') and (self.covers_meals or self.covers_local_transfers or self.covers_activities):raise ValueError('Whole-trip included coverage is recorded only on hotel/return-transport packages.')
        if self.observed_at and self.valid_until and timestamp(self.valid_until)<=timestamp(self.observed_at):raise ValueError('Expiry must follow quote observation.')
        return self

    def reviewed_total(self,now=None):
        now=now or datetime.now(timezone.utc)
        if self.availability!='available':raise ValueError('Supplier availability must be explicitly confirmed.')
        if not self.observed_at or not self.valid_until:raise ValueError('Observation and expiry timestamps are required.')
        observed,expiry=timestamp(self.observed_at),timestamp(self.valid_until)
        if not observed<=now<min(expiry,observed+timedelta(hours=24)):raise ValueError('Only current quotes, rechecked within 24 hours or earlier supplier expiry, can be published.')
        if iso_date(self.start_date)<now.astimezone(timezone(timedelta(hours=5))).date():raise ValueError('Cannot publish a quote for past travel dates.')
        if not self.source_url or len(self.evidence.strip())<30 or not self.supplier_reference.strip():raise ValueError('Supplier reference, HTTPS source and substantive quote evidence are required.')
        if (self.covers_meals or self.covers_local_transfers or self.covers_activities) and len(self.inclusions.strip())<30:raise ValueError('Describe explicit supplier-confirmed coverage for all quoted adults and all trip dates. Breakfast alone is not full meal coverage.')
        if self.category in ('meal','transfer') and (not self.full_service_confirmed or len(self.supplier_terms.strip())<30):raise ValueError('Explicitly confirm and describe every required meal/local-transfer service for every quoted adult and date. Partial services cannot fill the full-trip cost.')
        if self.category=='stay' and (not self.rooms or not self.room_type.strip()):raise ValueError('Confirm exact room quantity and room type for the full group.')
        if self.category=='transport' and (not self.origin.strip() or self.return_pricing is None):raise ValueError('Independently quoted outward and return fares and origin are required.')
        total=self.pricing.complete().total_minor
        if self.category=='transport':total+=self.return_pricing.complete().total_minor
        return total

    def effective_until(self):
        if not self.observed_at or not self.valid_until:return None
        return min(timestamp(self.valid_until),timestamp(self.observed_at)+timedelta(hours=24)).isoformat()
