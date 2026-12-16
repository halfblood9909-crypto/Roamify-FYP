"""Owner-scoped multi-destination Gemini tool workflow. No booking tools exposed."""
from datetime import datetime,timezone,timedelta
import json
from typing import Annotated
from fastapi import APIRouter,Depends,Header,HTTPException
from pydantic import Field
from google.cloud import firestore
from Backend.security.identity import signed_identity,Identity
from Backend.repositories.saved_trips import digest,get_saved_repository
from Backend.api.real_trips import stored,collection
from Backend.api.real_plans import read_quotes,generate_canonical
from Agents.travel_workflow import AgentPlanRequest,TravelWorkflow
from Backend.repositories.agent_jobs import get_agent_jobs

router=APIRouter(prefix='/api/real/agent-plan',tags=['Travel AI agent workflow'])
def db():return get_saved_repository().client

@router.post('',status_code=202)
def generate(body:AgentPlanRequest,identity:Annotated[Identity,Depends(signed_identity)],
    key:Annotated[str,Header(alias='Idempotency-Key',pattern=r'^[a-zA-Z0-9_-]{16,128}$')]):
    return stored(lambda:get_agent_jobs().create_agent(identity,key,body.model_dump(mode='json')))

@router.get('/current')
def current(identity:Annotated[Identity,Depends(signed_identity)]):
    return stored(lambda:get_agent_jobs().current(identity.uid))

@router.post('/{id}/cancel')
def cancel(id:Annotated[str,Field(pattern=r'^[a-f0-9]{32}$')],identity:Annotated[Identity,Depends(signed_identity)]):
    return stored(lambda:get_agent_jobs().cancel_agent(identity.uid,id))

@router.post('/{id}/retry',status_code=202)
def retry(id:Annotated[str,Field(pattern=r'^[a-f0-9]{32}$')],identity:Annotated[Identity,Depends(signed_identity)]):
    return stored(lambda:get_agent_jobs().retry_agent(identity.uid,id))

@router.get('/{id}')
def status(id:Annotated[str,Field(pattern=r'^[a-f0-9]{32}$')],identity:Annotated[Identity,Depends(signed_identity)]):
    def operation():
        if db().collection('plan_jobs').document(id).get(timeout=5).exists:return get_agent_jobs().read_agent(identity.uid,id)
        d=db().collection('real_agent_runs').document(id).get(timeout=5).to_dict()
        if not d or d['owner_uid']!=identity.uid:raise HTTPException(404,detail='Agent run not found.')
        phase=d['status']
        if phase=='running' and d['deadline']<=datetime.now(timezone.utc):phase='interrupted'
        return {'run_id':id,'status':phase,'progress':d['progress'],'result':d.get('result'),'failure_code':d.get('failure_code'),
            'historical':True,'notice':'Stored agent result is a snapshot, not a fresh availability or booking guarantee.'}
    return stored(operation)

@router.post('/{id}/save',status_code=201)
def save(id:Annotated[str,Field(pattern=r'^[a-f0-9]{32}$')],identity:Annotated[Identity,Depends(signed_identity)]):
    def operation():
        client=db();run=client.collection('plan_jobs').document(id);legacy=client.collection('real_agent_runs').document(id);target=collection(identity.uid).document(digest(['agent',id])[:32])
        @firestore.transactional
        def commit(tx):
            d=run.get(transaction=tx).to_dict();old_run=legacy.get(transaction=tx).to_dict();old=target.get(transaction=tx)
            if d:
                if d['owner_uid']!=identity.uid:raise HTTPException(404,detail='Agent run not found.')
                if d.get('mode')!='agent_plan' or d['state']!='succeeded':raise HTTPException(422,detail='Wait for a completed AI itinerary before saving.')
                d={**d,'status':d['result']['status']}
            else:d=old_run
            if not d or d['owner_uid']!=identity.uid:raise HTTPException(404,detail='Agent run not found.')
            if d['status']!='completed_provisional':raise HTTPException(422,detail='Only a completed, validated provisional itinerary can be saved.')
            if not old.exists:tx.create(target,{'kind':'agent_itinerary','title':d['request']['planning']['trip']['destination']+' AI itinerary','trip':d['request']['planning']['trip'],
                'saved_at':datetime.now(timezone.utc),'request':d['request'],'agent_result':d['result'],'request_hash':digest(['agent',id])})
            return {'id':target.id,'saved':True,'notice':'Provisional itinerary saved. Save a selected canonical quoted plan separately for its supplier price snapshot.'}
        return commit(client.transaction(max_attempts=3))
    return stored(operation)
