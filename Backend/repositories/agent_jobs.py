"""Agent jobs share the M5 queue; every worker write is lease/nonce fenced."""
from datetime import timedelta
from uuid import uuid4
import json,time,random,os
from threading import RLock
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from google.api_core.exceptions import Aborted
from fastapi import HTTPException
from Backend.repositories.jobs import JobRepository,TERMINAL
from Backend.repositories.saved_trips import get_saved_repository,now,digest,missing
from Agents.tool_runtime import AgentStopped

ROLES=('supervisor','accommodation','transport','weather','activities','itinerary','budget')
TRANSIENT={'GEMINI_TIMEOUT','GEMINI_RATE_LIMIT','GEMINI_RATE_WAIT_TIMEOUT','GEMINI_TOOL_PROVIDER_ERROR','AGENT_RUN_TIMEOUT','AGENT_STORAGE_UNAVAILABLE','AGENT_QUOTES_CHANGED'}

class AgentJobRepository(JobRepository):
    def __init__(self,saved):
        super().__init__(saved);self._mutation_lock=RLock()

    def transaction(self,fn):
        # LangGraph checkpoint/pending-write writers and the heartbeat can run
        # concurrently in one process. Serialize locally; still retry genuine
        # cross-process transaction conflicts (cancel/claim/lease recovery).
        with self._mutation_lock:
            for attempt in range(5):
                try:return firestore.transactional(fn)(self.client.transaction(max_attempts=1))
                except (Aborted,ValueError) as error:
                    if not isinstance(error,Aborted) and not isinstance(error.__cause__,Aborted):raise
                    if attempt==4:raise
                    time.sleep(random.uniform(.05,.2)*(attempt+1))

    def candidates(self):
        from Backend.product_mode import product_mode
        if product_mode()!='real':
            yield from super().candidates();return
        # Do not scan old sample jobs in real mode. Materialize each bounded
        # query before executing long model calls, so no gRPC stream stays open.
        for state in ('running','queued'):
            query=self.client.collection('plan_jobs').where(filter=FieldFilter('mode','==','agent_plan')).where(filter=FieldFilter('state','==',state)).limit(100)
            for doc in list(query.stream(timeout=10)):yield doc.id

    def owned(self,uid,id):
        d=self.ref(id).get(timeout=5).to_dict()
        if not d or d.get('mode')!='agent_plan' or d['owner_uid']!=uid:raise missing()
        return d

    def envelope(self,id,d,include_result=True):
        return {'run_id':id,'state':d['state'],'status':d.get('result',{}).get('status',d['state']),
            'request':d['request'],'stage':d['stage'],'attempt':d['attempt'],'completed_agents':d.get('completed_agents',[]),
            'progress':d.get('progress',[]),'tool_progress':d.get('tool_progress',[]),'checkpoint_at':d.get('checkpoint_at'),
            'error_code':d.get('error_code'),'can_retry':d['state']=='failed' and d['attempt']<8,
            'poll_after_ms':None if d['state'] in TERMINAL else 1500,
            'recovering':d['state']=='running' and d['lease_until']<=now(),
            'result':d.get('result') if include_result else None,'historical':d['state']=='succeeded',
            'notice':'Saved provider snapshots are not a fresh availability or booking guarantee.'}

    def read_agent(self,uid,id):
        d=self.owned(uid,id)
        if d['state'] not in TERMINAL and d['deadline']<=now():
            def expire(tx):
                fresh=self.ref(id).get(transaction=tx).to_dict()
                if fresh['state'] not in TERMINAL and fresh['deadline']<=now():
                    fresh.update(state='failed',stage='complete',error_code='DEADLINE_EXCEEDED',nonce=None)
                    tx.update(self.ref(id),{k:fresh[k] for k in ('state','stage','error_code','nonce')})
                return fresh
            d=self.transaction(expire)
        return self.envelope(id,d)

    def current(self,uid):
        gate=self.client.collection('job_admission').document(digest(['agent',uid])).get(timeout=5).to_dict()
        if not gate:return {'run':None}
        try:return {'run':self.read_agent(uid,gate['run_id'])}
        except HTTPException as e:
            if e.status_code==404:return {'run':None}
            raise

    def create_agent(self,identity,key,request):
        ref=self.ref(digest(['agent',identity.uid,key])[:32]);fingerprint=digest(request)
        gate=self.client.collection('job_admission').document(digest(['agent',identity.uid]))
        def commit(tx):
            old=ref.get(transaction=tx).to_dict();admission=gate.get(transaction=tx).to_dict()
            active=self.ref(admission['run_id']).get(transaction=tx).to_dict() if admission else None
            if old:
                if old['owner_uid']!=identity.uid or old.get('mode')!='agent_plan' or old['request_hash']!=fingerprint:raise HTTPException(409,detail='Retry key belongs to a different trip.')
                return ref.id
            if active and active['state'] not in TERMINAL and active['deadline']>now():
                raise HTTPException(409,detail={'code':'AGENT_RUN_ACTIVE','run_id':admission['run_id'],'message':'Restore or cancel your existing AI trip before starting another.'})
            t=now()
            tx.create(ref,{'mode':'agent_plan','workflow_version':1,'owner_uid':identity.uid,'anonymous':False,'request':request,'request_hash':fingerprint,
                'state':'queued','stage':'queued','attempt':0,'attempt_base':0,'created_at':t,'deadline':t+timedelta(minutes=15),
                'lease_until':t,'available_at':t,'nonce':None,'progress':[],'tool_progress':[],'completed_agents':[],'checkpoint_generation':1})
            tx.set(gate,{'run_id':ref.id})
            return ref.id
        return self.read_agent(identity.uid,self.transaction(commit))

    def claim(self,id):
        d=self.ref(id).get(timeout=5).to_dict()
        if not d or d.get('mode')!='agent_plan':return super().claim(id)
        def commit(tx):
            d=self.ref(id).get(transaction=tx).to_dict();t=now()
            if not d or d['state'] in TERMINAL or d.get('available_at',t)>t or (d['state']=='running' and d['lease_until']>t):return None
            if d['deadline']<=t or d['attempt']>=min(8,d.get('attempt_base',0)+3):
                tx.update(self.ref(id),{'state':'failed','stage':'complete','error_code':'DEADLINE_EXCEEDED' if d['deadline']<=t else 'ATTEMPTS_EXHAUSTED','nonce':None});return None
            d.update(state='running',attempt=d['attempt']+1,nonce=uuid4().hex,lease_until=t+timedelta(seconds=20),error_code=None,worker_pid=os.getpid())
            tx.update(self.ref(id),{k:d[k] for k in ('state','attempt','nonce','lease_until','error_code','worker_pid')});return d
        return self.transaction(commit)

    def control(self,id,nonce):
        d=self.ref(id).get(timeout=5).to_dict()
        if not self.owned_lease(d,nonce):raise AgentStopped('AGENT_LEASE_ENDED')

    def event(self,id,nonce,role,status,tool=None):
        def commit(tx):
            d=self.ref(id).get(transaction=tx).to_dict()
            if not self.owned_lease(d,nonce):raise AgentStopped('AGENT_LEASE_ENDED')
            if tool:
                events=[*d.get('tool_progress',[]),{'agent':role,'tool':tool,'status':status,'at':now().isoformat()}][-80:]
                tx.update(self.ref(id),{'tool_progress':events})
            elif status!='completed':
                events=[*d.get('progress',[]),{'agent':role,'status':status,'at':now().isoformat()}][-80:]
                tx.update(self.ref(id),{'stage':role,'progress':events})
        self.transaction(commit)

    def finish_agent(self,id,nonce,result):
        if len(json.dumps(result).encode())>850000:raise ValueError('Agent snapshot too large.')
        def commit(tx):
            d=self.ref(id).get(transaction=tx).to_dict()
            if not self.owned_lease(d,nonce):return False
            tx.update(self.ref(id),{'state':'succeeded','stage':'complete','result':result,'finished_at':now(),'nonce':None,'error_code':None})
            return True
        return self.transaction(commit)

    def fail_agent(self,id,nonce,code):
        def commit(tx):
            d=self.ref(id).get(transaction=tx).to_dict()
            if not self.owned_lease(d,nonce):return False
            retry=code in TRANSIENT and d['attempt']<min(8,d.get('attempt_base',0)+3)
            tx.update(self.ref(id),{'state':'queued' if retry else 'failed','stage':d['stage'] if retry else 'complete',
                'error_code':code,'nonce':None,'available_at':now()+timedelta(seconds=10)})
            return True
        return self.transaction(commit)

    def cancel_agent(self,uid,id):
        def commit(tx):
            d=self.ref(id).get(transaction=tx).to_dict()
            if not d or d.get('mode')!='agent_plan' or d['owner_uid']!=uid:raise missing()
            if d['state'] not in TERMINAL:
                d.update(state='cancelled',stage='complete',nonce=None)
                tx.update(self.ref(id),{'state':'cancelled','stage':'complete','nonce':None,'finished_at':now()})
            return self.envelope(id,d)
        return self.transaction(commit)

    def retry_agent(self,uid,id):
        def commit(tx):
            d=self.ref(id).get(transaction=tx).to_dict()
            if not d or d.get('mode')!='agent_plan' or d['owner_uid']!=uid:raise missing()
            gate=self.client.collection('job_admission').document(digest(['agent',uid]))
            admission=gate.get(transaction=tx).to_dict()
            active=self.ref(admission['run_id']).get(transaction=tx).to_dict() if admission else None
            if active and admission['run_id']!=id and active['state'] not in TERMINAL and active['deadline']>now():raise HTTPException(409,detail='Another AI run is active. Cancel or finish it first.')
            if d['state']!='failed' or d['attempt']>=8:raise HTTPException(409,detail='Only a failed run within its retry limit can resume.')
            # Preserve checkpoints. Cancelled and successful jobs cannot be resurrected.
            d.update(state='queued',stage='queued',nonce=None,attempt_base=d['attempt'],deadline=now()+timedelta(minutes=15),available_at=now(),error_code=None)
            tx.update(self.ref(id),{k:d[k] for k in ('state','stage','nonce','attempt_base','deadline','available_at','error_code')})
            tx.set(gate,{'run_id':id})
            return self.envelope(id,d)
        return self.transaction(commit)

def get_agent_jobs():return AgentJobRepository(get_saved_repository())
