"""Deterministic price tiers from complete, current, exact-group supplier quotes."""
from datetime import datetime,timezone,timedelta
from itertools import product
from typing import Annotated,Literal
from pydantic import Field
from Backend.schemas.trip import Contract,TripRequest
from Backend.schemas.admin_quote import AdminQuoteDraft
from Backend.schemas.supplier_quote import timestamp
from Backend.repositories.saved_trips import digest

class RealPlanRequest(Contract):
    trip:TripRequest
    rooms:Annotated[int,Field(ge=1,le=20)]
    origin:Annotated[str,Field(min_length=1,max_length=200)]
    visitor_category:Literal['domestic','student','foreign']='domestic'
    adults_only_confirmed:bool=False

TIERS=('economy','standard','premium')

def candidates(body,records,now):
    rows=[]
    if not body.adults_only_confirmed:return rows
    for id,d in records:
        if d.get('status')!='published':continue
        q=AdminQuoteDraft.model_validate(d['quote'])
        if q.destination!=body.trip.destination or q.people!=body.trip.people or q.visitor_category!=body.visitor_category:continue
        if not isinstance(d.get('reviewed_by'),str) or not d['reviewed_by'] or d.get('evidence_sha256')!=digest(q.evidence):raise ValueError('Invalid supplier review evidence.')
        try:total=q.reviewed_total(now)
        except ValueError:continue
        if type(d.get('revision')) is not int or d['revision']<1 or total!=d.get('total_minor'):raise ValueError('Invalid supplier quote integrity.')
        if q.category!='activity' and (q.start_date!=str(body.trip.start_date) or q.end_date!=str(body.trip.end_date)):continue
        if q.category=='stay' and (q.rooms!=body.rooms or (body.trip.stay_id and q.listing_id!=body.trip.stay_id)):continue
        if q.category=='transport' and (q.origin!=body.origin or (body.trip.transport_id and q.listing_id!=body.trip.transport_id)):continue
        if q.category=='activity' and not str(body.trip.start_date)<=q.start_date<=q.end_date<=str(body.trip.end_date):continue
        rows.append({'quote_id':id,'revision':d['revision'],'quote':q,'amount_minor':total})
    return sorted(rows,key=lambda r:(r['amount_minor'],r['quote_id']))

def component(r):
    q=r['quote']
    return {'quote_id':r['quote_id'],'revision':r['revision'],'quote_fingerprint':digest(q.model_dump()),'supplier':q.supplier,'listing_id':q.listing_id,
        'category':q.category,'amount_minor':r['amount_minor'],'currency':'PKR','start_date':q.start_date,'end_date':q.end_date,
        'people':q.people,'rooms':q.rooms,'room_type':q.room_type,'origin':q.origin,
        'pricing':q.pricing.complete().model_dump(),'return_pricing':q.return_pricing.complete().model_dump() if q.return_pricing else None,
        'effective_until':q.effective_until(),'supplier_valid_until':q.valid_until,'source_url':q.source_url,
        'inclusions':q.inclusions,'exclusions':q.exclusions,'supplier_terms':q.supplier_terms,'payment_terms':q.payment_terms,'cancellation_terms':q.cancellation_terms,'booking_terms_confirmed':q.booking_terms_confirmed,
        'covers_meals':q.covers_meals,'covers_local_transfers':q.covers_local_transfers,'covers_activities':q.covers_activities}

def build(body,records,now=None):
    now=now or datetime.now(timezone.utc)
    rows=candidates(body,records,now);missing=set();complete={}
    stays=[r for r in rows if r['quote'].category=='stay'];transport=[r for r in rows if r['quote'].category=='transport']
    if not body.adults_only_confirmed:missing.add('Confirm that every traveller is an adult; child prices are not assumed.')
    if not stays:missing.add('Exact-date full-group hotel quote with requested rooms and all taxes/fees.')
    if not transport:missing.add('Exact-origin outward and return transport quote, independently priced with all extras.')
    if len(stays)*len(transport)>10000:raise ValueError('Too many supplier combinations; narrow the request.')
    dates=[str(body.trip.start_date+timedelta(days=n)) for n in range((body.trip.end_date-body.trip.start_date).days+1)]
    def group(category):return [r for r in rows if r['quote'].category==category]
    full_activity=[r for r in group('activity') if r['quote'].full_service_confirmed and r['quote'].start_date==str(body.trip.start_date) and r['quote'].end_date==str(body.trip.end_date)]
    daily=[[r for r in group('activity') if r['quote'].start_date==day==r['quote'].end_date] for day in dates]
    def add(core,groups):
        # Independent non-negative component prices make the all-low/all-high
        # combinations exact global extrema for this core/coverage choice.
        selections=[tuple(0 for g in groups),tuple(len(g)-1 for g in groups),tuple((len(g)-1)//2 for g in groups)]
        # Balanced alternatives without enumerating an exponential itinerary space.
        for i,g in enumerate(groups):
            for j in range(1,len(g)):
                indices=[0]*len(groups);indices[i]=j;selections.append(tuple(indices))
        for indices in selections:
            selected=core+[g[i] for g,i in zip(groups,indices)]
            key=tuple(sorted(r['quote_id'] for r in selected))
            if len(key)!=len(set(key)):raise ValueError('A supplier quote cannot be charged twice.')
            total=sum(r['amount_minor'] for r in selected)
            complete[key]=(total,selected)
            if len(complete)>50000:raise ValueError('Too many distinct supplier combinations; narrow quote options.')
    for stay,bus in product(stays,transport):
        core=[stay,bus];groups=[];blocked=False
        for category,flag,label in [('meal','covers_meals','Full-trip meals are neither explicitly included nor separately quoted.'),('transfer','covers_local_transfers','Full-trip local transfers are neither explicitly included nor separately quoted.')]:
            if not any(getattr(r['quote'],flag) for r in core):
                choices=group(category)
                if not choices:missing.add(label);blocked=True
                else:groups.append(choices)
        if blocked:continue
        if any(r['quote'].covers_activities for r in core):add(core,groups)
        else:
            if full_activity:add(core,groups+[full_activity])
            if all(daily):add(core,groups+daily)
            elif not full_activity:missing.add('Complete supplier activity/admission coverage for every trip day is missing.')
    ordered=sorted(complete.values(),key=lambda item:(item[0],tuple(r['quote_id'] for r in item[1])))
    chosen={}
    if ordered:
        chosen['economy']=ordered[0]
        if ordered[-1][0]>ordered[0][0]:chosen['premium']=ordered[-1]
        middle=[v for v in ordered if ordered[0][0]<v[0]<ordered[-1][0]]
        if middle:
            target=(ordered[0][0]+ordered[-1][0])//2
            chosen['standard']=min(middle,key=lambda v:(abs(v[0]-target),v[0],tuple(r['quote_id'] for r in v[1])))
    plans=[]
    for tier in TIERS:
        if tier in chosen:
            total,selected=chosen[tier];parts=[component(r) for r in selected]
            plans.append({'tier':tier,'status':'available','total_minor':total,'within_budget':total<=body.trip.budget*100,
                'remaining_minor':body.trip.budget*100-total,'components':parts,
                'effective_until':min((p['effective_until'] for p in parts),key=timestamp),'missing':[]})
        else:
            reason=sorted(missing) if not ordered else ['Not enough distinct complete quoted price levels for this tier. No alternative price has been invented.']
            plans.append({'tier':tier,'status':'incomplete' if not ordered else 'unavailable','total_minor':None,'within_budget':None,'remaining_minor':None,'components':[],'effective_until':None,'missing':reason})
    return {'status':'quoted' if ordered else 'incomplete','request':body.model_dump(mode='json'),'trip':body.trip.model_dump(mode='json'),
        'currency':'PKR','generated_at':now.isoformat(),'plans':plans,'missing':[] if ordered else sorted(missing),
        'total':None,'within_budget':None,'notice':'Price tiers use complete reviewed supplier components, not luxury promises. Quote expiry and availability must be rechecked before booking. No assumed meal, admission or transfer allowance is added.'}
