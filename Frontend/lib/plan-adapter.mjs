import { ApiError } from './api.mjs';
import {tripSignature} from './trip.mjs';
export function adaptRecommendations(data){
  const tiers=['economy','standard','premium'];
  if(!data||!data.trip||typeof data.catalog_revision!=='string'||!data.catalog_revision||data.schema_version!==1||data.policy_version!=='three-cost-bands-v1'||!/^[a-f0-9]{32}$/.test(data.recommendation_set_id)||!/^[a-f0-9]{64}$/.test(data.revision)
    ||!Array.isArray(data.options)||data.options.length<1||data.options.length>3||typeof data.notice!=='string'
    ||!Array.isArray(data.unavailable_tiers)||JSON.stringify(data.unavailable_tiers)!==JSON.stringify(tiers.slice(data.options.length)))throw new ApiError('The comparison could not be verified. Please retry.');
  const options=data.options.map((o,i)=>{
    const result=adaptResult(o);
    if(!result.plan.forecast||!result.plan.generation||o.tier!==tiers[i]||result.plan.recommendation_tier!==o.tier||tripSignature(result.plan.trip)!==tripSignature(data.trip)
      ||result.plan.catalog_revision!==data.catalog_revision||result.plan.total<=(data.options[i-1]?.plan.total??-1)
      ||JSON.stringify(result.plan.forecast)!==JSON.stringify(data.options[0].plan.forecast))throw new ApiError('The alternatives do not form a consistent comparison.');
    return {...result,tier:o.tier};
  });
  if(new Set(options.map(o=>o.result_id)).size!==options.length)throw new ApiError('Duplicate plan references were rejected.');
  return {...data,options};
}
export function adaptResult(data) {
  if(!data || !/^[a-f0-9]{32}$/.test(data.result_id) || !/^[a-f0-9]{64}$/.test(data.revision) || typeof data.created_at!=='string') throw new ApiError('The server trip reference could not be verified.');
  return {...data,plan:adaptPlan(data.plan)};
}
export function adaptDestinations(data) {
  if (!Array.isArray(data) || data.some(item => !item || typeof item.name !== 'string' || typeof item.region !== 'string')) throw new ApiError('Destination information is incomplete. Please retry.');
  return data.map(({ name, region }) => ({ name, region }));
}
export function adaptInventory(data) {
  adaptDestinations(data);
  const amount = value => Number.isSafeInteger(value) && value >= 0;
  const validStay = r => typeof r?.id === 'string' && typeof r.name === 'string' && amount(r.nightly_price) && Number.isSafeInteger(r.room_capacity) && r.room_capacity > 0;
  const validRoute = r => typeof r?.id === 'string' && typeof r.name === 'string' && amount(r.return_price);
  const validActivity = r => typeof r?.id === 'string' && typeof r.name === 'string' && amount(r.price);
  const validReview = r => {
    try {
      const p = r.provenance, url = new URL(p.source_url);
      return r.planning_eligible === false && typeof r.id === 'string' && typeof r.name === 'string'
        && (r.advertised_price === null || amount(r.advertised_price)) && p.source_type === 'curated'
        && url.protocol === 'https:' && !url.username && !url.password && typeof p.price_basis === 'string'
        && Array.isArray(p.limitations) && p.limitations.length > 0 && p.limitations.every(note => typeof note === 'string');
    } catch { return false; }
  };
  const optionArrays = data.every(item => ['stay_options', 'transport_options', 'activity_options', 'reviewed_stays', 'reviewed_transport', 'reviewed_activities'].every(key => item[key] === undefined
    || (Array.isArray(item[key]) && item[key].every(key === 'stay_options' ? validStay : key === 'transport_options' ? validRoute : key === 'activity_options' ? validActivity : validReview))));
  if (!optionArrays) throw new ApiError('Travel option evidence or pricing is incomplete. Please retry.');
  if (data.some(item => typeof item.hotel?.name !== 'string' || !amount(item.hotel.nightly_price)
    || !Number.isInteger(item.hotel.room_capacity) || item.hotel.room_capacity < 1
    || typeof item.transport?.name !== 'string' || !amount(item.transport.return_price)
    || !Array.isArray(item.activities) || item.activities.some(activity => typeof activity.name !== 'string' || !amount(activity.price)))) {
    throw new ApiError('Travel catalog information is incomplete. Please retry.');
  }
  return data;
}
// Validate the response, then display server prices without rebuilding them.
export function adaptPlan(data) {
  const amount = value => Number.isSafeInteger(value) && value >= 0;
  const valid = data && data.trip && typeof data.trip.destination === 'string'
    && typeof data.trip.start_date === 'string' && typeof data.trip.end_date === 'string'
    && Number.isInteger(data.trip.people) && data.trip.people > 0 && amount(data.trip.budget)
    && Number.isInteger(data.nights) && data.nights > 0 && Number.isInteger(data.rooms) && data.rooms > 0
    && typeof data.hotel?.name === 'string' && amount(data.hotel.nightly_price)
    && (!data.trip.stay_id || data.trip.stay_id === data.hotel.id)
    && (!data.trip.transport_id || data.trip.transport_id === data.transport?.id)
    && typeof data.transport?.name === 'string' && amount(data.transport.return_price)
    && Array.isArray(data.days) && data.days.length > 0 && data.days.every(day => Number.isInteger(day.day)
      && /^\d{4}-\d{2}-\d{2}$/.test(day.date) && typeof day.activity?.name === 'string'
      && amount(day.activity.price) && typeof day.note === 'string')
    && ['accommodation', 'transport', 'activities', 'meals'].every(key => amount(data.costs?.[key]))
    && amount(data.total) && Number.isSafeInteger(data.remaining) && typeof data.within_budget === 'boolean'
    && data.mode === 'sample' && typeof data.weather === 'string' && typeof data.notice === 'string';
  if (!valid) throw new ApiError('The service returned an incomplete itinerary. Please retry; no missing travel options have been invented.');
  if (data.planning != null) adaptPlanning(data.planning, data);
  if (data.forecast !== undefined) adaptForecast(data.forecast, data.days.map(day => day.date));
  if (data.generation !== undefined && (!data.generation || !['gemini', 'deterministic'].includes(data.generation.method)
    || typeof data.generation.message !== 'string' || data.generation.catalog_validated !== true)) {
    throw new ApiError('The itinerary generation details could not be verified. Please retry.');
  }
  return data;
}

export function adaptPlanning(p, plan) {
  const amount = v => Number.isSafeInteger(v) && v >= 0;
  const rank = rows => Array.isArray(rows) && rows.length > 0 && rows.every(r => typeof r.id === 'string'
    && typeof r.name === 'string' && amount(r.group_subtotal) && typeof r.reason === 'string');
  if (!p || p.policy_version !== 'weather-options-v1' || !rank(p.ranked_stays) || !rank(p.ranked_transport)
    || !amount(p.cheapest_feasible_total) || p.cheapest_feasible_total > plan.total || !amount(p.proposed_total)
    || typeof p.budget_adjusted !== 'boolean' || !['gemini','deterministic','budget_baseline'].includes(p.selection_source)
    || typeof p.explanation !== 'string' || !Array.isArray(p.cautions) || p.cautions.some(t => typeof t !== 'string')
    || !Array.isArray(p.activity_decisions) || p.activity_decisions.length !== plan.days.length
    || p.activity_decisions.some((d,i) => d.date !== plan.days[i].date || typeof d.restricted !== 'boolean'
      || typeof d.reason !== 'string' || !Array.isArray(d.allowed_activity_ids) || !d.allowed_activity_ids.includes(plan.days[i].activity.id))
    || !p.ranked_stays.some(r => r.id === plan.hotel.id && r.group_subtotal === plan.costs.accommodation)
    || !p.ranked_transport.some(r => r.id === plan.transport.id && r.group_subtotal === plan.costs.transport)) {
    throw new ApiError('The planning decisions could not be verified. Please retry.');
  }
  return p;
}

export function adaptForecast(data, dates) {
    const f = data;
    const tripDates = new Set(dates);
    const finite = value => typeof value === 'number' && Number.isFinite(value);
    const forecastValid = f && ['available', 'partial', 'unavailable', 'outside_forecast_range'].includes(f.status)
      && typeof f.message === 'string' && typeof f.location === 'string'
      && (f.fetched_at === null || (typeof f.fetched_at === 'string' && Number.isFinite(Date.parse(f.fetched_at))))
      && Array.isArray(f.missing_dates) && f.missing_dates.every(date => tripDates.has(date))
      && Array.isArray(f.days) && f.days.every(day => tripDates.has(day.date) && typeof day.condition === 'string'
        && finite(day.low_c) && finite(day.high_c) && day.low_c <= day.high_c
        && (day.precipitation_probability === null || (finite(day.precipitation_probability) && day.precipitation_probability >= 0 && day.precipitation_probability <= 100)))
      && new Set([...f.days.map(day => day.date), ...f.missing_dates]).size === tripDates.size
      && f.days.length + f.missing_dates.length === tripDates.size
      && ((f.status === 'available' && f.missing_dates.length === 0 && f.days.length > 0)
        || (f.status === 'partial' && f.missing_dates.length > 0 && f.days.length > 0)
        || (['unavailable', 'outside_forecast_range'].includes(f.status) && f.days.length === 0));
    if (!forecastValid) throw new ApiError('The service returned incomplete weather information. Please retry.');
  return data;
}
