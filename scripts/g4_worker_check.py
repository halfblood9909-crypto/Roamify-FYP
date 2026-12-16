"""Kill only the launcher-owned worker currently processing our disposable G4 test run."""
import json,re,sys
from pathlib import Path
from Backend.repositories.agent_jobs import get_agent_jobs
from Backend.repositories.saved_trips import digest
from scripts.local_app import read_state,verified,stop_tree,configure_local_accounts

def main():
    configure_local_accounts()
    id=sys.argv[1]
    if not re.fullmatch('[a-f0-9]{32}',id):raise RuntimeError('Invalid verification run ID.')
    fixtures=json.loads(Path('.local/admin-browser-fixture.json').read_text())
    uid=next(f['uid'] for f in fixtures if f['role']=='regular')
    repo=get_agent_jobs();job=repo.owned(uid,id)
    if job['state']!='running' or not job.get('completed_agents'):raise RuntimeError('Test run is not checkpointed and running.')
    worker=next((e for e in read_state() if e['name']=='worker' and verified(e)),None)
    if not worker:raise RuntimeError('No owned worker to verify.')
    import psutil
    pids={worker['pid'],*(p.pid for p in psutil.Process(worker['pid']).children(recursive=True))}
    if job.get('worker_pid') not in pids:raise RuntimeError('Worker is not executing the selected test job.')
    if not stop_tree(worker):raise RuntimeError('Could not stop the owned test worker.')
    after=repo.ref(id).get(timeout=5).to_dict()
    cp=after['latest_checkpoint'];row=repo.ref(id).collection('agent_checkpoints').document(cp).get(timeout=5).to_dict()
    from Backend.repositories.agent_checkpoints import decode
    state=decode(row)['channel_values']
    evidence={'run_id':id,'completed_agents':after['completed_agents'],'checkpoint':cp,'old_attempt':after['attempt'],'worker_pid':worker['pid'],'worker_created_at':worker['created_at'],
        'agent_hashes':{a['role']:digest(a) for a in state.get('agents',[])}}
    Path('.local/g4-worker-kill-proof.json').write_text(json.dumps(evidence),encoding='utf-8')
    print('Stopped only the recorded worker processing the disposable test run; committed checkpoints preserved.')

if __name__=='__main__':main()
