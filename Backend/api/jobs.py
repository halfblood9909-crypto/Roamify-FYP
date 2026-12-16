from typing import Annotated
from fastapi import APIRouter, Depends, Request
from Backend.api.saved_trips import retry_key, safe_storage
from Backend.security.identity import Identity, current_identity
from Backend.schemas.jobs import CreateJobRequest, JobStatus
from Backend.schemas.saved_trips import ResourceId
from Backend.repositories.jobs import get_jobs
router=APIRouter(prefix='/api/v2/plan-jobs',tags=['generation jobs'])
@router.post('',response_model=JobStatus,status_code=202)
def create(request:Request,body:CreateJobRequest,identity:Annotated[Identity,Depends(current_identity)],key:Annotated[str,Depends(retry_key)]):
    return safe_storage(get_jobs().create,identity,key,body.trip.model_dump(mode='json',exclude_none=True),request.client.host if request.client else 'unknown',body.mode)
@router.get('/{id}',response_model=JobStatus)
def read(id:ResourceId,identity:Annotated[Identity,Depends(current_identity)]):
    return safe_storage(get_jobs().read,identity.uid,id)
@router.post('/{id}/cancel',response_model=JobStatus)
def cancel(id:ResourceId,identity:Annotated[Identity,Depends(current_identity)]):
    return safe_storage(get_jobs().cancel,identity.uid,id)
