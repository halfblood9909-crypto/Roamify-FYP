"""Persistent result IDs and owner-only saved trips. Public v1 is unchanged."""
import re
from typing import Annotated
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from Backend.security.identity import Identity, current_identity, signed_identity
from Backend.schemas.trip import TripRequest
from Backend.schemas.plan import to_v1
from Backend.schemas.saved_trips import SaveRequest, ResourceId
from Backend.services.planning import build_plan
from Backend.repositories.saved_trips import get_saved_repository, StorageUnavailable
from Backend.settings import get_settings

router=APIRouter(prefix='/api/v2',tags=['accounts and saved trips'])


def safe_storage(operation,*args,**kwargs):
    try: return operation(*args,**kwargs)
    except HTTPException: raise
    except Exception: raise StorageUnavailable('Saved-trip storage is temporarily unavailable.') from None


def retry_key(key: Annotated[str | None,Header(alias='Idempotency-Key')]=None):
    if not key or not re.fullmatch(r'[a-zA-Z0-9_-]{16,128}',key):
        raise HTTPException(422,detail='A valid retry key is required.')
    return key


@router.get('/auth/config')
def auth_config():
    s=get_settings()
    from Backend.product_mode import product_mode
    if product_mode()=='real' and (s.firebase_auth_emulator_host or s.firestore_emulator_host):
        return {'enabled':False,'reason':'Production authentication is not connected.'}
    if not s.saved_trips_enabled: return {'enabled':False}
    return {'enabled':True,'mode':'local' if s.firebase_auth_emulator_host else 'cloud',
        'web_config':{'apiKey':'demo-roamify-key' if s.firebase_auth_emulator_host else s.firebase_web_api_key,
                      'projectId':s.firestore_project_id,'authDomain':s.firestore_project_id+'.firebaseapp.com'},
        'emulator_url':'http://'+s.firebase_auth_emulator_host if s.firebase_auth_emulator_host else None,
        'social_providers':social_providers(bool(s.firebase_auth_emulator_host))}


def social_providers(local):
    import os
    return {'google':local or os.getenv('FIREBASE_GOOGLE_ENABLED','false').strip().lower()=='true',
            'apple':local or os.getenv('FIREBASE_APPLE_ENABLED','false').strip().lower()=='true',
            'demo':local}


@router.get('/auth/me')
def whoami(identity: Annotated[Identity,Depends(current_identity)]):
    return identity.model_dump()


@router.post('/results',status_code=201)
def generate_result(trip:TripRequest, response:Response, identity:Annotated[Identity,Depends(current_identity)], key:Annotated[str,Depends(retry_key)]):
    repository=get_saved_repository()
    reservation=safe_storage(repository.reserve,identity,key,trip.model_dump(mode='json',exclude_none=True))
    if 'existing' in reservation:
        response.status_code=200
        return safe_storage(repository.get_result,identity.uid,reservation['existing'])
    try:
        result=build_plan(trip)
        if result.trip.model_dump()!=trip.model_dump(): raise ValueError('Generated result must match its server request.')
        plan=to_v1(result)
        return safe_storage(repository.publish,identity,reservation,plan)
    except Exception:
        try: repository.abandon(reservation)
        except Exception: pass
        raise


@router.get('/results/{id}')
def read_result(id:ResourceId, identity:Annotated[Identity,Depends(current_identity)]):
    return safe_storage(get_saved_repository().get_result,identity.uid,id)


@router.post('/saved-plans',status_code=201)
def save_trip(body:SaveRequest, identity:Annotated[Identity,Depends(signed_identity)], key:Annotated[str,Depends(retry_key)]):
    return safe_storage(get_saved_repository().save,identity,body,key)


@router.get('/saved-plans')
def list_trips(identity:Annotated[Identity,Depends(signed_identity)], limit:int=Query(default=10,ge=1,le=20), cursor:str | None=Query(default=None,max_length=512)):
    return safe_storage(get_saved_repository().list_saved,identity.uid,limit,cursor)


@router.get('/saved-plans/{id}')
def open_trip(id:ResourceId, identity:Annotated[Identity,Depends(signed_identity)]):
    return safe_storage(get_saved_repository().open_saved,identity.uid,id)


@router.delete('/saved-plans/{id}',status_code=204)
def remove_trip(id:ResourceId, identity:Annotated[Identity,Depends(signed_identity)]):
    safe_storage(get_saved_repository().remove_saved,identity.uid,id)
    return Response(status_code=204)
