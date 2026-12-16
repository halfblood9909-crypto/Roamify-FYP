export function todayInPakistan(now = new Date()) {
  const parts = new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Karachi', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(now);
  const part = type => parts.find(item => item.type === type).value;
  return `${part('year')}-${part('month')}-${part('day')}`;
}
function dateValue(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return NaN;
  const stamp = Date.parse(`${value}T00:00:00Z`);
  return Number.isFinite(stamp) && new Date(stamp).toISOString().slice(0, 10) === value ? stamp : NaN;
}
export function requestFromDraft(draft) {
  return { destination: draft.destination, start_date: draft.start_date, end_date: draft.end_date, budget: Number(draft.budget), people: Number(draft.people),
    ...(draft.stay_id ? { stay_id: draft.stay_id } : {}), ...(draft.transport_id ? { transport_id: draft.transport_id } : {}) };
}
export const tripSignature = trip => JSON.stringify(requestFromDraft(trip));
export function validateTrip(draft, destinations, today = todayInPakistan()) {
  const trip = requestFromDraft(draft), errors = {};
  if (!destinations.some(item => item.name === trip.destination)) errors.destination = 'Choose an available destination.';
  const start = dateValue(trip.start_date), end = dateValue(trip.end_date);
  if (!Number.isFinite(start)) errors.start_date = 'Choose a departure date.';
  else if (trip.start_date < today) errors.start_date = 'Choose today or a future departure date.';
  if (!Number.isFinite(end)) errors.end_date = 'Choose a return date.';
  else if (Number.isFinite(start) && (end - start < 86400000 || end - start > 14 * 86400000)) errors.end_date = 'Return must be 1–14 nights after departure.';
  if (!Number.isInteger(trip.people) || trip.people < 1 || trip.people > 20) errors.people = 'Enter a whole number from 1 to 20 travellers.';
  if (!Number.isInteger(trip.budget) || trip.budget < 1 || trip.budget > 10000000) errors.budget = 'Enter a total budget from PKR 1 to 10,000,000 in whole rupees.';
  return errors;
}
export const money = amount => `PKR ${amount.toLocaleString('en-PK')}`;
export const formatDay = date => new Date(`${date}T12:00:00Z`).toLocaleDateString('en-GB', { timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'short' });
