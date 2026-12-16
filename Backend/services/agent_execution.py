"""Read-only agent execution inside the existing leased M5 worker."""
from datetime import datetime,timezone
from time import monotonic
from Backend.repositories.agent_checkpoints import FirestoreAgentSaver
from Backend.repositories.saved_trips import digest
from Backend.security.identity import Identity
from Backend.api.real_plans import read_quotes,generate_canonical
from Agents.travel_workflow import AgentPlanRequest,TravelWorkflow

def execute_agent(repo,id,claim,*,provider=None,weather_tool=None,records_loader=None,cost_tool=None):
    if claim.get('workflow_version')!=1:raise ValueError('Unsupported checkpoint workflow version.')
    control=lambda:repo.control(id,claim['nonce'])
    body=AgentPlanRequest.model_validate(claim['request']);identity=Identity(uid=claim['owner_uid'],anonymous=False)
    loader=records_loader or (lambda:read_quotes(body.planning))
    def costs(planning,records):
        control()
        key=id+'-'+digest([(i,d['revision'],digest(d['quote'])) for i,d in records])[:16]
        return generate_canonical(planning,identity,key,records=records)
    remaining=(claim['deadline']-datetime.now(timezone.utc)).total_seconds()
    workflow=TravelWorkflow(body,[],cost_tool or costs,provider=provider,weather_tool=weather_tool,
        records_loader=loader,control=control,deadline=monotonic()+min(240,remaining),
        progress=lambda role,status:repo.event(id,claim['nonce'],role,status),
        tool_progress=lambda role,name,status:repo.event(id,claim['nonce'],role,status,tool=name))
    saver=FirestoreAgentSaver(repo,id,claim['nonce'],claim.get('checkpoint_generation',1))
    result=workflow.run(checkpointer=saver,thread_id=id)|{'run_id':id,'cached':False,'request':claim['request']}
    control()
    return repo.finish_agent(id,claim['nonce'],result)
