"""Multiple-option eligibility, source boundaries and legacy revision compatibility."""
from copy import deepcopy
from datetime import timedelta
import json
import os
import unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from Backend.main import app
from Backend.catalog import catalog, Catalog
from Backend.schemas.trip import TripRequest
from Backend.clock import today_in_pakistan
from Backend.gemini import arrange
from Backend.test_fixtures import unavailable_forecast, SAMPLE_GENERATION


class MultiOptionTests(unittest.TestCase):
    def setUp(self):
        self.records = catalog.destinations()
        self.client = TestClient(app)
        start = today_in_pakistan() + timedelta(days=1)
        self.body = dict(destination='Hunza', start_date=str(start), end_date=str(start+timedelta(days=2)), people=3, budget=80000)
        weather = patch('Backend.services.planning.forecast', side_effect=unavailable_forecast)
        self.weather = weather.start(); self.addCleanup(weather.stop)
        ai = patch('Backend.services.planning.arrange', return_value=(None, SAMPLE_GENERATION))
        self.ai = ai.start(); self.addCleanup(ai.stop)

    def test_all_destinations_have_multiple_priced_and_reviewed_options(self):
        for d in self.records:
            self.assertGreaterEqual(len(d['stay_options']), 1)
            self.assertGreaterEqual(len(d['transport_options']), 1)
            for key in ('reviewed_stays', 'reviewed_transport'):
                self.assertGreaterEqual(len(d[key]), 2)
                for r in d[key]:
                    self.assertIs(r['planning_eligible'], False)
                    self.assertTrue(r['provenance']['source_url'].startswith('https://'))
                    self.assertEqual(r['provenance']['availability'], 'unverified')

    def test_selected_alternatives_are_server_costed_for_capacity_and_group(self):
        body = self.body | {'stay_id':'hunza-stay-02', 'transport_id':'hunza-transport-02'}
        response = self.client.post('/api/plan', json=body)
        self.assertEqual(response.status_code, 200)
        plan = response.json()
        self.assertEqual(plan['hotel']['id'], body['stay_id'])
        self.assertEqual(plan['transport']['id'], body['transport_id'])
        self.assertEqual(plan['rooms'], 1)
        self.assertEqual(plan['costs']['accommodation'], 17000)
        self.assertEqual(plan['costs']['transport'], 37500)
        self.assertEqual(plan['total'], 78500)
        self.assertEqual(plan['total'], sum(plan['costs'].values()))
        over = self.client.post('/api/plan', json=body | {'budget':1}).json()
        self.assertFalse(over['within_budget']); self.assertLess(over['remaining'], 0)

    def test_cross_destination_invented_reviewed_and_tampered_choices_fail_before_providers(self):
        for change in ({'stay_id':'lahore-stay-02'}, {'transport_id':'invented'},
                       {'stay_id':'hunza-reviewed-eagles-standard'}, {'transport_id':'hunza-reviewed-jinwheels-economy'},
                       {'stay_id':'hunza-stay-02','nightly_price':1}):
            response = self.client.post('/api/plan', json=self.body | change)
            self.assertEqual(response.status_code, 422)
        self.weather.assert_not_called(); self.ai.assert_not_called()

    def test_catalog_source_filters_and_cursor_isolation(self):
        page = self.client.get('/api/v2/catalog/stays', params={'destination_id':'hunza','source_type':'curated','limit':1}).json()
        self.assertEqual(page['inventory_status'], 'curated')
        self.assertFalse(page['items'][0]['record']['planning_eligible'])
        response = self.client.get('/api/v2/catalog/stays', params={'destination_id':'hunza','source_type':'sample','cursor':page['next_cursor']})
        self.assertEqual(response.status_code, 422)
        for kind in ('stays','transport'):
            mixed = self.client.get('/api/v2/catalog/'+kind, params={'destination_id':'hunza'}).json()
            self.assertEqual(len(mixed['items']), 2+len(self.records[0]['reviewed_stays' if kind=='stays' else 'reviewed_transport'])); self.assertEqual(mixed['inventory_status'], 'mixed')
        self.weather.assert_not_called(); self.ai.assert_not_called()

    def test_duplicate_options_evidence_and_quote_basis_are_validated(self):
        for mutate in (lambda d: d['stay_options'][0].update(id=d['hotel']['id']),
                       lambda d: d['reviewed_stays'][0].update(planning_eligible=True),
                       lambda d: d['reviewed_stays'][0]['provenance'].update(source_url='javascript:alert(1)'),
                       lambda d: d['reviewed_transport'][0]['provenance'].update(price_unit='room_night'),
                       lambda d: d['reviewed_stays'][0]['provenance'].update(recorded_on='bad-date')):
            records = deepcopy(self.records); mutate(records[0])
            with self.assertRaises(ValueError): Catalog(records)

    def test_legacy_bundle_keeps_its_historical_hash(self):
        records = deepcopy(self.records)
        for d in records:
            for key in ('stay_options','transport_options','reviewed_stays','reviewed_transport','activity_options','reviewed_activities'): d.pop(key)
            for a in d['activities']:
                a.pop('category'); a.pop('weather_suitability')
        self.assertEqual(Catalog(records).revision, '313e65a7f27d36b3')

    def test_gemini_can_choose_alternative_but_cannot_use_reviewed_quote(self):
        trip = TripRequest.model_validate(self.body)
        destination = catalog.destination('Hunza')
        valid = {'stay_id':'hunza-stay-02','transport_id':'hunza-transport-02','activity_ids':['hunza-activity-01']*3}
        seen = []
        def handler(request):
            payload = json.loads(request.content); seen.append(payload)
            return httpx.Response(200, json={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps(valid)}]}}]})
        with patch.dict(os.environ, {'GEMINI_API_KEY':'test-key'}), httpx.Client(transport=httpx.MockTransport(handler)) as client:
            selected, status = arrange(trip,destination,{},client=client)
        self.assertEqual(selected, valid); self.assertEqual(status['status'],'assisted')
        schema = seen[0]['generationConfig']['responseFormat']['text']['schema']
        self.assertIn('hunza-stay-02', schema['properties']['stay_id']['enum'])
        self.assertNotIn('reviewed_stays', seen[0]['contents'][0]['parts'][0]['text'])
        with self.assertRaises(ValueError):
            catalog.resolve('Hunza',valid | {'stay_id':'hunza-reviewed-eagles-standard'},3)

    def test_model_cannot_ignore_an_explicit_user_preference(self):
        self.ai.return_value = ({'stay_id':'hunza-stay-01','transport_id':'hunza-transport-01','activity_ids':['hunza-activity-01']*3},
                                SAMPLE_GENERATION)
        response = self.client.post('/api/plan',json=self.body | {'stay_id':'hunza-stay-02'})
        self.assertEqual(response.status_code,503)
