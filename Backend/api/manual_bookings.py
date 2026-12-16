"""Private customer approvals and server-authorized manual supplier desk."""
from typing import Annotated
from fastapi import APIRouter,Depends,Header
from Backend.security.identity import signed_identity,Identity
from Backend.api.admin_quotes import admin_identity
from Backend.api.real_trips import stored
from Backend.repositories.manual_bookings import get_booking_repository
from Backend.schemas.manual_booking import (Id,CreateQuoteReview,ApproveQuote,SubmitBooking,WithdrawBooking,RecordSupplierUpdate)

router=APIRouter(tags=['manual booking requests'])
Owner=Annotated[Identity,Depends(signed_identity)]
Admin=Annotated[Identity,Depends(admin_identity)]

@router.post('/api/real/booking-reviews',status_code=201)
def create(body:CreateQuoteReview,identity:Owner,key:Annotated[str,Header(alias='Idempotency-Key',pattern=r'^[a-zA-Z0-9_-]{16,128}$')]):
    return stored(lambda:get_booking_repository().create_review(identity.uid,key,body))

@router.get('/api/real/booking-reviews/{id}')
def review(id:Id,identity:Owner):return stored(lambda:get_booking_repository().get_review(identity.uid,id))

@router.post('/api/real/booking-reviews/{id}/approve')
def approve(id:Id,body:ApproveQuote,identity:Owner):return stored(lambda:get_booking_repository().approve(identity.uid,id,body))

@router.post('/api/real/booking-reviews/{id}/submit',status_code=201)
def submit(id:Id,body:SubmitBooking,identity:Owner):return stored(lambda:get_booking_repository().submit(identity.uid,id,body))

@router.get('/api/real/booking-requests')
def requests(identity:Owner,cursor:Id|None=None):return stored(lambda:get_booking_repository().list_requests(identity.uid,cursor))

@router.get('/api/real/booking-requests/{id}')
def request(id:Id,identity:Owner):return stored(lambda:get_booking_repository().get_request(identity.uid,id))

@router.get('/api/real/booking-requests/{id}/events')
def events(id:Id,identity:Owner):return stored(lambda:get_booking_repository().events(identity.uid,id))

@router.post('/api/real/booking-requests/{id}/withdraw')
def withdraw(id:Id,body:WithdrawBooking,identity:Owner):return stored(lambda:get_booking_repository().withdraw(identity.uid,id,body))

@router.get('/api/admin/booking-requests')
def admin_requests(identity:Admin,cursor:Id|None=None):return stored(lambda:get_booking_repository().list_requests(identity.uid,cursor,admin=True))

@router.get('/api/admin/booking-requests/{id}')
def admin_request(id:Id,identity:Admin):return stored(lambda:get_booking_repository().get_request(identity.uid,id,admin=True))

@router.get('/api/admin/booking-requests/{id}/events')
def admin_events(id:Id,identity:Admin):return stored(lambda:get_booking_repository().events(identity.uid,id,admin=True))

@router.post('/api/admin/booking-requests/{id}/supplier-update')
def supplier_update(id:Id,body:RecordSupplierUpdate,identity:Admin):return stored(lambda:get_booking_repository().record_supplier(identity.uid,id,body))
