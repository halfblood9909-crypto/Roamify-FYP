"""Multi-destination routing/isolation; model and quotes here are explicit offline fixtures."""
import unittest
from fastapi import HTTPException
from unittest.mock import patch,MagicMock
from Agents.travel_workflow import TravelWorkflow,SUPPORTED_DESTINATIONS
from Agents.tool_runtime import AgentFailure
from Backend.test_hunza_agents import body,FakeModel
from Backend.test_real_costing import record
from Backend.services.real_costing import build
from Backend.api.real_product import real_catalog
from Backend.api.agent_plan import generate
from Backend.security.identity import Identity

class TravelAgentTests(unittest.TestCase):
    def request(self,destination):
        b=body();b.planning.trip.destination=destination;return b
    def test_all_destinations_have_isolated_seven_agent_flows(self):
        catalog={d['name']:d['records'] for d in real_catalog()}
        for destination in SUPPORTED_DESTINATIONS:
            with self.subTest(destination=destination):
                calls=[]
                def weather(trip):calls.append(trip.destination);return {'status':'unavailable','source':'offline test','days':[]}
                w=TravelWorkflow(self.request(destination),[],lambda b,r:build(b,r),provider=FakeModel(),weather_tool=weather)
                r=w.run();self.assertEqual(r['destination'],destination)
                self.assertEqual(calls,[destination]);self.assertEqual(len(r['agents']),7)
                self.assertEqual({x['id'] for x in r['references']},{x['id'] for x in catalog[destination]})
                self.assertTrue({'stay','transport','activity'}<={x['kind'] for x in r['references']})
                self.assertTrue(all(d['activity_id'] in {x['id'] for x in catalog[destination] if x['kind']=='activity'} for d in r['itinerary']['days']))
                self.assertTrue(all(p['total_minor'] is None for p in r['costing']['plans']))
    def test_cross_destination_model_choices_are_rejected(self):
        foreign=next(r['id'] for d in real_catalog() if d['name']=='Hunza' for r in d['records'] if r['kind']=='activity')
        for destination in SUPPORTED_DESTINATIONS:
            if destination=='Hunza':continue
            def mutate(role,out):
                if role=='activities':out['reference_ids']=[foreign]
                return out
            w=TravelWorkflow(self.request(destination),[],lambda b,r:build(b,r),provider=FakeModel(mutate),weather_tool=lambda _:{'status':'unavailable'})
            with self.subTest(destination=destination),self.assertRaisesRegex(AgentFailure,'AGENT_LOOP_LIMIT'):w.run()
    def test_quote_scope_and_activity_alignment_for_each_destination(self):
        for destination in SUPPORTED_DESTINATIONS:
            b=self.request(destination);w=TravelWorkflow(b,[],lambda *_:None)
            stay=next(r['id'] for r in w.refs if r['kind']=='stay');bus=next(r['id'] for r in w.refs if r['kind']=='transport');activity=next(r['id'] for r in w.refs if r['kind']=='activity')
            rows=[record('h1'),record('h2',base=20000),record('h3',base=30000),record('bus','transport')]
            for _,d in rows:
                q=d['quote'];q.update(destination=destination,listing_id=bus if q['category']=='transport' else stay)
                if q['category']=='stay':q['covered_activity_ids']=[activity]
            state={'accommodation':{'reference_ids':[stay]},'transport':{'reference_ids':[bus]},'itinerary':{'days':[{'date':d,'activity_id':activity} for d in w.dates]}}
            w=TravelWorkflow(b,rows,lambda *_:None)
            with self.subTest(destination=destination):
                self.assertEqual([p['total_minor'] for p in build(b.planning,w.aligned_records(state))['plans']],[38000,48000,58000])
                foreign=b.model_copy(deep=True);foreign.planning.trip.destination='Lahore' if destination!='Lahore' else 'Skardu'
                self.assertTrue(all(p['total_minor'] is None for p in build(foreign.planning,rows)['plans']))
    def test_api_routes_supported_destinations_into_storage(self):
        # Storage boundary sentinel proves none of the five are rejected by a Hunza-only guard.
        for destination in SUPPORTED_DESTINATIONS:
            with self.subTest(destination=destination),patch('Backend.api.agent_plan.stored',side_effect=HTTPException(418,detail='test storage boundary')):
                with self.assertRaises(HTTPException) as error:generate(self.request(destination),Identity(uid='test-owner',anonymous=False),'destination-test-12345')
                self.assertEqual(error.exception.status_code,418)

if __name__=='__main__':unittest.main()
