"""Offline contract tests: fake model responses and synthetic quotes, never production data."""
import json,unittest
from unittest.mock import patch
from datetime import timedelta
from time import monotonic
from fastapi.testclient import TestClient
from Agents.hunza_workflow import AgentPlanRequest,HunzaWorkflow,SupervisorDecision
from Agents.tool_runtime import run_agent,Tool,EMPTY,AgentFailure
from Backend.clock import today_in_pakistan
from Backend.main import app
from Backend.services.real_costing import build
from Backend.security.identity import signed_identity,Identity
from Backend.test_real_costing import record,request

def body():
    return AgentPlanRequest.model_validate({'planning':{'trip':{'destination':'Hunza','start_date':str(today_in_pakistan()+timedelta(days=3)),
        'end_date':str(today_in_pakistan()+timedelta(days=5)),'people':3,'budget':100000},'rooms':2,'origin':'Islamabad','adults_only_confirmed':True}})

class FakeModel:
    def __init__(self,mutate=None):self.mutate=mutate
    def __call__(self,role,instructions,contents,declarations,allowed,timeout):
        finish='submit_'+role
        if finish not in allowed:
            names=[n for n in allowed if n!='inspect_reference']
            return {'role':'model','parts':[{'functionCall':{'name':n,'args':{}}} for n in names]}
        responses={p['functionResponse']['name']:p['functionResponse']['response'] for c in contents for p in c['parts'] if 'functionResponse' in p}
        if role=='supervisor':out={'proceed':True,'question':''}
        elif role in ('accommodation','transport'):
            kind='stay' if role=='accommodation' else 'transport'
            out={'reference_ids':[r['id'] for r in responses['search_'+kind+'_references']['items']], 'quote_ids':[], 'reason_codes':['source_reference_only']}
        elif role=='weather':out={'outlook':'forecast_unavailable'}
        elif role=='activities':out={'reference_ids':[r['id'] for r in responses['search_activity_references']['items']], 'quote_ids':[],'reason_codes':['confirmation_needed']}
        elif role=='itinerary':
            o=responses['get_approved_options'];ctx=json.loads(contents[0]['parts'][0]['text'])
            out={'hotel_id':o['hotel_ids'][0],'transport_id':o['transport_ids'][0], 'days':[{'date':d,'activity_id':o['activity_ids'][0],'pace':ctx['allowed_pace']} for d in o['dates']]}
        else:out={'preferred_tier':'','request_alternative':False,'reason_codes':['budget_gap']}
        if self.mutate:out=self.mutate(role,out)
        return {'role':'model','parts':[{'functionCall':{'name':finish,'args':out}}]}

class HunzaAgentTests(unittest.TestCase):
    def workflow(self,provider=None,records=None,cost=None):
        return HunzaWorkflow(body(),records or [],cost or (lambda b,rows:build(b,rows)|{'result_set_id':None}),provider=provider or FakeModel(),weather_tool=lambda _:{'status':'unavailable','days':[],'source':'offline test','missing_dates':[]})
    def test_seven_roles_call_evidence_tools_before_typed_decisions(self):
        r=self.workflow().run()
        self.assertEqual([a['role'] for a in r['agents']],['supervisor','accommodation','transport','weather','activities','itinerary','budget'])
        self.assertTrue(all(a['method']=='gemini_function_calling' and a['model_calls']==2 for a in r['agents']))
        self.assertEqual(r['status'],'completed_provisional');self.assertEqual(r['costing']['status'],'incomplete')
        self.assertTrue(all(p['total_minor'] is None for p in r['costing']['plans']))
        self.assertTrue(all(d['opening_hours'] is None and d['travel_time_minutes'] is None for d in r['itinerary']['days']))
    def test_unseen_model_ids_cannot_escape_validation(self):
        def mutate(role,o):
            if role=='activities':o['reference_ids']=['invented-site']
            return o
        with self.assertRaisesRegex(AgentFailure,'AGENT_LOOP_LIMIT'):self.workflow(FakeModel(mutate)).run()
    def test_wrong_dates_or_weather_are_rejected(self):
        for role in ['itinerary','weather']:
            def mutate(r,o):
                if r==role:
                    if r=='itinerary':o['days'][0]['date']='2099-01-01'
                    else:o['outlook']='forecast_available'
                return o
            with self.subTest(role=role),self.assertRaises(AgentFailure):self.workflow(FakeModel(mutate)).run()
    def test_model_cannot_call_booking_or_skip_evidence(self):
        for name in ['charge_card','submit_supervisor']:
            provider=lambda *args:{'role':'model','parts':[{'functionCall':{'name':name,'args':{'proceed':True,'question':''}}}]}
            with self.subTest(name=name),self.assertRaisesRegex(AgentFailure,'AGENT_TOOL_NOT_ALLOWED'):
                run_agent('supervisor',{}, {'read':Tool('read',EMPTY,lambda _: {})},['read'],SupervisorDecision,lambda _:None,provider=provider)
    def test_global_deadline_and_mixed_final_calls_fail_closed(self):
        with self.assertRaisesRegex(AgentFailure,'AGENT_RUN_TIMEOUT'):
            run_agent('supervisor',{}, {},[],SupervisorDecision,lambda _:None,deadline=monotonic()-1)
        provider=lambda *args:{'role':'model','parts':[{'functionCall':{'name':'submit_supervisor','args':{'proceed':True,'question':''}}},{'functionCall':{'name':'read','args':{}}}]}
        with self.assertRaisesRegex(AgentFailure,'AGENT_MIXED_FINAL_TOOL'):
            run_agent('supervisor',{}, {'read':Tool('read',EMPTY,lambda _: {})},[],SupervisorDecision,lambda _:None,provider=provider)
    def test_budget_repairs_unavailable_tier_without_fabricating_price(self):
        first=True
        def mutate(role,out):
            nonlocal first
            if role=='budget' and first:out['preferred_tier']='economy';first=False
            return out
        result=self.workflow(FakeModel(mutate)).run()
        self.assertEqual(result['budget_decision']['preferred_tier'],'')
        self.assertEqual(result['agents'][-1]['model_calls'],3)
        self.assertIn({'tool':'submit_budget','status':'rejected'},result['agents'][-1]['tool_calls'])
    def test_provider_pacing_is_bounded_without_sleeping_in_tests(self):
        from Agents.tool_runtime import pace_provider
        with patch('Agents.tool_runtime._next_provider_call',0),patch('Agents.tool_runtime.monotonic',return_value=100),patch('Agents.tool_runtime.sleep') as wait:
            pace_provider(200);wait.assert_not_called()
            pace_provider(200);wait.assert_called_once_with(6.5)
            with self.assertRaisesRegex(AgentFailure,'GEMINI_RATE_WAIT_TIMEOUT'):pace_provider(105)
    def test_actual_activity_id_coverage_required_for_complete_price(self):
        # Explicitly synthetic fixtures used only in memory.
        w=self.workflow();hotel=next(r['id'] for r in w.refs if r['kind']=='stay');bus=next(r['id'] for r in w.refs if r['kind']=='transport');activity=next(r['id'] for r in w.refs if r['kind']=='activity')
        rows=[record('h1'),record('h2',base=20000),record('h3',base=30000),record('bus','transport')]
        for _,d in rows:d['quote']['listing_id']=bus if d['quote']['category']=='transport' else hotel
        w=HunzaWorkflow(AgentPlanRequest(planning=request()),rows,lambda b,r:build(b,r),provider=FakeModel(),weather_tool=lambda _:{'status':'unavailable'})
        state={'accommodation':{'reference_ids':[hotel]},'transport':{'reference_ids':[bus]},'itinerary':{'days':[{'date':d,'activity_id':activity} for d in w.dates]}}
        self.assertEqual(build(w.planning,w.aligned_records(state))['status'],'incomplete')
        for _,d in rows:
            if d['quote']['category']=='stay':d['quote']['covered_activity_ids']=[activity]
        w=HunzaWorkflow(AgentPlanRequest(planning=request()),rows,lambda b,r:build(b,r),provider=FakeModel())
        self.assertEqual([p['total_minor'] for p in build(w.planning,w.aligned_records(state))['plans']],[38000,48000,58000])
        state['itinerary']['days'][0]['activity_id']='other-activity'
        self.assertEqual(build(w.planning,w.aligned_records(state))['status'],'incomplete')
    def test_auth_hunza_scope_and_client_prices(self):
        c=TestClient(app);p=body().model_dump(mode='json');headers={'Idempotency-Key':'hunza-agent-test-123456'}
        self.assertEqual(c.post('/api/real/agent-plan',json=p,headers=headers).status_code,401)
        app.dependency_overrides[signed_identity]=lambda:Identity(uid='offline-test',anonymous=False)
        try:
            self.assertEqual(c.post('/api/real/agent-plan',json=p|{'total_minor':1},headers=headers).status_code,422)
            p['planning']['trip']['destination']='Karachi'
            self.assertEqual(c.post('/api/real/agent-plan',json=p,headers=headers).status_code,422)
        finally:app.dependency_overrides.clear()

if __name__=='__main__':unittest.main()
