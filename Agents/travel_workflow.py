"""Destination-scoped Gemini tool-using planning, orchestrated with LangGraph."""
from datetime import datetime,timezone,timedelta
import json
from time import monotonic
from typing import Annotated,Literal,TypedDict,get_args
from pydantic import Field
from langgraph.graph import StateGraph,START,END
from Backend.schemas.trip import Contract,DestinationName
from Backend.services.real_costing import RealPlanRequest,candidates
from Backend.api.real_product import real_catalog
from Backend.services.weather_lookup import lookup_forecast
from Agents.tool_runtime import Tool,EMPTY,run_agent,AgentFailure
from Backend.repositories.saved_trips import digest

Reasons=Literal['matches_preferences','source_reference_only','current_quote_available','confirmation_needed','weather_uncertain','relaxed_pace','budget_gap','alternative_needed']
class AgentPlanRequest(Contract):
    planning:RealPlanRequest
    notes:Annotated[str,Field(max_length=1000)]=''
    pace:Literal['relaxed','balanced','active']='balanced'
    avoid_strenuous:bool=False

class SupervisorDecision(Contract):
    proceed:bool
    question:Annotated[str,Field(max_length=300)]
class Selection(Contract):
    reference_ids:Annotated[list[str],Field(max_length=8)]
    quote_ids:Annotated[list[str],Field(max_length=20)]
    reason_codes:Annotated[list[Reasons],Field(max_length=5)]
class WeatherDecision(Contract):
    outlook:Literal['forecast_available','forecast_partial','forecast_unavailable']
class Day(Contract):
    date:str
    activity_id:str
    pace:Literal['relaxed','balanced','active']
class ItineraryDecision(Contract):
    hotel_id:str
    transport_id:str
    days:Annotated[list[Day],Field(min_length=2,max_length=15)]
class BudgetDecision(Contract):
    preferred_tier:Literal['','economy','standard','premium']
    request_alternative:bool
    reason_codes:Annotated[list[Reasons],Field(max_length=5)]

class State(TypedDict,total=False):
    agents:list
    supervisor:dict
    accommodation:dict
    transport:dict
    weather:dict
    activities:dict
    itinerary:dict
    budget:dict
    round:int
    status:str
    forecast:dict
    weather_checked_at:str
    source_stamp:str
    quote_stamp:str
    costing:dict

SUPPORTED_DESTINATIONS=get_args(DestinationName)

class TravelWorkflow:
    def __init__(self,request,records,cost_tool,*,provider=None,weather_tool=None,progress=None,deadline=None,control=None,tool_progress=None,records_loader=None):
        self.control=control or (lambda:None);self.tool_progress=tool_progress or (lambda *_:None);self.records_loader=records_loader
        self.request=request;self.planning=request.planning;self.records=records;self.cost_tool=cost_tool
        self.provider=provider;self.weather_tool=weather_tool or lookup_forecast;self.progress=progress or (lambda *_:None)
        self.deadline=deadline or monotonic()+240;self.forecast=None;self.costing=None;self.cost_records=[];self.cost_signature=None
        self.destination=self.planning.trip.destination
        destination=next((d for d in real_catalog() if d['name']==self.destination),None)
        if self.destination not in SUPPORTED_DESTINATIONS or destination is None:raise AgentFailure('DESTINATION_NOT_SUPPORTED')
        self.refs=destination['records']
        self.refmap={r['id']:r for r in self.refs}
        self.refresh_quotes()
        self.source_stamp=digest(self.refs)
        self.dates=[str(self.planning.trip.start_date+timedelta(days=i)) for i in range((self.planning.trip.end_date-self.planning.trip.start_date).days+1)]

    def refresh_quotes(self):
        if self.records_loader:self.records=self.records_loader()
        self.quotes=candidates(self.planning,self.records,datetime.now(timezone.utc))
        self.quote_stamp=digest([(r['quote_id'],r['revision'],r['amount_minor'],r['quote'].model_dump()) for r in self.quotes])

    def basic(self,state):
        return {'trip':self.planning.model_dump(mode='json'),'preferences':{'notes':self.request.notes,'pace':self.request.pace,'avoid_strenuous':self.request.avoid_strenuous},
            'replan_round':state.get('round',0),'previous_budget':state.get('budget'),
            'capabilities':{'source_references':True,'published_supplier_quotes':True,'live_weather':True,'live_hotel_booking_api':False,'live_transport_booking_api':False,'payments':False}}

    def execute(self,role,state,tools,required,model,validator,extra=None):
        self.control();self.progress(role,'running')
        try:
            agent=run_agent(role,{**self.basic(state),**(extra or {})},tools,required,model,validator,provider=self.provider,deadline=self.deadline,control=self.control,on_event=lambda name,status:self.tool_progress(role,name,status))
        except AgentFailure:
            self.progress(role,'failed');raise
        self.progress(role,'completed')
        return {'agents':[*state.get('agents',[]),agent],role:agent['output'],'source_stamp':self.source_stamp,'quote_stamp':self.quote_stamp}

    def supervisor(self,state):
        tools={'inspect_requirements':Tool('Inspect validated trip requirements, preferences and prior budget outcome.',EMPTY,lambda _:self.basic(state)),
            'inspect_capabilities':Tool('Discover configured sources and unavailable supplier/booking services.',EMPTY,lambda _:self.basic(state)['capabilities'])}
        def validate(o):
            if not o.proceed and not o.question.strip():raise ValueError()
        return self.execute('supervisor',state,tools,['inspect_requirements'],SupervisorDecision,validate)

    def shortlist(self,role,kind,state):
        seen_refs=set();seen_quotes=set()
        def search(_):
            fixed=self.planning.trip.stay_id if kind=='stay' else self.planning.trip.transport_id
            rows=[r for r in self.refs if r['kind']==kind and (not fixed or r['id']==fixed)];seen_refs.update(r['id'] for r in rows)
            return {'destination':self.destination,'items':rows,'availability':'unconfirmed unless a matching published quote is returned','room_capacity':None,'operating_hours':None}
        def prices(_):
            rows=[{'quote_id':r['quote_id'],'listing_id':r['quote'].listing_id,'amount_minor':r['amount_minor'],'rooms':r['quote'].rooms,'room_type':r['quote'].room_type,'origin':r['quote'].origin,'effective_until':r['quote'].effective_until()} for r in self.quotes if r['quote'].category==kind]
            seen_quotes.update(r['quote_id'] for r in rows)
            return {'destination':self.destination,'items':rows,'currency':'PKR','no_quote_means':'unknown, not free'}
        def details(args):
            if set(args)!={'reference_id'} or args['reference_id'] not in seen_refs:raise ValueError()
            return self.refmap[args['reference_id']]
        tools={'search_'+kind+'_references':Tool('Read actual source-backed '+kind+' references for '+self.destination+'.',EMPTY,search),
            'search_exact_'+kind+'_quotes':Tool('Read current published exact-group/date supplier quotes; no reference price substitutions.',EMPTY,prices),
            'inspect_reference':Tool('Inspect an already retrieved source reference.',{'type':'object','properties':{'reference_id':{'type':'string'}},'required':['reference_id'],'additionalProperties':False},details)}
        def validate(o):
            if len(o.reference_ids)!=len(set(o.reference_ids)) or not set(o.reference_ids)<=seen_refs or not set(o.quote_ids)<=seen_quotes:raise ValueError()
            for id in o.quote_ids:
                if next(r for r in self.quotes if r['quote_id']==id)['quote'].listing_id not in o.reference_ids:raise ValueError()
        return self.execute(role,state,tools,['search_'+kind+'_references','search_exact_'+kind+'_quotes'],Selection,validate)

    def weather(self,state):
        def forecast(_):
            if self.forecast is None:self.forecast=self.weather_tool(self.planning.trip)
            return self.forecast
        tools={'get_forecast':Tool('Fetch actual Open-Meteo forecast with coverage gaps; never infer road safety.',EMPTY,forecast)}
        def validate(o):
            expected='forecast_available' if self.forecast['status']=='available' else 'forecast_partial' if self.forecast['status']=='partial' else 'forecast_unavailable'
            if o.outlook!=expected:raise ValueError()
        return self.execute('weather',state,tools,['get_forecast'],WeatherDecision,validate)|{'forecast':self.forecast,'weather_checked_at':datetime.now(timezone.utc).isoformat()}

    def activities(self,state):
        seen=set()
        def search(_):
            rows=[r for r in self.refs if r['kind']=='activity'];seen.update(r['id'] for r in rows)
            return {'destination':self.destination,'items':rows,'opening_hours':None,'visit_duration':None,'access_effort':None,'admission_prices':'Only exact published quotes, otherwise unknown.'}
        tools={'search_activity_references':Tool('Read approved '+self.destination+' activity references; operational gaps stay unknown.',EMPTY,search),
            'inspect_dated_weather':Tool('Inspect already fetched actual forecast; it does not confirm site opening/safety.',EMPTY,lambda _:self.forecast)}
        def validate(o):
            if len(o.reference_ids)!=len(set(o.reference_ids)) or not set(o.reference_ids)<=seen or o.quote_ids:raise ValueError()
        return self.execute('activities',state,tools,['search_activity_references','inspect_dated_weather'],Selection,validate,
            {'weather_outlook':state['weather']})

    def itinerary(self,state):
        options={'hotel_ids':state['accommodation']['reference_ids'],'transport_ids':state['transport']['reference_ids'],
            'activity_ids':state['activities']['reference_ids'],'dates':self.dates,'forecast':self.forecast,
            'constraints':'Source references do not confirm operating hours, visit duration, travel time, accessibility or date-specific availability. No clock times can be invented.'}
        tools={'get_approved_options':Tool('Read only validated specialist shortlists and exact allowed dates.',EMPTY,lambda _:options)}
        def validate(o):
            if o.hotel_id and o.hotel_id not in options['hotel_ids']:raise ValueError()
            if o.transport_id and o.transport_id not in options['transport_ids']:raise ValueError()
            if [d.date for d in o.days]!=self.dates:raise ValueError()
            if any(d.activity_id and d.activity_id not in options['activity_ids'] for d in o.days):raise ValueError()
            if any(d.pace!=self.request.pace for d in o.days):raise ValueError()
        return self.execute('itinerary',state,tools,['get_approved_options'],ItineraryDecision,validate,{'allowed_pace':self.request.pace})

    def aligned_records(self,state):
        days=state['itinerary']['days'];by_date={d['date']:d['activity_id'] for d in days};planned={v for v in by_date.values() if v}
        out=[]
        if not planned or any(not v for v in by_date.values()):return out
        for id,d in self.records:
            q=next((r['quote'] for r in self.quotes if r['quote_id']==id),None)
            if not q:continue
            if q.category=='stay' and q.listing_id not in state['accommodation']['reference_ids']:continue
            if q.category=='transport' and q.listing_id not in state['transport']['reference_ids']:continue
            if q.category in ('stay','transport') and q.covers_activities and not planned<=set(q.covered_activity_ids):continue
            if q.category=='activity':
                if q.start_date==q.end_date:
                    if by_date.get(q.start_date)!=q.listing_id:continue
                elif not (q.full_service_confirmed and (planned<=set(q.covered_activity_ids) or planned=={q.listing_id})):continue
            out.append((id,d))
        return out

    def budget(self,state):
        def calculate(_):
            records=self.aligned_records(state)
            signature=json.dumps([(i,d['revision']) for i,d in records])
            if signature!=self.cost_signature or self.costing is None:
                self.cost_records=records;self.costing=self.cost_tool(self.planning,records);self.cost_signature=signature
            return {'status':self.costing['status'],'tiers':[{k:p[k] for k in ('tier','status','total_minor','within_budget','missing')} for p in self.costing['plans']],
                'scope':'Prices match approved hotel/transport shortlists and the proposed dated activity IDs. Package coverage without matching activity IDs is not assumed.'}
        tools={'calculate_verified_costs':Tool('Call the authoritative exact-scope calculator; Gemini never supplies prices.',EMPTY,calculate)}
        def validate(o):
            available={p['tier'] for p in self.costing['plans'] if p['status']=='available'}
            if o.preferred_tier and o.preferred_tier not in available:raise ValueError("Only an available complete tier can be preferred. Use the empty string when no complete quoted tier exists.")
            if not available and o.preferred_tier:raise ValueError()
        return self.execute('budget',state,tools,['calculate_verified_costs'],BudgetDecision,validate)|{'costing':self.costing}

    def stale_from(self,state):
        if state.get('source_stamp') and state['source_stamp']!=self.source_stamp:return 'supervisor'
        if state.get('quote_stamp') and state['quote_stamp']!=self.quote_stamp:return 'accommodation'
        if state.get('weather_checked_at'):
            observed=datetime.fromisoformat(state['weather_checked_at'])
            fetched=(state.get('forecast') or {}).get('fetched_at')
            if fetched:observed=min(observed,datetime.fromisoformat(fetched.replace('Z','+00:00')))
            ttl=900 if (state.get('forecast') or {}).get('status') in ('available','partial') else 300
            if (datetime.now(timezone.utc)-observed).total_seconds()>ttl:return 'weather'
        return None

    def rewind(self,graph,config,state,first):
        roles=['supervisor','accommodation','transport','weather','activities','itinerary','budget']
        index=roles.index(first);invalid=roles[index:]
        updates={r:None for r in invalid}
        updates.update(agents=[a for a in state.get('agents',[]) if a['role'] not in invalid],costing=None,
            source_stamp=self.source_stamp,quote_stamp=self.quote_stamp)
        if 'weather' in invalid:updates.update(forecast=None,weather_checked_at=None);self.forecast=None
        self.costing=None;self.cost_signature=None
        self.progress(first,'refreshing')
        graph.update_state(config,updates,as_node=roles[index-1] if index else '__start__')

    def planning_graph(self):
        graph=StateGraph(State)
        graph.add_node('supervisor',self.supervisor)
        graph.add_node('accommodation',lambda s:self.shortlist('accommodation','stay',s))
        graph.add_node('transport',lambda s:self.shortlist('transport','transport',s))
        graph.add_node('weather',self.weather);graph.add_node('activities',self.activities);graph.add_node('itinerary',self.itinerary);graph.add_node('budget',self.budget)
        graph.add_edge(START,'supervisor')
        graph.add_conditional_edges('supervisor',lambda s:'accommodation' if s['supervisor']['proceed'] else END)
        for a,b in [('accommodation','transport'),('transport','weather'),('weather','activities'),('activities','itinerary'),('itinerary','budget')]:graph.add_edge(a,b)
        return graph

    def run(self,*,checkpointer=None,thread_id=None):
        graph=self.planning_graph()
        def after_budget(s):
            complete=[p for p in s['costing']['plans'] if p['status']=='available']
            if s['budget']['request_alternative'] and complete and all(not p['within_budget'] for p in complete) and s.get('round',0)<1:
                return 'replan'
            return END
        graph.add_node('replan',lambda s:{'round':s.get('round',0)+1})
        graph.add_conditional_edges('budget',after_budget);graph.add_edge('replan','supervisor')
        compiled=graph.compile(checkpointer=checkpointer);self.graph=compiled
        config={'recursion_limit':30,'configurable':{'thread_id':thread_id or 'offline'}}
        durable={'durability':'sync'} if checkpointer else {}
        snapshot=compiled.get_state(config) if checkpointer else None
        if snapshot and snapshot.values:
            values=snapshot.values;self.forecast=values.get('forecast')
            rewind=self.stale_from(values)
            if rewind:
                self.rewind(compiled,config,values,rewind)
            state=compiled.invoke(None,config,**durable)
        else:state=compiled.invoke({'agents':[],'round':0},config,**durable)
        # A recovered completed graph can still contain an old quote/forecast.
        # Refresh and invalidate dependent decisions before publishing anything.
        self.refresh_quotes()
        rewind=self.stale_from(state)
        if rewind:
            if not checkpointer:raise AgentFailure('AGENT_QUOTES_CHANGED')
            self.rewind(compiled,config,state,rewind)
            state=compiled.invoke(None,config,**durable)
            self.refresh_quotes()
            if self.stale_from(state):raise AgentFailure('AGENT_QUOTES_CHANGED')
        self.control()

        if not state['supervisor']['proceed']:
            return {'destination':self.destination,'status':'needs_details','question':state['supervisor']['question'],'agents':state['agents'],'costing':None,'itinerary':None}
        # Revalidate the canonical calculator snapshot once more after all AI calls.
        costing=self.cost_tool(self.planning,self.aligned_records(state))
        days=[]
        for day in state['itinerary']['days']:
            ref=self.refmap.get(day['activity_id'])
            days.append({**day,'activity_name':ref['name'] if ref else None,'source_url':ref['source_url'] if ref else None,
                'opening_hours':None,'visit_duration_minutes':None,'travel_time_minutes':None,'availability':'not_confirmed'})
        return {'destination':self.destination,'status':'completed_provisional','agents':state['agents'],'replan_rounds':state.get('round',0),
            'itinerary':{'days':days,'hotel_reference_id':state['itinerary']['hotel_id'],'transport_reference_id':state['itinerary']['transport_id'],
                'status':'source_validated_provisional','notice':'Only IDs, dates, stated pace and quote-cost alignment are validated. Opening hours, effort/access, travel durations and date-specific site access still need confirmation.'},
            'references':self.refs,'forecast':self.forecast,'costing':costing,'budget_decision':state['budget'],
            'notice':'Real Gemini function-calling agents; no supplier API booking, reservation or payment was executed. Named itinerary activities must match priced activity quotes/package coverage before a full total is shown.'}
