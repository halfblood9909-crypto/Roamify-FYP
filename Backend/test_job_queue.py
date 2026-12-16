import unittest
import os
from uuid import uuid4
from datetime import timedelta
from fastapi import HTTPException
from Backend.repositories.jobs import JobRepository
from Backend.repositories.saved_trips import SavedTripRepository
from google.cloud import firestore
from google.auth.credentials import AnonymousCredentials
def get_jobs():
    from Backend.settings import get_settings
    get_settings()
    return JobRepository(SavedTripRepository(firestore.Client(project="demo-roamify-m5-tests",credentials=AnonymousCredentials())))
from Backend.repositories.saved_trips import now
from Backend.security.identity import Identity

@unittest.skipUnless(os.getenv('RUN_JOB_INTEGRATION')=='1','Requires local Firestore emulator')
class QueueTests(unittest.TestCase):
    def test_recovery_fencing_cancel_and_ownership(self):
        repo=get_jobs(); identity=Identity(uid='m5-test-'+uuid4().hex,anonymous=False)
        trip={'destination':'Hunza','start_date':'2026-12-01','end_date':'2026-12-03','budget':90000,'people':2}
        key=uuid4().hex
        job=repo.create(identity,key,trip); id=job['id']
        self.assertEqual(repo.create(identity,key,trip)['id'],id)
        with self.assertRaises(HTTPException): repo.read('another-owner',id)
        first=repo.claim(id);self.assertIsNone(repo.claim(id))
        repo.ref(id).update({'lease_until':now()-timedelta(seconds=1)})
        second=repo.claim(id);self.assertEqual(second['attempt'],2)
        self.assertFalse(repo.finish(id,first['nonce'],{'test':True}))
        repo.cancel(identity.uid,id)
        self.assertFalse(repo.finish(id,second['nonce'],{'test':True}))
        self.assertEqual(repo.read(identity.uid,id)['state'],'cancelled')
    def test_atomic_result_and_deadline(self):
        repo=get_jobs(); identity=Identity(uid='m5-test-'+uuid4().hex,anonymous=True)
        job=repo.create(identity,uuid4().hex,{'test':'fixture'}); id=job['id'];claim=repo.claim(id)
        self.assertTrue(repo.finish(id,claim['nonce'],{'fixture':True}))
        status=repo.read(identity.uid,id)
        self.assertEqual(repo.saved.get_result(identity.uid,status['result_id'])['plan'],{'fixture':True})
        self.assertEqual(repo.cancel(identity.uid,id)['state'],'succeeded')

    def test_competing_claims_and_deadline(self):
        from concurrent.futures import ThreadPoolExecutor
        repo=get_jobs(); identity=Identity(uid='m5-test-'+uuid4().hex,anonymous=True)
        id=repo.create(identity,uuid4().hex,{'fixture':True})['id']
        with ThreadPoolExecutor(max_workers=2) as pool:
            claims=list(pool.map(repo.claim,[id,id]))
        self.assertEqual(sum(c is not None for c in claims),1)
        claim=next(c for c in claims if c)
        repo.ref(id).update({'deadline':now()-timedelta(seconds=1),'lease_until':now()-timedelta(seconds=1)})
        self.assertFalse(repo.finish(id,claim['nonce'],{'fixture':True}))
        self.assertIsNone(repo.claim(id))
        self.assertEqual(repo.read(identity.uid,id)['error_code'],'DEADLINE_EXCEEDED')
