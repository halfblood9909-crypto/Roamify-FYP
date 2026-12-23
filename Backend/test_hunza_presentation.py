"""No live network calls. Exercise the same LangGraph runtime with tool fixtures."""
import unittest
from datetime import timedelta
from unittest.mock import patch
from Backend.clock import today_in_pakistan
from Backend.weather import condition
from pydantic import ValidationError
from Agents.hunza_presentation import DemoRequest, HunzaPresentation
from Agents.tool_runtime import AgentFailure


def fixture(role, instructions, contents, declarations, allowed, timeout):
    name = allowed[0]
    args = {}
    if name.startswith('submit_'):
        evidence = contents[-1]['parts'][0]['functionResponse']['response']
        if role == 'supervisor':
            args = {'proceed':True,'question':''}
        elif role in ('accommodation','transport'):
            args = {'ids':[r['id'] for r in sorted(evidence['options'],key=lambda r:r['group_pkr'])]}
        elif role == 'weather':
            args = {'settings':['indoor' if w['indoor'] else 'outdoor'
                                for w in evidence['activity_days']]}
        elif role == 'activities':
            args = {'ids':[next(iter(row)) for row in evidence['groups'].values()]}
        elif role == 'itinerary':
            args = {'plans':evidence['approved']}
        elif role == 'budget':
            fits = [p['name'] for p in evidence['group_costs_pkr'] if p['balance']>=0]
            args = {'preferred':fits[-1] if fits else 'None'}
    return {'role':'model','parts':[{'functionCall':{'name':name,'args':args}}]}


class PresentationTests(unittest.TestCase):
    def setUp(self):
        self.start=today_in_pakistan()
        self.codes=[2,0,63,0]
        self.body=self.request(2,120000)
        mock=patch('Agents.hunza_presentation.lookup_forecast',side_effect=self.forecast)
        self.lookup=mock.start()
        self.addCleanup(mock.stop)

    def request(self,people,budget,nights=3):
        return DemoRequest(people=people,budget=budget,start_date=str(self.start),
                           end_date=str(self.start+timedelta(days=nights)))

    def forecast(self,query):
        return {'source':'Open-Meteo','location':query.destination,'days':[
            {'date':str(self.start+timedelta(days=i)), 'condition':condition(code),'code':code}
            for i,code in enumerate(self.codes) if code is not None and
            self.start+timedelta(days=i)<=query.end_date]}

    def test_destination_tools(self):
        for city,hotel in [('Skardu','FiveStar'),('Murree','Queenstown'),
                           ('Swat','Swat Hotel'),('Lahore','Hotel One')]:
            for nights in (1,2,3):
                with self.subTest(city=city,nights=nights):
                    self.codes=[0,63,0,0]
                    body=DemoRequest(**(self.request(5,120000,nights).model_dump() | {'destination':city}))
                    workflow=HunzaPresentation(body,provider=fixture)
                    self.assertIn(city,workflow.basic({})['scenario'])
                    result=workflow.run()
                    self.assertEqual(self.lookup.call_args.args[0].destination,city)
                    self.assertEqual(len(result['agents']),7)
                    plans=result['plans']
                    self.assertIn(hotel,plans[0]['hotel'])
                    self.assertEqual([p['name'] for p in plans],['Economy','Standard','Premium'])
                    self.assertLess(plans[0]['total'],plans[1]['total'])
                    self.assertLess(plans[1]['total'],plans[2]['total'])
                    for plan in plans:
                        self.assertIn(city,plan['days'][0]['route'])
                        self.assertIn(city,plan['days'][-1]['route'])
                        self.assertNotIn('Hunza',str(plan))
                        self.assertEqual(plan['total'],sum(plan['costs'].values()))
                        self.assertEqual(plan['balance'],body.budget-plan['total'])
                        self.assertCountEqual([d['setting'] for d in plan['days'] if d['setting']!='Travel'],
                                              ['Indoor','Outdoor'])

    def test_tiers(self):
        self.assertEqual(self.body.weather_query().destination,'Hunza')
        result = HunzaPresentation(self.body,provider=fixture).run()
        self.assertEqual(len(result['agents']),7)
        self.assertEqual([p['total'] for p in result['plans']],[58000,111600,207000])
        self.assertEqual(result['recommended'],'Standard')
        self.assertTrue(result['sample'])

    def test_weather_and_rooms(self):
        self.codes=[0,71,2,45]
        body = self.request(5,100)
        result = HunzaPresentation(body,provider=fixture).run()
        self.assertIsNone(result['recommended'])
        for p in result['plans']:
            self.assertEqual(p['rooms'],3)
            self.assertEqual(p['days'][1]['setting'],'Indoor')
            self.assertEqual(p['days'][2]['setting'],'Outdoor')
            self.assertEqual(sum(p['costs'].values()),p['total'])

    def test_planner_dates_drive_costs_and_visits(self):
        for nights in (1,2,3):
            body = self.request(2,200000,nights)
            result = HunzaPresentation(body,provider=fixture).run()
            for p in result['plans']:
                self.assertEqual(len(p['days']),nights+1)
                self.assertEqual(p['days'][-1]['date'],body.end_date)
                self.assertEqual(p['costs']['Hotel'],p['nightly']*nights)
                self.assertEqual(p['costs']['Meals'],p['mealsPerPersonDay']*2*(nights+1))
                self.assertEqual(sum(d['setting']!='Travel' for d in p['days']),2)

    def test_incorrect_weather_and_invented_ids_are_rejected(self):
        for bad, answer in [('weather',{'settings':['outdoor','outdoor']}),('activities',{'ids':['unknown']*6}),
                            ('budget',{'preferred':'Premium'}),('itinerary',{'plans':[]})]:
            def invalid(role,*args):
                allowed=args[-2]
                if role==bad and allowed==['submit_'+bad]:
                    return {'role':'model','parts':[{'functionCall':{'name':allowed[0],'args':answer}}]}
                return fixture(role,*args)
            with self.subTest(bad=bad), self.assertRaises(AgentFailure):
                HunzaPresentation(self.body,provider=invalid).run()

    def test_missing_days_never_get_made_up_weather(self):
        self.codes=[None,None,95,3]
        result=HunzaPresentation(self.body,provider=fixture).run()
        for plan in result['plans']:
            self.assertNotIn('code',plan['days'][1]['weather'])
            self.assertEqual(plan['days'][1]['setting'],'Indoor')
            self.assertEqual(plan['days'][2]['setting'],'Indoor')
        self.lookup.assert_called_once_with(self.body.weather_query())

    def test_all_group_sizes(self):
        for people in range(1,21):
            result=HunzaPresentation(self.request(people,10000000),provider=fixture).run()
            self.assertEqual(result['recommended'],'Premium')
            for plan in result['plans']:
                self.assertEqual(plan['rooms'],(people+1)//2)
                self.assertEqual(plan['costs']['Meals'],people*4*plan['mealsPerPersonDay'])
                self.assertEqual(plan['balance'],10000000-plan['total'])

    def test_no_client_prices_or_unknown_weather(self):
        for extra in [{'total':1},{'codes':[0,0,0,0]},{'end_date':str(self.start)},{'people':21},{'people':0}]:
            with self.assertRaises(ValidationError):
                DemoRequest.model_validate(self.body.model_dump()|extra)
