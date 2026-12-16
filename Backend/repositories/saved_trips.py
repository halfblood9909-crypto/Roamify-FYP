"""Owner-scoped immutable results and transactional saved pointers."""
import base64
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import hashlib
import json
import re
from uuid import uuid4
from google.cloud import firestore
from google.auth.credentials import AnonymousCredentials
from google.cloud.firestore_v1.base_query import FieldFilter
from fastapi import HTTPException
from Backend.settings import get_settings


def now(): return datetime.now(timezone.utc)


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


class StorageUnavailable(RuntimeError): pass


def missing(): return HTTPException(404, detail='Trip not found.')


class SavedTripRepository:
    def __init__(self, client):
        self.client = client

    def result_ref(self, id): return self.client.collection('plan_results').document(id)
    def saves(self, uid): return self.client.collection('users').document(digest(uid)).collection('saved_plans')
    def key_ref(self, uid, operation, key):
        return self.client.collection('idempotency_keys').document(digest([uid,operation,key]))

    def owned_result(self, data, uid, expected=None):
        if not data or data.get('owner_uid') != uid: raise missing()
        if data.get('expires_at') is not None and data['expires_at'] <= now(): raise missing()
        if expected and data.get('revision') != expected: raise HTTPException(409,detail='Trip revision changed. Reopen the trip.')
        if digest(data['plan']) != data.get('revision'): raise StorageUnavailable('Stored trip integrity check failed.')
        return data

    def envelope(self, id, data):
        return {'result_id':id, 'revision':data['revision'], 'created_at':data['created_at'].isoformat(),
                'expires_at':data['expires_at'].isoformat() if data.get('expires_at') else None, 'plan':data['plan'],
                **({'recommendation_set_id':data['recommendation_set_id']} if data.get('recommendation_set_id') else {})}

    def get_result(self, uid, id):
        data = self.result_ref(id).get(retry=None,timeout=5).to_dict()
        return self.envelope(id,self.owned_result(data,uid))

    def reserve(self, identity, key, request):
        ref=self.key_ref(identity.uid,'generate',key)
        request_hash=digest(request); attempt=uuid4().hex; result_id=uuid4().hex
        @firestore.transactional
        def commit(tx):
            previous=ref.get(transaction=tx).to_dict()
            if previous and previous.get('expires_at',now()) > now():
                if previous['request_hash'] != request_hash: raise HTTPException(409,detail='This retry key belongs to different trip details.')
                if previous['status']=='complete': return {'existing':previous['result_id']}
                if previous.get('lease_until',now()) > now(): raise HTTPException(409,detail='This trip request is still running. Retry shortly.')
            tx.set(ref,{'owner_uid':identity.uid,'request_hash':request_hash,'status':'pending','attempt':attempt,
                        'result_id':result_id,'lease_until':now()+timedelta(seconds=90),'expires_at':now()+timedelta(hours=48)})
            return {'result_id':result_id,'attempt':attempt,'key_id':ref.id}
        return commit(self.client.transaction(max_attempts=3))

    def publish(self, identity, reservation, plan):
        if len(json.dumps(plan).encode()) > 300_000: raise ValueError('Trip snapshot is too large.')
        key=self.client.collection('idempotency_keys').document(reservation['key_id'])
        result=self.result_ref(reservation['result_id'])
        created=now()
        data={'owner_uid':identity.uid,'revision':digest(plan),'plan':plan,'created_at':created,
              'expires_at':created+timedelta(hours=24 if identity.anonymous else 168),'saved':False,'receipt_refs':0}
        @firestore.transactional
        def commit(tx):
            pending=key.get(transaction=tx).to_dict()
            if not pending or pending.get('attempt') != reservation['attempt'] or pending['status'] != 'pending' or pending['lease_until'] <= now():
                raise HTTPException(409,detail='This request was superseded. Retry with your current trip details.')
            tx.create(result,data); tx.update(key,{'status':'complete'})
        commit(self.client.transaction(max_attempts=3))
        return self.envelope(result.id,data)

    def abandon(self, reservation):
        ref=self.client.collection('idempotency_keys').document(reservation['key_id'])
        @firestore.transactional
        def commit(tx):
            data=ref.get(transaction=tx).to_dict()
            if data and data.get('attempt')==reservation['attempt'] and data['status']=='pending':
                tx.update(ref,{'lease_until':now()})
        commit(self.client.transaction(max_attempts=3))

    def save(self, identity, body, key):
        result=self.result_ref(body.result_id)
        save_id=digest([identity.uid,body.result_id])[:32]
        saved=self.saves(identity.uid).document(save_id)
        retry=self.key_ref(identity.uid,'save',key)
        request_hash=digest(body.model_dump())
        @firestore.transactional
        def commit(tx):
            data=result.get(transaction=tx).to_dict()
            prior=saved.get(transaction=tx).to_dict()
            retry_data=retry.get(transaction=tx).to_dict()
            self.owned_result(data,identity.uid,body.expected_revision)
            if retry_data and retry_data.get('expires_at',now()) > now() and retry_data['request_hash'] != request_hash:
                raise HTTPException(409,detail='This retry key belongs to a different save request.')
            if retry_data and retry_data.get('expires_at',now()) > now() and not prior:
                raise missing()
            if prior:
                tx.set(retry,{'owner_uid':identity.uid,'request_hash':request_hash,'saved_id':save_id,'expires_at':now()+timedelta(hours=48)})
                return {'saved_id':save_id,**prior}
            p=data['plan']; created=now()
            pointer={'result_id':body.result_id,'revision':body.expected_revision,
                'title':body.title or (f"{p['trip']['destination']} {p['recommendation_tier'].title()} trip" if p.get('recommendation_tier') else f"{p['trip']['destination']} trip"),'saved_at':created,
                'summary':{'destination':p['trip']['destination'],'start_date':p['trip']['start_date'],
                           'end_date':p['trip']['end_date'],'people':p['trip']['people'],'total':p['total']}}
            tx.create(saved,pointer)
            tx.update(result,{'saved':True,'expires_at':None})
            tx.set(retry,{'owner_uid':identity.uid,'request_hash':request_hash,'saved_id':save_id,'expires_at':created+timedelta(hours=48)})
            return {'saved_id':save_id,**pointer}
        return self.pointer_json(commit(self.client.transaction(max_attempts=3)))

    @staticmethod
    def pointer_json(data):
        return {**data,'saved_at':data['saved_at'].isoformat()}

    def list_saved(self, uid, limit=10, cursor=None):
        collection=self.saves(uid)
        query=collection.order_by('saved_at',direction=firestore.Query.DESCENDING)
        if cursor:
            try:
                token=json.loads(base64.urlsafe_b64decode(cursor+'='*(-len(cursor)%4)))
                if set(token)!={'owner','id'} or token['owner']!=digest(uid) or not isinstance(token['id'],str) or not re.fullmatch(r'[a-f0-9]{32}',token['id']):
                    raise ValueError()
                anchor=collection.document(token['id']).get(retry=None,timeout=5)
                if not anchor.exists: raise HTTPException(409,detail='Saved list changed. Refresh from the beginning.')
                query=query.start_after(anchor)
            except HTTPException: raise
            except (ValueError,TypeError,KeyError): raise HTTPException(422,detail='Invalid saved-trip cursor.') from None
        records=list(query.limit(limit+1).stream(retry=None,timeout=5))
        items=[self.pointer_json({'saved_id':r.id,**r.to_dict()}) for r in records[:limit]]
        next_cursor=None
        if len(records)>limit:
            next_cursor=base64.urlsafe_b64encode(json.dumps({'owner':digest(uid),'id':items[-1]['saved_id']}).encode()).decode().rstrip('=')
        return {'items':items,'next_cursor':next_cursor}

    def open_saved(self, uid, id):
        data=self.saves(uid).document(id).get(retry=None,timeout=5).to_dict()
        if not data: raise missing()
        result=self.get_result(uid,data['result_id'])
        if result['revision'] != data['revision']: raise StorageUnavailable('Saved revision mismatch.')
        return {**self.pointer_json({'saved_id':id,**data}),**result}

    def remove_saved(self, uid, id):
        ref=self.saves(uid).document(id)
        @firestore.transactional
        def commit(tx):
            data=ref.get(transaction=tx).to_dict()
            if not data: raise missing()
            result=self.result_ref(data['result_id'])
            snapshot=result.get(transaction=tx).to_dict()
            self.owned_result(snapshot,uid,data['revision'])
            tx.delete(ref)
            tx.update(result,{'saved':False,'expires_at':None if snapshot.get('receipt_refs',0)>0 else now()+timedelta(days=7)})
        commit(self.client.transaction(max_attempts=3))

    def cleanup_expired(self, *, apply=False, limit=100, ids=None):
        candidates=([self.result_ref(id).get(retry=None,timeout=5) for id in ids] if ids is not None else
            self.client.collection('plan_results').where(filter=FieldFilter('expires_at','<=',now())).limit(limit).stream(retry=None,timeout=5))
        count=0
        for record in candidates:
            @firestore.transactional
            def remove(tx):
                data=record.reference.get(transaction=tx).to_dict()
                if not data or data.get('saved') or data.get('receipt_refs',0)>0 or not data.get('expires_at') or data['expires_at']>now(): return False
                if not isinstance(data.get('owner_uid'),str): return False
                pointer=self.saves(data['owner_uid']).document(digest([data['owner_uid'],record.id])[:32]).get(transaction=tx)
                if pointer.exists: return False
                if apply: tx.delete(record.reference)
                return True
            count+=int(remove(self.client.transaction(max_attempts=3)))
        return count

    def cleanup_retry_keys(self, *, apply=False, limit=100):
        count=0
        for record in self.client.collection('idempotency_keys').where(filter=FieldFilter('expires_at','<=',now())).limit(limit).stream(retry=None,timeout=5):
            @firestore.transactional
            def remove(tx):
                data=record.reference.get(transaction=tx).to_dict()
                if not data or not data.get('expires_at') or data['expires_at']>now(): return False
                if apply: tx.delete(record.reference)
                return True
            count+=int(remove(self.client.transaction(max_attempts=3)))
        return count


@lru_cache(maxsize=8)
def _repository(project,database,emulator):
    return SavedTripRepository(firestore.Client(project=project,database=database,
        credentials=AnonymousCredentials() if emulator else None))


def get_saved_repository():
    settings=get_settings()
    if not settings.saved_trips_enabled: raise HTTPException(503,detail='Account saving is not configured.')
    try: return _repository(settings.firestore_project_id,settings.firestore_database,settings.firestore_emulator_host)
    except Exception: raise StorageUnavailable('Saved-trip storage is unavailable.') from None
