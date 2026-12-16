"""Loopback-only acknowledgement for an explicit in-browser account check."""
from pathlib import Path
from typing import Annotated
from datetime import datetime,timezone
import json
from fastapi import APIRouter,Depends,Request,HTTPException
from Backend.security.identity import signed_identity,Identity
from Backend.schemas.trip import Contract

router=APIRouter(prefix='/api/real/local-verification',tags=['local development'])
class Report(Contract):
    google: bool
    backend_identity: bool
    saved: bool
    reopened: bool
    edited_resaved: bool
    reopened_edit: bool
    gemini: bool
    weather: bool

@router.post('')
def report(body:Report,request:Request,identity:Annotated[Identity,Depends(signed_identity)]):
    if not request.client or request.client.host not in ('127.0.0.1','::1','localhost'):
        raise HTTPException(404,detail='Not found.')
    path=Path(__file__).resolve().parents[2]/'.local'/'google-session-verification.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({**body.model_dump(),'at':datetime.now(timezone.utc).isoformat()},indent=2),encoding='utf-8')
    return {'recorded':True}
