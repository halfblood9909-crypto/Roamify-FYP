"""Real Firestore, isolated collections, offline model: durable G4 contract verification."""
import json,threading
from uuid import uuid4
from datetime import timedelta
from unittest.mock import patch
from Backend.repositories.saved_trips import get_saved_repository,SavedTripRepository,now
from Backend.repositories.agent_jobs import AgentJobRepository
from Backend.repositories.agent_checkpoints import FirestoreAgentSaver
from Backend.services.agent_execution import execute_agent
from Backend.security.identity import Identity
from Backend.test_hunza_agents import body,FakeModel
from Backend.services.real_costing import build
from Agents.tool_runtime import AgentFailure,AgentStopped

def main():
    actual=get_saved_repository().client;prefix='qa_g4_'+uuid4().hex
    from pathlib import Path
    manifest=Path('.local/g4-qa-prefixes.json');known=json.loads(manifest.read_text()) if manifest.exists() else [];known.append(prefix);manifest.write_text(json.dumps(known))
    class Isolated:
        def collection(self,name):
            assert name in ('plan_jobs','job_admission')
            return actual.collection(prefix+'_'+name)
        def transaction(self,**kwargs):return actual.transaction(**kwargs)
    repo=AgentJobRepository(SavedTripRepository(Isolated()));uid='qa-agent-owner-'+uuid4().hex;identity=Identity(uid=uid,anonymous=False)
    request=body().model_dump(mode='json');evidence={'realFirestore':True,'model':'explicit offline fake; no provider requests'}
    def run(id,claim,provider):
        stop=threading.Event()
        def pulse():
            while not stop.wait(3):
                if not repo.heartbeat(id,claim['nonce']):return
        thread=threading.Thread(target=pulse,daemon=True);thread.start()
        try:return execute_agent(repo,id,claim,provider=provider,weather_tool=lambda _:{'status':'unavailable','source':'offline test','days':[]},records_loader=lambda:[],cost_tool=lambda b,rows:build(b,rows)|{'result_set_id':None})
        finally:stop.set();thread.join(timeout=6)
    def cleanup_doc(doc):
        for collection in doc.collections():
            for child in list(collection.stream(timeout=20)):cleanup_doc(child.reference)
        doc.delete(timeout=5)
    try:
        job=repo.create_agent(identity,uuid4().hex,request);id=job['run_id'];claim=repo.claim(id)
        class StopAfterSupervisor(FakeModel):
            def __call__(self,role,*args):
                if role=='accommodation':raise AgentFailure('GEMINI_TIMEOUT')
                return super().__call__(role,*args)
        try:run(id,claim,StopAfterSupervisor())
        except AgentFailure:pass
        else:raise AssertionError('Expected interruption')
        first=repo.ref(id).get(timeout=5).to_dict();assert first['completed_agents']==['supervisor'],first.get('completed_agents')
        cp=first['latest_checkpoint'];assert cp;evidence['durableSupervisorCheckpoint']=True
        repo.ref(id).update({'lease_until':now()-timedelta(seconds=1)})
        recovered=repo.claim(id);assert recovered['attempt']==2
        try:FirestoreAgentSaver(repo,id,claim['nonce']).put({'configurable':{'thread_id':id,'checkpoint_ns':''}},{'id':'stale'}, {}, {})
        except AgentStopped:pass
        else:raise AssertionError('Stale checkpoint writer accepted')
        class NoSupervisor(FakeModel):
            def __call__(self,role,*args):
                assert role!='supervisor','Completed supervisor was replayed'
                return super().__call__(role,*args)
        assert run(id,recovered,NoSupervisor())
        finished=repo.read_agent(uid,id);assert finished['state']=='succeeded';assert len(finished['result']['agents'])==7
        evidence.update(recoveryWithoutRepeatingCompletedAgent=True,staleWriterFenced=True,nullPrices=all(p['total_minor'] is None for p in finished['result']['costing']['plans']))
        print('Checkpoint save, process-independent resume and stale writer fencing passed.',flush=True)
        # A cancelled in-flight node cannot execute another tool or publish output.
        job=repo.create_agent(identity,uuid4().hex,request);cancel_id=job['run_id'];lease=repo.claim(cancel_id)
        class CancelModel(FakeModel):
            def __call__(self,role,*args):
                repo.cancel_agent(uid,cancel_id)
                return super().__call__(role,*args)
        try:run(cancel_id,lease,CancelModel())
        except AgentStopped:pass
        else:raise AssertionError('Cancelled worker continued')
        assert repo.read_agent(uid,cancel_id)['state']=='cancelled';assert not repo.finish_agent(cancel_id,lease['nonce'],{})
        assert repo.claim(cancel_id) is None;evidence['cancellationFenced']=True
        from pathlib import Path
        Path('Docs/g4-checkpoint-transactions.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
        print('Cancellation and terminal-state fencing passed.',flush=True)
    finally:
        for name in ('plan_jobs','job_admission'):
            assert prefix.startswith('qa_g4_')
            for doc in list(actual.collection(prefix+'_'+name).stream(timeout=20)):cleanup_doc(doc.reference)
        manifest.write_text(json.dumps([p for p in known if p!=prefix]));print('Only isolated QA jobs/checkpoints removed.',flush=True)

if __name__=='__main__':main()
