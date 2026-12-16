"""M3 decision/policy cases, independent of live provider availability."""
from copy import deepcopy
from datetime import timedelta, datetime, timezone
import json
import os
import unittest
from unittest.mock import patch, Mock
import httpx
from fastapi.testclient import TestClient
from Backend.main import app
from Backend.catalog import catalog, Catalog
from Backend.schemas.trip import TripRequest
from Backend.schemas.plan import PlanV1
from Backend.schemas.providers import Forecast
from Backend.clock import today_in_pakistan
from Backend.test_fixtures import unavailable_forecast, SAMPLE_GENERATION
from Backend.gemini import arrange
from Backend.services import weather_lookup
from Agents.accommodation import rank_stays
from Agents.transportation import rank_transport
from Agents.activities import dated_options
from Agents.orchestrator import run


class AgentTests(unittest.TestCase):
    def setUp(self):
        start = today_in_pakistan()+timedelta(days=1)
        self.trip = TripRequest(destination='Hunza',start_date=start,end_date=start+timedelta(days=2),people=3,budget=80000)
        self.destination = catalog.destination('Hunza')
        self.client = TestClient(app)
        with weather_lookup._lock: weather_lookup._cache.clear()

    def weather(self, codes=(0,0,0), rain=(0,0,0)):
        value = unavailable_forecast('Hunza',self.trip.start_date,self.trip.end_date)
        value.update(status='available',code=None,fetched_at=datetime.now(timezone.utc).isoformat(),missing_dates=[],days=[])
        for i, code in enumerate(codes):
            date = str(self.trip.start_date+timedelta(days=i))
            if code is None:
                value['missing_dates'].append(date); continue
            value['days'].append(dict(date=date,code=code,condition='Provider fixture',low_c=2,high_c=10,precipitation_probability=rain[i]))
        if value['missing_dates']: value['status']='partial'
        return value

    def generate(self, weather=None, trip=None, arranger=None, records=None):
        return run(trip or self.trip, Catalog(records or catalog.destinations()),
                   Mock(return_value=weather or self.weather()), arranger or Mock(return_value=(None,SAMPLE_GENERATION)))

    def test_group_ranking_uses_capacity_and_stable_ties(self):
        stays = rank_stays(self.trip,self.destination)
        self.assertEqual(stays[0].record.id,'hunza-stay-02')
        self.assertEqual(stays[0].subtotal,17000)
        two = self.trip.model_copy(update={'people':2})
        self.assertEqual(rank_stays(two,self.destination)[0].record.id,'hunza-stay-01')
        self.destination['stay_options'][0]['nightly_price']=6500
        self.assertEqual(rank_stays(two,self.destination)[0].record.id,'hunza-stay-01')
        self.assertEqual(rank_transport(self.trip,self.destination)[0].subtotal,30000)

    def test_activity_shortlists_are_bounded_and_retain_the_cheapest_option(self):
        for i in range(20):
            record=deepcopy(self.destination['activities'][0])
            record.update(id=f'hunza-extra-{i:02}',price=1000+i)
            self.destination['activities'].append(record)
        self.destination['activities'][-1]['price']=0
        _, days=dated_options(self.trip,self.destination,Forecast.model_validate(self.weather()))
        self.assertTrue(all(len(day.allowed_activity_ids)==12 for day in days))
        self.assertTrue(all('hunza-extra-19' in day.allowed_activity_ids for day in days))

    def test_partial_forecast_is_dated_and_missing_day_is_not_invented(self):
        plan = self.generate(self.weather((0,95,None),(0,None,None)))
        self.assertFalse(plan.planning.activity_decisions[0].restricted)
        self.assertTrue(plan.planning.activity_decisions[1].restricted)
        self.assertEqual(plan.days[1].activity.id,'hunza-activity-indoor-demo')
        self.assertIn('No forecast',plan.days[2].note)
        self.assertEqual(plan.costs.activities,8400)
        self.assertEqual(plan.total,68900)
        self.assertEqual(plan.total,sum(plan.costs.model_dump().values()))

    def test_drizzle_freezing_and_probability_thresholds_use_codes(self):
        _, days = dated_options(self.trip,self.destination,Forecast.model_validate(self.weather((51,56,0),(20,20,60))))
        self.assertFalse(days[0].restricted)
        self.assertTrue(days[1].restricted); self.assertTrue(days[2].restricted)
        _, days = dated_options(self.trip,self.destination,Forecast.model_validate(self.weather((0,0,0),(59,None,0))))
        self.assertFalse(any(d.restricted for d in days))

    def test_missing_weather_preserves_uncertainty_and_explicit_preferences(self):
        trip = self.trip.model_copy(update={'stay_id':'hunza-stay-01','transport_id':'hunza-transport-02'})
        plan = self.generate(unavailable_forecast('Hunza',trip.start_date,trip.end_date),trip=trip)
        self.assertEqual(plan.hotel.id,trip.stay_id); self.assertEqual(plan.transport.id,trip.transport_id)
        self.assertFalse(any(d.restricted for d in plan.planning.activity_decisions))
        self.assertTrue(all('uncertain' in d.reason for d in plan.planning.activity_decisions))

    def test_no_indoor_options_returns_clear_error_before_ai(self):
        rows = catalog.destinations(); rows[0]['activity_options']=[]
        ai = Mock()
        with patch('Backend.services.planning.catalog.snapshot',return_value=Catalog(rows)), \
             patch('Backend.services.planning.forecast',return_value=self.weather((95,95,95))), \
             patch('Backend.services.planning.arrange',ai):
            response = self.client.post('/api/plan',json=self.trip.model_dump(mode='json'))
        self.assertEqual(response.status_code,422)
        self.assertEqual(response.json()['error']['code'],'NO_ACTIVITY_OPTIONS')
        ai.assert_not_called()

    def test_unavailable_stay_or_route_does_not_reach_weather(self):
        for primary, options, code in [('hotel','stay_options','NO_STAY_OPTIONS'),('transport','transport_options','NO_TRANSPORT_OPTIONS')]:
            rows = catalog.destinations()
            for r in [rows[0][primary],*rows[0][options]]: r['provenance']['availability']='unavailable'
            with patch('Backend.services.planning.catalog.snapshot',return_value=Catalog(rows)), \
                 patch('Backend.services.planning.forecast') as weather:
                response = self.client.post('/api/plan',json=self.trip.model_dump(mode='json'))
            self.assertEqual(response.status_code,422); self.assertEqual(response.json()['error']['code'],code)
            weather.assert_not_called()

    def test_budget_replacement_recosts_and_labels_final_arrangement_honestly(self):
        proposal={'stay_id':'hunza-stay-01','transport_id':'hunza-transport-02','activity_ids':['hunza-activity-03']*3}
        metadata={'method':'gemini','status':'assisted','catalog_validated':True,'model':'fixture','message':'Proposed by fixture.'}
        trip=self.trip.model_copy(update={'budget':70000})
        plan=self.generate(trip=trip,arranger=Mock(return_value=(proposal,metadata)))
        self.assertEqual(plan.total,65000); self.assertTrue(plan.within_budget)
        self.assertEqual(plan.planning.proposed_total,93200)
        self.assertTrue(plan.planning.budget_adjusted)
        self.assertEqual(plan.planning.selection_source,'budget_baseline')
        self.assertEqual(plan.generation.method,'deterministic')
        self.assertEqual(plan.generation.code,'PLAN_BUDGET_BASELINE')
        low=self.generate(trip=self.trip.model_copy(update={'budget':1}))
        self.assertEqual(low.total,65000); self.assertEqual(low.remaining,-64999)
        self.assertFalse(low.within_budget)

    def test_clearly_infeasible_budget_skips_ai_and_false_assisted_state_is_rejected(self):
        ai=Mock()
        plan=self.generate(trip=self.trip.model_copy(update={'budget':1}),arranger=ai)
        ai.assert_not_called(); self.assertEqual(plan.total,65000)
        self.assertEqual(plan.generation.code,'PLAN_BUDGET_BASELINE')
        metadata={'method':'gemini','status':'assisted','catalog_validated':True,'model':'fixture','message':'Invalid empty proposal.'}
        with self.assertRaises(ValueError): self.generate(arranger=Mock(return_value=(None,metadata)))

    def test_gemini_repairs_a_date_ineligible_id_even_when_in_catalog(self):
        weather=self.weather((0,95,0)); _, days=dated_options(self.trip,self.destination,Forecast.model_validate(weather))
        good={'stay_id':'hunza-stay-02','transport_id':'hunza-transport-01','activity_ids':['hunza-activity-01','hunza-activity-indoor-demo','hunza-activity-03']}
        bad=good | {'activity_ids':['hunza-activity-01']*3}
        replies=[bad,good]; calls=[]
        def handler(request):
            calls.append(json.loads(request.content))
            return httpx.Response(200,json={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps(replies.pop(0))}]}}]})
        with patch.dict(os.environ,{'GEMINI_API_KEY':'fixture'}),httpx.Client(transport=httpx.MockTransport(handler)) as client:
            choice,status=arrange(self.trip,self.destination,weather,client=client,allowed_by_date=[d.model_dump() for d in days])
        self.assertEqual(choice,good); self.assertEqual(status['status'],'assisted'); self.assertEqual(len(calls),2)

    def test_deadline_skips_ai_and_uses_valid_fallback(self):
        ai=Mock()
        with patch('Agents.orchestrator.monotonic',side_effect=[0,30,31]):
            plan=self.generate(arranger=ai)
        ai.assert_not_called(); self.assertEqual(plan.generation.code,'GEMINI_TIMEOUT')
        self.assertEqual(len(plan.days),3)

    def test_shared_cache_and_report_integrity(self):
        provider=Mock(return_value=self.weather())
        with patch('Backend.services.planning.forecast',provider),patch('Backend.services.weather_lookup.forecast',provider), \
             patch('Backend.services.planning.arrange',return_value=(None,SAMPLE_GENERATION)):
            query={'destination':'Hunza','start_date':str(self.trip.start_date),'end_date':str(self.trip.end_date)}
            self.assertEqual(self.client.get('/api/weather',params=query).status_code,200)
            result=self.client.post('/api/plan',json=self.trip.model_dump(mode='json'))
        provider.assert_called_once(); self.assertEqual(result.status_code,200)
        data=result.json(); broken=deepcopy(data)
        broken['planning']['activity_decisions'][0]['allowed_activity_ids']=[]
        with self.assertRaises(ValueError): PlanV1.model_validate(broken)
        broken=deepcopy(data); broken['planning']['cheapest_feasible_total']=data['total']+1
        with self.assertRaises(ValueError): PlanV1.model_validate(broken)
