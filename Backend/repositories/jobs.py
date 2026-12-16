"""Transactional durable queue. Every worker mutation is fenced by a lease nonce."""
from datetime import timedelta
from uuid import uuid4
import json
from fastapi import HTTPException
from google.cloud import firestore
from Backend.repositories.saved_trips import get_saved_repository, now, digest, missing

TERMINAL={'succeeded','failed','cancelled'}

class JobRepository:
    def __init__(self, saved): self.saved=saved; self.client=saved.client
    def ref(self,id): return self.client.collection('plan_jobs').document(id)
    def transaction(self,fn):
        import random, time
        from google.api_core.exceptions import Aborted
        for attempt in range(4):
            try: return firestore.transactional(fn)(self.client.transaction(max_attempts=1))
            except ValueError as error:
                if not isinstance(error.__cause__,Aborted) or attempt==3: raise
                time.sleep(random.uniform(.05,.4)*(attempt+1))
    def status(self,id,d):
        return dict(id=id,state=d['state'],stage=d['stage'],attempt=d['attempt'],result_id=d.get('result_id'),result_revision=d.get('result_revision'),error_code=d.get('error_code'),poll_after_ms=None if d['state'] in TERMINAL else 1500, recommendation_set_id=d.get('recommendation_set_id'))
    def read(self,uid,id):
        d=self.ref(id).get(timeout=5).to_dict()
        if not d or d['owner_uid']!=uid: raise missing()
        return self.status(id,d)
    def create(self,identity,key,trip,ip=None,mode='single'):
        if mode not in ('single','three_plans'):raise ValueError('Invalid output mode.')
        request_hash=digest(trip if mode=='single' else {'mode':mode,'version':1,'trip':trip})
        ref=self.ref(uuid4().hex); retry=self.saved.key_ref(identity.uid,'job',key)
        gate=self.client.collection('job_admission').document(digest(identity.uid))
        ipgate=self.client.collection('job_admission').document(digest(['ip',ip])) if ip else None
        def commit(tx):
            ipdata=ipgate.get(transaction=tx).to_dict() if ipgate else None
            old=retry.get(transaction=tx).to_dict(); admission=gate.get(transaction=tx).to_dict() or {}
            if old:
                if old['request_hash']!=request_hash: raise HTTPException(409,detail='Retry key conflict.')
                return old['job_id']
            if ipdata and ipdata.get('until',now())>now(): raise HTTPException(429,detail='Wait before generating another trip.')
            if admission.get('until',now())>now(): raise HTTPException(429,detail='Wait before generating another trip.')
            d=dict(owner_uid=identity.uid,anonymous=identity.anonymous,trip=trip,mode=mode,state='queued',stage='queued',attempt=0,created_at=now(),deadline=now()+timedelta(minutes=4),lease_until=now(),nonce=None)
            tx.create(ref,d);tx.create(retry,dict(request_hash=request_hash,job_id=ref.id,expires_at=now()+timedelta(hours=48)))
            tx.set(gate,{'until':now()+timedelta(seconds=15)})
            if ipgate: tx.set(ipgate,{'until':now()+timedelta(seconds=2)})
            return ref.id
        return self.read(identity.uid,self.transaction(commit))
    def cancel(self,uid,id):
        ref=self.ref(id)
        def commit(tx):
            d=ref.get(transaction=tx).to_dict()
            if not d or d['owner_uid']!=uid: raise missing()
            if d['state'] not in TERMINAL:
                d.update(state='cancelled',stage='complete',nonce=None);tx.update(ref,{'state':'cancelled','stage':'complete','nonce':None})
            return self.status(id,d)
        return self.transaction(commit)
    def claim(self,id):
        ref=self.ref(id)
        def commit(tx):
            d=ref.get(transaction=tx).to_dict()
            if not d or d['state'] in TERMINAL or (d['state']=='running' and d['lease_until']>now()): return None
            if d['deadline']<=now() or d['attempt']>=3:
                tx.update(ref,dict(state='failed',stage='complete',error_code='DEADLINE_EXCEEDED' if d['deadline']<=now() else 'ATTEMPTS_EXHAUSTED'));return None
            d.update(state='running',stage='planning',attempt=d['attempt']+1,nonce=uuid4().hex,lease_until=now()+timedelta(seconds=20))
            tx.update(ref,{k:d[k] for k in ('state','stage','attempt','nonce','lease_until')});return d
        return self.transaction(commit)
    def owned_lease(self,d,nonce): return d and d['state']=='running' and d['nonce']==nonce and d['lease_until']>now() and d['deadline']>now()
    def heartbeat(self,id,nonce):
        ref=self.ref(id)
        def commit(tx):
            d=ref.get(transaction=tx).to_dict()
            if not self.owned_lease(d,nonce): return False
            tx.update(ref,{'lease_until':now()+timedelta(seconds=20)});return True
        return self.transaction(commit)
    def finish(self,id,nonce,plan=None):
        ref=self.ref(id); result=self.saved.result_ref(uuid4().hex)
        if plan is not None and len(json.dumps(plan).encode())>300000: raise ValueError('Snapshot too large')
        def commit(tx):
            d=ref.get(transaction=tx).to_dict()
            if not self.owned_lease(d,nonce): return False
            if plan is None:
                tx.update(ref,dict(state='failed',stage='complete',error_code='PLANNING_FAILED'));return True
            created=now(); revision=digest(plan)
            tx.create(result,dict(owner_uid=d['owner_uid'],revision=revision,plan=plan,created_at=created,expires_at=created+timedelta(hours=24 if d['anonymous'] else 168),saved=False,receipt_refs=0))
            tx.update(ref,dict(state='succeeded',stage='complete',result_id=result.id,result_revision=revision));return True
        return self.transaction(commit)
    def candidates(self):
        # Separate bounded equality queries need no composite index.
        for state in ('running','queued'):
            for doc in self.client.collection('plan_jobs').where('state','==',state).limit(100).stream(): yield doc.id

    def finish_recommendations(self,id,nonce,content):
        from Backend.schemas.recommendations import RecommendationContent
        from Backend.repositories.recommendations import set_ref
        RecommendationContent.model_validate(content)
        if len(json.dumps(content).encode())>850000:raise ValueError('Comparison snapshot too large.')
        ref=self.ref(id);parent=set_ref(self.saved,uuid4().hex)
        children=[{'tier':o['tier'],'result_id':uuid4().hex,'revision':digest(o['plan'])} for o in content['options']]
        revision=digest({'content':content,'children':children})
        def commit(tx):
            d=ref.get(transaction=tx).to_dict()
            if not self.owned_lease(d,nonce):return False
            if d.get('mode')!='three_plans' or content['trip']!=d['trip']:raise ValueError('Recommendation request mismatch.')
            created=now();expiry=created+timedelta(hours=24 if d['anonymous'] else 168)
            for option,child in zip(content['options'],children):
                tx.create(self.saved.result_ref(child['result_id']),dict(owner_uid=d['owner_uid'],revision=child['revision'],
                    plan=option['plan'],created_at=created,expires_at=expiry,saved=False,receipt_refs=0,recommendation_set_id=parent.id))
            tx.create(parent,dict(owner_uid=d['owner_uid'],revision=revision,content=content,children=children,
                created_at=created,expires_at=expiry))
            tx.update(ref,dict(state='succeeded',stage='complete',recommendation_set_id=parent.id,result_revision=revision))
            return True
        return self.transaction(commit)

def get_jobs(): return JobRepository(get_saved_repository())
