from copy import deepcopy
from datetime import timedelta
from io import BytesIO
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from pypdf import PdfReader
from Backend.main import app
from Backend.clock import today_in_pakistan
from Backend.schemas.trip import TripRequest
from Backend.services.planning import build_plan
from Backend.schemas.plan import to_v1
from Backend.services.pdf_export import render_pdf
from Backend.test_fixtures import unavailable_forecast, SAMPLE_GENERATION
from Backend import test_saved_trips as accounts


def sample(nights=2):
    start=today_in_pakistan()+timedelta(days=3)
    trip=TripRequest(destination='Hunza',start_date=start,end_date=start+timedelta(days=nights),people=3,budget=1000000)
    with patch('Backend.services.planning.forecast',side_effect=unavailable_forecast),patch('Backend.services.planning.arrange',return_value=(None,SAMPLE_GENERATION)):
        return to_v1(build_plan(trip))


class PdfRenderingTests(unittest.TestCase):
    def test_itinerary_is_actual_pdf_preserves_money_dates_and_unknown_weather(self):
        plan=sample();before=deepcopy(plan)
        raw=render_pdf(plan,reference='a'*32);self.assertTrue(raw.startswith(b'%PDF-'))
        reader=PdfReader(BytesIO(raw));text='\n'.join(page.extract_text() for page in reader.pages)
        self.assertIn(f"PKR {plan['total']:,}",text);self.assertIn('NO PAYMENT COLLECTED',text)
        self.assertIn('no forecast available',text);self.assertIn('not a refreshed forecast',text)
        for day in plan['days']:self.assertIn(day['date'],text)
        self.assertEqual(plan,before);self.assertLess(len(reader.pages),5)

    def test_long_itinerary_paginated_with_footers_and_literal_untrusted_markup(self):
        plan=sample(14);plan['hotel']['name']='<img src="http://127.0.0.1/private"/> & Hotel'
        reader=PdfReader(BytesIO(render_pdf(plan,reference='b'*32)))
        self.assertGreater(len(reader.pages),2)
        text='\n'.join(page.extract_text() for page in reader.pages)
        self.assertIn('<img src=',text)
        for day in plan['days']:self.assertIn(f"Day {day['day']} / {day['date']}",text)
        for index,page in enumerate(reader.pages,1):self.assertIn('Page '+str(index),page.extract_text())

    def test_receipt_is_one_page_and_never_claims_payment(self):
        plan=sample();receipt={'issued_at':'2026-11-13T08:00:00+00:00'}
        reader=PdfReader(BytesIO(render_pdf(plan,reference='c'*32,receipt=receipt)))
        self.assertEqual(len(reader.pages),1)
        text=reader.pages[0].extract_text()
        self.assertIn('Demo receipt',text);self.assertIn('NO SUPPLIER BOOKING',text)
        self.assertNotIn('Day 1 /',text)

    def test_export_routes_require_authentication(self):
        client=TestClient(app)
        for path in ['/api/v2/results/'+'a'*32+'/pdf','/api/v2/demo-receipts/'+'a'*32+'/pdf']:
            response=client.get(path);self.assertEqual(response.status_code,401)
            self.assertEqual(response.headers['Cache-Control'],'no-store')


@unittest.skipUnless(os.getenv('RUN_ACCOUNT_INTEGRATION')=='1','Requires local account emulators')
class PdfAccountIntegration(unittest.TestCase):
    setUp=accounts.AccountIntegrationTests.setUp
    account=accounts.AccountIntegrationTests.account
    headers=accounts.AccountIntegrationTests.headers
    result=accounts.AccountIntegrationTests.result
    save=accounts.AccountIntegrationTests.save

    def test_owner_only_download_and_original_saved_snapshot(self):
        result=self.result();saved=self.save(result)
        path='/api/v2/results/'+result['result_id']+'/pdf'
        response=self.client.get(path,headers=self.headers())
        self.assertEqual(response.status_code,200);self.assertEqual(response.headers['content-type'],'application/pdf')
        self.assertEqual(response.headers['cache-control'],'no-store');self.assertEqual(response.headers['x-content-type-options'],'nosniff')
        self.assertIn('attachment;',response.headers['content-disposition'])
        self.assertIn(f"PKR {result['plan']['total']:,}",PdfReader(BytesIO(response.content)).pages[0].extract_text())
        self.assertEqual(self.client.get(path,headers=self.headers(self.b)).status_code,404)
        original=self.client.get('/api/v2/saved-plans/'+saved['saved_id'],headers=self.headers()).json()
        self.assertEqual(original['plan'],result['plan'])
        receipt=self.client.post('/api/v2/demo-receipts',headers=self.headers(key=uuid4().hex),json={
            'saved_id':saved['saved_id'],'expected_revision':result['revision'],'demo_acknowledged':True}).json()
        path='/api/v2/demo-receipts/'+receipt['receipt_id']+'/pdf'
        response=self.client.get(path,headers=self.headers());self.assertEqual(response.status_code,200)
        self.assertIn('NO PAYMENT COLLECTED',PdfReader(BytesIO(response.content)).pages[0].extract_text())
        self.assertEqual(self.client.get(path,headers=self.headers(self.b)).status_code,404)
        self.assertEqual(self.client.get(path,headers=self.headers(self.account(True))).status_code,403)
