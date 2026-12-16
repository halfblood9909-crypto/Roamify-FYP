"""Coordinate decisions against one immutable catalog snapshot."""
from time import monotonic
from Backend.schemas.catalog import Stay, Transport, Activity
from Backend.schemas.plan import PlanV1, PlanDay
from Backend.schemas.providers import Generation
from Agents.accommodation import rank_stays
from Agents.transportation import rank_transport
from Agents.activities import dated_options
from Agents.weather import get_weather
from Agents.itinerary import validate_arrangement, deterministic_selection
from Agents.cost import cost_selection
from Agents.contracts import PlanningReport, RankExplanation


def run(trip, snapshot, forecast_provider, arranger):
    deadline = monotonic()+20
    destination = snapshot.destination(trip.destination)
    stays, routes = rank_stays(trip, destination), rank_transport(trip, destination)
    stay_pool = [r for r in stays if not trip.stay_id or r.record.id == trip.stay_id][:5]
    route_pool = [r for r in routes if not trip.transport_id or r.record.id == trip.transport_id][:5]
    destination['hotel'] = stay_pool[0].record.model_dump(mode='json', exclude_unset=True)
    destination['stay_options'] = [r.record.model_dump(mode='json', exclude_unset=True) for r in stay_pool[1:]]
    destination['transport'] = route_pool[0].record.model_dump(mode='json', exclude_unset=True)
    destination['transport_options'] = [r.record.model_dump(mode='json', exclude_unset=True) for r in route_pool[1:]]
    weather = get_weather(trip, forecast_provider)
    _, decisions = dated_options(trip, destination, weather)
    allowed_ids = {id for day in decisions for id in day.allowed_activity_ids}
    destination['activities'] = [r for r in destination['activities'] if r['id'] in allowed_ids]
    destination['activity_options'] = [r for r in destination.get('activity_options', []) if r['id'] in allowed_ids]

    def resolve(proposal):
        h, t, a = validate_arrangement(destination, proposal, decisions)
        h, t, a = Stay.model_validate(h), Transport.model_validate(t), [Activity.model_validate(r) for r in a]
        return h, t, a, cost_selection(trip, h, t, a)

    baseline = deterministic_selection(destination, decisions, cheapest=True)
    baseline_total = resolve(baseline)[3].total
    infeasible_budget = baseline_total > trip.budget
    if infeasible_budget:
        proposal, metadata = baseline, {'method':'deterministic','status':'fallback','catalog_validated':True,
            'code':'PLAN_BUDGET_BASELINE','message':'Even the lowest-cost approved sample plan exceeds this budget. Gemini was not called; the exact minimum shortfall is shown.'}
    elif monotonic() < deadline-1:
        proposal, metadata = arranger(trip, destination, weather.model_dump(mode='json', exclude_none=True),
            allowed_by_date=[day.model_dump() for day in decisions], deadline=deadline)
    else:
        proposal, metadata = None, {'method':'deterministic','status':'fallback','catalog_validated':True,
            'code':'GEMINI_TIMEOUT','message':'Planning time budget exhausted; approved deterministic choices were used.'}
    if monotonic() > deadline:
        proposal, metadata = None, {'method':'deterministic','status':'fallback','catalog_validated':True,
            'code':'GEMINI_TIMEOUT','message':'Planning time budget exhausted; approved deterministic choices were used.'}
    generation = Generation.model_validate(metadata)
    if proposal is None and generation.method == 'gemini':
        raise ValueError('Assisted generation requires an actual validated proposal.')
    proposal = proposal or deterministic_selection(destination, decisions)
    hotel, route, activities, summary = resolve(proposal)
    proposed_total = summary.total
    adjusted = summary.total > trip.budget and baseline_total < summary.total
    source = 'budget_baseline' if infeasible_budget else 'gemini' if generation.method == 'gemini' else 'deterministic'
    if adjusted:
        hotel, route, activities, summary = resolve(baseline)
        source = 'budget_baseline'
        if generation.method == 'gemini':
            generation = Generation(method='deterministic',status='fallback',catalog_validated=True,
                code='PLAN_BUDGET_BASELINE',message='The proposed AI arrangement exceeded budget; the approved lowest-cost baseline was selected instead.')
    days = [PlanDay(day=index+1, date=decision.date, activity=activity,
        note=('Arrival and check-in; leave room for local travel and rest. ' if index == 0 else 'Allow time for meals, local travel and rest. ')+decision.reason)
        for index, (activity, decision) in enumerate(zip(activities, decisions))]
    report = PlanningReport(
        ranked_stays=[RankExplanation(id=r.record.id,name=r.record.name,group_subtotal=r.subtotal,reason=r.reason) for r in stays],
        ranked_transport=[RankExplanation(id=r.record.id,name=r.record.name,group_subtotal=r.subtotal,reason=r.reason) for r in routes],
        activity_decisions=decisions, cheapest_feasible_total=baseline_total, proposed_total=proposed_total,
        budget_adjusted=adjusted, selection_source=source,
        explanation='Options rank by full-group cost, then stable ID. Explicit preferences are respected. '+
            (f'The minimum approved shortfall is PKR {baseline_total-trip.budget}.' if infeasible_budget else
             'A cheaper approved baseline replaced the over-budget proposal.' if adjusted else 'The selected arrangement passed dated eligibility and cost checks.'),
        cautions=['Demo suitability labels are catalog design assumptions, not verified supplier opening/access conditions.',
                  'Forecasts do not establish road safety. Missing dates remain uncertain.'])
    return PlanV1(catalog_revision=snapshot.revision,generation=generation,trip=trip,
        nights=(trip.end_date-trip.start_date).days,rooms=summary.rooms,hotel=hotel,transport=route,days=days,
        costs=summary.costs,total=summary.total,remaining=summary.remaining,within_budget=summary.within_budget,
        weather=weather.message,forecast=weather,planning=report,
        notice='Fictional demo inventory and estimated prices. Return transport starts in Islamabad; local transfers are excluded. No booking is connected. '+generation.message)
