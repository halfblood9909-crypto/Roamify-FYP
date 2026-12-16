"""Exact-scope published manual components, never a fabricated full trip total."""
from datetime import datetime,timezone
from typing import Annotated,Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import Field,field_validator,model_validator
from Backend.security.identity import signed_identity,Identity
from Backend.schemas.trip import Contract,DestinationName,iso_date
from Backend.schemas.admin_quote import AdminQuoteDraft
from Backend.api.admin_quotes import db,safe
from Backend.repositories.saved_trips import digest

router=APIRouter(prefix='/api/real/supplier-quotes',tags=['reviewed supplier quotes'])
class Lookup(Contract):
    destination:DestinationName
    category:Literal['stay','transport','activity','meal','transfer']
    listing_id:Annotated[str,Field(pattern=r'^[a-z0-9][a-z0-9-]{0,99}$')]
    start_date:str
    end_date:str
    people:Annotated[int,Field(ge=1,le=20)]
    visitor_category:Literal['domestic','student','foreign']
    adults_only_confirmed:bool=False
    rooms:Annotated[int,Field(ge=1,le=20)]|None=None
    room_type:Annotated[str,Field(max_length=200)]=''
    origin:Annotated[str,Field(max_length=200)]=''
    @field_validator('start_date','end_date')
    @classmethod
    def date(cls,v):return str(iso_date(v))

def eligible(d,body,now=None):
    if d.get('status')!='published' or not body.adults_only_confirmed:return None
    q=AdminQuoteDraft.model_validate(d['quote'])
    if d.get('evidence_sha256')!=digest(q.evidence):raise ValueError('Quote evidence integrity check failed.')
    if any(getattr(q,k)!=getattr(body,k) for k in ('destination','category','listing_id','start_date','end_date','people','visitor_category')):return None
    if q.category=='stay' and (q.rooms!=body.rooms or q.room_type!=body.room_type):return None
    if q.category=='transport' and q.origin!=body.origin:return None
    try:total=q.reviewed_total(now)
    except ValueError:return None
    if total!=d.get('total_minor'):raise ValueError('Quote integrity check failed.')
    return {'supplier':q.supplier,'category':q.category,'listing_id':q.listing_id,'destination':q.destination,
        'start_date':q.start_date,'end_date':q.end_date,'people':q.people,'currency':'PKR','amount_minor':total,
        'pricing':q.pricing.complete().model_dump(),'return_pricing':q.return_pricing.complete().model_dump() if q.return_pricing else None,
        'rooms':q.rooms,'room_type':q.room_type,'origin':q.origin,'valid_until':q.valid_until,'effective_until':q.effective_until(),'source_url':q.source_url,
        'inclusions':q.inclusions,'exclusions':q.exclusions,'supplier_terms':q.supplier_terms}

@router.post('/match')
def match(body:Lookup,identity:Annotated[Identity,Depends(signed_identity)]):
    def operation():
        from google.cloud.firestore_v1.base_query import FieldFilter
        docs=list(db().collection('supplier_quotes').where(filter=FieldFilter('status','==','published')).where(filter=FieldFilter('quote.listing_id','==',body.listing_id)).limit(101).stream(timeout=10))
        if len(docs)>100:raise HTTPException(503,detail='Quote matching requires a narrower registry index. No price substituted.')
        rows=[]
        for doc in docs:
            row=eligible(doc.to_dict(),body)
            if row:rows.append(dict(row,quote_id=doc.id,revision=doc.to_dict()['revision']))
        return {'items':rows,'total':None,'within_budget':None,'notice':'Reviewed component quotes only. No complete trip total or booking is confirmed.'}
    return safe(operation)
