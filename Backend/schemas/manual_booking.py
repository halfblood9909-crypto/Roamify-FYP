"""Customer decisions and manual facts, never browser-authored prices."""
from typing import Annotated,Literal
from pydantic import Field,field_validator
from Backend.schemas.trip import Contract
from Backend.schemas.supplier_quote import timestamp
from urllib.parse import urlsplit

Id=Annotated[str,Field(pattern=r'^[a-f0-9]{32}$')]
Revision=Annotated[int,Field(ge=1,le=1000000)]
Hash=Annotated[str,Field(pattern=r'^[a-f0-9]{64}$')]
class CreateQuoteReview(Contract):
    result_set_id:Id
    tier:Literal['economy','standard','premium']

class ApproveQuote(Contract):
    review_hash:Hash
    expected_revision:Revision
    scope_and_total_accepted:bool=False
    supplier_terms_read:bool=False
    manual_request_understood:bool=False

class SubmitBooking(Contract):
    review_hash:Hash
    expected_revision:Revision

class WithdrawBooking(Contract):
    expected_revision:Revision

class RecordSupplierUpdate(Contract):
    expected_revision:Revision
    review_hash:Hash
    component_id:Annotated[str,Field(pattern=r'^[a-zA-Z0-9_-]{1,128}$')]
    action:Literal['contacted','confirmed','unavailable','cancelled']
    observed_at:str
    supplier_reference:Annotated[str,Field(min_length=1,max_length=200)]
    source_url:Annotated[str,Field(min_length=1,max_length=2000)]
    evidence:Annotated[str,Field(min_length=30,max_length=12000)]
    public_note:Annotated[str,Field(max_length=1000)]=''
    actual_supplier_response:bool=False
    final_reservation_not_availability:bool=False
    exact_approved_scope_and_terms:bool=False
    all_supplier_confirmation_conditions_met:bool=False

    @field_validator('observed_at')
    @classmethod
    def instant(cls,v):return timestamp(v).isoformat()

    @field_validator('source_url')
    @classmethod
    def url(cls,v):
        p=urlsplit(v)
        if p.scheme!='https' or not p.hostname or p.username or p.password or p.fragment:raise ValueError('Use an HTTPS evidence/source URL without credentials or a fragment.')
        return v
