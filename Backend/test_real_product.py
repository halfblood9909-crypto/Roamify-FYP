import os
import unittest
from datetime import timedelta
from unittest.mock import patch
from fastapi import HTTPException
from fastapi.testclient import TestClient
from Backend.main import app
from Backend.clock import today_in_pakistan
from Backend.schemas.trip import TripRequest
from Backend.services.planning import build_plan
from Backend.services.recommendations import build_recommendations

class RealProductTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{'ROAMIFY_PRODUCT_MODE':'real'});self.env.start();self.addCleanup(self.env.stop)
        self.client=TestClient(app)
    def test_sample_endpoints_cannot_generate_or_publish_real_success(self):
        for method,path in [('post','/api/plan'),('post','/api/v2/plan-jobs'),('post','/api/v2/demo-receipts'),
                            ('get','/api/v2/results/'+'a'*32+'/pdf'),('get','/api/v2/catalog/stays'),('get','/api/destinations')]:
            r=getattr(self.client,method)(path);self.assertEqual(r.status_code,503)
            self.assertEqual(r.json()['code'],'REAL_SERVICE_NOT_CONNECTED')
    def test_direct_services_also_reject_fictional_generation(self):
        start=today_in_pakistan()+timedelta(days=2)
        trip=TripRequest(destination='Hunza',start_date=start,end_date=start+timedelta(days=2),people=3,budget=100000)
        for fn in (build_plan,build_recommendations):
            with self.assertRaises(HTTPException):fn(trip)
    def test_real_catalog_has_sources_but_no_fictional_prices(self):
        r=self.client.get('/api/real/catalog');self.assertEqual(r.status_code,200)
        self.assertEqual(len(r.json()),5)
        for d in r.json():
            self.assertNotIn('hotel',d)
            for row in d['records']:
                self.assertIsNone(row['total']);self.assertTrue(row['source_url'].startswith('https://'))
                self.assertNotIn('nightly_price',row);self.assertNotIn('advertised_price',row)
        self.assertNotIn('Demo ',r.text)
    def test_no_total_when_complete_quote_is_missing(self):
        day=today_in_pakistan()+timedelta(days=2)
        r=self.client.post('/api/real/plan',json={'destination':'Hunza','start_date':str(day),'end_date':str(day+timedelta(days=2)),'people':3,'budget':100000})
        self.assertEqual(r.status_code,200);self.assertIsNone(r.json()['total']);self.assertEqual(r.json()['plans'],[])
        self.assertIsNone(r.json()['within_budget'])
    def test_real_ai_extracts_only_requirements_never_prices(self):
        with patch('Backend.api.assistant.admit'),patch('Backend.api.assistant.extract',return_value={'status':'ready','brief':{'destination':'Hunza'}}):
            r=self.client.post('/api/real/brief',json={'message':'Hunza ka trip'})
        self.assertEqual(r.status_code,200);self.assertIsNone(r.json()['total']);self.assertEqual(r.json()['quote_status'],'not_checked')
    def test_real_mode_disables_simulated_auth(self):
        from types import SimpleNamespace
        with patch('Backend.api.saved_trips.get_settings',return_value=SimpleNamespace(firebase_auth_emulator_host='127.0.0.1:9099',firestore_emulator_host='127.0.0.1:8080')):
            self.assertFalse(self.client.get('/api/v2/auth/config').json()['enabled'])
