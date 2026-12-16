from copy import deepcopy
from datetime import timedelta
import os
import unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi import HTTPException
from pydantic import ValidationError
from Backend.clock import today_in_pakistan
from Backend.catalog import catalog
from Backend.schemas.trip import TripRequest
from Backend.schemas.recommendations import RecommendationContent
from Backend.services.recommendations import build_recommendations
from Backend.test_fixtures import unavailable_forecast,SAMPLE_GENERATION
from Backend.repositories.recommendations import read_set
from Backend.repositories.saved_trips import now
from Backend.security.identity import Identity
from Backend import test_job_queue as queues


def trip(destination='Hunza',people=3,nights=2,budget=100000):
    start=today_in_pakistan()+timedelta(days=3)
    return TripRequest(destination=destination,start_date=start,end_date=start+timedelta(days=nights),people=people,budget=budget)


def build(t,**options):
    return build_recommendations(t,forecast_provider=unavailable_forecast,arranger=lambda *a,**k:(None,SAMPLE_GENERATION),**options)


class RecommendationTests(unittest.TestCase):
    def test_five_destinations_distinct_ordered_costs_shared_snapshot(self):
        for destination in ('Hunza','Skardu','Murree','Swat','Lahore'):
            result=build(trip(destination));plans=[o['plan'] for o in result['options']]
            self.assertEqual([o['tier'] for o in result['options']],['economy','standard','premium'])
            self.assertEqual(len({p['total'] for p in plans}),3)
            self.assertEqual(sorted(p['total'] for p in plans),[p['total'] for p in plans])
            self.assertTrue(all(p['within_budget'] for p in plans))
            self.assertTrue(all(p['forecast']==plans[0]['forecast'] for p in plans))
            for p in plans:self.assertEqual(sum(p['costs'].values()),p['total'])

    def test_budget_shortfall_and_quantity_boundaries(self):
        for people,nights,budget in [(1,1,1),(3,2,67000),(20,14,10000000)]:
            r=build(trip(people=people,nights=nights,budget=budget))
            for option in r['options']:
                p=option['plan'];self.assertEqual(p['rooms'],(people+p['hotel']['room_capacity']-1)//p['hotel']['room_capacity'])
                self.assertEqual(len(p['days']),nights+1);self.assertEqual(p['remaining'],budget-p['total'])
                self.assertEqual(p['within_budget'],p['total']<=budget)
            if budget==1:self.assertTrue(all(not o['plan']['within_budget'] for o in r['options']))

    def test_only_one_or_two_affordable_levels_keep_exact_shortfall(self):
        lowest=[o['plan']['total'] for o in build(trip(budget=1))['options']]
        for index in (0,1):
            r=build(trip(budget=lowest[index]))
            self.assertEqual(sum(o['plan']['within_budget'] for o in r['options']),index+1)
            self.assertEqual([o['plan']['total'] for o in r['options']],lowest)

    def test_one_price_level_is_not_cloned_and_preferences_are_preserved(self):
        snapshot=catalog.snapshot();destination=snapshot.destination('Hunza')
        destination['stay_options']=[];destination['transport_options']=[]
        destination['activities']=destination['activities'][:1];destination['activity_options']=[]
        class Single:
            revision=snapshot.revision
            def destination(self,name):return deepcopy(destination)
        t=trip();t.stay_id=destination['hotel']['id'];t.transport_id=destination['transport']['id']
        r=build(t,snapshot=Single())
        self.assertEqual(len(r['options']),1);self.assertEqual(r['unavailable_tiers'],['standard','premium'])
        self.assertEqual(r['options'][0]['plan']['hotel']['id'],t.stay_id)

    def test_one_shared_weather_call_one_bounded_ai_call_and_invalid_ids_safe(self):
        t=trip();weather=unavailable_forecast('Hunza',t.start_date,t.end_date)
        from Backend.schemas.providers import Forecast
        with patch('Backend.services.recommendations.get_weather',return_value=Forecast.model_validate(weather)) as provider:
            calls=[]
            def ai(*a,**k):
                calls.append((a,k))
                return {'stay_id':'invented','transport_id':'invented','activity_ids':['invented']*3},{'method':'gemini','status':'assisted','catalog_validated':True,'model':'test','message':'test'}
            r=build_recommendations(t,arranger=ai)
            self.assertEqual(provider.call_count,1);self.assertEqual(len(calls),1)
            self.assertTrue(all(o['plan']['generation']['method']=='deterministic' for o in r['options']))
        broken=deepcopy(r);broken['options'][1]['plan']['total']=broken['options'][0]['plan']['total']
        with self.assertRaises(ValidationError):RecommendationContent.model_validate(broken)


@unittest.skipUnless(os.getenv('RUN_JOB_INTEGRATION')=='1','Requires local Firestore')
class RecommendationQueueTests(unittest.TestCase):
    def test_atomic_publish_child_ownership_idempotency_and_cancel_fence(self):
        repo=queues.get_jobs();identity=Identity(uid='comparison-'+uuid4().hex,anonymous=False)
        t=trip();body=t.model_dump(mode='json',exclude_none=True);content=build(t);key=uuid4().hex
        job=repo.create(identity,key,body,mode='three_plans');self.assertEqual(repo.create(identity,key,body,mode='three_plans')['id'],job['id'])
        with self.assertRaises(HTTPException):repo.create(identity,key,body)
        first=repo.claim(job['id']);repo.ref(job['id']).update({'lease_until':now()-timedelta(seconds=1)})
        second=repo.claim(job['id']);self.assertFalse(repo.finish_recommendations(job['id'],first['nonce'],content))
        self.assertTrue(repo.finish_recommendations(job['id'],second['nonce'],content))
        status=repo.read(identity.uid,job['id']);self.assertIsNone(status['result_id']);self.assertTrue(status['recommendation_set_id'])
        saved=read_set(repo.saved,identity.uid,status['recommendation_set_id'])
        self.assertEqual([o['plan'] for o in saved['options']],[o['plan'] for o in content['options']])
        with self.assertRaises(HTTPException):read_set(repo.saved,'other-owner',status['recommendation_set_id'])
        for o in saved['options']:
            with self.assertRaises(HTTPException):repo.saved.get_result('other-owner',o['result_id'])
        # A different owner avoids admission throttling, not the lease fence.
        other=Identity(uid='comparison-'+uuid4().hex,anonymous=False)
        cancelled=repo.create(other,uuid4().hex,body,mode='three_plans');claim=repo.claim(cancelled['id']);repo.cancel(other.uid,cancelled['id'])
        self.assertFalse(repo.finish_recommendations(cancelled['id'],claim['nonce'],content))
        self.assertIsNone(repo.read(other.uid,cancelled['id'])['recommendation_set_id'])

    def test_expired_container_cleanup_preserves_saved_child(self):
        from Backend.repositories.recommendations import set_ref,cleanup_sets
        from Backend.schemas.saved_trips import SaveRequest
        repo=queues.get_jobs();identity=Identity(uid='retention-'+uuid4().hex,anonymous=False)
        t=trip();job=repo.create(identity,uuid4().hex,t.model_dump(mode='json',exclude_none=True),mode='three_plans');claim=repo.claim(job['id'])
        repo.finish_recommendations(job['id'],claim['nonce'],build(t))
        parent=repo.read(identity.uid,job['id'])['recommendation_set_id'];data=read_set(repo.saved,identity.uid,parent);child=data['options'][0]
        repo.saved.save(identity,SaveRequest(result_id=child['result_id'],expected_revision=child['revision']),uuid4().hex)
        set_ref(repo.saved,parent).update({'expires_at':now()-timedelta(seconds=1)})
        with self.assertRaises(HTTPException):read_set(repo.saved,identity.uid,parent)
        cleanup_sets(repo.saved,apply=True)
        self.assertEqual(repo.saved.get_result(identity.uid,child['result_id'])['plan'],child['plan'])
