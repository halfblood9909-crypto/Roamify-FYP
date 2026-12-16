"""Authentication boundaries offline; real Auth/Firestore flows when explicitly enabled."""
from copy import deepcopy
from datetime import timedelta
import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import unittest
from unittest.mock import patch
from uuid import uuid4
import httpx
import jwt
from fastapi.testclient import TestClient
from firebase_admin import auth
from Backend.main import app
from Backend.security.identity import Identity, verify_token, admin_app
from Backend.repositories.saved_trips import get_saved_repository, digest, now, StorageUnavailable
from Backend.schemas.saved_trips import SaveRequest
from Backend.services.planning import build_plan
from Backend.clock import today_in_pakistan
from Backend.test_fixtures import unavailable_forecast, SAMPLE_GENERATION


class AccountBoundaryTests(unittest.TestCase):
    def setUp(self): self.client=TestClient(app)

    def test_private_routes_require_a_bearer_and_public_routes_remain_available(self):
        for method,path in [('get','/api/v2/auth/me'),('get','/api/v2/results/'+'a'*32),('get','/api/v2/saved-plans')]:
            r=getattr(self.client,method)(path)
            self.assertEqual(r.status_code,401);self.assertEqual(r.headers.get('cache-control'),'no-store')
        self.assertEqual(self.client.get('/api/destinations').status_code,200)

    def test_token_verification_rejects_expired_revoked_or_invalid_claims_safely(self):
        env={'SAVED_TRIPS_ENABLED':'true','FIRESTORE_PROJECT_ID':'demo-roamify','FIRESTORE_EMULATOR_HOST':'127.0.0.1:8080','FIREBASE_AUTH_EMULATOR_HOST':'127.0.0.1:9099'}
        with patch.dict(os.environ,env):
            for error in (auth.InvalidIdTokenError('private-sentinel'),auth.ExpiredIdTokenError('private-sentinel',None),ValueError('private-sentinel')):
                with patch('Backend.security.identity.auth.verify_id_token',side_effect=error):
                    r=self.client.get('/api/v2/auth/me',headers={'Authorization':'Bearer synthetic-test-token'})
                self.assertEqual(r.status_code,401);self.assertNotIn('private-sentinel',r.text)
            claims={'uid':'a','sub':'a','exp':int(now().timestamp())+3600,'iat':int(now().timestamp()),'aud':'demo-roamify','iss':'https://securetoken.google.com/demo-roamify','firebase':{'sign_in_provider':'password'}}
            with patch('Backend.security.identity.auth.verify_id_token',return_value=claims) as verify:
                r=self.client.get('/api/v2/auth/me',headers={'Authorization':'Bearer synthetic-test-token'})
                self.assertEqual(r.status_code,200);self.assertFalse(r.json()['anonymous'])
                self.assertTrue(verify.call_args.kwargs['check_revoked'])

    def test_anonymous_save_denied_and_arbitrary_browser_prices_not_accepted(self):
        with patch('Backend.security.identity.verify_token',return_value=Identity(uid='guest',anonymous=True)):
            r=self.client.post('/api/v2/saved-plans',json={'result_id':'a'*32,'expected_revision':'b'*64},headers={'Authorization':'Bearer synthetic','Idempotency-Key':'a'*20})
            self.assertEqual(r.status_code,403)
        with patch('Backend.security.identity.verify_token',return_value=Identity(uid='signed',anonymous=False)):
            for extra in ({'owner_uid':'other'},{'total':1},{'plan':{'total':1}}):
                r=self.client.post('/api/v2/saved-plans',json={'result_id':'a'*32,'expected_revision':'b'*64,**extra},headers={'Authorization':'Bearer synthetic','Idempotency-Key':'a'*20})
                self.assertEqual(r.status_code,422)

    def test_storage_failure_has_no_fake_save_or_sensitive_error(self):
        with patch('Backend.security.identity.verify_token',return_value=Identity(uid='signed',anonymous=False)), \
             patch('Backend.api.saved_trips.get_saved_repository',side_effect=StorageUnavailable('private-sentinel')):
            r=self.client.get('/api/v2/saved-plans',headers={'Authorization':'Bearer synthetic'})
        self.assertEqual(r.status_code,503);self.assertNotIn('private-sentinel',r.text)


@unittest.skipUnless(os.getenv('RUN_ACCOUNT_INTEGRATION')=='1','Run explicitly with local Auth and Firestore.')
class AccountIntegrationTests(unittest.TestCase):
    def setUp(self):
        environment={'SAVED_TRIPS_ENABLED':'true','FIRESTORE_PROJECT_ID':'demo-roamify','FIRESTORE_EMULATOR_HOST':'127.0.0.1:8080','FIREBASE_AUTH_EMULATOR_HOST':'127.0.0.1:9099','CATALOG_BACKEND':'json'}
        self.env=patch.dict(os.environ,environment);self.env.start();self.addCleanup(self.env.stop)
        self.client=TestClient(app);self.repo=get_saved_repository()
        self.weather=patch('Backend.services.planning.forecast',side_effect=unavailable_forecast);self.weather.start();self.addCleanup(self.weather.stop)
        self.ai=patch('Backend.services.planning.arrange',return_value=(None,SAMPLE_GENERATION));self.ai.start();self.addCleanup(self.ai.stop)
        self.build=patch('Backend.api.saved_trips.build_plan',wraps=build_plan);self.generated=self.build.start();self.addCleanup(self.build.stop)
        self.a=self.account();self.b=self.account()
        start=today_in_pakistan()+timedelta(days=1)
        self.body={'destination':'Hunza','start_date':str(start),'end_date':str(start+timedelta(days=2)),'people':3,'budget':80000}

    def account(self,anonymous=False):
        payload={'returnSecureToken':True}
        if not anonymous: payload.update(email=f'm4-{uuid4().hex}@example.test',password=secrets.token_urlsafe(16))
        r=httpx.post('http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:signUp?key=demo-roamify-key',json=payload,timeout=5)
        r.raise_for_status();data=r.json();return {'uid':data['localId'],'token':data['idToken']}

    def headers(self,user=None,key=None): return {'Authorization':'Bearer '+(user or self.a)['token'],'Idempotency-Key':key or uuid4().hex}
    def result(self,user=None,key=None):
        r=self.client.post('/api/v2/results',json=self.body,headers=self.headers(user,key));self.assertEqual(r.status_code,201);return r.json()
    def save(self,result,user=None,key=None):
        r=self.client.post('/api/v2/saved-plans',json={'result_id':result['result_id'],'expected_revision':result['revision']},headers=self.headers(user,key));self.assertEqual(r.status_code,201);return r.json()

    def test_real_verified_auth_save_and_reopen_without_regeneration(self):
        result=self.result();saved=self.save(result)
        before=self.generated.call_count
        r=self.client.get('/api/v2/saved-plans/'+saved['saved_id'],headers=self.headers())
        self.assertEqual(r.status_code,200);self.assertEqual(r.json()['plan'],result['plan'])
        self.assertEqual(self.generated.call_count,before)
        self.assertIsNone(self.repo.result_ref(result['result_id']).get().to_dict()['expires_at'])

    def test_cross_owner_get_save_remove_and_list_are_denied(self):
        result=self.result();saved=self.save(result)
        for method,path in [('get','/api/v2/results/'+result['result_id']),('get','/api/v2/saved-plans/'+saved['saved_id']),('delete','/api/v2/saved-plans/'+saved['saved_id'])]:
            self.assertEqual(getattr(self.client,method)(path,headers=self.headers(self.b)).status_code,404)
        r=self.client.post('/api/v2/saved-plans',json={'result_id':result['result_id'],'expected_revision':result['revision']},headers=self.headers(self.b))
        self.assertEqual(r.status_code,404)
        self.assertEqual(self.client.get('/api/v2/saved-plans',headers=self.headers(self.b)).json()['items'],[])

    def test_generation_and_save_idempotency_and_body_conflicts(self):
        key=uuid4().hex;result=self.result(key=key)
        r=self.client.post('/api/v2/results',json=self.body,headers=self.headers(key=key))
        self.assertEqual(r.status_code,200);self.assertEqual(r.json()['result_id'],result['result_id']);self.assertEqual(self.generated.call_count,1)
        r=self.client.post('/api/v2/results',json=self.body|{'budget':1},headers=self.headers(key=key));self.assertEqual(r.status_code,409)
        savekey=uuid4().hex;first=self.save(result,key=savekey);second=self.save(result,key=savekey)
        self.assertEqual(first['saved_id'],second['saved_id'])
        r=self.client.post('/api/v2/saved-plans',json={'result_id':result['result_id'],'expected_revision':result['revision'],'title':'Different'},headers=self.headers(key=savekey))
        self.assertEqual(r.status_code,409)

    def test_concurrent_duplicate_generation_has_one_publisher(self):
        entered,release=Event(),Event();key=uuid4().hex
        def slow(trip):
            entered.set();release.wait(4);return build_plan(trip)
        with patch('Backend.api.saved_trips.build_plan',side_effect=slow) as generator,ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(self.client.post,'/api/v2/results',json=self.body,headers=self.headers(key=key))
            self.assertTrue(entered.wait(3))
            duplicate=self.client.post('/api/v2/results',json=self.body,headers=self.headers(key=key))
            self.assertEqual(duplicate.status_code,409)
            release.set();self.assertEqual(future.result(timeout=6).status_code,201)
        generator.assert_called_once()

    def test_anonymous_temporary_ownership_but_not_permanent_saving(self):
        guest=self.account(anonymous=True);result=self.result(user=guest)
        self.assertEqual(self.client.get('/api/v2/results/'+result['result_id'],headers=self.headers(guest)).status_code,200)
        r=self.client.post('/api/v2/saved-plans',json={'result_id':result['result_id'],'expected_revision':result['revision']},headers=self.headers(guest))
        self.assertEqual(r.status_code,403)
        stored=self.repo.result_ref(result['result_id']).get().to_dict()
        self.assertLessEqual((stored['expires_at']-stored['created_at']).total_seconds(),86401)

    def test_expired_results_and_stale_revisions_reject_saving(self):
        result=self.result()
        r=self.client.post('/api/v2/saved-plans',json={'result_id':result['result_id'],'expected_revision':'0'*64},headers=self.headers());self.assertEqual(r.status_code,409)
        self.repo.result_ref(result['result_id']).update({'expires_at':now()-timedelta(seconds=1)})
        self.assertEqual(self.client.get('/api/v2/results/'+result['result_id'],headers=self.headers()).status_code,404)
        r=self.client.post('/api/v2/saved-plans',json={'result_id':result['result_id'],'expected_revision':result['revision']},headers=self.headers());self.assertEqual(r.status_code,404)

    def test_saved_snapshot_is_unchanged_by_catalog_and_old_trip_dates_can_reopen(self):
        result=self.result();p=deepcopy(result['plan'])
        for i,day in enumerate(p['days']): day['date']=f'2025-10-{10+i:02}'
        p['trip'].update(start_date='2025-10-10',end_date='2025-10-12')
        p['forecast']['missing_dates']=[d['date'] for d in p['days']]
        for decision,day in zip(p['planning']['activity_decisions'],p['days']):decision['date']=day['date']
        revision=digest(p)
        self.repo.result_ref(result['result_id']).update({'plan':p,'revision':revision})
        result.update(plan=p,revision=revision);saved=self.save(result)
        with patch('Backend.services.planning.catalog.snapshot',side_effect=AssertionError('Reopen must not read current catalog')):
            opened=self.client.get('/api/v2/saved-plans/'+saved['saved_id'],headers=self.headers())
        self.assertEqual(opened.status_code,200);self.assertEqual(opened.json()['plan'],p)

    def test_owner_pagination_cursor_and_remove_undo(self):
        one=self.result();first=self.save(one);self.save(self.result())
        page=self.client.get('/api/v2/saved-plans?limit=1',headers=self.headers()).json()
        self.assertEqual(len(page['items']),1);self.assertTrue(page['next_cursor'])
        r=self.client.get('/api/v2/saved-plans',params={'cursor':page['next_cursor']},headers=self.headers(self.b));self.assertEqual(r.status_code,422)
        second=self.client.get('/api/v2/saved-plans',params={'cursor':page['next_cursor']},headers=self.headers()).json();self.assertEqual(len(second['items']),1)
        self.assertEqual(self.client.delete('/api/v2/saved-plans/'+first['saved_id'],headers=self.headers()).status_code,204)
        data=self.repo.result_ref(one['result_id']).get().to_dict();self.assertFalse(data['saved']);self.assertIsNotNone(data['expires_at'])
        self.assertEqual(self.save(one)['saved_id'],first['saved_id'])

    def test_disabled_and_expired_tokens_fail_closed(self):
        auth.update_user(self.b['uid'],disabled=True,app=admin_app('demo-roamify','127.0.0.1:9099'))
        self.assertEqual(self.client.get('/api/v2/auth/me',headers=self.headers(self.b)).status_code,401)
        claims=jwt.decode(self.a['token'],options={'verify_signature':False});claims['exp']=int(now().timestamp())-60
        expired=jwt.encode(claims,key='',algorithm='none')
        self.assertEqual(self.client.get('/api/v2/auth/me',headers={'Authorization':'Bearer '+expired}).status_code,401)

    def test_retry_lease_fences_stale_publication(self):
        identity=Identity(uid=self.a['uid'],anonymous=False);key=uuid4().hex
        old=self.repo.reserve(identity,key,self.body)
        self.repo.client.collection('idempotency_keys').document(old['key_id']).update({'lease_until':now()-timedelta(seconds=1)})
        fresh=self.repo.reserve(identity,key,self.body)
        source=self.result()['plan']
        with self.assertRaises(Exception) as error:self.repo.publish(identity,old,source)
        self.assertEqual(error.exception.status_code,409)
        published=self.repo.publish(identity,fresh,source);self.assertEqual(published['result_id'],fresh['result_id'])

    def test_cleanup_preserves_saved_pointer_and_receipt_references(self):
        expired=self.result();saved_result=self.result();receipt_result=self.result()
        self.save(saved_result)
        for result in (expired,saved_result,receipt_result):
            self.repo.result_ref(result['result_id']).update({'expires_at':now()-timedelta(seconds=1),'saved':False})
        self.repo.result_ref(receipt_result['result_id']).update({'receipt_refs':1})
        ids=[r['result_id'] for r in (expired,saved_result,receipt_result)]
        self.assertEqual(self.repo.cleanup_expired(ids=ids),1)
        self.assertTrue(self.repo.result_ref(expired['result_id']).get().exists)
        self.assertEqual(self.repo.cleanup_expired(apply=True,ids=ids),1)
        self.assertFalse(self.repo.result_ref(expired['result_id']).get().exists)
        self.assertTrue(self.repo.result_ref(saved_result['result_id']).get().exists)
        self.assertTrue(self.repo.result_ref(receipt_result['result_id']).get().exists)
