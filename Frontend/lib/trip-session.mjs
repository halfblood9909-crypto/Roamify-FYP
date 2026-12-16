import { adaptPlan } from './plan-adapter.mjs';
export const TRIP_SESSION_KEY = 'roamify-trip-preview-v1';
export function readTripSession(storage) {
  try {
    const value = JSON.parse(storage.getItem(TRIP_SESSION_KEY));
    if (value?.version !== 1 || !value.draft || !['destination', 'start_date', 'end_date', 'people', 'budget'].every(key => typeof value.draft[key] === 'string')) return null;
    if(value.resultRef&&(!/^[a-f0-9]{32}$/.test(value.resultRef.id)||!/^[a-f0-9]{64}$/.test(value.resultRef.revision)||typeof value.resultRef.ownerUid!=='string')) return null;
    const options = Object.fromEntries(['stay_id', 'transport_id'].filter(key => typeof value.draft[key] === 'string' && /^[a-z][a-z0-9-]{0,99}$/.test(value.draft[key])).map(key => [key, value.draft[key]]));
    return { draft: { ...Object.fromEntries(['destination', 'start_date', 'end_date', 'people', 'budget'].map(key => [key, value.draft[key]])), ...options },
      plan: value.plan ? adaptPlan(value.plan) : null, needsRefresh: value.needsRefresh === true,
      ...(value.comparisonRef&&/^[a-f0-9]{32}$/.test(value.comparisonRef.id)&&typeof value.comparisonRef.ownerUid==='string'?{comparisonRef:value.comparisonRef}:{}),
      ...(value.resultRef && /^[a-f0-9]{32}$/.test(value.resultRef.id) && /^[a-f0-9]{64}$/.test(value.resultRef.revision) && typeof value.resultRef.ownerUid==='string'
        ? {resultRef:value.resultRef} : {}) };
  } catch { return null; }
}
export function writeTripSession(storage, value) {
  try { storage.setItem(TRIP_SESSION_KEY, JSON.stringify({ version: 1, ...value })); } catch { /* Storage is optional. */ }
}
