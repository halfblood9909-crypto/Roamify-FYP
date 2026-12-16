import os,unittest
from uuid import uuid4
from copy import deepcopy
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from pydantic import ValidationError
from Backend.api.receipts import ConfirmReceipt
from Backend.test_saved_trips import AccountIntegrationTests
from Backend.repositories.saved_trips import digest

class ReceiptContracts(unittest.TestCase):
 def test_explicit_ack_and_no_client_money(self):
  body=dict(saved_id='a'*32,expected_revision='b'*64,demo_acknowledged=True)
  ConfirmReceipt.model_validate(body)
  for extra in ({'total':1},{'owner_uid':'someone'},{'demo_acknowledged':False},{'demo_acknowledged':1}):
   with self.assertRaises(ValidationError):ConfirmReceipt.model_validate(body|extra)

@unittest.skipUnless(os.getenv('RUN_ACCOUNT_INTEGRATION')=='1','Requires local account emulators')
class ReceiptIntegration(unittest.TestCase):
 setUp=AccountIntegrationTests.setUp
 account=AccountIntegrationTests.account
 headers=AccountIntegrationTests.headers
 result=AccountIntegrationTests.result
 save=AccountIntegrationTests.save
 def confirm(self,saved,revision,key=None,user=None,**extras):
  return self.client.post('/api/v2/demo-receipts',json=dict(saved_id=saved,expected_revision=revision,demo_acknowledged=True)|extras,headers=self.headers(user,key))
 def test_duplicate_owner_and_immutable_retention(self):
  r=self.result();s=self.save(r);key=uuid4().hex
  a=self.confirm(s['saved_id'],r['revision'],key);self.assertEqual(a.status_code,201);receipt=a.json()
  self.assertEqual(receipt['total'],r['plan']['total']);self.assertIn('NO PAYMENT COLLECTED',receipt['notice'])
  for k in (key,uuid4().hex):self.assertEqual(self.confirm(s['saved_id'],r['revision'],k).json(),receipt)
  self.assertEqual(self.repo.result_ref(r['result_id']).get().to_dict()['receipt_refs'],1)
  self.assertEqual(self.client.get('/api/v2/demo-receipts/'+receipt['receipt_id'],headers=self.headers(self.b)).status_code,404)
  self.assertEqual(self.client.get('/api/v2/demo-receipts',headers=self.headers(self.b)).json()['items'],[])
  self.client.delete('/api/v2/saved-plans/'+s['saved_id'],headers=self.headers())
  self.assertEqual(self.client.get('/api/v2/demo-receipts/'+receipt['receipt_id'],headers=self.headers()).json(),receipt)
  self.assertIsNone(self.repo.result_ref(r['result_id']).get().to_dict()['expires_at'])
  self.assertEqual(self.confirm(s['saved_id'],r['revision'],key).json(),receipt)
 def test_bad_inputs_guest_stale_and_budget(self):
  r=self.result();s=self.save(r)
  self.assertEqual(self.confirm(s['saved_id'],r['revision'],total=1).status_code,422)
  self.assertEqual(self.confirm(s['saved_id'],'0'*64).status_code,409)
  guest=self.account(True);self.assertEqual(self.confirm(s['saved_id'],r['revision'],user=guest).status_code,403)
  self.assertEqual(self.confirm(s['saved_id'],r['revision'],user=self.b).status_code,404)
  self.body['budget']=1;over=self.result();saved=self.save(over)
  self.assertEqual(self.confirm(saved['saved_id'],over['revision']).status_code,409)
 def test_key_conflict(self):
  first=self.result();s=self.save(first);key=uuid4().hex
  self.assertEqual(self.confirm(s['saved_id'],first['revision'],key).status_code,201)
  self.assertEqual(self.confirm(s['saved_id'],'0'*64,key).status_code,409)

 def test_concurrent_duplicate_confirmation(self):
  r=self.result();s=self.save(r)
  with ThreadPoolExecutor(max_workers=2) as pool:
   responses=list(pool.map(lambda _:self.confirm(s['saved_id'],r['revision']),range(2)))
  self.assertEqual([a.status_code for a in responses],[201,201])
  self.assertEqual(responses[0].json(),responses[1].json())
  self.assertEqual(self.repo.result_ref(r['result_id']).get().to_dict()['receipt_refs'],1)
