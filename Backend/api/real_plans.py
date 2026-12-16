"""Private canonical quoted plans; browser prices are never accepted."""
import json
from datetime import datetime,timezone
from typing import Annotated,Literal
from uuid import uuid4
from fastapi import APIRouter,Depends,Header,HTTPException
from pydantic import Field
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from Backend.security.identity import signed_identity,Identity
from Backend.repositories.saved_trips import get_saved_repository,digest
from Backend.api.real_trips import stored,collection
from Backend.services.real_costing import RealPlanRequest,build
from Backend.schemas.trip import Contract
from Backend.schemas.supplier_quote import timestamp

router=APIRouter(prefix='/api/real/plans',tags=['real quoted plans'])
def db():return get_saved_repository().client

def read_quotes(body):
    from Backend.api.admin_quotes import references
    known={(r['destination'],r['kind'],r['id']) for r in references()}
    docs=list(db().collection('supplier_quotes').where(filter=FieldFilter('status','==','published')).where(filter=FieldFilter('quote.destination','==',body.trip.destination)).limit(501).stream(timeout=10))
    if len(docs)>500:raise HTTPException(503,detail='Too many supplier quotes for this destination; narrow the registry before planning.')
    return [(d.id,d.to_dict()) for d in docs if (d.to_dict()['quote']['destination'],d.to_dict()['quote']['category'],d.to_dict()['quote']['listing_id']) in known]

def fence(client,tx,components):
    from Backend.schemas.admin_quote import AdminQuoteDraft
    now=datetime.now(timezone.utc);records=[]
    for c in {v['quote_id']:v for v in components}.values():
        d=client.collection('supplier_quotes').document(c['quote_id']).get(transaction=tx).to_dict()
        if not d or d.get('status')!='published' or d.get('revision')!=c['revision']:raise HTTPException(409,detail='A supplier quote changed or was revoked. Compare plans again.')
        q=AdminQuoteDraft.model_validate(d['quote'])
        try:total=q.reviewed_total(now)
        except ValueError:raise HTTPException(409,detail='A supplier quote expired or became unavailable. Compare plans again.') from None
        if total!=c['amount_minor'] or d.get('total_minor')!=total or d.get('evidence_sha256')!=digest(q.evidence) or digest(q.model_dump())!=c['quote_fingerprint']:raise HTTPException(409,detail='Supplier quote integrity changed. Compare plans again.')
        records.append((c['quote_id'],d))
    return records

@router.post('')
def generate(body:RealPlanRequest,identity:Annotated[Identity,Depends(signed_identity)],
    key:Annotated[str,Header(alias='Idempotency-Key',pattern=r'^[a-zA-Z0-9_-]{16,128}$')]):
    return generate_canonical(body,identity,key)

def generate_canonical(body,identity,key,records=None):
    def operation():
        client=db();ref=client.collection('real_plan_results').document(digest([identity.uid,key])[:32]);request_hash=digest(body.model_dump(mode='json')) if records is None else digest({'request':body.model_dump(mode='json'),'quotes':[(id,d['revision']) for id,d in records]})
        old=ref.get(timeout=5).to_dict()
        if old:
            if old['owner_uid']!=identity.uid or old['request_hash']!=request_hash:raise HTTPException(409,detail='Retry key belongs to another request.')
            if timestamp(old['effective_until'])<=datetime.now(timezone.utc):raise HTTPException(409,detail='Quotes expired. Compare plans again with a new request.')
            @firestore.transactional
            def reread(tx):
                fence(client,tx,[c for p in old['result']['plans'] for c in p['components']])
                return old['result']
            return reread(client.transaction(max_attempts=3))
        result=build(body,read_quotes(body) if records is None else records)
        available=[p for p in result['plans'] if p['status']=='available']
        if not available:return result|{'result_set_id':None}
        result['result_set_id']=ref.id
        if len(json.dumps(result).encode())>700000:raise HTTPException(503,detail='Supplier plan detail is too large. No truncated or assumed total returned.')
        expiry=min((p['effective_until'] for p in available),key=timestamp)
        @firestore.transactional
        def commit(tx):
            previous=ref.get(transaction=tx).to_dict()
            if previous:
                if previous['request_hash']!=request_hash:raise HTTPException(409,detail='Retry key belongs to another request.')
                fence(client,tx,[c for p in previous['result']['plans'] for c in p['components']])
                return previous['result']
            fence(client,tx,[c for p in available for c in p['components']])
            tx.create(ref,{'owner_uid':identity.uid,'request_hash':request_hash,'result':result,'effective_until':expiry})
            return result
        return commit(client.transaction(max_attempts=3))
    return stored(operation)

class SelectPlan(Contract):
    tier:Literal['economy','standard','premium']

@router.post('/{id}/save',status_code=201)
def save_plan(id:Annotated[str,Field(pattern=r'^[a-f0-9]{32}$')],body:SelectPlan,identity:Annotated[Identity,Depends(signed_identity)]):
    def operation():
        client=db();result=client.collection('real_plan_results').document(id);target=collection(identity.uid).document(digest([id,body.tier])[:32])
        @firestore.transactional
        def commit(tx):
            d=result.get(transaction=tx).to_dict();prior=target.get(transaction=tx)
            if not d or d['owner_uid']!=identity.uid:raise HTTPException(404,detail='Plan not found.')
            plan=next(p for p in d['result']['plans'] if p['tier']==body.tier)
            if plan['status']!='available':raise HTTPException(422,detail='This tier has no complete verified total to save.')
            if prior.exists:return {'id':target.id,'saved':True}
            fence(client,tx,plan['components'])
            now=datetime.now(timezone.utc)
            tx.create(target,{'kind':'quoted_plan','title':d['result']['trip']['destination']+' '+body.tier.title()+' plan',
                'trip':d['result']['trip'],'request':d['result']['request'],'plan':plan,'result_set_id':id,'saved_at':now,
                'request_hash':digest([id,body.tier])})
            return {'id':target.id,'saved':True}
        return commit(client.transaction(max_attempts=3))
    return stored(operation)

def snapshot_status(plan):
    if timestamp(plan['effective_until'])<=datetime.now(timezone.utc):return 'expired_or_changed'
    client=db()
    @firestore.transactional
    def check(tx):fence(client,tx,plan['components'])
    try:check(client.transaction(max_attempts=3));return 'current'
    except HTTPException as e:
        if e.status_code==409:return 'expired_or_changed'
        raise
