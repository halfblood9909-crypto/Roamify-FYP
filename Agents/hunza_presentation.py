"""Read-only presentation adapter for the seven TravelWorkflow nodes."""
import json
from pathlib import Path
from time import monotonic
from typing import Annotated, Literal, get_args

from langgraph.graph import END
from datetime import timedelta
from Backend.schemas.weather_query import WeatherQuery
from Backend.services.weather_lookup import lookup_forecast
from pydantic import Field, model_validator
from Agents.travel_workflow import TravelWorkflow, Tool, EMPTY, AgentFailure
from Backend.schemas.trip import Contract, DestinationName

PUBLIC = Path(__file__).resolve().parents[1] / 'Frontend/public'
DEMOS = {city: json.loads((PUBLIC / f'{city.lower()}-demo.json').read_text(encoding='utf8'))
         for city in get_args(DestinationName)}
DATA = DEMOS['Hunza']
TIERS = [t['name'] for t in DATA['tiers']]


class DemoRequest(Contract):
    destination: DestinationName = 'Hunza'
    people: Annotated[int, Field(ge=1, le=20)]
    budget: Annotated[int, Field(ge=1, le=10000000)]
    start_date: str
    end_date: str

    def weather_query(self):
        return WeatherQuery(destination=self.destination, start_date=self.start_date, end_date=self.end_date)

    @model_validator(mode='after')
    def valid_dates(self):
        query = self.weather_query()
        if str((query.end_date-query.start_date).days) not in DEMOS[self.destination]['schedules']:
            raise ValueError('Choose 1–3 nights.')
        return self

    focus: Literal['heritage', 'photography', 'food', 'value'] = 'heritage'


class Order(Contract):
    ids: list[str]


class Conditions(Contract):
    settings: list[Literal['indoor','outdoor']]


class Package(Contract):
    hotel: str
    transport: str
    first: str
    second: str


class Packages(Contract):
    plans: list[Package]


class Recommendation(Contract):
    preferred: Literal['Economy','Standard','Premium','None']


def check(ok, message):
    if not ok:
        raise ValueError(message)


class HunzaPresentation(TravelWorkflow):
    # No quote store, Firestore, checkpoint recovery or reservation tools in this adapter.
    def __init__(self, body, *, provider=None, progress=None, control=None, weather_tool=None):
        self.body = body
        self.data = DEMOS[body.destination]
        self.provider = provider
        self.deadline = monotonic() + 230
        self.progress = progress or (lambda *_: None)
        self.control = control or (lambda: None)
        self.tool_progress = lambda *_: None
        self.source_stamp = self.quote_stamp = body.destination.lower() + '-demo'
        query = body.weather_query()
        self.nights = (query.end_date-query.start_date).days
        self.dates = [str(query.start_date+timedelta(days=i)) for i in range(self.nights+1)]
        self.forecast = (weather_tool or lookup_forecast)(query)
        by_date = {day['date']:day for day in self.forecast['days']}
        self.conditions = []
        for day in self.dates:
            row = by_date.get(day, {})
            self.conditions.append(dict(row, date=day, name=row.get('condition','Forecast unavailable'),
                                        indoor=row.get('code') not in (0,1,2,3)))
        self.schedule = [self.data['days'][key] if isinstance(key,int) else self.data[key]
                         for key in self.data['schedules'][str(self.nights)]]
        self.visits = [n for n,spec in enumerate(self.schedule,1) if 'indoorAlternatives' in spec]
        self.rooms = (body.people + self.data['roomCapacity']-1)//self.data['roomCapacity']

    def basic(self, state):
        return {'scenario':f'Demo rates, real forecast when available. Islamabad to {self.body.destination} return, {self.nights} nights.', 'dates':self.dates,
                'capabilities':{'demo_data':True,'booking':False,'live_weather':True}, 'tiers_in_order':TIERS, 'group_size':self.body.people,
                'group_budget_pkr':self.body.budget, 'interest':self.body.focus}

    def decide(self, role, state, name, description, evidence, model, validate):
        return self.execute(role, state, {name:Tool(description, EMPTY, lambda _:evidence)},
                            [name], model, validate, {'task':description})

    def shortlist(self, role, kind, state):
        stay = kind == 'stay'
        rows = []
        for i,t in enumerate(self.data['tiers']):
            units = (self.body.people+t['capacity']-1)//t['capacity']
            rows.append({'id':t['photo'] if stay else ['coach','hatchback','sedan'][i],
                         'name':t['hotel' if stay else 'transport'],
                         'group_pkr':self.rooms*self.nights*t['nightly'] if stay else units*t['returnRate']})
        ordered = sorted(rows,key=lambda row:row['group_pkr'])
        def validate(o):
            check(o.ids==[r['id'] for r in ordered], 'Rank all three ids by increasing group_pkr.')
        return self.decide(role,state,'compare_demo_'+kind,
            'Rank all three ids by increasing sample group cost, cheapest first. Return ids only.',
            {'options':rows[::-1]},Order,validate)

    def weather(self,state):
        visits = [self.conditions[n-1] for n in self.visits]
        def validate(o):
            check(o.settings==['indoor' if w['indoor'] else 'outdoor' for w in visits],
                  'Use outdoor for codes 0 to 3. All other or missing codes require indoor.')
        return self.decide('weather',state,'read_open_meteo_forecast',
            'Return settings for the two supplied activity dates in order. Codes 0 to 3 allow outdoor. '
            'Use indoor for every other code or unavailable forecast. Do not infer road safety.',
            {'source':self.forecast['source'],'fetched_at':self.forecast.get('fetched_at'),
             'location':self.forecast['location'],'activity_days':visits},Conditions,validate)

    def options(self,state):
        rows={}
        for i,tier in enumerate(TIERS):
            for day,setting in zip(self.visits,state['weather']['settings']):
                key=tier[0]+str(day)
                choices=self.schedule[day-1]
                rows[key]={}
                for suffix,field in [('a',setting),('b',setting+'Alternatives')]:
                    activity,rate=choices[field][i]
                    rows[key][key+suffix]={'name':activity,'pkr_per_person':rate,'setting':setting}
        return rows

    def activities(self,state):
        rows=self.options(state)
        order=' '.join(rows)
        def validate(o):
            check(len(o.ids)==6 and all(v in row for v,row in zip(o.ids,rows.values())),
                  'Choose one ID from each group in this order: '+order+'.')
        return self.decide('activities',state,'search_weather_activities',
            'Choose one ID per group matching the interest. Prefer lower fees when close to the group budget or focused on value. Return six ids ordered '+order+'.',
            {'weather':state['weather'],'groups':rows},Order,validate)

    def itinerary(self,state):
        approved=[]
        for i,tier in enumerate(TIERS):
            ids=state['activities']['ids'][2*i:2*i+2]
            approved.append({'hotel':state['accommodation']['ids'][i],'transport':state['transport']['ids'][i],
                             'first':ids[0],'second':ids[1]})
        def validate(o):
            check([p.model_dump() for p in o.plans]==approved,'Use the three approved bundles in order without swapping ids.')
        return self.decide('itinerary',state,'get_approved_options',
            'Assemble all three approved plans in order. Use supplied hotel, transport, first and second activity IDs exactly.',
            {'approved':approved},Packages,validate)

    def calculate(self,state):
        group=self.body.people
        rows=self.options(state)
        plans=[]
        for i,bundle in enumerate(state['itinerary']['plans']):
            t=next(t for t in self.data['tiers'] if t['photo']==bundle['hotel'])
            transport=self.data['tiers'][['coach','hatchback','sedan'].index(bundle['transport'])]
            units=(group+transport['capacity']-1)//transport['capacity']
            days=[]
            for day,(spec,w) in enumerate(zip(self.schedule,self.conditions),1):
                if day in self.visits:
                    choice=rows[t['name'][0]+str(day)][bundle['first' if day==self.visits[0] else 'second']]
                    activity,rate,setting=choice['name'],choice['pkr_per_person'],choice['setting'].title()
                else:
                    activity,rate=spec['indoor'][i]
                    setting='Travel'
                days.append(dict(date=self.dates[day-1] if self.dates else None,route=spec['route'],activity=activity,price=rate*group,weather=w,setting=setting))
            costs={'Hotel':self.rooms*self.nights*t['nightly'],'Return transport':units*transport['returnRate'],
                   'Local transfers':((group+2)//3)*t['localPerGroup'],'Meals':group*len(days)*t['mealsPerPersonDay'],
                   'Activities':sum(d['price'] for d in days)}
            total=sum(costs.values())
            plans.append(dict(t,rooms=self.rooms,units=units,days=days,costs=costs,total=total,balance=self.body.budget-total))
        if not plans[0]['total']<plans[1]['total']<plans[2]['total']:
            raise AgentFailure('INVALID_DEMO_ORDER')
        return plans

    def budget(self,state):
        plans=self.calculate(state)
        totals=[{k:p[k] for k in ('name','total','balance')} for p in plans]
        def validate(o):
            eligible=[p['name'] for p in plans if p['balance']>=0]
            check(o.preferred==(eligible[-1] if eligible else 'None'),'Choose the highest tier with nonnegative balance, or None.')
        return self.decide('budget',state,'calculate_demo_costs',
            'Choose the highest affordable tier with balance >= 0, or None if all exceed budget.',
            {'group_costs_pkr':totals},Recommendation,validate) | {'costing':{'plans':plans}}

    def run(self):
        graph=self.planning_graph()
        graph.add_edge('budget',END)
        state=graph.compile().invoke({'agents':[],'round':0})
        if not state['supervisor']['proceed']:
            raise AgentFailure('DEMO_NEEDS_DETAILS')
        preferred=state['budget']['preferred']
        return {'mode':'gemini_demo','plans':state['costing']['plans'],'recommended':None if preferred=='None' else preferred,
                'agents':state['agents'],'sample':True,'forecast':self.forecast}

