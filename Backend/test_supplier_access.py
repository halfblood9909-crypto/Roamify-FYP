import json
import os
import unittest
from datetime import timedelta
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from pydantic import ValidationError
from Backend.main import app
from Backend.clock import today_in_pakistan
from Backend.security.identity import current_identity, Identity
from Backend.suppliers.booking import AvailabilityProbe, SupplierAccessError, access, readiness, probe_availability

ENV = {'BOOKING_DEMAND_ENABLED':'true','BOOKING_DEMAND_ENVIRONMENT':'sandbox',
       'BOOKING_DEMAND_API_TOKEN':'synthetic-test-secret','BOOKING_DEMAND_AFFILIATE_ID':'123456'}


def probe():
    day = today_in_pakistan()+timedelta(days=3)
    return AvailabilityProbe(listing_id='booking-sandbox-orion', checkin=str(day),
        checkout=str(day+timedelta(days=2)), adults_per_room=[2,1], booker_country='pk', platform='desktop')


class SupplierAccessTests(unittest.TestCase):
    def test_disabled_or_missing_credentials_never_calls_network(self):
        for change, code in [({'BOOKING_DEMAND_ENABLED':'false'},'SUPPLIER_DISABLED'),
                             ({'BOOKING_DEMAND_API_TOKEN':''},'SUPPLIER_CREDENTIALS_MISSING')]:
            with patch.dict(os.environ,ENV|change), patch('Backend.suppliers.booking.httpx.Client') as network:
                with self.assertRaisesRegex(SupplierAccessError,code): probe_availability(probe())
                network.assert_not_called()

    def test_invalid_configuration_safe_and_isolated_from_existing_settings(self):
        from Backend.settings import get_settings
        for change in ({'BOOKING_DEMAND_ENVIRONMENT':'http://evil.test'}, {'BOOKING_DEMAND_ENABLED':'yes'},
                       {'BOOKING_DEMAND_API_TOKEN':'secret\r\nX-Injected: hi'}, {'BOOKING_DEMAND_AFFILIATE_ID':'123\n456'}):
            with patch.dict(os.environ,ENV|change):
                self.assertEqual(readiness()['hotel']['status'],'configuration_invalid')
                get_settings()  # Optional supplier errors must not break Gemini/weather startup.

    def test_read_only_request_uses_fixed_host_exact_allocation_and_redacts_response(self):
        def handler(request):
            self.assertEqual(str(request.url),'https://demandapi-sandbox.booking.com/3.2/accommodations/availability')
            self.assertEqual(request.headers['Authorization'],'Bearer synthetic-test-secret')
            self.assertEqual(request.headers['X-Affiliate-Id'],'123456')
            body=json.loads(request.content)
            self.assertEqual(body['guests']['allocation'],[{'number_of_adults':2,'children':[]},{'number_of_adults':1,'children':[]}])
            self.assertEqual(body['guests']['number_of_adults'],3)
            self.assertEqual(body['extras'],['extra_charges']);self.assertEqual(body['currency'],'PKR')
            self.assertEqual(body['accommodations'],[10507360])
            return httpx.Response(200,json={'data':[{'id':10507360,'products':[{'price':{'charges':[]},'private_token':'never-expose'}]}]})
        with patch.dict(os.environ,ENV), httpx.Client(transport=httpx.MockTransport(handler)) as client:
            result=probe_availability(probe(),client)
            self.assertEqual(result['status'],'availability_received');self.assertTrue(result['sandbox_data'])
            self.assertIsNone(result['total_minor']);self.assertFalse(result['complete_quote'])
            self.assertNotIn('never-expose',json.dumps(result));self.assertNotIn('synthetic-test-secret',json.dumps(readiness()))

    def test_errors_never_expose_provider_body_or_follow_redirects(self):
        for status,code in [(401,'SUPPLIER_UNAUTHORIZED'),(403,'SUPPLIER_ACCESS_DENIED'),(429,'SUPPLIER_RATE_LIMITED'),
                            (503,'SUPPLIER_UNAVAILABLE'),(302,'SUPPLIER_UNAVAILABLE')]:
            requests=[]
            def handler(request):
                requests.append(request)
                return httpx.Response(status,text='secret provider internals',headers={'Location':'https://evil.test/'})
            with patch.dict(os.environ,ENV), httpx.Client(transport=httpx.MockTransport(handler),follow_redirects=True) as client:
                with self.assertRaises(SupplierAccessError) as error: probe_availability(probe(),client)
                self.assertEqual(str(error.exception),code);self.assertEqual(len(requests),1)

    def test_timeout_malformed_oversized_wrong_hotel_or_error_envelope_never_become_quote(self):
        cases=[httpx.Response(200,text='not json'),httpx.Response(200,json={'data':{},'error':'private'}),
               httpx.Response(200,json={'data':[],'errors':[{'message':'secret'}]}),
               httpx.Response(200,json={'data':[{'id':1,'products':[]}]}),httpx.Response(200,text='x'*1_000_001)]
        for response in cases:
            with patch.dict(os.environ,ENV), httpx.Client(transport=httpx.MockTransport(lambda _:response)) as client:
                with self.assertRaises(SupplierAccessError):probe_availability(probe(),client)
        def timeout(request):raise httpx.ReadTimeout('secret url/token',request=request)
        with patch.dict(os.environ,ENV), httpx.Client(transport=httpx.MockTransport(timeout)) as client:
            with self.assertRaisesRegex(SupplierAccessError,'^SUPPLIER_TIMEOUT$'):probe_availability(probe(),client)

    def test_unknown_property_and_inexact_guest_input_rejected(self):
        with patch.dict(os.environ,ENV|{'BOOKING_DEMAND_ENVIRONMENT':'production'}), httpx.Client(transport=httpx.MockTransport(lambda _:self.fail('No network expected'))) as client:
            b=probe();b.listing_id='unmapped-hotel'
            with self.assertRaisesRegex(SupplierAccessError,'HOTEL_MAPPING_REQUIRED'):probe_availability(b,client)
        for changed in ({'adults_per_room':[1.5]},{'adults_per_room':[True]},{'adults_per_room':[20,1]},
                        {'booker_country':'PK'},{'price':1},{'booker_country':'us','platform':'browser'}):
            with self.assertRaises(ValidationError):AvailabilityProbe.model_validate(probe().model_dump()|changed)

    def test_sandbox_ids_cannot_leak_into_production_or_real_ids_into_sandbox(self):
        for environment, listing in [('production','booking-sandbox-orion'),('sandbox','lahore-provider-hotel-17038580')]:
            with patch.dict(os.environ,ENV|{'BOOKING_DEMAND_ENVIRONMENT':environment}), patch('Backend.suppliers.booking.httpx.Client') as network:
                b=probe();b.listing_id=listing
                with self.assertRaisesRegex(SupplierAccessError,'SUPPLIER_ENVIRONMENT_MISMATCH'):probe_availability(b)
                network.assert_not_called()

    def test_explicit_production_uses_real_mapping_and_not_sandbox_data(self):
        def handler(request):
            self.assertEqual(request.url.host,'demandapi.booking.com')
            self.assertEqual(json.loads(request.content)['accommodations'],[17038580])
            return httpx.Response(200,json={'data':[]})
        with patch.dict(os.environ,ENV|{'BOOKING_DEMAND_ENVIRONMENT':'production'}),httpx.Client(transport=httpx.MockTransport(handler)) as client:
            b=probe();b.listing_id='lahore-provider-hotel-17038580'
            result=probe_availability(b,client)
            self.assertFalse(result['sandbox_data']);self.assertEqual(result['status'],'no_availability')

    def test_status_requires_identity_and_never_makes_provider_calls(self):
        client=TestClient(app)
        self.assertEqual(client.get('/api/v2/pricing/suppliers').status_code,401)
        app.dependency_overrides[current_identity]=lambda:Identity(uid='supplier-test',anonymous=False)
        try:
            with patch.dict(os.environ,ENV),patch('Backend.suppliers.booking.httpx.Client') as network:
                response=client.get('/api/v2/pricing/suppliers')
                self.assertEqual(response.status_code,200);self.assertEqual(response.headers['Cache-Control'],'no-store')
                self.assertEqual(response.json()['hotel']['status'],'configured_untested')
                self.assertFalse(response.json()['complete_live_costing_enabled']);network.assert_not_called()
                self.assertNotIn('synthetic-test-secret',response.text);self.assertNotIn('123456',response.text)
        finally:app.dependency_overrides.clear()

    def test_frontend_launcher_does_not_inherit_supplier_secrets(self):
        from scripts.local_app import client_environment
        with patch.dict(os.environ,ENV):
            safe=client_environment()
            self.assertNotIn('BOOKING_DEMAND_API_TOKEN',safe)
            self.assertNotIn('BOOKING_DEMAND_AFFILIATE_ID',safe)
