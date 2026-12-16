'use client';
import Link from 'next/link';
import { Hero, HowItWorks } from './landing';
import AppearanceSelect from './appearance-select';
import { modules } from '../lib/modules.mjs';
import { ModuleIcon } from './module-frame';
import { useTrip } from './trip-provider';
import TravelImage from './travel-image';
import { destinationArt, travelArt } from '../lib/travel-art.mjs';

export default function HomePage() {
  const { destinations, catalogStatus, retryCatalog, change } = useTrip();
  return <div className="shell home-shell"><header className="masthead"><Link href="/" className="wordmark">roamify</Link><nav className="home-nav" aria-label="Main navigation"><a href="#destinations">Destinations</a><Link href="/weather">Weather</Link><Link href="/planner" className="nav-plan">Plan a trip ↗</Link></nav><AppearanceSelect /></header>
    <main><Hero plannerHref="/planner" /><section className="home-destinations visual-destinations" id="destinations"><div className="destination-editorial-heading"><div><p className="eyebrow">FIVE PLACES. A THOUSAND LITTLE MOMENTS.</p><h2>Some places stay<br /><em>with you forever.</em></h2></div><p>Find mountain stillness, pine-scented mornings or a city that never runs out of stories.</p></div><div className="destination-photo-grid">{destinations.map((place, index) => <Link className={`destination-photo destination-photo-${index}`} href="/planner" key={place.name} onClick={() => change('destination', place.name)}><TravelImage art={destinationArt(place.name)} sizes="(max-width:600px) 90vw, (max-width:900px) 45vw, 40vw" /><span className="destination-number">0{index + 1}</span><div><small>{place.region}</small><h3>{place.name}</h3><span>Start your chapter ↗</span></div><p className="image-concept-label">Generated travel inspiration</p></Link>)}</div>{catalogStatus === 'error' && <button className="secondary" onClick={retryCatalog}>Retry destinations</button>}{catalogStatus === 'loading' && <p role="status">Finding your next destination…</p>}</section>
      <section className="home-journey-feature"><div className="journey-feature-image"><TravelImage art={travelArt.road} /><span>GO A LITTLE FURTHER.</span></div><div><p className="eyebrow">THE JOURNEY IS PART OF THE STORY</p><h2>Take the long way.<br /><em>Bring the right plan.</em></h2><p>From your first mountain morning to your last city stroll, keep your stay, route, experiences and budget in one connected trip.</p><Link href="/planner" className="primary">Make room for adventure ↗</Link><small>Original generated journey concept</small></div></section>
      <section className="home-modules"><p className="eyebrow">THE WHOLE JOURNEY, TOGETHER</p><h2>Less switching tabs.<br /><em>More looking forward.</em></h2><div className="home-module-grid">{modules.map((item, index) => <Link href={item.path} key={item.key}><ModuleIcon index={index} /><span>{item.label}<small>{item.short}</small></span><b>↗</b></Link>)}</div></section><HowItWorks plannerHref="/planner" /></main><footer className="footer"><strong>roamify · Open Horizons</strong><span>Hunza · Skardu · Murree · Swat · Lahore</span><Link href="/planner">Start your next chapter ↗</Link></footer>
  </div>;
}
