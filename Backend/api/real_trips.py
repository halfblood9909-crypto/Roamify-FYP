"""Private, unpriced trip requirements. Never accepts browser totals or bookings."""
from typing import Annotated
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import Field
from google.cloud import firestore
from Backend.schemas.trip import Contract, TripRequest
from Backend.security.identity import signed_identity, Identity
from Backend.repositories.saved_trips import digest, StorageUnavailable, get_saved_repository

router=APIRouter(prefix='/api/real/saved-trips',tags=['real saved trips'])

class SaveBrief(Contract):
    trip: TripRequest
    title: Annotated[str,Field(min_length=1,max_length=100)]

def collection(uid):
    return get_saved_repository().client.collection('real_trip_owners').document(digest(uid)).collection('trips')

def output(snapshot):
    d=snapshot.to_dict()
    if d.get('kind')=='agent_itinerary':
        return {'id':snapshot.id,'title':d['title'],'trip':d['trip'],'saved_at':d['saved_at'].isoformat(),
            'kind':'agent_itinerary','request':d['request'],'agent_result':d['agent_result'],'total':None,'quote_status':'historical_provisional'}
    if d.get('kind')=='quoted_plan':
        return {'id':snapshot.id,'title':d['title'],'trip':d['trip'],'saved_at':d['saved_at'].isoformat(),
            'kind':'quoted_plan','total':None,'total_minor':d['plan']['total_minor'],'plan':d['plan'],
            'request':d['request'],'result_set_id':d.get('result_set_id'),'quote_status':'saved_snapshot'}
    return {'id':snapshot.id,'title':d['title'],'trip':d['trip'],'saved_at':d['saved_at'].isoformat(),
            'kind':'trip_requirements','total':None,'quote_status':'not_confirmed'}

def stored(operation):
    try:return operation()
    except HTTPException:raise
    except Exception:raise StorageUnavailable('Saved trips unavailable.') from None

@router.post('',status_code=201)
def save(body:SaveBrief,identity:Annotated[Identity,Depends(signed_identity)],
         key:Annotated[str,Header(alias='Idempotency-Key',pattern=r'^[a-zA-Z0-9_-]{16,128}$')]):
    if body.trip.stay_id or body.trip.transport_id:
        raise HTTPException(422,detail='Supplier selections are not yet verified. Save trip requirements only.')
    def operation():
        c=collection(identity.uid);ref=c.document(digest(key)[:32]);payload=body.model_dump(mode='json',exclude_none=True)
        @firestore.transactional
        def commit(tx):
            old=ref.get(transaction=tx)
            if old.exists:
                if old.to_dict()['request_hash']!=digest(payload):raise HTTPException(409,detail='Retry key belongs to different trip details.')
                return output(old)
            d={**payload,'request_hash':digest(payload),'saved_at':datetime.now(timezone.utc)}
            tx.create(ref,d)
            return {'id':ref.id,'title':d['title'],'trip':d['trip'],'saved_at':d['saved_at'].isoformat(),
                    'kind':'trip_requirements','total':None,'quote_status':'not_confirmed'}
        return commit(c._client.transaction(max_attempts=3))
    return stored(operation)

@router.get('')
def listing(identity:Annotated[Identity,Depends(signed_identity)],
            cursor:Annotated[str|None,Query(pattern=r'^[a-f0-9]{32}$')]=None):
    def operation():
        c=collection(identity.uid);q=c.order_by('__name__')
        if cursor:
            snap=c.document(cursor).get(timeout=5)
            if not snap.exists:raise HTTPException(400,detail='Refresh your saved trips list.')
            q=q.start_after(snap)
        docs=list(q.limit(21).stream(timeout=10))
        return {'items':[output(d) for d in docs[:20]],'next_cursor':docs[19].id if len(docs)>20 else None}
    return stored(operation)

@router.get('/{id}')
def open_trip(id:Annotated[str,Field(pattern=r'^[a-f0-9]{32}$')],identity:Annotated[Identity,Depends(signed_identity)]):
    def operation():
        d=collection(identity.uid).document(id).get(timeout=5)
        if not d.exists:raise HTTPException(404,detail='Trip not found.')
        result=output(d)
        if result['kind']=='quoted_plan':
            from Backend.api.real_plans import snapshot_status
            result['quote_status']=snapshot_status(result['plan'])
        return result
    return stored(operation)
