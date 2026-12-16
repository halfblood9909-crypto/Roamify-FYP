"""G5 real Firestore transactions in isolated QA collections; no supplier contact."""
import copy,json
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from datetime import datetime,timezone,timedelta
from fastapi.testclient import TestClient
from Backend.main import app
from Backend.repositories.saved_trips import get_saved_repository
from Backend.repositories.manual_bookings import BookingRepository
from Backend.security.identity import signed_identity,Identity
from Backend.api.admin_quotes import admin_identity,references
from Backend.test_real_costing import request,record

def main():
    actual=get_saved_repository().client;prefix='qa_g5_'+uuid4().hex
    names=('supplier_quotes','real_plan_results','booking_reviews','booking_requests','booking_intents')
    class Isolated:
        def collection(self,name):
            assert name in names
            return actual.collection(prefix+'_'+name)
        def transaction(self,**kw):return actual.transaction(**kw)
    db=Isolated();repo=BookingRepository(db);proof={'isolated_real_firestore':True,'production_synthetic_quotes':False,'supplier_messages_sent':0,'payments_collected':0};fixtures={}
    owner='g5-isolated-owner';c=TestClient(app)
    def identity(uid):app.dependency_overrides[signed_identity]=lambda:Identity(uid=uid,anonymous=False)
    def expect(response,status=200):
        assert response.status_code==status,(response.status_code,response.text)
        return response.json()
    def quote_set(terms=True):
        refs=references();stay=next(r['id'] for r in refs if r['kind']=='stay' and r['destination']=='Hunza');bus=next(r['id'] for r in refs if r['kind']=='transport' and r['destination']=='Hunza')
        rows=[record(uuid4().hex,base=n) for n in (10000,20000,30000)]+[record(uuid4().hex,'transport')]
        for id,d in rows:
            d['quote'].update(listing_id=bus if d['quote']['category']=='transport' else stay,supplier_terms='SYNTHETIC exact approved group, services and dates.',payment_terms='SYNTHETIC no advance payment required for QA only.',cancellation_terms='SYNTHETIC free cancellation before departure for QA.',booking_terms_confirmed=terms)
            db.collection('supplier_quotes').document(id).set(d)
        return rows
    def new_review(tier='economy',terms=True):
        rows=quote_set(terms);identity(owner)
        # Restrict this compare to the just-created isolated set.
        with patch('Backend.api.real_plans.read_quotes',return_value=rows):
            plans=expect(c.post('/api/real/plans',json=request().model_dump(mode='json'),headers={'Idempotency-Key':uuid4().hex}))
        review=expect(c.post('/api/real/booking-reviews',json={'result_set_id':plans['result_set_id'],'tier':tier},headers={'Idempotency-Key':uuid4().hex}),201)
        return review,rows
    def approve(v):return expect(c.post('/api/real/booking-reviews/'+v['id']+'/approve',json={'review_hash':v['review_hash'],'expected_revision':v['revision'],'scope_and_total_accepted':True,'supplier_terms_read':True,'manual_request_understood':True}))
    def submit(v):return expect(c.post('/api/real/booking-reviews/'+v['id']+'/submit',json={'review_hash':v['review_hash'],'expected_revision':v['revision']}),201)
    def detail(id):return expect(c.get('/api/real/booking-requests/'+id))
    def update(d,component,action='confirmed',**extra):
        body={'expected_revision':d['revision'],'review_hash':d['review_hash'],'component_id':component,'action':action,'observed_at':datetime.now(timezone.utc).isoformat(),'supplier_reference':'SYNTHETIC-QA-RESERVATION','source_url':'https://example.test/private-evidence','evidence':'SYNTHETIC QA ONLY: actual external contact is not being performed. Simulated evidence for isolated tests.','public_note':'SYNTHETIC QA supplier status recorded.','actual_supplier_response':True,'final_reservation_not_availability':True,'exact_approved_scope_and_terms':True,'all_supplier_confirmation_conditions_met':True}|extra
        return c.post('/api/admin/booking-requests/'+d['id']+'/supplier-update',json=body)
    def cleanup(ref):
        for col in ref.collections():
            for d in list(col.stream(timeout=20)):cleanup(d.reference)
        ref.delete(timeout=10)
    try:
        with patch('Backend.api.real_plans.db',return_value=db),patch('Backend.api.manual_bookings.get_booking_repository',return_value=repo):
            identity(owner);app.dependency_overrides[admin_identity]=lambda:Identity(uid='g5-isolated-admin',anonymous=False)
            v,rows=new_review();fixtures['review']=copy.deepcopy(v)
            expect(c.post('/api/real/booking-reviews/'+v['id']+'/submit',json={'review_hash':v['review_hash'],'expected_revision':1}),409)
            expect(c.post('/api/real/booking-reviews/'+v['id']+'/approve',json={'review_hash':v['review_hash'],'expected_revision':1}),422)
            approved=approve(v);fixtures['approved']=copy.deepcopy(approved);assert approve(v)['revision']==approved['revision']
            target=submit(approved);assert submit(approved)['id']==target['id'];d=detail(target['id']);fixtures['submitted']=copy.deepcopy(d);assert d['state']=='submitted' and d['payment_state']=='not_collected'
            listed=expect(c.get('/api/real/booking-requests'));assert any(x['id']==d['id'] and x['quote_valid'] is None for x in listed['items'])
            assert expect(c.get('/api/admin/booking-requests'))['items']
            proof['owner_and_admin_request_lists']=True
            other,_=new_review('premium');other=approve(other);expect(c.post('/api/real/booking-reviews/'+other['id']+'/submit',json={'review_hash':other['review_hash'],'expected_revision':other['revision']}),409)
            proof['approval_required_idempotent_submit_and_duplicate_scope_gate']=True
            identity('g5-other-owner');expect(c.get('/api/real/booking-requests/'+d['id']),404);expect(c.get('/api/real/booking-requests/'+d['id']+'/events'),404);expect(c.get('/api/real/booking-reviews/'+v['id']),404);identity(owner);proof['cross_owner_private']=True
            expect(update(d,d['components'][0]['component_id'],all_supplier_confirmation_conditions_met=False),422)
            d=expect(update(d,d['components'][0]['component_id'],'contacted'));assert d['state']=='awaiting_supplier'
            d=expect(update(d,d['components'][0]['component_id']));fixtures['partial']=copy.deepcopy(d);assert d['state']=='partially_confirmed' and not d['all_supplier_confirmations_recorded']
            d=expect(update(d,d['components'][1]['component_id']));fixtures['confirmed']=copy.deepcopy(d);assert d['state']=='supplier_confirmed' and '(manual)' in d['status_label']
            repo.events(owner,d['id'])
            ev=expect(c.get('/api/real/booking-requests/'+d['id']+'/events'));fixtures['events']=ev;assert all('private' not in e and 'actor_uid' not in e for e in ev['items'])
            admin_ev=expect(c.get('/api/admin/booking-requests/'+d['id']+'/events'));assert any(e.get('private') for e in admin_ev['items'])
            proof['partial_not_complete_final_conditions_required_private_audit']=True
            # Expiry never erases already recorded reservations.
            db.collection('supplier_quotes').document(rows[0][0]).update({'status':'revoked','revision':2})
            d=detail(d['id']);assert d['state']=='supplier_confirmed' and not d['quote_valid']
            d=expect(c.post('/api/real/booking-requests/'+d['id']+'/withdraw',json={'expected_revision':d['revision']}));assert d['state']=='cancellation_requested'
            d=expect(update(d,d['components'][0]['component_id'],'cancelled'));assert d['state']=='cancellation_requested'
            d=expect(update(d,d['components'][1]['component_id'],'cancelled'));assert d['state']=='cancelled';fixtures['cancelled']=copy.deepcopy(d)
            proof['confirmed_facts_preserved_and_cancellation_waits_for_suppliers']=True
            # Term completeness is separate from mathematical price completeness.
            v,_=new_review(terms=False);assert not v['can_approve'] and v['missing'];expect(c.post('/api/real/booking-reviews/'+v['id']+'/approve',json={'review_hash':v['review_hash'],'expected_revision':1,'scope_and_total_accepted':True,'supplier_terms_read':True,'manual_request_understood':True}),422);fixtures['missing_terms']=v
            v,rows=new_review();db.collection('supplier_quotes').document(rows[-1][0]).update({'revision':2})
            expect(c.post('/api/real/booking-reviews/'+v['id']+'/approve',json={'review_hash':v['review_hash'],'expected_revision':1,'scope_and_total_accepted':True,'supplier_terms_read':True,'manual_request_understood':True}),409)
            assert expect(c.get('/api/real/booking-reviews/'+v['id']))['state']=='needs_requote'
            v,rows=new_review();v=approve(v);db.collection('supplier_quotes').document(rows[-1][0]).update({'quote.valid_until':(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()})
            expect(c.post('/api/real/booking-reviews/'+v['id']+'/submit',json={'review_hash':v['review_hash'],'expected_revision':v['revision']}),409)
            proof['missing_terms_changed_quote_and_expired_approval_blocked']=True
            v,rows=new_review();v=approve(v);t=submit(v);d=detail(t['id']);db.collection('supplier_quotes').document(rows[-1][0]).update({'revision':2})
            d=expect(update(d,d['components'][0]['component_id']));assert d['state']=='needs_requote' and d['components'][0]['status']=='requires_review'
            d=expect(c.post('/api/real/booking-requests/'+d['id']+'/withdraw',json={'expected_revision':d['revision']}));assert d['state']=='cancellation_requested'
            d=expect(update(d,d['components'][0]['component_id'],'cancelled'));assert d['state']=='cancelled'
            proof['stale_confirmation_preserves_evidence_without_claiming_booking']=True
            # Remove admin override: signed-in regular account still cannot access desk.
            app.dependency_overrides.pop(admin_identity);expect(c.get('/api/admin/booking-requests'),403);proof['server_admin_role_required']=True
            Path('Docs/g5-ui-fixture.json').write_text(json.dumps(fixtures,indent=2),encoding='utf-8')
            Path('Docs/g5-transactions.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
            print('G5 isolated Firestore approval, expiry, ownership, tracking, supplier evidence and cancellation checks passed.')
    finally:
        app.dependency_overrides.clear()
        assert prefix.startswith('qa_g5_')
        for name in names:
            for d in list(db.collection(name).stream(timeout=20)):cleanup(d.reference)
        print('Only isolated G5 QA records removed; production quotes and customer trips untouched.')

if __name__=='__main__':main()
