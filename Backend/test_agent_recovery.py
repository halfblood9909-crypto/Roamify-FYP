"""Native LangGraph recovery and freshness invalidation with explicit offline model/data."""
import unittest
from datetime import datetime,timezone,timedelta
from langgraph.checkpoint.memory import InMemorySaver
from Agents.travel_workflow import TravelWorkflow,SupervisorDecision
from Agents.tool_runtime import AgentFailure,AgentStopped,run_agent,Tool,EMPTY
from Backend.test_hunza_agents import body,FakeModel
from Backend.test_real_costing import record
from Backend.services.real_costing import build

class AgentRecoveryTests(unittest.TestCase):
    def workflow(self,model=None,records=None):
        return TravelWorkflow(body(),records or [],lambda b,r:build(b,r)|{'result_set_id':None},provider=model or FakeModel(),weather_tool=lambda _:{'status':'unavailable','days':[]})
    def test_resume_reuses_completed_nodes(self):
        saver=InMemorySaver()
        class FailWeather(FakeModel):
            def __call__(self,role,*args):
                if role=='weather':raise AgentFailure('GEMINI_TIMEOUT')
                return super().__call__(role,*args)
        with self.assertRaises(AgentFailure):self.workflow(FailWeather()).run(checkpointer=saver,thread_id='recovery')
        called=[]
        class Resume(FakeModel):
            def __call__(self,role,*args):called.append(role);return super().__call__(role,*args)
        result=self.workflow(Resume()).run(checkpointer=saver,thread_id='recovery')
        self.assertEqual(set(called),{'weather','activities','itinerary','budget'});self.assertEqual(len(result['agents']),7)
    def test_stale_forecast_rewinds_weather_and_dependants(self):
        saver=InMemorySaver();w=self.workflow();first=w.run(checkpointer=saver,thread_id='weather-age')
        w.graph.update_state({'configurable':{'thread_id':'weather-age'}},{'weather_checked_at':(datetime.now(timezone.utc)-timedelta(minutes=20)).isoformat()},as_node='budget')
        called=[]
        class Refresh(FakeModel):
            def __call__(self,role,*args):called.append(role);return super().__call__(role,*args)
        result=self.workflow(Refresh()).run(checkpointer=saver,thread_id='weather-age')
        self.assertEqual(set(called),{'weather','activities','itinerary','budget'})
        self.assertEqual(result['agents'][:3],first['agents'][:3]);self.assertEqual(len(result['agents']),7)
    def test_cached_forecast_age_uses_original_fetch_time(self):
        current=datetime.now(timezone.utc)
        state={'weather_checked_at':current.isoformat(),'forecast':{'status':'available','fetched_at':(current-timedelta(minutes=16)).isoformat()}}
        self.assertEqual(self.workflow().stale_from(state),'weather')
    def test_new_quotes_rewind_price_dependants_and_expired_quotes_become_unknown(self):
        saver=InMemorySaver();w=self.workflow();first=w.run(checkpointer=saver,thread_id='quote-change')
        hotel=next(r['id'] for r in w.refs if r['kind']=='stay');bus=next(r['id'] for r in w.refs if r['kind']=='transport');activities=[r['id'] for r in w.refs if r['kind']=='activity']
        rows=[record('h1'),record('h2',base=20000),record('h3',base=30000),record('b','transport')]
        for _,d in rows:
            q=d['quote'];q['listing_id']=bus if q['category']=='transport' else hotel
            q['start_date']=str(body().planning.trip.start_date);q['end_date']=str(body().planning.trip.end_date)
            if q['category']=='stay':q['covered_activity_ids']=activities
        called=[]
        class Refresh(FakeModel):
            def __call__(self,role,*args):called.append(role);return super().__call__(role,*args)
        priced=self.workflow(Refresh(),rows).run(checkpointer=saver,thread_id='quote-change')
        self.assertNotIn('supervisor',called);self.assertEqual(priced['agents'][0],first['agents'][0]);self.assertEqual([p['total_minor'] for p in priced['costing']['plans']],[38000,48000,58000])
        for _,d in rows:d['quote']['valid_until']=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
        # Empty current registry represents revoked/expired offers; historical
        # complete checkpoint amounts cannot become a fresh returned price.
        unpriced=self.workflow().run(checkpointer=saver,thread_id='quote-change')
        self.assertTrue(all(p['total_minor'] is None for p in unpriced['costing']['plans']))
    def test_cancel_after_provider_reply_prevents_tool_execution(self):
        cancelled=False;executed=[]
        def model(*args):
            nonlocal cancelled
            cancelled=True
            return {'role':'model','parts':[{'functionCall':{'name':'read','args':{}}}]}
        def control():
            if cancelled:raise AgentStopped('cancelled')
        with self.assertRaises(AgentStopped):run_agent('supervisor',{}, {'read':Tool('read',EMPTY,lambda _:executed.append(True))},['read'],SupervisorDecision,lambda _:None,provider=model,control=control)
        self.assertEqual(executed,[])

if __name__=='__main__':unittest.main()
