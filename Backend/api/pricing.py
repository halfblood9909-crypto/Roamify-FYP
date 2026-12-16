"""Authoritative partial real-price check. Unknowns never become zero/full totals."""
import json
from pathlib import Path
from typing import Annotated,Literal
from pydantic import Field,field_validator
from fastapi import APIRouter,Depends,HTTPException
from Backend.schemas.trip import Contract,TripRequest,iso_date,DestinationName
from Backend.schemas.catalog import CatalogId
from Backend.security.identity import Identity,current_identity
from Backend.catalog import catalog
from Backend.supplier_quotes import matching_quote, quote_line, availability, fare_reference

FILE=Path(__file__).resolve().parents[2]/'Data/pricing/published-rates.json'
class Visit(Contract):
    listing_id:CatalogId
    date:str
    @field_validator('date')
    @classmethod
    def valid_date(cls,v):return str(iso_date(v))
class RealPriceRequest(Contract):
    trip:TripRequest
    visitor_category:Literal['domestic','student','foreign']
    rooms:Annotated[int,Field(ge=1,le=20)]|None=None
    origin:Literal['Islamabad','Rawalpindi']='Islamabad'
    adults_only_confirmed:bool=False
    stay_id:CatalogId|None=None
    transport_id:CatalogId|None=None
    visits:Annotated[list[Visit],Field(max_length=15)]=Field(default_factory=list)

def load_rates():
    try:
        raw=json.loads(FILE.read_text(encoding='utf-8-sig'))
        if raw.get('verified_quotes'):raise ValueError('Verified quote import is not yet enabled; never accept unvalidated quotes.')
        for row in raw['tariffs']:
            if set(row['amounts'])!={'domestic','student','foreign'} or row['unit']!='person_visit' or any(type(v) is not int or v<0 for v in row['amounts'].values()):raise ValueError()
        return raw
    except Exception:raise HTTPException(503,detail='Real-price evidence unavailable; no estimate substituted.') from None

def hotel_snapshots(destination):
    try:
        file=FILE.with_name('provider-hotel-snapshots.json')
        if file.stat().st_size>300000:raise ValueError()
        rows=json.loads(file.read_text(encoding='utf-8-sig'))['offers']
        selected={}
        for r in rows:
            if r['currency']!='PKR' or type(r['display_total_minor']) is not int or r['display_total_minor']<0 or not r['source_url'].startswith('https://www.booking.com/') or r['all_mandatory_charges_confirmed'] is not False:raise ValueError()
            if iso_date(r['checkin'])>=iso_date(r['checkout']):raise ValueError()
            if r['destination']==destination:selected[r['id']]=r
        return selected
    except Exception:raise HTTPException(503,detail='Hotel snapshot evidence unavailable.') from None

def records(destination):
    d=catalog.destination(destination)
    return {r['id']:r for key in ('reviewed_stays','reviewed_transport','reviewed_activities') for r in d.get(key,[])}

def estimate(body):
    evidence=load_rates();rows=records(body.trip.destination);hotels=hotel_snapshots(body.trip.destination);lines=[];missing=[]
    for field,kind in [('stay_id','stay'),('transport_id','transport')]:
        id=getattr(body,field)
        if not id:missing.append('Select a real '+kind+' reference; complete dated quote still required.');continue
        if id not in rows and id not in hotels:raise HTTPException(422,detail='Choose a matching real reference for this destination.')
        q=matching_quote(body,kind,id)
        if q:
            lines.append(quote_line(q))
            continue
        if kind=='transport':
            fare=fare_reference(body,id)
            if fare:
                lines.append(fare)
                missing.append('NATCO dated fares lack confirmed mandatory extras, exact eligible group quote and group-seat availability; no group total accepted.')
                continue
        if kind=='stay' and id in hotels:
            h=hotels[id];matches=(str(body.trip.start_date)==h['checkin'] and str(body.trip.end_date)==h['checkout'] and body.trip.people==h['adults'] and body.rooms==h['rooms'])
            lines.append({'category':'stay','listing_id':id,'name':h['name'],'status':'dated_provider_reference','amount':None,'provider_display_total_minor':h['display_total_minor'],'quote_scope':{'checkin':h['checkin'],'checkout':h['checkout'],'adults':h['adults'],'rooms':h['rooms']},'scope_matches':matches,'source_url':h['source_url'],'reviewed_on':h['reviewed_on'],'conditions':h['conditions']})
            missing.append('Hotel provider display price has unresolved extra taxes/fees; '+('scope matches but complete quote is not confirmed.' if matches else 'dates, party or requested room quantity differ/are unspecified: do not reuse or scale this snapshot.'))
            continue
        if id not in rows or rows[id]['kind']!=kind:raise HTTPException(422,detail='Choose a matching real reference for this destination.')
        r=rows[id]
        lines.append({'category':kind,'listing_id':id,'name':r['name'],'status':'quote_required','amount':None,'reference_amount':r['advertised_price'],'reference_unit':r['provenance']['price_unit'],'source_url':r['provenance']['source_url'],'reason':'Published reference is not a complete dated group quote; mandatory charges and applicable quantities are unresolved.'})
        missing.append('Complete dated '+kind+' quote including mandatory charges'+(' and both return legs.' if kind=='transport' else ' and room occupancy.'))
    ids={t['listing_id']:t for t in evidence['tariffs']};seen=set();dated=set();subtotal=0
    for visit in body.visits:
        if not str(body.trip.start_date)<=visit.date<=str(body.trip.end_date):raise HTTPException(422,detail='Activity date must be inside the trip.')
        key=(visit.listing_id,visit.date)
        if key in seen:raise HTTPException(422,detail='Duplicate activity on the same date.')
        seen.add(key);dated.add(visit.date)
        if visit.listing_id=='swat-reviewed-resort-entry' and body.trip.destination=='Swat':
            r={'name':'Malam Jabba general resort entry'}
        elif visit.listing_id in rows and rows[visit.listing_id]['kind']=='activity':r=rows[visit.listing_id]
        else:raise HTTPException(422,detail='Choose a real activity belonging to this destination.')
        tariff=ids.get(visit.listing_id)
        if tariff:
            unit=tariff['amounts'][body.visitor_category];amount=unit*body.trip.people;subtotal+=amount
            lines.append({'category':'activity','listing_id':visit.listing_id,'name':r['name'],'date':visit.date,'status':'published_tariff','unit_price':unit,'quantity':body.trip.people,'amount':amount,'source_url':tariff['source_url'],'reviewed_on':evidence['reviewed_on'],'date_verified':False,'conditions':tariff['conditions']})
            missing.append('Confirm '+r['name']+' ticket eligibility, mandatory extras and applicability on '+visit.date+'.')
        else:
            lines.append({'category':'activity','listing_id':visit.listing_id,'name':r['name'],'date':visit.date,'status':'quote_required','amount':None,'source_url':r['provenance']['source_url']});missing.append('Confirmed admission/inclusions for '+r['name']+'.')
    if len(dated)!=(body.trip.end_date-body.trip.start_date).days+1:missing.append('Real activity/admission coverage for every trip day is incomplete.')
    missing+=['Meals and local transfers have no verified group quote; no allowance silently added.']
    quoted=[l for l in lines if l['status']=='verified_quote']
    return {'status':'incomplete','currency':'PKR','verified_component_subtotal_minor':sum(l['amount_minor'] for l in quoted) if quoted else None,'hotel_transport_complete':{l['category'] for l in quoted}=={'stay','transport'},'published_activity_subtotal':subtotal if any(l['status']=='published_tariff' for l in lines) else None,'total':None,'within_budget':None,'lines':lines,'missing':missing,'notice':'Partial real-price evidence, not a complete trip total or supplier booking. Only exact-scope, unexpired reviewed quotes enter the verified component subtotal. Demo estimate is separate and is not used to fill unknown prices.'}

router=APIRouter(prefix='/api/v2/pricing',tags=['real pricing evidence'])
@router.get('/suppliers')
def suppliers(identity:Annotated[Identity,Depends(current_identity)]):
    from Backend.suppliers.booking import readiness
    return readiness()

@router.get('/references')
def references(destination:DestinationName,identity:Annotated[Identity,Depends(current_identity)]):
    data=load_rates();r=list(records(destination).values())
    r.extend({'id':h['id'],'name':h['name']+' (16–18 Nov 2026; 2 adults / 1 room)','kind':'stay'} for h in hotel_snapshots(destination).values())
    if destination=='Swat':r.append({'id':'swat-reviewed-resort-entry','name':'Malam Jabba general resort entry','kind':'activity'})
    return {'items':[{'id':x['id'],'name':x['name'],'kind':x['kind']} for x in r],'tariff_review_date':data['reviewed_on'],'current_verified_quotes':availability(destination)}
@router.post('/estimate')
def real_estimate(body:RealPriceRequest,identity:Annotated[Identity,Depends(current_identity)]):return estimate(body)
