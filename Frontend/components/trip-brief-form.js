import { todayInPakistan } from '../lib/trip.mjs';
import { useEffect, useState } from 'react';

const fields = [
  { name: 'start_date', label: 'Departure', type: 'date' },
  { name: 'end_date', label: 'Return', type: 'date' },
  { name: 'people', label: 'Travellers', type: 'number', min: 1, max: 20 },
  { name: 'budget', label: 'Total group budget · PKR', type: 'number', min: 1, max: 10000000 },
];
export default function TripBriefForm({ draft, destinations, inventory = [], catalogStatus, catalogError, onRetry, onChange, onSubmit, busy, slow, onCancel, errors, errorRef }) {
  const [today, setToday] = useState('');
  const collection = inventory.find(item => item.name === draft.destination);
  useEffect(() => { setToday(todayInPakistan()); }, []);
  return <section className="brief" id="planner" aria-labelledby="brief-title"><h2 id="brief-title">Where are we off to?</h2>
    <p className="origin-field">Starting from <strong>Islamabad</strong><span>· Return bus route in this first version.</span></p>
    {catalogStatus === 'loading' && <p role="status" className="catalog-message">Loading available destinations…</p>}
    {catalogStatus === 'error' && <div className="message error" role="alert"><p>{catalogError}</p><button type="button" className="link-button" onClick={onRetry}>Retry connection</button></div>}
    {catalogStatus === 'ready' && !destinations.length && <p className="message" role="status">No destinations are available. Please try again later.</p>}
    {Object.keys(errors).length > 0 && <div className="message error error-summary" ref={errorRef} role="alert" tabIndex={-1}><strong>Please check your trip details.</strong><ul>{Object.entries(errors).map(([field, message]) => <li key={field}>{field === '_form' ? message : <a href={`#${field}`}>{message}</a>}</li>)}</ul></div>}
    <form id="trip-form" onSubmit={onSubmit} noValidate aria-busy={busy}>
      <label className="field" htmlFor="destination">Where to?<select id="destination" name="destination" value={draft.destination} disabled={catalogStatus !== 'ready' || !destinations.length} onChange={event => onChange('destination', event.target.value)} aria-invalid={Boolean(errors.destination)} aria-describedby={errors.destination ? 'destination-error' : undefined}>
        {!draft.destination && <option value="">Choose a destination</option>}{destinations.map(item => <option key={item.name} value={item.name}>{item.name}</option>)}
      </select>{errors.destination && <span id="destination-error" className="field-error">{errors.destination}</span>}</label>
      {collection && [['stay_id', 'Stay preference', 'hotel', 'stay_options'], ['transport_id', 'Transport preference', 'transport', 'transport_options']].map(([field, label, primary, options]) => collection[options]?.length > 0 && <label className="field" key={field} htmlFor={field}>{label}<select id={field} disabled={catalogStatus!=='ready'} value={draft[field] || ''} onChange={e => onChange(field, e.target.value)} aria-invalid={Boolean(errors[field])}><option value="">Let the planner choose a demo option</option>{[collection[primary], ...collection[options]].map(record => <option key={record.id} value={record.id}>{record.name}</option>)}</select>{errors[field] && <span className="field-error">{errors[field]}</span>}</label>)}
      {fields.map(field => <label key={field.name} className="field" htmlFor={field.name}>{field.label}<input id={field.name} name={field.name} disabled={catalogStatus!=='ready'} type={field.type} value={draft[field.name]} min={field.type === 'date' ? today : field.min} max={field.max} step={field.type === 'number' ? 1 : undefined} required onChange={event => onChange(field.name, event.target.value)} aria-invalid={Boolean(errors[field.name])} aria-describedby={errors[field.name] ? `${field.name}-error` : undefined} />{errors[field.name] && <span id={`${field.name}-error`} className="field-error">{errors[field.name]}</span>}</label>)}
      <button className="primary" type="submit" disabled={busy || catalogStatus !== 'ready' || !destinations.length}>{busy ? 'Preparing your plan…' : 'Build my trip ↗'}</button>
      <p className="form-foot">1–14 nights · Budget for the whole group · Sample prices, no live bookings.</p>
    </form>
    {busy && <div className="generation-status"><p>{slow ? 'This is taking longer than usual. Your request is still running.' : 'Preparing your itinerary and checking the estimate…'}</p><button type="button" className="link-button" onClick={onCancel}>Cancel request</button></div>}
  </section>;
}
