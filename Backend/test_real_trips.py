import unittest
from datetime import timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient
from Backend.main import app
from Backend.clock import today_in_pakistan
from Backend.security.identity import signed_identity, Identity

class RealTripTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app)
        self.body={'title':'Hunza trip','trip':{'destination':'Hunza','start_date':str(today_in_pakistan()+timedelta(days=3)),
            'end_date':str(today_in_pakistan()+timedelta(days=5)),'people':3,'budget':100000}}
        app.dependency_overrides[signed_identity]=lambda:Identity(uid='test-owner',anonymous=False)
        self.addCleanup(app.dependency_overrides.clear)

    def post(self,body):
        return self.client.post('/api/real/saved-trips',json=body,headers={'Idempotency-Key':'test-retry-key-123456'})

    def test_rejects_browser_prices_and_invalid_requirements_before_storage(self):
        with patch('Backend.api.real_trips.collection') as storage:
            for body in [self.body|{'total':1},self.body|{'trip':self.body['trip']|{'people':0}},self.body|{'title':''}]:
                self.assertEqual(self.post(body).status_code,422)
            storage.assert_not_called()

    def test_rejects_unverified_supplier_selections(self):
        self.assertEqual(self.post(self.body|{'trip':self.body['trip']|{'stay_id':'hotel-1'}}).status_code,422)

    def test_id_and_retry_key_validation(self):
        self.assertEqual(self.client.get('/api/real/saved-trips/invalid').status_code,422)
        self.assertEqual(self.client.post('/api/real/saved-trips',json=self.body).status_code,422)

    def test_missing_identity_rejected(self):
        app.dependency_overrides.clear()
        self.assertEqual(self.client.get('/api/real/saved-trips').status_code,401)

    def test_storage_failure_is_safe_and_not_empty_success(self):
        with patch('Backend.api.real_trips.collection',side_effect=RuntimeError('private-secret-sentinel')):
            r=self.client.get('/api/real/saved-trips')
            self.assertEqual(r.status_code,503)
            self.assertNotIn('private-secret-sentinel',r.text)
