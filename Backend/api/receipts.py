"""Owner-only immutable demo receipts; never a payment or supplier reservation."""
from typing import Annotated, Literal
from pydantic import Field, field_validator
from fastapi import APIRouter, Depends, HTTPException, Query
from google.cloud import firestore
from Backend.schemas.trip import Contract
from Backend.schemas.saved_trips import ResourceId, Revision
from Backend.security.identity import Identity, signed_identity
from Backend.repositories.saved_trips import get_saved_repository, digest, now, missing, StorageUnavailable
from Backend.api.saved_trips import safe_storage, retry_key
from Backend.clock import today_in_pakistan

NOTICE='DEMO — NO PAYMENT COLLECTED — NO SUPPLIER BOOKING'
class ConfirmReceipt(Contract):
    saved_id: ResourceId
    expected_revision: Revision
    demo_acknowledged: Literal[True]
    @field_validator('demo_acknowledged',mode='before')
    @classmethod
    def explicit_ack(cls,value):
        if value is not True:raise ValueError('Explicit demo acknowledgement required.')
        return value

class ReceiptRepository:
    def __init__(self,saved): self.saved=saved;self.client=saved.client
    def collection(self,uid): return self.client.collection('users').document(digest(uid)).collection('demo_receipts')
    def serialize(self,id,d):
        if digest(d['snapshot'])!=d['snapshot_hash']: raise StorageUnavailable('Receipt integrity check failed.')
        return dict(receipt_id=id,status='demo_confirmed',notice=NOTICE,issued_at=d['issued_at'].isoformat(),saved_id=d['saved_id'],result_id=d['result_id'],revision=d['revision'],currency='PKR',total=d['snapshot']['total'],plan=d['snapshot'])
    def read(self,uid,id):
        d=self.collection(uid).document(id).get(timeout=5).to_dict()
        if not d:raise missing()
        return self.serialize(id,d)
    def confirm(self,identity,body,key):
        pointer=self.saved.saves(identity.uid).document(body.saved_id)
        receipt_id=digest([identity.uid,body.saved_id,body.expected_revision])[:32]
        receipt=self.collection(identity.uid).document(receipt_id)
        retry=self.saved.key_ref(identity.uid,'demo-confirm',key);request_hash=digest(body.model_dump())
        def commit(tx):
            prior=receipt.get(transaction=tx).to_dict();previous=retry.get(transaction=tx).to_dict()
            if previous and previous['request_hash']!=request_hash:raise HTTPException(409,detail='Retry key conflict.')
            if prior:
                tx.set(retry,dict(request_hash=request_hash,receipt_id=receipt_id))
                return prior
            saved=pointer.get(transaction=tx).to_dict()
            if not saved:raise missing()
            if saved['revision']!=body.expected_revision:raise HTTPException(409,detail='Reopen your saved trip.')
            result=self.saved.result_ref(saved['result_id']);data=result.get(transaction=tx).to_dict()
            self.saved.owned_result(data,identity.uid,body.expected_revision)
            p=data['plan'];costs=p.get('costs',{})
            if (not p.get('days') or not p.get('hotel') or not p.get('transport') or not costs or
                any(type(v) is not int or v<0 for v in costs.values()) or type(p.get('total')) is not int or sum(costs.values())!=p['total'] or
                p['total']>p['trip']['budget'] or not p.get('within_budget') or p['trip']['start_date']<str(today_in_pakistan())):
                raise HTTPException(409,detail='This trip is incomplete, over budget or its departure has passed.')
            created=now();d=dict(saved_id=body.saved_id,result_id=saved['result_id'],revision=body.expected_revision,snapshot=p,snapshot_hash=digest(p),issued_at=created)
            tx.create(receipt,d);tx.update(result,{'receipt_refs':data.get('receipt_refs',0)+1,'expires_at':None})
            tx.set(retry,dict(request_hash=request_hash,receipt_id=receipt_id))
            return d
        import random,time
        from google.api_core.exceptions import Aborted
        for attempt in range(4):
            try:
                data=firestore.transactional(commit)(self.client.transaction(max_attempts=1))
                return self.serialize(receipt_id,data)
            except ValueError as error:
                if not isinstance(error.__cause__,Aborted) or attempt==3:raise
                time.sleep(random.uniform(.05,.4)*(attempt+1))
    def list(self,uid,limit,cursor):
        q=self.collection(uid).order_by('issued_at',direction=firestore.Query.DESCENDING)
        if cursor:
            anchor=self.collection(uid).document(cursor).get(timeout=5)
            if not anchor.exists:raise missing()
            q=q.start_after(anchor)
        docs=list(q.limit(limit+1).stream(timeout=5));items=[self.serialize(d.id,d.to_dict()) for d in docs[:limit]]
        return {'items':items,'next_cursor':docs[limit-1].id if len(docs)>limit else None}

def repository():return ReceiptRepository(get_saved_repository())
router=APIRouter(prefix='/api/v2/demo-receipts',tags=['demo receipts'])
@router.post('',status_code=201)
def confirm(body:ConfirmReceipt,identity:Annotated[Identity,Depends(signed_identity)],key:Annotated[str,Depends(retry_key)]):
    return safe_storage(repository().confirm,identity,body,key)
@router.get('')
def receipts(identity:Annotated[Identity,Depends(signed_identity)],limit:int=Query(10,ge=1,le=20),cursor:ResourceId|None=None):
    return safe_storage(repository().list,identity.uid,limit,cursor)
@router.get('/{id}')
def receipt(id:ResourceId,identity:Annotated[Identity,Depends(signed_identity)]):
    return safe_storage(repository().read,identity.uid,id)
