from typing import Annotated
from fastapi import APIRouter,Depends
from Backend.security.identity import Identity,current_identity
from Backend.schemas.saved_trips import ResourceId
from Backend.repositories.saved_trips import get_saved_repository
from Backend.repositories.recommendations import read_set
from Backend.api.saved_trips import safe_storage

router=APIRouter(prefix='/api/v2/recommendations',tags=['three-plan recommendations'])

@router.get('/{id}')
def read(id:ResourceId,identity:Annotated[Identity,Depends(current_identity)]):
    return safe_storage(read_set,get_saved_repository(),identity.uid,id)
