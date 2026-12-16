import copy,unittest
from datetime import datetime,timezone,timedelta
from unittest.mock import patch,MagicMock
from fastapi.testclient import TestClient
from pydantic import ValidationError
from Backend.main import app
from Backend.schemas.admin_quote import AdminQuoteDraft
from Backend.api.admin_quotes import admin_identity,envelope
from Backend.api.manual_quote_lookup import Lookup,eligible
from Backend.security.identity import signed_identity,Identity
from Backend.repositories.saved_trips import digest

NOW=datetime.now(timezone.utc)
def fixture(category='stay'):
    return {'category':category,'destination':'Hunza','listing_id':'test-reference','supplier':'SYNTHETIC TEST ONLY',
        'supplier_reference':'test-reference-1','start_date':str((NOW+timedelta(days=3)).date()),'end_date':str((NOW+timedelta(days=5)).date()),
        'people':3,'availability':'available','rooms':2 if category=='stay' else None,'room_type':'Test room' if category=='stay' else '',
        'origin':'Islamabad' if category=='transport' else '',
        'pricing':{'display_amount_minor':10000,'mandatory_charges':[{'name':'Included tax','amount_minor':1000,'treatment':'included'},{'name':'Additional fee','amount_minor':500,'treatment':'additional'}],
        'mandatory_charges_complete':True,'charges_statement':'SYNTHETIC TEST ONLY; compulsory charges confirmed.'},
        'return_pricing':{'display_amount_minor':17000,'mandatory_charges':[],'mandatory_charges_complete':True,'charges_statement':'Independent synthetic return fare; no additional charges.'} if category=='transport' else None,
        'observed_at':(NOW-timedelta(minutes=5)).isoformat(),'valid_until':(NOW+timedelta(hours=1)).isoformat(),
        'source_url':'https://example.test/quote','evidence':'SYNTHETIC TEST ONLY, not a genuine supplier quote. Exact scope and amounts for automated tests only.'}

class AdminQuoteTests(unittest.TestCase):
    def tearDown(self):app.dependency_overrides.clear()
    def test_included_tax_and_independent_return_leg(self):
        self.assertEqual(AdminQuoteDraft.model_validate(fixture()).reviewed_total(NOW),10500)
        self.assertEqual(AdminQuoteDraft.model_validate(fixture('transport')).reviewed_total(NOW),27500)
    def test_unknowns_not_zero_and_drafts_cannot_publish(self):
        for changes in [{'availability':'unknown'},{'observed_at':None},{'valid_until':None},{'evidence':''},
            {'pricing':{'display_amount_minor':None}}, {'pricing':{'display_amount_minor':0}}, {'return_pricing':None,'category':'transport','rooms':None,'room_type':'','origin':'Islamabad'}]:
            with self.subTest(changes=changes),self.assertRaises(ValueError):AdminQuoteDraft.model_validate(fixture()|changes).reviewed_total(NOW)
    def test_expired_future_and_overdue_review_rejected(self):
        for changes in [{'valid_until':(NOW-timedelta(minutes=1)).isoformat()}, {'observed_at':(NOW+timedelta(minutes=5)).isoformat()},
            {'observed_at':(NOW-timedelta(hours=25)).isoformat(),'valid_until':(NOW+timedelta(days=2)).isoformat()}]:
            with self.assertRaises(ValueError):AdminQuoteDraft.model_validate(fixture()|changes).reviewed_total(NOW)
        q=AdminQuoteDraft.model_validate(fixture()|{'valid_until':(NOW+timedelta(days=2)).isoformat()})
        self.assertEqual(q.reviewed_total(NOW),10500)
        with self.assertRaises(ValueError):q.reviewed_total(NOW+timedelta(hours=24))
    def test_duplicate_charges_and_impossible_included_tax_rejected(self):
        for charge in [{'name':'Included tax','amount_minor':100,'treatment':'additional'},{'name':'Too much included','amount_minor':20000,'treatment':'included'}]:
            q=fixture();q['pricing']['mandatory_charges'].append(charge)
            with self.assertRaises(ValueError):AdminQuoteDraft.model_validate(q).reviewed_total(NOW)
    def test_browser_totals_and_boolean_amounts_rejected(self):
        with self.assertRaises(ValidationError):AdminQuoteDraft.model_validate(fixture()|{'total_minor':1})
        q=fixture();q['pricing']['display_amount_minor']=True
        with self.assertRaises(ValidationError):AdminQuoteDraft.model_validate(q)
    def test_exact_scope_and_revoked_or_expired_excluded(self):
        q=AdminQuoteDraft.model_validate(fixture());d={'quote':q.model_dump(),'status':'published','total_minor':10500,'evidence_sha256':digest(q.evidence)}
        b=Lookup.model_validate({**{k:getattr(q,k) for k in ('destination','category','listing_id','start_date','end_date','people','visitor_category','rooms','room_type')},'adults_only_confirmed':True})
        self.assertEqual(eligible(d,b,NOW)['amount_minor'],10500)
        self.assertIsNone(eligible(d,b.model_copy(update={'people':2}),NOW))
        self.assertIsNone(eligible(d,b.model_copy(update={'adults_only_confirmed':False}),NOW))
        self.assertIsNone(eligible(d|{'status':'draft'},b,NOW));self.assertIsNone(eligible(d|{'status':'revoked'},b,NOW))
        self.assertIsNone(eligible(d,b,NOW+timedelta(hours=2)))
    def test_admin_routes_require_authentication(self):
        self.assertEqual(TestClient(app).get('/api/admin/me').status_code,401)
    def test_regular_user_cannot_access_admin(self):
        app.dependency_overrides[signed_identity]=lambda:Identity(uid='regular',anonymous=False)
        fake=MagicMock();fake.collection.return_value.document.return_value.get.return_value.to_dict.return_value={'enabled':True,'uid':'other-owner'}
        with patch('Backend.api.admin_quotes.db',return_value=fake):
            self.assertEqual(TestClient(app).get('/api/admin/quotes').status_code,403)
            self.assertEqual(TestClient(app).post('/api/admin/quotes',json=fixture(),headers={'Idempotency-Key':'admin-test-key-123456'}).status_code,403)
    def test_publish_attestation_and_revision_conflict(self):
        app.dependency_overrides[admin_identity]=lambda:Identity(uid='admin',anonymous=False)
        fake=MagicMock();fake.collection.return_value.document.return_value.get.return_value.to_dict.return_value={'revision':2}
        with patch('Backend.api.admin_quotes.db',return_value=fake),patch('Backend.api.admin_quotes.firestore.transactional',side_effect=lambda fn:fn):
            c=TestClient(app)
            self.assertEqual(c.post('/api/admin/quotes/'+'a'*32+'/review',json={'expected_revision':1,'action':'publish','attestation':True}).status_code,409)
            self.assertEqual(c.post('/api/admin/quotes/'+'a'*32+'/review',json={'expected_revision':2,'action':'publish','attestation':False}).status_code,422)
    def test_blank_registry_is_not_a_free_quote(self):
        q=AdminQuoteDraft.model_validate(fixture()|{'availability':'unknown'});d={'quote':q.model_dump(),'revision':1,'status':'draft','updated_at':NOW,'total_minor':0}
        self.assertIsNone(envelope('a'*32,d)['total_minor'])
    def test_stale_review_expires_even_when_supplier_validity_is_longer(self):
        q=AdminQuoteDraft.model_validate(fixture()|{'observed_at':(NOW-timedelta(hours=25)).isoformat(),'valid_until':(NOW+timedelta(days=2)).isoformat()})
        d={'quote':q.model_dump(),'revision':1,'status':'published','updated_at':NOW,'total_minor':10500}
        row=envelope('a'*32,d)
        self.assertEqual(row['status'],'expired');self.assertIsNone(row['total_minor'])
