"""Private PDF downloads from existing owner-checked immutable snapshots."""
from typing import Annotated
from fastapi import APIRouter, Depends, Response
from Backend.schemas.saved_trips import ResourceId
from Backend.security.identity import Identity, current_identity, signed_identity
from Backend.api.saved_trips import safe_storage
from Backend.repositories.saved_trips import get_saved_repository
from Backend.api.receipts import repository as receipt_repository
from Backend.services.pdf_export import render_pdf

router=APIRouter(prefix='/api/v2',tags=['private PDF exports'])


def pdf_response(content, name):
    return Response(content,media_type='application/pdf',headers={
        'Content-Disposition':f'attachment; filename="{name}.pdf"',
        'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})


@router.get('/results/{id}/pdf')
def itinerary(id:ResourceId,identity:Annotated[Identity,Depends(current_identity)]):
    result=safe_storage(get_saved_repository().get_result,identity.uid,id)
    return pdf_response(render_pdf(result['plan'],reference=id),'roamify-itinerary-'+id[:12])


@router.get('/demo-receipts/{id}/pdf')
def receipt(id:ResourceId,identity:Annotated[Identity,Depends(signed_identity)]):
    original=safe_storage(receipt_repository().read,identity.uid,id)
    return pdf_response(render_pdf(original['plan'],reference=id,receipt=original),'roamify-demo-receipt-'+id[:12])
