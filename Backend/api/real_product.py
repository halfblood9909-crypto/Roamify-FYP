"""Real source references and real provider outputs; unknown prices stay null."""
from fastapi import APIRouter,Request
from Backend.catalog import catalog
from Backend.listing_urls import LISTING_URLS
from Backend.settings import get_settings
from Backend.product_mode import product_mode
from Backend.schemas.trip import TripRequest

router=APIRouter(prefix='/api/real',tags=['real product'])

@router.get('/capabilities')
def capabilities():
    s=get_settings()
    return {'mode':product_mode(),'weather':s.weather_enabled,'ai_brief':bool(s.gemini_api_key.get_secret_value()),
        'authentication':bool(s.saved_trips_enabled and not s.firebase_auth_emulator_host and not s.firestore_emulator_host),
        'complete_quotes':False,'quoted_plans':True,'payments':False,'bookings':False,'manual_booking_requests':True,'supplier_api_reservations':False,
        'notice':'Source listings do not establish current availability. Manual requests require exact quote approval and actual supplier acknowledgement; no automated reservation or payment is available.'}

@router.get('/catalog')
def real_catalog():
    destinations=[]
    for d in catalog.snapshot().destinations():
        records=[]
        for key in ('reviewed_stays','reviewed_transport','reviewed_activities'):
            for r in d.get(key,[]):
                p=r['provenance']
                records.append({'id':r['id'],'name':r['name'],'kind':r['kind'],
                    'source_url':LISTING_URLS.get(r['id'], p['source_url']),
                    'reviewed_on':p.get('recorded_on') or p.get('reviewed_on'),'availability':'not_confirmed','total':None})
        destinations.append({'name':d['name'],'region':d['region'],'records':records})
    return destinations

@router.post('/plan')
def check_trip(trip:TripRequest):
    return {'status':'scope_required','trip':trip.model_dump(mode='json',exclude_none=True),
        'total':None,'within_budget':None,'plans':[],
        'missing':['Requested room quantity and departure city are required for exact matching.',
                   'Confirm whether all travellers are adults and provide their visitor category.',
                   'Published quotes must cover all mandatory meals, transfers and activities.'],
        'message':'Trip requirements validated. A trip total requires complete supplier quotes.'}

@router.post('/brief')
def brief(request:Request,body:dict):
    from Backend.api.assistant import AssistantRequest,extract,admit
    from Backend.repositories.saved_trips import digest
    from pydantic import ValidationError
    from fastapi import HTTPException
    try:parsed=AssistantRequest.model_validate(body)
    except ValidationError:raise HTTPException(422,detail='Provide a trip description of 1–1500 characters.') from None
    admit('real-'+digest(request.client.host if request.client else 'unknown'))
    result=extract(parsed.message,parsed.brief.model_dump() if parsed.brief else None)
    return result|{'message':'Review the extracted requirements. No supplier availability, itinerary or price has been confirmed.','total':None,'quote_status':'not_checked'}
