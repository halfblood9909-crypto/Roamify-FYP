"""Distinct cost bands from one catalog/forecast; no invented price premiums."""
from itertools import product
from time import monotonic
from Backend.catalog import catalog
from Backend.weather import forecast
from Backend.gemini import arrange
from Backend.schemas.plan import PlanV1, PlanDay, to_v1
from Backend.schemas.catalog import Stay, Transport, Activity
from Backend.schemas.providers import Generation
from Agents.accommodation import rank_stays
from Agents.transportation import rank_transport
from Agents.activities import dated_options
from Agents.weather import get_weather
from Agents.itinerary import validate_arrangement
from Agents.cost import cost_selection
from Agents.contracts import PlanningReport, RankExplanation
from Backend.schemas.recommendations import RecommendationContent

TIERS = ('economy','standard','premium')


def build_recommendations(trip, *, snapshot=None, forecast_provider=None, arranger=None):
    from Backend.product_mode import require_sample
    require_sample()
    snapshot = snapshot or catalog.snapshot()
    forecast_provider, arranger = forecast_provider or forecast, arranger or arrange
    deadline = monotonic()+20
    destination = snapshot.destination(trip.destination)
    stays, routes = rank_stays(trip,destination), rank_transport(trip,destination)
    stays = [s for s in stays if not trip.stay_id or s.record.id==trip.stay_id]
    routes = [r for r in routes if not trip.transport_id or r.record.id==trip.transport_id]
    if len(stays)*len(routes)*5>5000:
        raise ValueError('Recommendation candidate limit exceeded.')
    weather = get_weather(trip,forecast_provider)
    records, decisions = dated_options(trip,destination,weather)
    activities = {a.id:a for a in records}
    # Price-ranked activity scenarios, not an exponential product of every day.
    # Includes the exact per-day minimum, preserving the valid cost baseline.
    scenarios=[]
    for position in ('low','middle','high','varied'):
        sequence=[]
        for index,day in enumerate(decisions):
            ids=sorted(day.allowed_activity_ids,key=lambda id:(activities[id].price,id))
            choice=0 if position=='low' else len(ids)//2 if position=='middle' else len(ids)-1 if position=='high' else index%len(ids)
            sequence.append(activities[ids[choice]])
        scenarios.append((sequence,None))
    # One bounded Gemini call contributes an approved activity sequence to the
    # comparison pool. Hotel/transport cost bands remain server decisions.
    ai_destination={**destination,'hotel':stays[0].record.model_dump(mode='json'),
                    'stay_options':[s.record.model_dump(mode='json') for s in stays[1:]],
                    'transport':routes[0].record.model_dump(mode='json'),
                    'transport_options':[r.record.model_dump(mode='json') for r in routes[1:]]}
    minimum=cost_selection(trip,stays[0].record,routes[0].record,scenarios[0][0]).total
    if minimum<=trip.budget:
        proposal, metadata = arranger(trip,ai_destination,weather.model_dump(mode='json',exclude_none=True),
            allowed_by_date=[d.model_dump() for d in decisions],deadline=deadline)
    else:
        proposal,metadata=None,{'method':'deterministic','status':'fallback','catalog_validated':True,
            'code':'PLAN_BUDGET_BASELINE','message':'No approved candidate fits this budget; computed alternatives show exact shortfalls.'}
    ai_generation=Generation.model_validate(metadata)
    if proposal and ai_generation.method=='gemini' and monotonic()<=deadline:
        try:
            _,_,selected=validate_arrangement(ai_destination,proposal,decisions)
            scenarios.append(([Activity.model_validate(a) for a in selected],ai_generation))
        except (ValueError,KeyError,TypeError):
            ai_generation=Generation(method='deterministic',status='fallback',catalog_validated=True,code='GEMINI_INVALID_OUTPUT',message='AI proposal failed validation; approved deterministic candidates used.')
    elif ai_generation.method=='gemini':
        ai_generation=Generation(method='deterministic',status='fallback',catalog_validated=True,code='GEMINI_TIMEOUT' if monotonic()>deadline else 'GEMINI_INVALID_OUTPUT',message='No usable AI proposal was accepted; approved deterministic candidates used.')
    # Bound work explicitly; an overlarge catalog is rejected instead of silently
    # dropping cheaper records or disguising a truncated pool as exhaustive.
    if len(stays)*len(routes)*len(scenarios)>5000:
        raise ValueError('Recommendation candidate limit exceeded.')
    candidates={}
    for stay,route,(sequence,generation) in product(stays,routes,scenarios):
        summary=cost_selection(trip,stay.record,route.record,sequence)
        signature=(stay.record.id,route.record.id,tuple(a.id for a in sequence))
        existing=candidates.get(signature)
        if existing is None or generation is not None:
            candidates[signature]=(summary,stay,route,sequence,generation)
    # One representative per distinct total; prefer genuine AI activity sequences
    # on a tie, then stable inventory IDs. No duplicate-price tier fabrication.
    by_total={}
    for signature,value in sorted(candidates.items(),key=lambda kv:(kv[1][0].total,kv[1][4] is None,kv[0])):
        by_total.setdefault(value[0].total,value)
    levels=sorted(by_total)
    affordable=[n for n in levels if n<=trip.budget]
    if len(affordable)>=3:
        totals=[affordable[0],affordable[len(affordable)//2],affordable[-1]]
    else:
        totals=(affordable+[n for n in levels if n>trip.budget])[:3]
    baseline=levels[0]
    options=[]
    for tier,total in zip(TIERS,totals):
        summary,stay,route,sequence,generation=by_total[total]
        if generation:
            generation=generation.model_copy(update={'message':'Gemini arranged the approved activity sequence; the server selected this cost band and calculated all prices.'})
        else:
            generation=ai_generation if ai_generation.method=='deterministic' else Generation(method='deterministic',status='fallback',catalog_validated=True,code='PLAN_TIER_POLICY',
                message='Approved deterministic cost-band selection. No AI generation is claimed for this option.')
        report=PlanningReport(
            ranked_stays=[RankExplanation(id=s.record.id,name=s.record.name,group_subtotal=s.subtotal,reason=s.reason) for s in stays],
            ranked_transport=[RankExplanation(id=r.record.id,name=r.record.name,group_subtotal=r.subtotal,reason=r.reason) for r in routes],
            activity_decisions=decisions,cheapest_feasible_total=baseline,proposed_total=total,budget_adjusted=False,
            selection_source='gemini' if generation.method=='gemini' else 'deterministic',
            explanation=f'{tier.title()} cost band from the approved demo candidate pool. Actual group quantities determine the total.',
            cautions=['Cost bands do not establish hotel quality or luxury.','Weather does not establish opening hours or road safety.'])
        plan=PlanV1(catalog_revision=snapshot.revision,generation=generation,trip=trip,nights=(trip.end_date-trip.start_date).days,
            rooms=summary.rooms,hotel=stay.record,transport=route.record,
            days=[PlanDay(day=i+1,date=d.date,activity=a,note=d.reason) for i,(a,d) in enumerate(zip(sequence,decisions))],
            costs=summary.costs,total=total,remaining=summary.remaining,within_budget=summary.within_budget,
            weather=weather.message,forecast=weather,planning=report,recommendation_tier=tier,
            notice='Fictional demo inventory and estimated prices. No payment or supplier booking. Local transfers and unlisted extras excluded.')
        options.append({'tier':tier,'plan':to_v1(plan)})
    content={'schema_version':1,'trip':trip.model_dump(mode='json',exclude_none=True),'catalog_revision':snapshot.revision,
            'options':options,'unavailable_tiers':list(TIERS[len(options):]),
            'notice':'Three cost bands, not verified quality levels. '+('Some alternatives exceed your budget.' if len(affordable)<3 else 'All displayed alternatives fit the group budget.')+
                (' Fewer than three distinct valid price levels are available.' if len(options)<3 else ''),
            'candidate_count':len(candidates),'policy_version':'three-cost-bands-v1','ai_proposal':ai_generation.model_dump(mode='json',exclude_none=True)}
    RecommendationContent.model_validate(content)
    return content
