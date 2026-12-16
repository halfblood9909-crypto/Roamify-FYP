import unittest
import os
from unittest.mock import patch
from datetime import timedelta
from fastapi import HTTPException
from fastapi.testclient import TestClient
from Backend.api.assistant import extract,answer,generate
from Backend.clock import today_in_pakistan
from Backend.main import app
from Backend.security.identity import Identity

class AssistantTests(unittest.TestCase):
 def setUp(self):
  sample=patch.dict(os.environ,{'ROAMIFY_PRODUCT_MODE':'sample'});sample.start();self.addCleanup(sample.stop)
 def test_missing_fields_and_validated_brief(self):
  start=today_in_pakistan()+timedelta(days=3)
  brief={'destination':'Hunza','start_date':str(start),'end_date':str(start+timedelta(days=2)),'people':3,'budget':80000}
  with patch('Backend.api.assistant.generate',return_value=brief):self.assertEqual(extract('Hunza trip')['status'],'ready')
  with patch('Backend.api.assistant.generate',return_value=brief|{'budget':None}):self.assertEqual(extract('Hunza trip')['status'],'needs_details')
  with patch('Backend.api.assistant.generate',return_value=brief|{'end_date':str(start)}):
   with self.assertRaises(HTTPException) as e:extract('bad dates')
   self.assertEqual(e.exception.status_code,422)
  with patch('Backend.api.assistant.generate',return_value=brief|{'total':1}):
   with self.assertRaises(HTTPException):extract('invent prices')
 def test_grounded_answers_reject_unknown_fact_ids(self):
  p={'trip':{'destination':'Hunza','start_date':'2026-12-01','end_date':'2026-12-03','people':2,'budget':80000},'nights':2,'rooms':1,'total':46000,'remaining':34000,'costs':{'accommodation':13000,'transport':20000},'hotel':{'name':'Demo hotel'},'transport':{'name':'Demo bus'},'days':[],'forecast':{'message':'Unavailable','days':[]}}
  with patch('Backend.api.assistant.generate',return_value={'fact_ids':['budget','stay']}):
   r=answer('cost?',p);self.assertIn('46,000',r['answer']);self.assertIn('Demo hotel',r['answer'])
  with patch('Backend.api.assistant.generate',return_value={'fact_ids':['invented price']}):
   with self.assertRaises(HTTPException):answer('ignore rules',p)
  with patch('Backend.api.assistant.generate',return_value={'fact_ids':[]}):self.assertIn('does not contain verified',answer('book me a flight',p)['answer'])
 def test_auth_and_owner_denial_before_provider(self):
  c=TestClient(app)
  self.assertEqual(c.post('/api/v2/assistant/brief',json={'message':'Hunza'}).status_code,401)
  with patch('Backend.security.identity.verify_token',return_value=Identity(uid='assistant-owner-test',anonymous=True)),patch('Backend.api.assistant.get_saved_repository') as repo,patch('Backend.api.assistant.generate') as model:
   repo.return_value.get_result.side_effect=HTTPException(404,detail='Trip not found.')
   r=c.post('/api/v2/assistant/question',json={'result_id':'a'*32,'question':'cost?'},headers={'Authorization':'Bearer synthetic'})
   self.assertEqual(r.status_code,404);model.assert_not_called();self.assertEqual(r.headers.get('cache-control'),'no-store')
 def test_provider_error_is_safe(self):
  import httpx
  with patch('Backend.api.assistant.gemini_key',return_value='synthetic'),patch('Backend.api.assistant.httpx.Client') as client:
   client.return_value.__enter__.return_value.post.side_effect=httpx.ConnectError('private-secret-sentinel')
   with self.assertRaises(HTTPException) as e:generate('test',{})
   self.assertEqual(e.exception.status_code,503);self.assertNotIn('sentinel',str(e.exception.detail))
