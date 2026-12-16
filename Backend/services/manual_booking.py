"""Deterministic quote approval and truthful manual supplier status rules."""
from datetime import datetime,timezone
from fastapi import HTTPException
from Backend.repositories.saved_trips import digest
from Backend.services.real_costing import RealPlanRequest,candidates,build,component
from Backend.schemas.supplier_quote import timestamp

POLICY_VERSION=1
NOTICES=[
    'Approval covers only the exact group, dates, services, amount and supplier terms listed here.',
    'Submitting a manual request does not reserve a room or seat. Supplier acceptance is still required.',
    'Roamify does not collect payment in this flow. Supplier payment conditions remain applicable.',
    'Changes to price, services or supplier terms require a new quote review and approval.',
    'Opening hours, access and itinerary timing remain provisional unless explicitly confirmed by the supplier.',
]
TERMINAL={'cancelled','unfulfilled'}
LABELS={'submitted':'Request received — supplier confirmation pending','awaiting_supplier':'Awaiting supplier response',
    'partially_confirmed':'Some supplier confirmations recorded — trip incomplete',
    'supplier_confirmed':'All supplier confirmations recorded (manual)',
    'needs_requote':'New quotes and fresh approval required','requires_attention':'Supplier issue — manual review required',
    'cancellation_requested':'Cancellation requested — supplier resolution pending','cancelled':'Request cancelled',
    'unfulfilled':'Request closed without a complete reservation'}

def hash_review(request,plan):return digest({'policy_version':POLICY_VERSION,'request':request,'plan':plan,'notices':NOTICES})

def intent_key(uid,request):
    r=RealPlanRequest.model_validate(request)
    return digest([uid,r.trip.destination,str(r.trip.start_date),str(r.trip.end_date),r.trip.people,r.rooms,r.origin,r.visitor_category,r.adults_only_confirmed])

def validate_snapshot(request,plan,records,now=None):
    now=now or datetime.now(timezone.utc)
    try:body=RealPlanRequest.model_validate(request)
    except ValueError:raise HTTPException(409,detail='Trip scope is no longer valid. Compare current quotes again.') from None
    if plan.get('status')!='available' or type(plan.get('total_minor')) is not int or not plan.get('components'):raise HTTPException(422,detail='Only a complete canonical quoted plan can enter booking review.')
    rows=candidates(body,records,now);by_id={r['quote_id']:r for r in rows};ids=[c['quote_id'] for c in plan['components']]
    if len(ids)!=len(set(ids)) or set(ids)!=set(by_id):raise HTTPException(409,detail='Supplier component scope changed.')
    for c in plan['components']:
        if component(by_id[c['quote_id']])!=c:raise HTTPException(409,detail='Quoted supplier details changed. Compare current quotes again.')
    totals=sum(r['amount_minor'] for r in rows)
    valid=build(body,records,now)
    if totals!=plan['total_minor'] or not any(p['status']=='available' and p['total_minor']==totals for p in valid['plans']):raise HTTPException(409,detail='The complete trip amount could not be verified.')
    if timestamp(plan['effective_until'])<=now:raise HTTPException(409,detail='The quote review expired. Compare current quotes again.')
    missing=[]
    for r in rows:
        q=r['quote']
        if not q.booking_terms_confirmed or any(not v.strip() for v in (q.payment_terms,q.cancellation_terms,q.supplier_terms)):
            missing.append(q.supplier+': exact booking, payment and cancellation terms need supplier confirmation.')
    return missing

def aggregate_request(d,quote_valid=True):
    states=[c['status'] for c in d['components']]
    if d.get('cancel_requested_at'):
        return 'cancelled' if all(s in ('cancelled','unavailable') for s in states) else 'cancellation_requested'
    if all(s=='confirmed' for s in states):return 'supplier_confirmed'
    if all(s in ('cancelled','unavailable') for s in states):return 'unfulfilled'
    if not quote_valid or any(s=='requires_review' for s in states):return 'needs_requote'
    if any(s=='confirmed' for s in states):return 'partially_confirmed'
    if any(s in ('unavailable','cancelled') for s in states):return 'requires_attention'
    if any(s=='contacted' for s in states):return 'awaiting_supplier'
    return 'submitted'

def confirmation_allowed(body):
    return body.actual_supplier_response and body.final_reservation_not_availability and body.exact_approved_scope_and_terms and body.all_supplier_confirmation_conditions_met
