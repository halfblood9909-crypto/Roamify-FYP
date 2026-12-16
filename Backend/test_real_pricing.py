import unittest
from datetime import date,timedelta
from unittest.mock import patch
from pydantic import ValidationError
from fastapi import HTTPException
from fastapi.testclient import TestClient
from Backend.api.pricing import RealPriceRequest,estimate
from Backend.clock import today_in_pakistan
from Backend.main import app

class RealPricingTests(unittest.TestCase):
 def body(self,dest='Lahore',category='domestic',id='lahore-reviewed-shahi-hammam'):
  start=today_in_pakistan()+timedelta(days=3)
  return {'trip':{'destination':dest,'start_date':str(start),'end_date':str(start+timedelta(days=2)),'people':3,'budget':100000},'visitor_category':category,'visits':[{'listing_id':id,'date':str(start)}]}
 def test_real_tariff_multiplied_by_explicit_visitor_category(self):
  for category,amount in [('domestic',150),('student',60),('foreign',1200)]:
   r=estimate(RealPriceRequest.model_validate(self.body(category=category)))
   self.assertEqual(r['published_activity_subtotal'],amount);self.assertIsNone(r['total']);self.assertIsNone(r['within_budget']);self.assertEqual(r['status'],'incomplete');self.assertFalse(r['lines'][0]['date_verified'])
 def test_unknown_admission_and_starting_hotel_prices_not_guessed(self):
  b=self.body('Hunza',id='hunza-reviewed-baltit');b['stay_id']='hunza-reviewed-eagles-standard';b['transport_id']='hunza-reviewed-natco'
  r=estimate(RealPriceRequest.model_validate(b));self.assertIsNone(r['published_activity_subtotal']);self.assertTrue(all(line['amount'] is None for line in r['lines']));self.assertEqual(r['lines'][0]['reference_amount'],14000);self.assertIsNone(r['total'])
 def test_wrong_destination_duplicate_visit_and_date_denied(self):
  for kind in ('destination','duplicate','date'):
   b=self.body()
   if kind=='destination':b['trip']['destination']='Swat'
   elif kind=='duplicate':b['visits']*=2
   else:b['visits'][0]['date']='2020-01-01'
   with self.assertRaises(HTTPException):estimate(RealPriceRequest.model_validate(b))
 def test_no_client_prices_no_implicit_category_or_private_routes(self):
  for extra in ({'total':1},{'visitor_category':'all'},{'owner_uid':'x'}):
   with self.assertRaises(ValidationError):RealPriceRequest.model_validate(self.body()|extra)
  self.assertEqual(TestClient(app).post('/api/v2/pricing/estimate',json=self.body()).status_code,401)
 def test_future_malam_entry_not_silently_treated_as_dated_quote(self):
  r=estimate(RealPriceRequest.model_validate(self.body('Swat',id='swat-reviewed-resort-entry')))
  self.assertEqual(r['published_activity_subtotal'],6300);self.assertIsNone(r['total']);self.assertTrue(any('day of purchase' in s for s in r['lines'][0]['conditions']))

 @patch("Backend.schemas.trip.today_in_pakistan", return_value=date(2026,11,13))
 def test_provider_group_snapshot_is_not_a_nightly_or_complete_quote(self,_today):
  b=self.body();b['trip']['people']=2;b['trip']['start_date']='2026-11-16';b['trip']['end_date']='2026-11-18';b['visits']=[];b['rooms']=1;b['stay_id']='lahore-provider-hotel-17038580'
  r=estimate(RealPriceRequest.model_validate(b));line=r['lines'][0]
  self.assertEqual(line['provider_display_total_minor'],1151280);self.assertTrue(line['scope_matches']);self.assertIsNone(line['amount']);self.assertIsNone(r['total'])
  b.pop('rooms');self.assertFalse(estimate(RealPriceRequest.model_validate(b))['lines'][0]['scope_matches']);b['rooms']=1
  b['trip']['people']=3;r=estimate(RealPriceRequest.model_validate(b));self.assertFalse(r['lines'][0]['scope_matches']);self.assertEqual(r['lines'][0]['provider_display_total_minor'],1151280)
