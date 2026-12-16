import copy,unittest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from Backend.main import app
from Backend.security.identity import signed_identity,Identity
from Backend.test_admin_quotes import NOW
from Backend.test_real_costing import record,request
from Backend.services.real_costing import build
from Backend.services.manual_booking import hash_review,validate_snapshot,aggregate_request,confirmation_allowed,intent_key,LABELS
from Backend.schemas.manual_booking import RecordSupplierUpdate

def booking_rows():
    rows=[record('hotel'),record('bus','transport')]
    for _,d in rows:d['quote'].update(supplier_terms='SYNTHETIC exact approved services and dates only.',payment_terms='SYNTHETIC no advance payment required for test.',cancellation_terms='SYNTHETIC free cancellation before test departure.',booking_terms_confirmed=True)
    return rows

class ManualBookingTests(unittest.TestCase):
    def tearDown(self):app.dependency_overrides.clear()
    def test_snapshot_requires_complete_current_costs_and_supplier_terms(self):
        rows=booking_rows();b=request();p=build(b,rows,NOW)['plans'][0]
        self.assertEqual(validate_snapshot(b.model_dump(mode='json'),p,rows,NOW),[])
        rows[0][1]['quote']['booking_terms_confirmed']=False
        p=build(b,rows,NOW)['plans'][0]
        self.assertTrue(validate_snapshot(b.model_dump(mode='json'),p,rows,NOW))
        p['total_minor']+=1
        with self.assertRaises(HTTPException):validate_snapshot(b.model_dump(mode='json'),p,rows,NOW)
    def test_short_explicit_supplier_terms_are_not_rejected_by_word_count(self):
        rows=booking_rows()
        for _,d in rows:d['quote'].update(supplier_terms='No other terms.',payment_terms='Pay at arrival.',cancellation_terms='Non-refundable.')
        p=build(request(),rows,NOW)['plans'][0]
        self.assertEqual(validate_snapshot(request().model_dump(mode='json'),p,rows,NOW),[])
        for _,d in rows:d['quote']['payment_terms']='   '
        p=build(request(),rows,NOW)['plans'][0]
        self.assertTrue(validate_snapshot(request().model_dump(mode='json'),p,rows,NOW))
    def test_approval_hash_binds_terms_amount_scope_policy(self):
        rows=booking_rows();b=request().model_dump(mode='json');p=build(request(),rows,NOW)['plans'][0];h=hash_review(b,p)
        for field,value in [('total_minor',1),('tier','premium')]:
            other=copy.deepcopy(p);other[field]=value;self.assertNotEqual(h,hash_review(b,other))
        other=copy.deepcopy(p);other['components'][0]['payment_terms']='changed';self.assertNotEqual(h,hash_review(b,other))
        other=copy.deepcopy(b);other['rooms']=1;self.assertNotEqual(h,hash_review(other,p))
    def test_duplicate_trip_intent_ignores_budget_and_tier_but_not_owner(self):
        b=request().model_dump(mode='json');other=copy.deepcopy(b);other['trip']['budget']+=100
        self.assertEqual(intent_key('a',b),intent_key('a',other));self.assertNotEqual(intent_key('a',b),intent_key('b',b))
    def test_partial_and_availability_never_mean_complete_reservation(self):
        def state(*statuses,**kwargs):return aggregate_request({'components':[{'status':s} for s in statuses]}|kwargs)
        self.assertEqual(state('pending','pending'),'submitted')
        self.assertEqual(state('contacted','pending'),'awaiting_supplier')
        self.assertEqual(state('confirmed','pending'),'partially_confirmed')
        self.assertEqual(state('confirmed','requires_review'),'needs_requote')
        self.assertEqual(state('confirmed','confirmed'),'supplier_confirmed')
        self.assertEqual(state('confirmed','cancelled',cancel_requested_at=True),'cancellation_requested')
        self.assertEqual(state('cancelled','unavailable',cancel_requested_at=True),'cancelled')
        self.assertEqual(state('unavailable','cancelled'),'unfulfilled')
        self.assertNotIn('Booking confirmed',LABELS.values())
    def test_final_confirmation_requires_every_attestation_and_evidence(self):
        b={'expected_revision':1,'review_hash':'a'*64,'component_id':'hotel','action':'confirmed','observed_at':NOW.isoformat(),'supplier_reference':'SYNTHETIC','source_url':'https://example.test/evidence','evidence':'SYNTHETIC reservation acknowledgement for tests only.'}
        self.assertFalse(confirmation_allowed(RecordSupplierUpdate.model_validate(b)))
        flags=dict.fromkeys(['actual_supplier_response','final_reservation_not_availability','exact_approved_scope_and_terms','all_supplier_confirmation_conditions_met'],True)
        self.assertTrue(confirmation_allowed(RecordSupplierUpdate.model_validate(b|flags)))
        for field in flags:self.assertFalse(confirmation_allowed(RecordSupplierUpdate.model_validate(b|flags|{field:False})))
        with self.assertRaises(ValidationError):RecordSupplierUpdate.model_validate(b|{'source_url':'https://user:secret@example.test'})
    def test_routes_private_and_no_browser_amounts_or_states(self):
        c=TestClient(app)
        for path in ['/api/real/booking-requests','/api/real/booking-reviews/'+'a'*32,'/api/admin/booking-requests']:
            self.assertEqual(c.get(path).status_code,401)
        app.dependency_overrides[signed_identity]=lambda:Identity(uid='test',anonymous=False)
        self.assertEqual(c.post('/api/real/booking-reviews',json={'result_set_id':'a'*32,'tier':'economy','total_minor':1},headers={'Idempotency-Key':'test-manual-booking-key'}).status_code,422)
        self.assertEqual(c.post('/api/real/booking-reviews/'+'a'*32+'/approve',json={'review_hash':'a'*64,'expected_revision':1,'state':'confirmed'}).status_code,422)
