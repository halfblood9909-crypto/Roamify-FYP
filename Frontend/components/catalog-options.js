'use client';
import { useState } from 'react';
import Link from 'next/link';
import { useTrip } from './trip-provider';
import { money } from '../lib/trip.mjs';
import TravelImage from './travel-image';
import { destinationArt } from '../lib/travel-art.mjs';

const units = { room_night: '/ room / night', room_day: '/ room / day', room_quote: '/ seasonal room quote', vehicle_one_way: '/ vehicle / one way', vehicle_back_to_back: '/ vehicle / back-to-back trip' };
function Evidence({ record }) {
  const p = record.provenance;
  if (!p?.source_url) return <p className="small">Fictional demo option · No live availability</p>;
  return <div className="catalog-evidence"><span className="status-pill">Public source reviewed · {p.recorded_on}</span><p>{p.price_basis}</p><ul>{p.limitations.map(note => <li key={note}>{note}</li>)}</ul><a className="text-action" href={p.source_url} target="_blank" rel="noreferrer">View supplier source ↗</a><p className="small">Source review confirms the published information only. Current price and access need confirmation.</p></div>;
}
export default function CatalogOptions({ kind, destination }) {
  const t = useTrip();
  const [source, setSource] = useState('all');
  const stay = kind === 'stays';
  const rows = t.inventory.filter(d => !destination || d.name === destination).flatMap(d => {
    const records = stay ? [d.hotel, ...(d.stay_options || []), ...(d.reviewed_stays || [])]
      : [d.transport, ...(d.transport_options || []), ...(d.reviewed_transport || [])];
    return records.map(record => ({ record, destination: d.name, region: d.region }));
  }).filter(({ record }) => source === 'all' || record.provenance?.source_type === source);
  const preference = stay ? t.draft.stay_id : t.draft.transport_id;
  function action(row) {
    if (row.record.planning_eligible === false) return <p className="quote-required">Quote required · Excluded from trip totals</p>;
    return <Link href="/planner" className="text-action" onClick={() => t.chooseOption(stay ? 'stay_id' : 'transport_id', row.destination, row.record.id)}>{preference === row.record.id && t.draft.destination === row.destination ? 'Selected for your next trip' : 'Use this demo option'} ↗</Link>;
  }
  return <><div className="catalog-source-toolbar"><label>Listing type<select aria-label={`${stay ? 'Stay' : 'Transport'} listing type`} value={source} onChange={e => setSource(e.target.value)}><option value="all">All listings</option><option value="curated">Reviewed supplier references</option><option value="sample">Priced demo planning options</option></select></label><p>{rows.length} option{rows.length === 1 ? '' : 's'} · Supplier references and fictional planning prices are labelled separately.</p></div>
    <div className={stay ? 'stay-collection' : 'transport-list'}>{rows.map(row => {
      const r = row.record, reviewed = r.planning_eligible === false;
      const price = reviewed ? r.advertised_price : stay ? r.nightly_price : r.return_price;
      const unit = reviewed ? units[r.provenance.price_unit] : stay ? '/ room / night' : 'return / person';
      return stay ? <article className="catalog-stay" key={r.id}><div className="stay-cover"><TravelImage art={destinationArt(row.destination)} /><span>{row.region}</span><strong>{row.destination}</strong><small>Generated destination concept · Not a property photo</small></div><div className="catalog-stay-body"><p className="eyebrow">{reviewed ? 'REVIEWED SUPPLIER REFERENCE' : 'FICTIONAL DEMO OPTION'}</p><h3>{r.name}</h3>{r.area&&<p>{r.area}</p>}<p><strong>{price === null ? 'PKR quote required' : money(price)}</strong> {unit}</p><p className="small">{(reviewed ? r.capacity : r.room_capacity) ? `${reviewed ? r.capacity : r.room_capacity}-person published capacity` : 'Capacity needs confirmation'}</p><Evidence record={r} />{action(row)}</div></article>
        : <article className="transport-row" key={r.id}><span className="transport-symbol">↔</span><div><span className="eyebrow">{reviewed ? 'REVIEWED SUPPLIER REFERENCE' : 'DEMO RETURN FARE'}</span><h3>{r.name}</h3><Evidence record={r} /></div><div className="transport-price"><strong>{price === null ? 'Quote required' : money(price)}</strong><span>{unit || 'PKR fare not confirmed'}</span>{action(row)}</div></article>;
    })}</div>{!rows.length && t.catalogStatus === 'ready' && <p>No listings match this filter.</p>}</>;
}

export function ReviewedActivities({destination}) {
 const t=useTrip();
 const rows=t.inventory.filter(d=>!destination||d.name===destination).flatMap(d=>(d.reviewed_activities||[]).map(record=>({record,destination:d.name})));
 return <section aria-label="Reviewed real activities"><div className="section-toolbar"><div><p className="eyebrow">REAL PLACES · REVIEWED SOURCES</p><h2>Explore the local story.</h2></div><span className="status-pill">{rows.length} reviewed references</span></div><p>These real places retain their source and review date. Entry fees and access must be confirmed; they are excluded from demo trip totals.</p><div className="reviewed-activity-grid">{rows.map(({record:r,destination:name})=><article className="reviewed-activity" key={r.id}><p className="eyebrow">{name} · {r.category}</p><h3>{r.name}</h3><p>{r.area}</p><p><strong>{r.advertised_price===null?'Entry price not confirmed':money(r.advertised_price)+' advertised from'}</strong></p><p className="small">Setting: {r.weather_suitability}. {r.suitability_basis}</p><Evidence record={r}/><p className="quote-required">Reference only · Excluded from trip totals</p></article>)}</div></section>;
}
