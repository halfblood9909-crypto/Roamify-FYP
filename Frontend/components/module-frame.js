'use client';
import Link from 'next/link';
import { modules } from '../lib/modules.mjs';
import AppearanceSelect from './appearance-select';
import { useTrip } from './trip-provider';
import TravelImage from './travel-image';
import { travelArt } from '../lib/travel-art.mjs';
import { AccountLabel } from './account-pages';

const paths = [
  'M12 3 3 7l9 4 9-4-9-4Zm-9 9 9 4 9-4M3 17l9 4 9-4',
  'M4 21V5h16v16M8 9h2m4 0h2M8 13h2m4 0h2M10 21v-4h4v4',
  'M5 17h14V6c0-3-14-3-14 0v11Zm0-6h14M7 21l2-4m8 4-2-4M8 14h.01M16 14h.01',
  'm12 3 3 6 6 3-6 3-3 6-3-6-6-3 6-3 3-6Z',
  'M8 17h10a4 4 0 0 0 0-8 6 6 0 0 0-11 0 4 4 0 0 0 1 8Zm-3-13 1 1m6-4v2m8 1-1 1',
  'M12 3v9h9A9 9 0 0 0 12 3Zm-4 2a9 9 0 1 0 12 12H8V5Z',
  'M3 6h18v14H3V6Zm0 4h18M6 16h5M5 6V3h14v3',
  'M6 3h9l4 4v14H6V3Zm8 0v5h5M9 12h7M9 16h7',
];
export function ModuleIcon({ index = 0 }) {
  return <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[index]} /></svg>;
}
function Navigation({ current }) {
  return <nav className="module-nav" aria-label="Travel modules">{modules.map((item, index) => <Link key={item.key} href={item.path} aria-current={item.key === current ? 'page' : undefined}><ModuleIcon index={index} /><span>{item.label}</span><small>{String(index + 1).padStart(2, '0')}</small></Link>)}</nav>;
}
export default function ModuleFrame({ kind, children }) {
  const { plan, stale, phase, clearTrip, recommendations } = useTrip();
  const page = modules.find(item => item.key === kind);
  const art = travelArt[{ planner: 'lake', accommodation: 'forest', transportation: 'road', activities: 'city', weather: 'lake', cost: 'road', payments: 'forest', invoicing: 'city' }[kind]];
  return <div className="workspace"><a className="skip" href="#module-content">Skip to page content</a>
    <aside className="workspace-sidebar"><Link href="/" className="workspace-brand">roamify<span>OPEN HORIZONS</span></Link><p className="sidebar-caption">A LITTLE FURTHER.</p><Navigation current={kind} /><div className="sidebar-bottom"><span className="sidebar-dot" />Five places. Endless possibilities.<p>Made for exploring Pakistan.</p><Link href="/">Back to the open road ↗</Link></div></aside>
    <div className="workspace-body"><header className="workspace-topbar"><Link href="/" className="mobile-brand">roamify</Link><div className="breadcrumb">Your travel workspace <span>/</span> <strong>{page.label}</strong></div><div className="workspace-tools"><AccountLabel /><AppearanceSelect /></div></header>
      <details className="mobile-module-menu"><summary>Explore travel modules <span>☰</span></summary><Navigation current={kind} /></details>
      <div className="current-trip"><div><span className="context-label">CURRENT TRIP</span>{plan ? <p><strong>{plan.trip.destination}</strong><span>{plan.trip.start_date} → {plan.trip.end_date} · {plan.trip.people} travellers</span></p> : <p><strong>Your next adventure is waiting.</strong><span>Build a trip to connect your travel details.</span></p>}</div><div className="trip-context-actions">{phase === 'pending' && <span role="status">Preparing your trip…</span>}{plan && <><span className={`status-pill ${stale ? 'warning' : ''}`}>{stale ? 'Needs updating' : plan.recommendation_tier?`${plan.recommendation_tier.toUpperCase()} selected`:'Trip preview'}</span><button className="text-action" onClick={clearTrip}>Clear</button></>}<Link href={recommendations?'/planner#plan-options':'/planner'} className="text-action">{recommendations?'Compare plans':plan ? 'Edit trip' : 'Plan a trip'} ↗</Link></div></div>
      <main id="module-content" className={`module-content module-${kind}`}><div className="module-heading visual-heading"><div className="visual-heading-copy"><p className="eyebrow">{page.short}</p><h1>{page.title}<br /><em>{page.accent}</em></h1><p>{page.description}</p></div><figure className="module-travel-cover"><TravelImage art={art} preload sizes="(max-width: 600px) 100vw, (max-width: 900px) 45vw, 36vw" /><figcaption><span>THE OPEN HORIZONS COLLECTION</span><strong>{art.caption}.</strong><small>Generated travel concept</small></figcaption><span className="photo-stamp" aria-hidden="true">r.</span></figure></div>{children}</main>
      <footer className="workspace-footer"><span>roamify · A little further, a little freer.</span><span>Sample travel estimates · No supplier bookings</span></footer>
    </div>
  </div>;
}
