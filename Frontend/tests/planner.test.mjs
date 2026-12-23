import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, mkdirSync, writeFileSync, cpSync } from 'node:fs';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { Window } from 'happy-dom';
import { act } from 'react';
import { validateTrip, todayInPakistan, tripSignature } from '../lib/trip.mjs';
import { adaptPlan, adaptDestinations, adaptInventory, adaptRecommendations } from '../lib/plan-adapter.mjs';
import { normalizeApiError, getDestinations, fetchPrivatePdf } from '../lib/api.mjs';
import { TRIP_SESSION_KEY, readTripSession, writeTripSession } from '../lib/trip-session.mjs';
import { modules } from '../lib/modules.mjs';

// Use Next's installed compiler to exercise the real React components in a DOM.
// This tests behavior, not browser layout, and needs no additional transpiler.
const require = createRequire(import.meta.url);
const { transform, loadBindings } = require('next/dist/build/swc');
await loadBindings();
const base = fileURLToPath(new URL('..', import.meta.url));
mkdirSync(`${base}/.test-build/components`, { recursive: true });
cpSync(`${base}/lib`, `${base}/.test-build/lib`, { recursive: true });
// Node-only DOM tests do not need CSS rendering; stub local CSS module imports.
for (const name of readdirSync(`${base}/components`).filter(name => name.endsWith('.module.css'))) {
  writeFileSync(`${base}/.test-build/components/${name}`, 'module.exports = new Proxy({}, { get: (_, key) => key === "__esModule" ? false : String(key) });');
}
for (const name of readdirSync(`${base}/components`).filter(name => name.endsWith('.js'))) {
  const result = await transform(readFileSync(`${base}/components/${name}`, 'utf8'), {
    filename: name, jsc: { parser: { syntax: 'ecmascript', jsx: true }, target: 'es2022', transform: { react: { runtime: 'automatic' } } }, module: { type: 'commonjs' },
  });
  writeFileSync(`${base}/.test-build/components/${name}`, result.code);
}
const window = new Window({ url: 'http://localhost:3000' });
Object.assign(globalThis, { window, self: window, document: window.document, localStorage: window.localStorage, HTMLElement: window.HTMLElement, IS_REACT_ACT_ENVIRONMENT: true });
Object.defineProperty(globalThis, 'navigator', { value: window.navigator, configurable: true });
const { createRoot } = require('react-dom/client');
const TravelPlanner = require(`${base}/.test-build/components/travel-planner.js`).default;
const ModulePage = require(`${base}/.test-build/components/module-page.js`).default;
const { TripProvider } = require(`${base}/.test-build/components/trip-provider.js`);
const { AuthContext } = require(`${base}/.test-build/components/auth-provider.js`);
const React = require('react');
const catalog = JSON.parse(readFileSync(new URL('../../Data/destinations.json', import.meta.url), 'utf8'));
const $ = id => document.getElementById(id);
const addDays = (date, days) => new Date(Date.parse(`${date}T12:00:00Z`) + days * 86400000).toISOString().slice(0, 10);
const start = addDays(todayInPakistan(), 7), end = addDays(start, 2);
const valid = { destination: 'Hunza', start_date: start, end_date: end, people: '3', budget: '80000' };
const response = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } });
function sample(trip) {
  const d = catalog.find(item => item.name === trip.destination);
  return { trip, nights: 2, rooms: 2, hotel: d.hotel, transport: d.transport,
    days: d.activities.map((activity, index) => ({ day: index + 1, date: addDays(trip.start_date, index), activity, note: 'Service-provided daily note.' })),
    costs: { accommodation: 26000, transport: 30000, activities: 10500, meals: 13500 },
    total: 80000, remaining: trip.budget - 80000, within_budget: trip.budget >= 80000,
    mode: 'sample', weather: 'Live weather is not connected yet.', notice: 'Fictional demo accommodation. No booking is connected.',
  };
}
let root, container, requests, planHandler, catalogHandler, weatherHandler;
async function mount() {
  requests = [];
  planHandler = async trip => response(sample(trip));
  catalogHandler ??= async () => response(catalog);
  globalThis.fetch = async (url, options) => {
    requests.push({ url, ...options });
    if (url.startsWith('/api/weather?')) return weatherHandler(url, options);
    return url === '/api/destinations' ? catalogHandler() : planHandler(JSON.parse(options.body), options.signal);
  };
  container = document.createElement('div'); document.body.append(container); root = createRoot(container);
  await act(async () => { root.render(React.createElement(TravelPlanner)); });
}
async function unmount() { await act(async () => root.unmount()); container.remove(); catalogHandler = null; }
async function fill(name, value) {
  await act(async () => {
    const element = $(name);
    const prototype = element.tagName === 'SELECT' ? window.HTMLSelectElement.prototype : window.HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(prototype, 'value').set.call(element, value);
    element.dispatchEvent(new window.Event(element.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true }));
  });
}
async function brief() { for (const [field, value] of Object.entries(valid)) await fill(field, value); }
async function submit() { await act(async () => { $('trip-form').dispatchEvent(new window.Event('submit', { bubbles: true, cancelable: true })); }); }
const button = text => [...container.querySelectorAll('button')].find(item => item.textContent.includes(text));

test('validation handles real dates, limits, whole-group input and Pakistan date boundary', () => {
  assert.deepEqual(validateTrip(valid, catalog), {});
  for (const change of [{ end_date: start }, { end_date: addDays(start, 15) }, { people: '2.5' }, { budget: '0' }, { budget: '10000001' }, { destination: 'Unknown' }, { start_date: '2026-02-30' }]) assert(Object.keys(validateTrip({ ...valid, ...change }, catalog)).length);
  assert.deepEqual(validateTrip({ ...valid, end_date: addDays(start, 14) }, catalog), {});
  assert.equal(todayInPakistan(new Date('2026-10-25T20:00:00Z')), '2026-10-26');
  assert.equal(tripSignature(valid), tripSignature({ ...valid, people: 3, budget: 80000 }));
});
test('adapters reject incomplete travel data and error mapping links API fields', () => {
  assert.throws(() => adaptDestinations({ items: catalog }));
  assert.throws(() => adaptPlan({ ...sample({ ...valid, people: 3, budget: 80000 }), hotel: null }));
  assert.throws(() => adaptPlan(sample({ ...valid, people: 3, budget: 80000, stay_id: 'hunza-stay-02' })), /incomplete itinerary/);
  assert.deepEqual(normalizeApiError(422, { detail: [{ loc: ['body', 'budget'], msg: 'Whole rupees required' }] }).fields, { budget: 'Whole rupees required' });
});
test('real form loads API choices, submits typed input, renders server totals and marks edited result stale', async () => {
  await mount(); await brief();
  planHandler = async trip => response({ ...sample(trip), total: 77777, remaining: 2223 });
  await submit();
  assert.equal($('result-title').textContent, 'Notes from Hunza.');
  assert.match(container.querySelector('.estimate').textContent, /77,777/); // Display server value; never recompute locally.
  assert.equal(container.querySelectorAll('.day').length, 3);
  assert.equal(JSON.parse(requests.find(item => item.url === '/api/plan').body).people, 3);
  assert.equal(document.activeElement, $('result-title'));
  assert(!button('Print itinerary').disabled);
  await fill('budget', '10000');
  assert.match(container.querySelector('.stale').textContent, /Previous itinerary/);
  assert(button('Print itinerary').disabled);
  assert(!button('Save preview')); assert(!button('Confirm demo'));
  await unmount();
});
test('invalid dates focus summary, preserve values and recover after correction', async () => {
  await mount(); await brief(); await fill('end_date', start); await submit();
  assert.equal($('end_date').getAttribute('aria-invalid'), 'true');
  assert.equal(document.activeElement, container.querySelector('.error-summary'));
  assert.equal(requests.filter(item => item.url === '/api/plan').length, 0);
  await fill('end_date', end); await submit();
  assert.equal($('result-title').textContent, 'Notes from Hunza.');
  await unmount();
});
test('an input edit cancels the old request and a late response cannot overwrite a new trip', async () => {
  await mount(); await brief();
  let resolveOld, oldTrip, oldSignal;
  planHandler = (trip, signal) => { oldTrip = trip; oldSignal = signal; return new Promise(resolve => { resolveOld = resolve; }); };
  await submit(); await submit();
  assert.equal(requests.filter(item => item.url === '/api/plan').length, 1);
  await fill('destination', 'Skardu'); assert(oldSignal.aborted);
  planHandler = async trip => response(sample(trip)); await submit();
  await act(async () => resolveOld(response(sample(oldTrip))));
  assert.equal($('result-title').textContent, 'Notes from Skardu.');
  assert(!container.querySelector('.stale'));
  await unmount();
});
test('refresh failure keeps previous result stale and server field errors remain recoverable', async () => {
  await mount(); await brief(); await submit();
  planHandler = async () => response({ detail: 'private stack trace must not be exposed' }, 503);
  await submit();
  assert($('result-title')); assert(container.querySelector('.stale')); assert(button('Print itinerary').disabled);
  assert.match(container.querySelector('.request-error').textContent, /temporarily unavailable/);
  assert(!container.textContent.includes('private stack trace'));
  planHandler = async () => response({ detail: [{ loc: ['body', 'budget'], msg: 'Try a different budget' }] }, 422);
  await submit(); assert.equal($('budget').getAttribute('aria-invalid'), 'true'); assert.equal($('budget').value, '80000');
  await fill('budget', '10000'); planHandler = async trip => response(sample(trip)); await submit();
  assert.match(container.querySelector('.budget-state').textContent, /over your budget/);
  assert(!container.querySelector('.stale'));
  await unmount();
});
test('explicit cancellation preserves the brief and ignores a late result', async () => {
  await mount(); await brief();
  let resolve, submitted, signal;
  planHandler = (trip, currentSignal) => { submitted = trip; signal = currentSignal; return new Promise(done => { resolve = done; }); };
  await submit();
  await act(async () => button('Cancel request').click());
  assert(signal.aborted); assert.equal($('start_date').value, start); assert(!button('Cancel request'));
  await act(async () => resolve(response(sample(submitted))));
  assert(!$('result-title'));
  await unmount();
});
test('catalog failure allows retry without losing draft and explicit theme choice persists', async () => {
  catalogHandler = async () => response({}, 503); await mount();
  await fill('start_date', start);
  assert(button('Build my trip').disabled);
  catalogHandler = async () => response(catalog);
  await act(async () => button('Retry connection').click());
  assert.equal($('destination').options.length, 5); assert.equal($('start_date').value, start);
  await fill('appearance', 'dark');
  assert.equal(document.documentElement.dataset.theme, 'dark'); assert.equal(localStorageValue(), 'dark');
  await unmount();
});
function localStorageValue() { return window.localStorage.getItem('roamify-theme'); }
test('non-JSON service errors are readable and do not expose response bodies', async () => {
  globalThis.fetch = async () => new Response('<html>proxy details</html>', { status: 502 });
  await assert.rejects(getDestinations(), /unreadable response/);
});
test('system theme follows OS changes while an explicit choice takes precedence', async () => {
  window.localStorage.removeItem('roamify-theme');
  const original = window.matchMedia;
  const query = new window.EventTarget(); query.matches = false;
  window.matchMedia = () => query;
  await mount(); assert.equal(document.documentElement.dataset.theme, 'light');
  await act(async () => { query.matches = true; query.dispatchEvent(new window.Event('change')); });
  assert.equal(document.documentElement.dataset.theme, 'dark');
  await fill('appearance', 'light');
  await act(async () => query.dispatchEvent(new window.Event('change')));
  assert.equal(document.documentElement.dataset.theme, 'light');
  await unmount(); window.matchMedia = original;
});

function forecastFixture(trip, status = 'available') {
  const dates = [trip.start_date, addDays(trip.start_date, 1), trip.end_date];
  const available = status === 'available' ? dates : status === 'partial' ? dates.slice(0, 1) : [];
  return { status, location: 'Karimabad / Hunza', message: status === 'available' ? 'Daily forecast for your trip dates.' : 'Forecast unavailable for some dates.',
    fetched_at: available.length ? '2026-10-26T10:00:00Z' : null,
    missing_dates: dates.filter(date => !available.includes(date)),
    days: available.map(date => ({ date, condition: 'Rain / showers', code: 61, low_c: 4, high_c: 15, precipitation_probability: 80 })) };
}
test('weather adapter rejects invalid coverage, units of values and invented temperatures', () => {
  const plan = sample({ ...valid, people: 3, budget: 80000 });
  for (const status of ['available', 'partial', 'unavailable', 'outside_forecast_range']) {
    assert.equal(adaptPlan({ ...plan, forecast: forecastFixture(plan.trip, status) }).forecast.status, status);
  }
  const forecast = forecastFixture(plan.trip);
  assert.throws(() => adaptPlan({ ...plan, forecast: { ...forecast, days: [{ ...forecast.days[0], low_c: null }] } }), /weather information/);
  assert.throws(() => adaptPlan({ ...plan, forecast: { ...forecast, missing_dates: [plan.trip.start_date] } }), /weather information/);
  assert.throws(() => adaptPlan({ ...plan, generation: { method: 'gemini', catalog_validated: false, message: 'AI result' } }), /could not be verified/);
});
test('real result renders attributed forecasts and truthful AI or fallback states', async () => {
  await mount(); await brief();
  planHandler = async trip => response({ ...sample(trip), forecast: forecastFixture(trip, 'partial'),
    generation: { method: 'gemini', status: 'assisted', catalog_validated: true, message: 'Gemini arranged approved sample activities.' } });
  await submit();
  assert(container.textContent.includes('AI-assisted arrangement'));
  assert(container.textContent.includes('80% precipitation chance'));
  assert(container.textContent.includes('Dates without a forecast (2)'));
  assert.equal(container.querySelector('.weather a').href, 'https://open-meteo.com/');
  planHandler = async trip => response({ ...sample(trip), forecast: forecastFixture(trip, 'unavailable'),
    generation: { method: 'deterministic', status: 'fallback', catalog_validated: true, message: 'AI planning was unavailable. Sample planning rules were used.' } });
  await submit();
  assert(!container.textContent.includes('AI-assisted arrangement'));
  assert(!container.textContent.includes('80% precipitation chance'));
  assert(container.textContent.includes('No forecast retrieved'));
  assert(container.textContent.includes('AI planning was unavailable.'));
  await unmount();
});
async function showModule(kind, persist = true) {
  await act(async () => { root.render(React.createElement(TripProvider, { persist }, React.createElement(ModulePage, { kind }))); });
}
test('all eight modules share one generated trip across navigation and session reload', async () => {
  window.sessionStorage.clear(); await mount(); await showModule('planner'); await brief(); await submit();
  const postCount = () => requests.filter(request => request.method === 'POST').length;
  const generated = postCount();
  for (const module of modules) {
    await showModule(module.key);
    assert(container.querySelector('h1'), `${module.key} needs its own page heading`);
    assert(container.textContent.includes('Hunza'));
    assert(container.querySelector(`a[aria-current="page"][href="${module.path}"]`));
    assert.equal(postCount(), generated, 'Viewing another module must not regenerate through Gemini.');
  }
  await showModule('cost'); assert(container.textContent.includes('PKR 80,000'));
  await showModule('payments'); assert(container.textContent.includes('Sign in to confirm a demo trip'));
  assert(!container.querySelector('input[type="password"], input[autocomplete="cc-number"]'));
  await showModule('invoicing'); assert(container.textContent.includes('Sign in to view your receipts'));
  assert(readTripSession(window.sessionStorage).plan);
  await unmount(); await mount(); await showModule('cost');
  assert(container.textContent.includes('PKR 80,000'), 'Reload should restore the same-session preview.');
  assert.equal(requests.filter(request => request.method === 'POST').length, 0);
  await unmount(); window.sessionStorage.clear();
});
test('standalone weather calls only forecast API and shows changed-query state', async () => {
  await mount(); await showModule('weather', false);
  weatherHandler = async url => {
    const query = Object.fromEntries(new URL(url, 'http://localhost').searchParams);
    return response(forecastFixture(query));
  };
  await fill('forecast-start', start); await fill('forecast-end', end);
  await act(async () => container.querySelector('.weather-query').dispatchEvent(new window.Event('submit', { bubbles: true, cancelable: true })));
  assert(container.textContent.includes('80% precipitation chance'));
  assert.equal(requests.filter(request => request.url.startsWith('/api/weather?')).length, 1);
  assert.equal(requests.filter(request => request.method === 'POST').length, 0);
  await fill('forecast-destination', 'Skardu');
  assert(container.textContent.includes('Previous forecast shown.'));
  await unmount();
});
test('weather late response cannot replace a changed query', async () => {
  await mount(); await showModule('weather', false);
  let finish, signal;
  weatherHandler = (url, options) => { signal = options.signal; return new Promise(resolve => { finish = resolve; }); };
  await fill('forecast-start', start); await fill('forecast-end', end);
  await act(async () => container.querySelector('.weather-query').dispatchEvent(new window.Event('submit', { bubbles: true, cancelable: true })));
  await fill('forecast-destination', 'Skardu'); assert(signal.aborted);
  await act(async () => finish(response(forecastFixture({ start_date: start, end_date: end }))));
  assert(!container.textContent.includes('80% precipitation chance'));
  await unmount();
});
test('malformed or blocked session storage does not invent a plan', () => {
  const storage = window.sessionStorage;
  storage.setItem(TRIP_SESSION_KEY, '{invalid'); assert.equal(readTripSession(storage), null);
  storage.setItem(TRIP_SESSION_KEY, JSON.stringify({ version: 1, draft: valid, plan: { total: 1 } }));
  assert.equal(readTripSession(storage), null);
  assert.doesNotThrow(() => writeTripSession({ setItem() { throw new Error('blocked'); } }, {}));
  storage.clear();
});
test('reviewed references show source and quote status without generating a plan', async () => {
  window.sessionStorage.clear(); await mount(); await showModule('accommodation', false);
  assert(container.textContent.includes("Eagle's Nest"));
  const reviewed = [...container.querySelectorAll('.catalog-stay')].find(card => card.textContent.includes("Eagle's Nest"));
  assert(reviewed.textContent.includes('Quote required'));
  assert.equal(reviewed.querySelector('a').href, 'https://eaglesnesthotels.com/rooms/');
  assert(![...reviewed.querySelectorAll('a')].some(link => link.getAttribute('href') === '/planner'));
  assert.equal(requests.filter(r => r.method === 'POST').length, 0);
  await unmount();
});
test('planning preferences survive reload, affect the request and clear across destinations', async () => {
  window.sessionStorage.clear(); await mount(); await showModule('planner'); await brief();
  await fill('stay_id','hunza-stay-02'); await fill('transport_id','hunza-transport-02');
  planHandler = async trip => response({ ...sample(trip), hotel: catalog[0].stay_options[0], transport: catalog[0].transport_options[0], rooms: 1,
    costs: { accommodation: 17000, transport: 37500, activities: 10500, meals: 13500 }, total: 78500, remaining: 1500 });
  await submit();
  assert(container.textContent.includes('Selected room capacity: up to 3 people each.'));
  const body = JSON.parse(requests.find(r => r.url === '/api/plan').body);
  assert.equal(body.stay_id,'hunza-stay-02'); assert.equal(body.transport_id,'hunza-transport-02');
  assert.equal(readTripSession(window.sessionStorage).draft.stay_id,'hunza-stay-02');
  await unmount(); await mount(); await showModule('planner');
  assert.equal($('stay_id').value,'hunza-stay-02');
  await fill('destination','Lahore');
  assert.equal($('stay_id').value,''); assert.equal($('transport_id').value,'');
  assert(!tripSignature({ ...valid, stay_id:'hunza-stay-02' }).includes('lahore-stay'));
  await unmount(); window.sessionStorage.clear();
});
test('catalog adapter rejects unsafe evidence links and unpriced planning options', () => {
  const unsafe = structuredClone(catalog); unsafe[0].reviewed_stays[0].provenance.source_url='javascript:alert(1)';
  assert.throws(() => adaptInventory(unsafe),/evidence or pricing/);
  const incomplete = structuredClone(catalog); incomplete[0].stay_options[0].nightly_price=null;
  assert.throws(() => adaptInventory(incomplete),/evidence or pricing/);
});

test('server ranking explanations display and invalid dated decisions are rejected', async () => {
  await mount(); await brief();
  const report = plan => ({ policy_version: 'weather-options-v1',
    ranked_stays: [{ id:plan.hotel.id, name:plan.hotel.name, group_subtotal:plan.costs.accommodation, reason:'Full group room-night cost.' }],
    ranked_transport: [{ id:plan.transport.id, name:plan.transport.name, group_subtotal:plan.costs.transport, reason:'Full group return fare.' }],
    activity_decisions:plan.days.map(d => ({date:d.date, allowed_activity_ids:[d.activity.id],restricted:false,reason:'No forecast restriction.'})),
    cheapest_feasible_total:65000, proposed_total:plan.total, budget_adjusted:false, selection_source:'deterministic',
    explanation:'Options rank by full-group cost.', cautions:['Demo suitability is not verified supplier access.'] });
  planHandler = async trip => { const p=sample(trip); return response({...p,planning:report(p)}); };
  await submit();
  assert(container.querySelector('.agent-decisions').textContent.includes('How your trip was chosen'));
  assert(container.querySelector('.agent-decisions').textContent.includes('PKR 65,000'));
  const p=sample({...valid,people:3,budget:80000}), broken=report(p);
  broken.activity_decisions[0].allowed_activity_ids=[];
  assert.throws(() => adaptPlan({...p,planning:broken}),/planning decisions/);
  await unmount();
});

test('signed-in generation uses server result IDs and saving sends no browser prices', async () => {
  window.sessionStorage.clear();await mount();
  let jobTrip;
  const privateCalls=[],fallback=globalThis.fetch;
  globalThis.fetch=async(url,options)=>{
    if(url==='/api/v2/plan-jobs'){privateCalls.push({url,...options});jobTrip=JSON.parse(options.body).trip;return response({id:'d'.repeat(32)});}
    if(url==='/api/v2/plan-jobs/'+'d'.repeat(32))return response({state:'succeeded',result_id:'a'.repeat(32)});
    if(url==='/api/v2/results/'+'a'.repeat(32)){privateCalls.push({url,...options});const trip=jobTrip;return response({result_id:'a'.repeat(32),revision:'b'.repeat(64),created_at:new Date().toISOString(),expires_at:null,plan:sample(trip)});}
    if(url==='/api/v2/demo-receipts'){privateCalls.push({url,...options});const receipt={receipt_id:'e'.repeat(32),issued_at:new Date().toISOString(),total:sample(jobTrip).total,plan:sample(jobTrip),notice:'DEMO — NO PAYMENT COLLECTED — NO SUPPLIER BOOKING'};return response(options?.body?receipt:{items:[receipt],next_cursor:null});}
    if(url==='/api/v2/saved-plans'){privateCalls.push({url,...options});return response({saved_id:'c'.repeat(32)});}
    return fallback(url,options);
  };
  const account={status:'ready',enabled:true,user:{uid:'owner-a',email:'test@example.test',isAnonymous:false},token:async()=> 'test-token'};
  async function render(auth){await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:auth},React.createElement(TripProvider,{persist:true},React.createElement(ModulePage,{kind:'planner'})))));}
  await render(account);await brief();await submit();
  assert.equal(privateCalls[0].headers.Authorization,'Bearer test-token');
  assert.equal(privateCalls[0].url,'/api/v2/plan-jobs');
  await act(async()=>button('Save trip').click());
  const save=privateCalls.find(r=>r.url==='/api/v2/saved-plans');
  assert.deepEqual(JSON.parse(save.body),{result_id:'a'.repeat(32),expected_revision:'b'.repeat(64)});
  assert(container.textContent.includes('View saved trips'));
  assert(!window.sessionStorage.getItem(TRIP_SESSION_KEY).includes('test-token'));
  await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:account},React.createElement(TripProvider,{persist:true},React.createElement(ModulePage,{kind:'payments'})))));
  assert(button('Confirm demo trip').disabled);
  await act(async()=>container.querySelector('input[type="checkbox"]').click());
  await act(async()=>button('Confirm demo trip').click());
  const confirmation=privateCalls.find(r=>r.url==='/api/v2/demo-receipts'&&r.body);
  assert.deepEqual(JSON.parse(confirmation.body),{saved_id:'c'.repeat(32),expected_revision:'b'.repeat(64),demo_acknowledged:true});
  assert(container.textContent.includes('Demo trip confirmed.'));
  await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:account},React.createElement(TripProvider,{persist:true},React.createElement(ModulePage,{kind:'invoicing'})))));
  assert(container.textContent.includes('STORED DEMO RECEIPT'));
  assert(container.textContent.includes('NO PAYMENT COLLECTED'));

  await render({...account,user:{uid:'owner-b',isAnonymous:false}});
  assert(!$('result-title'),'Account changes must clear the former private trip.');
  await unmount();window.sessionStorage.clear();
});
test('another account cannot hydrate a previous private browser-session preview', async()=>{
  window.sessionStorage.clear();
  writeTripSession(window.sessionStorage,{draft:valid,plan:sample({...valid,people:3,budget:80000}),needsRefresh:false,
    resultRef:{id:'a'.repeat(32),revision:'b'.repeat(64),ownerUid:'owner-a'}});
  await mount();
  const account={status:'ready',enabled:true,user:{uid:'owner-b',isAnonymous:false},token:async()=> 'test-token'};
  await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:account},React.createElement(TripProvider,{persist:true},React.createElement(ModulePage,{kind:'planner'})))));
  assert(!$('result-title'));assert.equal($('start_date').value,'');
  await unmount();window.sessionStorage.clear();
});

test('assistant extracts a reviewed brief before starting the durable planner',async()=>{
 window.sessionStorage.clear();await mount();
 const fallback=globalThis.fetch,calls=[];
 const extracted={...valid,people:3,budget:80000};
 globalThis.fetch=async(url,options)=>{
  if(url==='/api/v2/assistant/brief'){calls.push({url,...options});return response({status:'ready',brief:extracted,message:'Review these details.'});}
  if(url==='/api/v2/plan-jobs'){calls.push({url,...options});return response({id:'f'.repeat(32)});}
  if(url==='/api/v2/plan-jobs/'+'f'.repeat(32))return response({state:'succeeded',result_id:'a'.repeat(32)});
  if(url==='/api/v2/results/'+'a'.repeat(32))return response({result_id:'a'.repeat(32),revision:'b'.repeat(64),created_at:new Date().toISOString(),plan:sample(extracted)});
  if(url==='/api/v2/assistant/question'){calls.push({url,...options});return response({answer:'Whole-group estimate: PKR 80,000.',notice:'Original snapshot'});}
  return fallback(url,options);
 };
 const account={status:'ready',enabled:true,user:{uid:'assistant-owner',isAnonymous:true},token:async()=>'synthetic'};
 await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:account},React.createElement(TripProvider,{persist:true},React.createElement(ModulePage,{kind:'planner'})))));
 async function message(text){await act(async()=>{const el=$('assistant-message');Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype,'value').set.call(el,text);el.dispatchEvent(new window.Event('input',{bubbles:true}));});}
 await message('Hunza, 3 log, 80000 budget');
 await act(async()=>button('Understand my trip').click());
 assert(container.textContent.includes('Review your trip brief.'));
 assert.equal(calls.filter(c=>c.url==='/api/v2/plan-jobs').length,0);
 await act(async()=>button('Build this trip').click());
 assert.deepEqual(JSON.parse(calls.find(c=>c.url==='/api/v2/plan-jobs').body).trip,extracted);
 await act(async()=>button('Ask about this itinerary').click());await message('Total kitna hai?');
 await act(async()=>button('Ask assistant').click());
 const q=JSON.parse(calls.find(c=>c.url==='/api/v2/assistant/question').body);
 assert.deepEqual(q,{question:'Total kitna hai?',result_id:'a'.repeat(32)});
 assert(container.textContent.includes('Whole-group estimate: PKR 80,000.'));
 await unmount();window.sessionStorage.clear();
});

test('reviewed real activities expose evidence and unknown fees without altering the itinerary',async()=>{
 window.sessionStorage.clear();await mount();await showModule('activities');
 assert(container.textContent.includes('Explore the local story.'));
 assert(container.textContent.includes('Swat Museum'));
 assert(container.textContent.includes('Entry price not confirmed'));
 assert(container.textContent.includes('Reference only · Excluded from trip totals'));
 const evidence=[...container.querySelectorAll('section[aria-label="Reviewed real activities"] a')];
 assert(evidence.length>=25);assert(evidence.every(a=>a.href.startsWith('https://')));
 assert.equal(requests.filter(r=>r.method==='POST').length,0);
 await unmount();window.sessionStorage.clear();
});

test('real price panel keeps published fees separate and never fills unknown trip total',async()=>{
 window.sessionStorage.clear();await mount();const fallback=globalThis.fetch,calls=[];
 // Sample fixture IDs belong to Hunza; retain the real fixture and test unknown trip pricing with Hunza references.
 const plan=sample({...valid,people:3,budget:80000});
 writeTripSession(window.sessionStorage,{draft:valid,plan,needsRefresh:false,resultRef:{id:'a'.repeat(32),revision:'b'.repeat(64),ownerUid:'pricing-owner'}});
 globalThis.fetch=async(url,options)=>{
  if(url.startsWith('/api/v2/pricing/references'))return response({items:[{id:'hunza-reviewed-baltit',name:'Baltit Fort',kind:'activity'}]});
  if(url==='/api/v2/pricing/estimate'){calls.push(JSON.parse(options.body));return response({status:'incomplete',total:null,published_activity_subtotal:null,lines:[{name:'Baltit Fort',amount:null,source_url:'https://example.test/'}],missing:['Hotel quote unknown'],notice:'No demo prices used'});}
  return fallback(url,options);
 };
 const account={status:'ready',enabled:true,user:{uid:'pricing-owner',isAnonymous:false},token:async()=>'synthetic'};
 await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:account},React.createElement(TripProvider,{persist:true},React.createElement(ModulePage,{kind:'cost'})))));
 assert(button('Check real prices').disabled);
 const category=container.querySelector('.real-price-fields select[required]');
 await act(async()=>{Object.getOwnPropertyDescriptor(window.HTMLSelectElement.prototype,'value').set.call(category,'domestic');category.dispatchEvent(new window.Event('change',{bubbles:true}));});
 await act(async()=>button('Check real prices').click());
 assert(container.textContent.includes('Complete real trip total unavailable'));
 assert(container.textContent.includes('Complete price unknown'));
 assert.equal(calls[0].visitor_category,'domestic');assert(!('total' in calls[0]));
 await unmount();window.sessionStorage.clear();
});

test('verified hotel taxes and independent return legs render as components, with explicit adult eligibility',async()=>{
 window.sessionStorage.clear();await mount();const fallback=globalThis.fetch,calls=[];let expiredQuote=false;
 const plan=sample({...valid,people:3,budget:80000});
 writeTripSession(window.sessionStorage,{draft:valid,plan,needsRefresh:false,resultRef:{id:'a'.repeat(32),revision:'b'.repeat(64),ownerUid:'quote-owner'}});
 const pricing={display_amount_minor:100000,mandatory_charges:[{name:'Included tax',amount_minor:10000,treatment:'included'},{name:'Additional fee',amount_minor:5000,treatment:'additional'}],total_minor:105000,charges_statement:'Synthetic test only; all mandatory charges listed.'};
 globalThis.fetch=async(url,options)=>{
  if(url.startsWith('/api/v2/pricing/references'))return response({items:[{id:'hunza-reviewed-eagles-standard',name:'Synthetic quote test option',kind:'stay'}]});
  if(url==='/api/v2/pricing/estimate'){calls.push(JSON.parse(options.body));return response({status:'incomplete',total:null,verified_component_subtotal_minor:316000,published_activity_subtotal:null,lines:[{name:'Synthetic hotel quote',status:'verified_quote',amount:null,amount_minor:105000,quote_id:'synthetic-stay',hotel_pricing:pricing,room_type:'Double',rooms:1,valid_until:new Date(Date.now()+(expiredQuote?-1000:3600000)).toISOString(),source_url:'https://example.test/'},{name:'Synthetic return fare',status:'verified_quote',amount:null,amount_minor:211000,quote_id:'synthetic-transport',valid_until:new Date(Date.now()+(expiredQuote?-1000:3600000)).toISOString(),legs:[{origin:'Rawalpindi',destination:'Hunza',service_date:'2026-11-16',service_class:'Adult',passengers:3,pricing},{origin:'Hunza',destination:'Rawalpindi',service_date:'2026-11-18',service_class:'Adult',passengers:3,pricing:{...pricing,display_amount_minor:101000,total_minor:106000}}],source_url:'https://example.test/'}],missing:['Meals and local transfers unquoted'],notice:'Synthetic fixture only'});}
  return fallback(url,options);
 };
 const account={status:'ready',enabled:true,user:{uid:'quote-owner',isAnonymous:false},token:async()=>'synthetic'};
 await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:account},React.createElement(TripProvider,{persist:true},React.createElement(ModulePage,{kind:'cost'})))));
 const category=container.querySelector('.real-price-fields select[required]');
 await act(async()=>{Object.getOwnPropertyDescriptor(window.HTMLSelectElement.prototype,'value').set.call(category,'domestic');category.dispatchEvent(new window.Event('change',{bubbles:true}));});
 await act(async()=>container.querySelector('.real-price-check input[type="checkbox"]').click());
 await act(async()=>button('Check real prices').click());
 assert.equal(calls[0].adults_only_confirmed,true);assert.equal(calls[0].origin,'Islamabad');assert(!('total' in calls[0]));
 assert(container.textContent.includes('PKR 3,160.00'));
 assert(container.textContent.includes('already included'));assert(container.textContent.includes('additional'));
 assert(container.textContent.includes('Return: Hunza → Rawalpindi'));assert(container.textContent.includes('PKR 1,060.00'));
 assert(container.textContent.includes('Complete real trip total unavailable'));
 await act(async()=>container.querySelector('.real-price-check input[type="checkbox"]').click());
 assert(!container.querySelector('.real-price-result'));
 expiredQuote=true;await act(async()=>button('Check real prices').click());
 assert(!container.querySelector('.real-price-result'));assert(container.textContent.includes('Supplier quote expired. Run the real-price check again.'));
 await unmount();window.sessionStorage.clear();
});

test('private PDF download authenticates without putting tokens in URLs and rejects non-PDF/errors',async()=>{
 const previous=globalThis.fetch,calls=[];
 try{
  globalThis.fetch=async(url,options)=>{calls.push({url,options});return new Response('%PDF-1.4 synthetic',{headers:{'Content-Type':'application/pdf'}});};
  const blob=await fetchPrivatePdf('itinerary','a'.repeat(32),{token:'private-test-token'});
  assert.equal(blob.type,'application/pdf');assert.equal(calls[0].options.headers.Authorization,'Bearer private-test-token');
  assert.equal(calls[0].options.cache,'no-store');assert(!calls[0].url.includes('private-test-token'));
  globalThis.fetch=async()=>new Response('{}',{headers:{'Content-Type':'application/json'}});
  await assert.rejects(()=>fetchPrivatePdf('itinerary','a'.repeat(32),{token:'x'}),/did not return a PDF/);
  globalThis.fetch=async()=>new Response('{}',{status:401,headers:{'Content-Type':'application/json'}});
  await assert.rejects(()=>fetchPrivatePdf('receipt','a'.repeat(32),{token:'x'}),/Sign in again/);
  await assert.rejects(()=>fetchPrivatePdf('receipt','../other',{token:'x'}),/server-generated/);
 }finally{globalThis.fetch=previous;}
});

test('account changes cancel a PDF request before an old token can start the download',async()=>{
 window.sessionStorage.clear();await mount();const previous=globalThis.fetch;
 const PdfDownload=require(`${base}/.test-build/components/pdf-download.js`).default;
 let resolveToken,requests=0;const token=new Promise(resolve=>resolveToken=resolve);
 globalThis.fetch=async()=>{requests++;return new Response('%PDF-1.4 synthetic',{headers:{'Content-Type':'application/pdf'}});};
 const first={status:'ready',user:{uid:'pdf-owner'},token:()=>token};
 try{
  await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:first},React.createElement(PdfDownload,{kind:'itinerary',id:'a'.repeat(32),ownerUid:'pdf-owner'}))));
  await act(async()=>button('Download itinerary PDF').click());
  await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:{status:'ready',user:{uid:'other-owner'},token:async()=>'other'}},React.createElement(PdfDownload,{kind:'itinerary',id:'a'.repeat(32),ownerUid:'pdf-owner'}))));
  await act(async()=>resolveToken('private-old-token'));
  assert.equal(requests,0);assert(button('Download itinerary PDF').disabled);
 }finally{globalThis.fetch=previous;await unmount();window.sessionStorage.clear();}
});

function comparisonFixture(trip){
 const tiers=['economy','standard','premium'];
 return {schema_version:1,policy_version:'three-cost-bands-v1',trip,catalog_revision:'comparison-test',recommendation_set_id:'e'.repeat(32),revision:'f'.repeat(64),unavailable_tiers:[],notice:'Sample cost bands.',options:tiers.map((tier,i)=>{
  const plan=sample(trip),total=65000+i*15000;
  return {tier,result_id:String(i+1).repeat(32),revision:String(i+1).repeat(64),created_at:'2026-11-14T00:00:00Z',plan:{...plan,catalog_revision:'comparison-test',recommendation_tier:tier,total,remaining:trip.budget-total,within_budget:total<=trip.budget,costs:{...plan.costs,accommodation:plan.costs.accommodation+(total-plan.total)},forecast:forecastFixture(trip),generation:{method:'deterministic',status:'fallback',catalog_validated:true,message:'Approved cost-band selection.'}}};
 })};
}

test('three-plan adapter rejects duplicate tiers, totals and mismatched weather',()=>{
 const data=comparisonFixture({...valid,people:3,budget:100000});assert.equal(adaptRecommendations(data).options.length,3);
 for(const mutate of [d=>d.options[1].plan.total=d.options[0].plan.total,d=>d.options[1].tier='economy',d=>d.options[1].plan.forecast.fetched_at=null,d=>d.options[1].result_id=d.options[0].result_id]){
  const broken=structuredClone(data);mutate(broken);assert.throws(()=>adaptRecommendations(broken));
 }
});

test('authenticated generation compares three options and saves only the explicitly chosen child',async()=>{
 window.sessionStorage.clear();await mount();const fallback=globalThis.fetch,calls=[];let comparison;
 globalThis.fetch=async(url,options)=>{
  calls.push({url,...options});
  if(url==='/api/v2/plan-jobs'){const body=JSON.parse(options.body);assert.equal(body.mode,'three_plans');comparison=comparisonFixture(body.trip);return response({id:'a'.repeat(32)});}
  if(url==='/api/v2/plan-jobs/'+'a'.repeat(32))return response({state:'succeeded',recommendation_set_id:'e'.repeat(32)});
  if(url==='/api/v2/recommendations/'+'e'.repeat(32))return response(comparison);
  if(url==='/api/v2/saved-plans')return response({saved_id:'b'.repeat(32)});
  return fallback(url,options);
 };
 const account={status:'ready',enabled:true,user:{uid:'comparison-owner',isAnonymous:false},token:async()=>'synthetic'};
 const view=kind=>React.createElement(AuthContext.Provider,{value:account},React.createElement(TripProvider,{persist:true},React.createElement(ModulePage,{kind})));
 await act(async()=>root.render(view('planner')));await brief();await fill('budget','100000');await submit();
 assert(container.querySelector('[aria-label="Compare three trip plans"]'));assert(!container.querySelector('#result-title'));
 await act(async()=>button('Choose Standard').click());assert(container.querySelector('#result-title'));await act(async()=>button('Save trip').click());
 const save=JSON.parse(calls.find(c=>c.url==='/api/v2/saved-plans').body);assert.equal(save.result_id,'2'.repeat(32));assert(!('total' in save));
 await act(async()=>button('Choose Premium').click());assert(container.textContent.includes('PREMIUM / SELECTED SAMPLE ITINERARY'));
 await act(async()=>root.render(view('cost')));assert(container.textContent.includes('PKR 95,000'));
 await act(async()=>root.render(view('planner')));await fill('budget','90000');assert(button('Choose Economy').disabled);
 await unmount();window.sessionStorage.clear();
});

test('planner waits for account preview hydration before accepting new input',async()=>{
 window.sessionStorage.clear();await mount();
 const view=auth=>React.createElement(AuthContext.Provider,{value:auth},React.createElement(TripProvider,{persist:true},React.createElement(ModulePage,{kind:'planner'})));
 await act(async()=>root.render(view({status:'loading',enabled:true,user:null,token:async()=>null})));
 assert($('destination').disabled);assert($('budget').disabled);
 await act(async()=>root.render(view({status:'ready',enabled:true,user:{uid:'hydrated-owner',isAnonymous:false},token:async()=>'synthetic'})));
 assert(!$('destination').disabled);await brief();assert.equal($('destination').value,'Hunza');
 await unmount();window.sessionStorage.clear();
});

test('signup offers Google separately from email and reports cancelled social sign-in',async()=>{
 window.sessionStorage.clear();await mount();const {LoginPage}=require(`${base}/.test-build/components/account-pages.js`),calls=[];
 const auth={status:'ready',enabled:true,mode:'local',user:{uid:'guest',isAnonymous:true},socialProviders:{google:true,apple:true,demo:true},social:async(provider,mode)=>{calls.push({provider,mode});throw new Error('Sign-in was cancelled. You can try again.');}};
 await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:auth},React.createElement(LoginPage))));
 assert(button('Sign in with Google'));await act(async()=>button('Create account').click());
 assert(button('Sign up with Google'));assert(!button('Sign up with Apple'));assert(container.textContent.includes('simulated Google'));
 await act(async()=>button('Sign up with Google').click());assert.deepEqual(calls,[{provider:'google',mode:'register'}]);
 assert(container.querySelector('[role=alert]').textContent.includes('cancelled'));assert(!container.textContent.includes('You’re signed in.'));
 assert(container.querySelector('#account-email'));await unmount();window.sessionStorage.clear();
});

test.after(async () => { await window.happyDOM.abort(); });


test('forgot password requests a generic reset email and prevents immediate repeats',async()=>{
 await mount();const {ForgotPassword}=require(`${base}/.test-build/components/account-security.js`);let sent,back=false;
 const auth={resetEmail:async email=>{sent=email;}};
 await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:auth},React.createElement(ForgotPassword,{onBack:()=>{back=true;}}))));
 await act(async()=>{const el=$('reset-email');Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set.call(el,'person@example.test');el.dispatchEvent(new window.Event('input',{bubbles:true}));});
 await act(async()=>container.querySelector('form').dispatchEvent(new window.Event('submit',{bubbles:true,cancelable:true})));
 assert.equal(sent,'person@example.test');assert(container.textContent.includes('If an eligible account exists'));assert(container.querySelector('button.primary').disabled);
 await act(async()=>button('Back to sign in').click());assert(back);await unmount();
});

test('email verification refresh is server-driven and resend is cooled down',async()=>{
 await mount();const {EmailVerification}=require(`${base}/.test-build/components/account-security.js`);let sent=0,refreshed=0;
 const auth={user:{uid:'member',emailVerified:false},sendVerification:async()=>{sent++;},refreshVerification:async()=>{refreshed++;return false;}};
 const view=a=>React.createElement(AuthContext.Provider,{value:a},React.createElement(EmailVerification));
 await act(async()=>root.render(view(auth)));await act(async()=>button('Send verification email').click());assert.equal(sent,1);assert(button('Resend in 60s').disabled);
 await act(async()=>button('I verified my email — check again').click());assert.equal(refreshed,1);assert(container.textContent.includes('Not verified yet'));
 await act(async()=>root.render(view({...auth,user:{uid:'member',emailVerified:true}})));assert(container.textContent.includes('Email verified ✓'));assert(!container.textContent.includes('Send verification email'));await unmount();
});

test('reset action strips its code, checks password confirmation and completes once',async()=>{
 await mount();const Action=require(`${base}/.test-build/components/account-action.js`).default;let completed=0;
 window.history.replaceState(null,'','/account-action?mode=resetPassword&oobCode=synthetic-code');
 const auth={status:'ready',enabled:true,inspectAction:async(mode,code)=>{assert.equal(mode,'resetPassword');assert.equal(code,'synthetic-code');},confirmReset:async(code,password)=>{assert.equal(code,'synthetic-code');assert.equal(password,'Newpassword123!');completed++;}};
 await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:auth},React.createElement(Action))));assert(!window.location.search.includes('oobCode'));
 async function passwordInputs(a,b){await act(async()=>{for(const [i,value] of [a,b].entries()){const input=container.querySelectorAll('input')[i];Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set.call(input,value);input.dispatchEvent(new window.Event('input',{bubbles:true}));}});}
 await passwordInputs('Newpassword123!','Different123!');await act(async()=>container.querySelector('form').dispatchEvent(new window.Event('submit',{bubbles:true,cancelable:true})));assert.equal(completed,0);assert(container.textContent.includes('Passwords do not match'));
 await passwordInputs('Newpassword123!','Newpassword123!');await act(async()=>container.querySelector('form').dispatchEvent(new window.Event('submit',{bubbles:true,cancelable:true})));assert.equal(completed,1);assert(container.textContent.includes('Password reset complete'));assert.equal(container.querySelectorAll('input').length,0);await unmount();window.history.replaceState(null,'','/');
});


test('login errors distinguish incorrect credentials, connectivity and throttling without reflecting private errors',async()=>{
 const {accountErrorMessage}=await import('../lib/auth-errors.mjs');
 for(const code of ['auth/invalid-credential','auth/invalid-login-credentials','auth/wrong-password','auth/user-not-found'])assert(accountErrorMessage({code}).startsWith('Email or password is incorrect.'));
 assert(accountErrorMessage({code:'auth/network-request-failed'}).includes('Connection unavailable'));
 assert(accountErrorMessage({code:'auth/too-many-requests'}).includes('Too many attempts'));
 assert(!accountErrorMessage({code:'unknown',message:'private-password-sentinel'}).includes('private-password-sentinel'));
});


test('admin quote money conversion preserves unknowns and exact paise without guessing',()=>{
 const {minor}=require(`${base}/.test-build/components/admin-quotes.js`);
 assert.equal(minor(''),null);assert.equal(minor('0'),0);assert.equal(minor('1234.56'),123456);assert.equal(minor('12.1'),1210);
 for(const value of ['-1','1.001','1e3','NaN','unknown'])assert.throws(()=>minor(value));
});


test('quoted plan snapshots mark stale supplier prices as historical instead of current budget claims',async()=>{
 await mount();const {QuotedPlanSnapshot}=require(`${base}/.test-build/components/real-quoted-plans.js`);
 const plan={tier:'economy',total_minor:10500,within_budget:true,effective_until:new Date(Date.now()+3600000).toISOString(),components:[]};
 await act(async()=>root.render(React.createElement(QuotedPlanSnapshot,{plan,quoteStatus:'current'})));assert(container.textContent.includes('Within your group budget'));
 await act(async()=>root.render(React.createElement(QuotedPlanSnapshot,{plan,quoteStatus:'expired_or_changed'})));assert(container.textContent.includes('Saved historical price'));assert(!container.textContent.includes('Within your group budget'));assert(container.textContent.includes('Compare current plans'));await unmount();
});


test('Hunza agents send only scope/preferences, render unknown costs and discard previous-owner results',async()=>{
 await mount();const Planner=require(`${base}/.test-build/components/hunza-agent-planner.js`).default;
 let sent;globalThis.fetch=async(url,opts)=>{if(url.endsWith('/current'))return response({run:null});sent={url,body:JSON.parse(opts.body),headers:opts.headers};return response({state:'succeeded',run_id:'a'.repeat(32),attempt:1,request:sent.body,completed_agents:[],result:{status:'completed_provisional',run_id:'a'.repeat(32),cached:false,agents:[{role:'supervisor',model_calls:2,tool_calls:[{tool:'inspect_requirements',status:'returned'}]}],references:[],forecast:{status:'unavailable'},itinerary:{notice:'Provisional access and times.',days:[{date:start,activity_name:'Reviewed activity',pace:'relaxed',source_url:'https://example.test/source'}]},costing:{plans:[{tier:'economy',status:'incomplete',total_minor:null,missing:['Exact quote missing']}]},notice:'No booking executed.'}});};
 const render=async uid=>act(async()=>root.render(React.createElement(AuthContext.Provider,{value:{status:'ready',user:{uid,isAnonymous:false},token:async expected=>{assert.equal(expected,uid);return 'synthetic-token';}}},React.createElement(Planner,{trip:valid,onSelected:()=>{}}))));
 await render('owner-a');await act(async()=>container.querySelector('form').dispatchEvent(new window.Event('submit',{bubbles:true,cancelable:true})));
 assert.equal(sent.url,'/api/real/agent-plan');assert.equal(sent.body.planning.trip.people,3);assert.equal(sent.body.planning.trip.budget,80000);assert(!('total_minor' in sent.body));assert.equal(sent.headers.Authorization,'Bearer synthetic-token');assert(container.textContent.includes('Total unknown'));assert(container.textContent.includes('Reviewed activity'));
 await render('owner-b');assert(!container.textContent.includes('Reviewed activity'));assert(!container.textContent.includes('Save AI itinerary'));await unmount();
});


test('all five destination agent forms label the selected trip and drop old destination results',async()=>{
 await mount();const Planner=require(`${base}/.test-build/components/travel-agent-planner.js`).default;
 const auth={status:'ready',user:{uid:'multi-owner',isAnonymous:false},token:async()=> 'synthetic-token'};
 let tripDestination;
 globalThis.fetch=async(url,opts)=>{if(url.endsWith('/current'))return response({run:null});const p=JSON.parse(opts.body);tripDestination=p.planning.trip.destination;return response({state:'succeeded',run_id:'b'.repeat(32),attempt:1,request:p,completed_agents:[],result:{destination:tripDestination,status:'completed_provisional',run_id:'b'.repeat(32),cached:false,agents:[],references:[],forecast:{status:'unavailable'},itinerary:{notice:'Unknown access and duration.',days:[]},costing:{plans:[{tier:'economy',status:'incomplete',total_minor:null,missing:['Actual quote missing']}]},notice:'No booking.'}});};
 for(const destination of ['Hunza','Skardu','Murree','Swat','Lahore']){
  await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:auth},React.createElement(Planner,{trip:{...valid,destination},onSelected:()=>{}}))));
  assert(!container.textContent.includes('your provisional itinerary'));
  assert(button('Run '+destination+' AI agents'));
  await act(async()=>container.querySelector('form').dispatchEvent(new window.Event('submit',{bubbles:true,cancelable:true})));
  assert.equal(tripDestination,destination);assert(container.textContent.includes(destination+' · your provisional itinerary'));assert(container.textContent.includes('Total unknown'));
 }
 await unmount();
});


test('G4 reload restores owner-scoped running job without posting, and cancellation beats a late poll',async()=>{
 await mount();const Planner=require(`${base}/.test-build/components/travel-agent-planner.js`).default;
 const uid='g4-reload-owner',id='d'.repeat(32),payload={planning:{trip:{...valid,people:3,budget:80000},rooms:2,origin:'Islamabad',visitor_category:'domestic',adults_only_confirmed:true},notes:'Private scope',pace:'relaxed',avoid_strenuous:true};
 const running={run_id:id,state:'running',attempt:1,request:payload,stage:'accommodation',completed_agents:['supervisor'],progress:[],tool_progress:[{agent:'supervisor',tool:'inspect_requirements',status:'returned'}],poll_after_ms:1500};
 let late,posts=[];globalThis.fetch=async(url,opts)=>{
  if(url.endsWith('/current'))return response({run:running});
  if(url.endsWith('/cancel')){posts.push(url);return response({...running,state:'cancelled',stage:'complete'});}
  if(url.endsWith('/'+id))return new Promise(resolve=>{late=resolve;});
  throw new Error('Unexpected request');
 };
 function Wrapper(){const [trip,setTrip]=React.useState({destination:'',start_date:'',end_date:'',people:'',budget:''});return React.createElement(Planner,{trip,onRestore:setTrip,onSelected:()=>{}});}
 await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:{status:'ready',user:{uid,isAnonymous:false},token:async expected=>{assert.equal(expected,uid);return 'synthetic-token';}}},React.createElement(Wrapper))));
 assert(container.textContent.includes('Hunza AI run · running'));assert(container.textContent.includes('1 of 7 agent checkpoints'));assert(button('Run Hunza AI agents').disabled);assert.equal(posts.length,0);
 assert.equal(container.querySelector('input[type="number"]').value,'2');assert(container.textContent.includes('inspect_requirements'));
 const ref=JSON.parse(localStorage.getItem('roamify-agent-run:'+uid));assert.deepEqual(Object.keys(ref).sort(),['dismissed','id']);assert.equal(ref.id,id);
 await act(async()=>button('Cancel AI run').click());assert(container.textContent.includes('Hunza AI run · cancelled'));assert.equal(posts.length,1);
 await act(async()=>late(response(running)));assert(container.textContent.includes('Hunza AI run · cancelled'));assert(!button('Cancel AI run'));await unmount();localStorage.removeItem('roamify-agent-run:'+uid);
});

test('G4 failed-step retry preserves checkpoints and uses the existing run endpoint',async()=>{
 await mount();const Planner=require(`${base}/.test-build/components/travel-agent-planner.js`).default;
 const uid='g4-retry-owner',id='e'.repeat(32),request={planning:{trip:{...valid,people:3,budget:80000},rooms:2,origin:'Islamabad',visitor_category:'domestic',adults_only_confirmed:true},notes:'',pace:'balanced',avoid_strenuous:false};
 const failed={run_id:id,state:'failed',attempt:2,request,stage:'complete',completed_agents:['supervisor','accommodation'],can_retry:true,error_code:'GEMINI_TIMEOUT',progress:[],tool_progress:[]};let retries=0;
 globalThis.fetch=async(url,opts)=>{if(url.endsWith('/current'))return response({run:failed});if(url.endsWith('/retry')){assert.deepEqual(JSON.parse(opts.body),{});retries++;return response({...failed,state:'queued',stage:'queued',can_retry:false,error_code:null});}if(url.endsWith('/'+id))return response({...failed,state:'queued',stage:'queued',can_retry:false,error_code:null});throw new Error('Unexpected endpoint');};
 await act(async()=>root.render(React.createElement(AuthContext.Provider,{value:{status:'ready',user:{uid,isAnonymous:false},token:async()=> 'synthetic-token'}},React.createElement(Planner,{trip:valid,onSelected:()=>{}}))));
 assert(container.textContent.includes('2 of 7 agent checkpoints'));await act(async()=>button('Retry failed step').click());assert.equal(retries,1);assert(container.textContent.includes('Hunza AI run · queued'));assert(container.textContent.includes('2 of 7 agent checkpoints'));await unmount();localStorage.removeItem('roamify-agent-run:'+uid);
});


test('G5 quote review requires three explicit acknowledgements and submits only the exact version',async()=>{
 await mount();const {ApprovalPanel}=require(`${base}/.test-build/components/manual-bookings.js`);
 const review={id:'a'.repeat(32),revision:1,review_hash:'b'.repeat(64),state:'awaiting_approval',quote_valid:true,can_approve:true,can_submit:false,missing:[],notices:['Manual request is not a reservation.'],request:{trip:{...valid,people:3},rooms:2,origin:'Islamabad'},plan:{tier:'economy',total_minor:38000,within_budget:true,effective_until:new Date(Date.now()+3600000).toISOString(),components:[]}};let sent=null,submitted=null;
 const render=async v=>act(async()=>root.render(React.createElement(ApprovalPanel,{review:v,busy:false,onApprove:b=>sent=b,onSubmit:b=>submitted=b})));
 await render(review);assert.equal(sent,null);assert(button('Approve this exact quote').disabled);
 for(const input of container.querySelectorAll('input[type=checkbox]'))await act(async()=>input.click());
 await act(async()=>button('Approve this exact quote').click());assert.deepEqual(Object.keys(sent).sort(),['expected_revision','manual_request_understood','review_hash','scope_and_total_accepted','supplier_terms_read']);assert.equal(submitted,null);
 await render({...review,state:'approved',revision:2,can_approve:false,can_submit:true});assert(!button('Approve this exact quote'));await act(async()=>button('Submit manual booking request').click());assert.deepEqual(submitted,{review_hash:review.review_hash,expected_revision:2});
 await render({...review,can_approve:false,state:'needs_information',missing:['Actual cancellation terms missing.']});assert(!button('Approve this exact quote'));assert(!button('Submit manual booking request'));assert(container.textContent.includes('Approval blocked'));await unmount();
});

test('G5 supplier tracking separates partial confirmations, manual final evidence and cancellation',async()=>{
 await mount();const {RequestPanel}=require(`${base}/.test-build/components/manual-bookings.js`);
 const plan={tier:'economy',total_minor:38000,effective_until:new Date(Date.now()+3600000).toISOString(),components:[]};const record={id:'c'.repeat(32),revision:2,trip:{...valid,people:3},tier:'economy',plan,approved_total_minor:38000,quote_valid:true,missing:[],state:'partially_confirmed',status_label:'Some supplier confirmations recorded — trip incomplete',all_supplier_confirmations_recorded:false,components:[{component_id:'hotel',supplier:'SYNTHETIC hotel',category:'stay',status:'confirmed',supplier_reference:'QA-ONLY'},{component_id:'bus',supplier:'SYNTHETIC bus',category:'transport',status:'pending'}]};let withdrawal;
 const render=async d=>act(async()=>root.render(React.createElement(RequestPanel,{record:d,events:{items:[]},admin:false,busy:false,onWithdraw:b=>withdrawal=b})));
 await render(record);assert(container.textContent.includes('A complete reservation has not been confirmed'));assert(container.textContent.includes('not collected'));assert(!container.textContent.includes('Booking confirmed'));await act(async()=>button('Request withdrawal / cancellation').click());assert.deepEqual(withdrawal,{expected_revision:2});
 await render({...record,state:'cancellation_requested',cancel_requested_at:new Date().toISOString()});assert(!button('Request withdrawal / cancellation'));assert(container.textContent.includes('no refund is implied'));
 await render({...record,state:'supplier_confirmed',all_supplier_confirmations_recorded:true,status_label:'All supplier confirmations recorded (manual)'});assert(!container.textContent.includes('A complete reservation has not been confirmed'));assert(container.textContent.includes('not live supplier API confirmations'));await unmount();
});


test('G5 refresh retains the approved review, disables actions while rechecking and clears on signout',async()=>{
 await mount();const ManualBookings=require(`${base}/.test-build/components/manual-bookings.js`).default;
 const {AppRouterContext}=require('next/dist/shared/lib/app-router-context.shared-runtime');
 const {SearchParamsContext}=require('next/dist/shared/lib/hooks-client-context.shared-runtime');
 const id='7'.repeat(32),hash='8'.repeat(64),review={id,revision:1,review_hash:hash,state:'awaiting_approval',quote_valid:true,can_approve:true,can_submit:false,missing:[],notices:['No reservation is made.'],request:{trip:{...valid,people:3},rooms:2,origin:'Islamabad'},plan:{tier:'economy',total_minor:38000,within_budget:true,effective_until:new Date(Date.now()+3600000).toISOString(),components:[]}};
 let reads=0,finishRefresh;const approved={...review,revision:2,state:'approved',can_approve:false,can_submit:true};
 globalThis.fetch=async(url,opts)=>{if(url.endsWith('/booking-requests'))return response({items:[],next_cursor:null});if(url.endsWith('/approve'))return response(approved);if(url.endsWith('/booking-reviews/'+id)){reads++;if(reads>1)return new Promise(resolve=>{finishRefresh=resolve;});return response(review);}throw new Error('Unexpected G5 endpoint');};
 const owner={status:'ready',user:{uid:'g5-refresh-owner',isAnonymous:false},token:async()=> 'synthetic-token'};
 const render=async auth=>act(async()=>root.render(React.createElement(AppRouterContext.Provider,{value:{replace:()=>{},push:()=>{}}},React.createElement(SearchParamsContext.Provider,{value:new URLSearchParams('review='+id)},React.createElement(AuthContext.Provider,{value:auth},React.createElement(ManualBookings))))));
 await render(owner);for(const check of container.querySelectorAll('input[type=checkbox]'))await act(async()=>check.click());
 await act(async()=>button('Approve this exact quote').click());
 assert.equal(reads,2);assert(container.textContent.includes('Quote approved. No request sent yet.'));assert(container.textContent.includes('Refreshing records'));assert(button('Submit manual booking request').disabled);
 await render({status:'ready',user:null});assert(!container.textContent.includes('Quote approved. No request sent yet.'));assert(container.textContent.includes('Sign in to view your private requests'));
 await act(async()=>finishRefresh(response(approved)));assert(!button('Submit manual booking request'));await unmount();
});
