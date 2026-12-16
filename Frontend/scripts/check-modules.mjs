// Run against the started Next.js/FastAPI pair. Forecast checks do not call Gemini.
import assert from 'node:assert/strict';
import { modules } from '../lib/modules.mjs';
import { todayInPakistan } from '../lib/trip.mjs';
import { adaptForecast } from '../lib/plan-adapter.mjs';
const base = new URL(process.argv[2] || 'http://localhost:3001');
for (const module of modules) {
  const response = await fetch(new URL(module.path, base), { signal: AbortSignal.timeout(15000) });
  assert.equal(response.status, 200, module.path);
  const html = await response.text();
  assert(html.includes(module.title), `${module.path}: page heading missing`);
  assert(html.includes(`href="${module.path}"`));
  console.log(`Page OK: ${module.path}`);
}
const today = todayInPakistan();
const params = new URLSearchParams({ destination: 'Hunza', start_date: today, end_date: today });
const weather = await fetch(new URL(`/api/weather?${params}`, base), { signal: AbortSignal.timeout(15000) });
assert.equal(weather.status, 200);
const data = adaptForecast(await weather.json(), [today]);
console.log(`Standalone weather: ${data.status}; ${data.days.length} forecast day(s).`);
const invalid = await fetch(new URL(`/api/weather?${new URLSearchParams({ destination: 'Unknown', start_date: today, end_date: today })}`, base));
assert.equal(invalid.status, 422);
console.log('Eight-page routes and standalone weather integration passed.');
