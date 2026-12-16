"""Run separately: python -m Backend.worker. Restart safely reclaims expired leases."""
import threading
import time
from Backend.repositories.agent_jobs import get_agent_jobs as get_jobs
from Agents.tool_runtime import AgentFailure,AgentStopped
from Backend.schemas.trip import TripRequest
from Backend.schemas.plan import to_v1
from Backend.services.planning import build_plan

def execute(repo,id,claim):
    stop=threading.Event()
    def pulse():
        while not stop.wait(5):
            try:
                if not repo.heartbeat(id,claim['nonce']): return
            except Exception: return
    thread=threading.Thread(target=pulse,daemon=True);thread.start()
    try:
        if claim.get('mode')=='agent_plan':
            from Backend.services.agent_execution import execute_agent
            execute_agent(repo,id,claim);return
        if claim.get('mode')=='three_plans':
            from Backend.services.recommendations import build_recommendations
            trip=TripRequest.model_validate(claim['trip'])
            repo.finish_recommendations(id,claim['nonce'],build_recommendations(trip))
            return
        trip=TripRequest.model_validate(claim['trip']); result=build_plan(trip)
        if result.trip.model_dump()!=trip.model_dump(): raise ValueError('Request mismatch')
        repo.finish(id,claim['nonce'],to_v1(result))
    except AgentStopped:pass
    except Exception as error:
        try:
            if claim.get('mode')=='agent_plan':
                from fastapi import HTTPException
                code=error.code if isinstance(error,AgentFailure) else 'AGENT_QUOTES_CHANGED' if isinstance(error,HTTPException) and error.status_code==409 else 'AGENT_STORAGE_UNAVAILABLE' if type(error).__name__ in ('StorageUnavailable','ServiceUnavailable','DeadlineExceeded') else 'AGENT_EXECUTION_FAILED'
                repo.fail_agent(id,claim['nonce'],code)
            else:repo.finish(id,claim['nonce'])
        except Exception:pass
    finally: stop.set();thread.join(timeout=6)

def main():
    while True:
        try:
            repo=get_jobs()
            for id in repo.candidates():
                claim=repo.claim(id)
                if claim: execute(repo,id,claim)
        except Exception: print('Worker storage unavailable; retrying.',flush=True)
        time.sleep(1)

if __name__=='__main__': main()
