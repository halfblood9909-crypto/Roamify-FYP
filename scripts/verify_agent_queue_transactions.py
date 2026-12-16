"""Isolated real-Firestore G4 admission/retry/deadline checks. No AI or production offers."""
import json
from pathlib import Path
from uuid import uuid4
from datetime import timedelta
from fastapi import HTTPException
from Backend.repositories.saved_trips import get_saved_repository,SavedTripRepository,now
from Backend.repositories.agent_jobs import AgentJobRepository
from Backend.security.identity import Identity
from Backend.test_hunza_agents import body

def main():
    actual=get_saved_repository().client;prefix='qa_g4_queue_'+uuid4().hex
    class Isolated:
        def collection(self,name):return actual.collection(prefix+'_'+name)
        def transaction(self,**kwargs):return actual.transaction(**kwargs)
    repo=AgentJobRepository(SavedTripRepository(Isolated()));owner=Identity(uid='qa-g4-owner',anonymous=False);request=body().model_dump(mode='json')
    def rejected(fn,status):
        try:fn()
        except HTTPException as e:assert e.status_code==status;return
        raise AssertionError('Expected rejection')
    try:
        key=uuid4().hex;first=repo.create_agent(owner,key,request);id=first['run_id'];assert repo.create_agent(owner,key,request)['run_id']==id
        rejected(lambda:repo.create_agent(owner,key,request|{'notes':'different'}),409)
        rejected(lambda:repo.create_agent(owner,uuid4().hex,request),409)
        assert repo.current(owner.uid)['run']['run_id']==id;assert repo.current('other')['run'] is None
        for fn in [lambda:repo.read_agent('other',id),lambda:repo.cancel_agent('other',id),lambda:repo.retry_agent('other',id)]:rejected(fn,404)
        claim=repo.claim(id);assert repo.fail_agent(id,claim['nonce'],'GEMINI_AUTH_ERROR');assert repo.read_agent(owner.uid,id)['state']=='failed'
        other=repo.create_agent(owner,uuid4().hex,request);rejected(lambda:repo.retry_agent(owner.uid,id),409);repo.cancel_agent(owner.uid,other['run_id'])
        resumed=repo.retry_agent(owner.uid,id);assert resumed['run_id']==id and resumed['state']=='queued';assert repo.current(owner.uid)['run']['run_id']==id
        lease=repo.claim(id);assert lease['attempt']==2;repo.cancel_agent(owner.uid,id);rejected(lambda:repo.retry_agent(owner.uid,id),409)
        expired=repo.create_agent(owner,uuid4().hex,request)['run_id'];repo.ref(expired).update({'deadline':now()-timedelta(seconds=1)})
        assert repo.read_agent(owner.uid,expired)['error_code']=='DEADLINE_EXCEEDED';assert repo.claim(expired) is None
        evidence={'realFirestore':True,'isolatedCollections':True,'idempotencyAndScopeConflict':True,'oneActiveRunPerOwner':True,'ownerIsolation':True,'sameRunRetry':True,'retryCannotDisplaceActiveRun':True,'cancelledCannotResume':True,'deadlineTerminal':True}
        Path('Docs/g4-queue-transactions.json').write_text(json.dumps(evidence,indent=2));print('G4 queue admission, idempotency, retry, cancellation, owner isolation and deadlines passed.')
    finally:
        for name in ('plan_jobs','job_admission'):
            for d in list(actual.collection(prefix+'_'+name).stream(timeout=20)):d.reference.delete(timeout=5)
        print('Only isolated G4 queue QA documents removed.')

if __name__=='__main__':main()
