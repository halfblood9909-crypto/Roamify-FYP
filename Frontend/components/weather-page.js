'use client';
import { useEffect, useRef, useState } from 'react';
import { useTrip } from './trip-provider';
import { getForecast } from '../lib/api.mjs';
import { adaptForecast } from '../lib/plan-adapter.mjs';
import { todayInPakistan } from '../lib/trip.mjs';
import WeatherPanel from './weather-panel';

export function forecastDates(start, end) {
  const a = Date.parse(`${start}T12:00:00Z`), b = Date.parse(`${end}T12:00:00Z`);
  if (!Number.isFinite(a) || !Number.isFinite(b) || b < a || b-a > 14*86400000
    || new Date(a).toISOString().slice(0,10) !== start || new Date(b).toISOString().slice(0,10) !== end) return [];
  return Array.from({ length: (b-a)/86400000+1 }, (_, index) => new Date(a+index*86400000).toISOString().slice(0,10));
}
export default function WeatherPage() {
  const { plan, draft, destinations, catalogStatus, retryCatalog } = useTrip();
  const [query, setQuery] = useState({ destination: '', start_date: '', end_date: '' });
  const [lookup, setLookup] = useState(null), [phase, setPhase] = useState('idle'), [error, setError] = useState('');
  const active = useRef(null), sequence = useRef(0), edited = useRef(false), errorRef = useRef(null);
  useEffect(() => {
    if (edited.current) return;
    const source = plan?.trip || draft;
    setQuery({ destination: source.destination || destinations[0]?.name || '', start_date: source.start_date || todayInPakistan(), end_date: source.end_date || todayInPakistan() });
  }, [plan, draft.destination, destinations]);
  useEffect(() => () => { sequence.current += 1; active.current?.abort(); }, []);
  useEffect(() => { if (error) errorRef.current?.focus(); }, [error]);
  function change(field, value) {
    edited.current = true; sequence.current += 1; active.current?.abort(); active.current = null;
    setPhase('idle'); setError(''); setQuery(current => ({ ...current, [field]: value }));
  }
  async function submit(event) {
    event.preventDefault();
    if (active.current) return;
    const dates = forecastDates(query.start_date, query.end_date);
    if (!destinations.some(item => item.name === query.destination) || !dates.length || query.start_date < todayInPakistan()) {
      setError('Choose a supported destination and a valid forecast range of 1–15 days, starting today or later.'); return;
    }
    const controller = new AbortController(), key = ++sequence.current;
    active.current = controller; setPhase('pending'); setError('');
    const timer = setTimeout(() => controller.abort(), 10000);
    try {
      const forecast = adaptForecast(await getForecast(query, controller.signal), dates);
      if (key !== sequence.current) return;
      setLookup({ forecast, signature: JSON.stringify(query), destination: query.destination }); setPhase('success');
    } catch (cause) {
      if (key !== sequence.current) return;
      setPhase('error'); setError(controller.signal.aborted ? 'The weather service took too long. Please try again.' : cause.message);
    } finally {
      clearTimeout(timer); if (key === sequence.current) active.current = null;
    }
  }
  const display = lookup?.forecast || plan?.forecast;
  const changed = lookup && lookup.signature !== JSON.stringify(query);
  const lead = display?.days[0];
  return <><form className="weather-query" onSubmit={submit} noValidate aria-busy={phase === 'pending'}><label>Destination<select id="forecast-destination" value={query.destination} disabled={catalogStatus !== 'ready'} onChange={e => change('destination', e.target.value)}><option value="">Choose destination</option>{destinations.map(item => <option key={item.name}>{item.name}</option>)}</select></label><label>From<input id="forecast-start" type="date" value={query.start_date} onChange={e => change('start_date', e.target.value)} /></label><label>To<input id="forecast-end" type="date" value={query.end_date} onChange={e => change('end_date', e.target.value)} /></label><button className="primary" disabled={phase === 'pending' || catalogStatus !== 'ready'}>{phase === 'pending' ? 'Checking the sky…' : 'Check forecast ↗'}</button></form>
    {catalogStatus === 'error' && <button className="secondary" onClick={retryCatalog}>Retry destinations</button>}{error && <p ref={errorRef} tabIndex={-1} role="alert" className="message error">{error}</p>}
    <section className="weather-atmosphere"><div><p className="eyebrow">{lookup ? 'YOUR LATEST LOOKUP' : plan?.forecast ? 'FROM YOUR ITINERARY' : 'A LITTLE PREPARATION GOES A LONG WAY'}</p><h2>{lookup?.destination || plan?.trip.destination || 'Look ahead.'}</h2><p>{lead ? lead.condition : 'A forecast for your dates, when available.'}</p></div><div className="weather-temperature">{lead ? <><strong>{lead.high_c}<small>°C</small></strong><span>High · Low {lead.low_c} °C</span></> : <><strong>—<small>°C</small></strong><span>No temperature retrieved</span></>}</div><span className="weather-ring" aria-hidden="true" /></section>
    {changed && <p className="stale">Previous forecast shown. Check again for your changed destination or dates.</p>}{!lookup && plan?.forecast && <p className="data-footnote">This is the forecast returned with your itinerary. Check again to request an updated forecast; this does not change your itinerary.</p>}
    <div role="status" className="screen-reader">{phase === 'success' ? 'Forecast updated.' : phase === 'pending' ? 'Fetching actual weather data.' : ''}</div>
    {display ? <div className="standalone-forecast"><WeatherPanel plan={{ forecast: display, weather: display.message }} /></div> : <div className="editorial-note"><span>THE FORECAST, ON YOUR TERMS</span><p>Choose a destination and dates above. Daily forecasts extend up to 16 days ahead; later trips show an out-of-range notice. No itinerary or AI request is needed.</p></div>}
  </>;
}
