'use client';
import TravelAssistant from './travel-assistant';
import RealPriceCheck from './real-price-check';
import { useState } from 'react';
import Link from 'next/link';
import { useTrip } from './trip-provider';
import CatalogOptions,{ReviewedActivities} from './catalog-options';
import {DemoCheckout,DemoReceipts} from './demo-receipts';
import { SaveTripControl } from './account-pages';
import TripBriefForm from './trip-brief-form';
import PlanResults from './plan-results';
import PlanComparison from './plan-comparison';
import { money, formatDay } from '../lib/trip.mjs';
import TravelImage from './travel-image';
import { travelArt, destinationArt, activityArt } from '../lib/travel-art.mjs';

export function PlannerView() {
  const t = useTrip();
  return <><TravelAssistant /><div className="planner-composition"><div className="planner-form-surface"><TripBriefForm inventory={t.inventory} draft={t.draft} destinations={t.destinations} catalogStatus={t.catalogStatus} catalogError={t.catalogError} onRetry={t.retryCatalog} onChange={t.change} onSubmit={t.submit} busy={t.phase === 'pending'} slow={t.slow} onCancel={() => t.cancelRequest()} errors={t.errors} errorRef={t.errorRef} /></div><aside className="planner-postcard"><TravelImage art={travelArt.forest} /><span>THE BEST PART?</span><h2>You haven’t<br /><em>been there yet.</em></h2><p>Five destinations. Three ways to go.</p><small>Generated retreat concept</small></aside></div>
    <p className={t.phase === 'pending' ? 'message' : 'screen-reader'} role="status">{t.announcement}</p>{t.requestError && <div className="message error" role="alert"><h3>Let’s give that another go.</h3><p>{t.requestError}</p></div>}
    <PlanComparison />
    {t.plan && <><SaveTripControl /><div className="next-steps"><span>Your trip details are connected.</span><Link href="/accommodation">Explore your stay ↗</Link><Link href="/weather">Check the weather ↗</Link><Link href="/cost">See the numbers ↗</Link></div><PlanResults plan={t.plan} stale={t.stale} headingRef={t.headingRef} /></>}
    {!t.plan && !t.recommendations && <div className="planning-principles"><div><span>01</span><h3>Your people. Your pace.</h3><p>Choose dates and a budget for the whole group.</p></div><div><span>02</span><h3>A thoughtful starting point.</h3><p>AI arranges approved sample activities; the server checks every price.</p></div><div><span>03</span><h3>A little room to wander.</h3><p>Review the forecast, the details and the estimate before you travel.</p></div></div>}
  </>;
}

function CatalogStatus() {
  const t = useTrip();
  return t.catalogStatus === 'error' ? <div className="message error" role="alert"><p>{t.catalogError}</p><button className="secondary" onClick={t.retryCatalog}>Retry catalog</button></div>
    : t.catalogStatus === 'loading' ? <p role="status" className="catalog-message">Loading the travel catalog…</p> : !t.inventory.length ? <p>No travel records are available yet.</p> : null;
}
function CatalogChooser({ destination, setDestination }) {
  const { destinations } = useTrip();
  return <label className="catalog-filter">EXPLORE A DESTINATION<select aria-label="Browse destination" value={destination} onChange={event => setDestination(event.target.value)}><option value="">All destinations</option>{destinations.map(item => <option key={item.name}>{item.name}</option>)}</select></label>;
}
export function AccommodationView() {
  const t = useTrip(), p = t.plan;
  const [destination, setDestination] = useState(p?.trip.destination || '');
  return <>{p && <section className="stay-feature"><div className="stay-illustration"><TravelImage art={travelArt.forest} /><span>YOUR PLACE IN {p.trip.destination.toUpperCase()}</span><div><strong>{String(p.rooms).padStart(2, '0')}</strong><p>room{p.rooms > 1 ? 's' : ''} to settle into</p></div><small>Fictional retreat concept · Not a property photograph</small></div><div className="stay-details"><span className="status-pill">Selected in your itinerary</span><h2>{p.hotel.name}</h2><p>A sample stay for your {p.nights}-night chapter in {p.trip.destination}.</p><div className="stay-facts"><span><strong>{p.trip.people}</strong>travellers</span><span><strong>{p.rooms}</strong>rooms</span><span><strong>{p.nights}</strong>nights</span></div><div className="selected-price"><strong>{money(p.hotel.nightly_price)}</strong><span>per room / night</span></div><p className="small">Capacity: {p.hotel.room_capacity || 2} people per room. Room type and availability are unverified.</p><Link href="/cost" className="text-action">See the whole-group estimate ↗</Link></div></section>}
    <div className="section-toolbar"><div><p className="eyebrow">THE CURRENT COLLECTION</p><h2>{p ? 'A few places to begin.' : 'Find your place to land.'}</h2></div><CatalogChooser destination={destination} setDestination={setDestination} /></div><CatalogStatus />
    <CatalogOptions kind="stays" destination={destination} />
    <p className="data-footnote">Reviewed references retain their original price basis and source date. Only labelled demo options can be included in an estimated itinerary; reviewed quotes need supplier confirmation first.</p></>;
}
export function TransportationView() {
  const t = useTrip(), p = t.plan;
  const [destination, setDestination] = useState(p?.trip.destination || '');
  return <><section className="journey-board photo-journey-board"><TravelImage art={travelArt.road} sizes="(max-width:900px) 100vw, 75vw" /><div><p className="eyebrow">YOUR STARTING POINT</p><h2>Islamabad</h2><p>Return travel, with the fare basis made clear.</p></div><div className="route-track"><span /> <i /> <b>↗</b> <i /> <span /></div><div><p className="eyebrow">YOUR NEXT CHAPTER</p><h2>{p?.trip.destination || destination || 'Somewhere new'}</h2><p>{p ? `${p.trip.people} travellers · ${money(p.costs.transport)} group estimate` : 'Choose a destination to explore the route.'}</p></div></section>
    <div className="section-toolbar"><div><p className="eyebrow">THERE & BACK</p><h2>The routes we know.</h2></div><CatalogChooser destination={destination} setDestination={setDestination} /></div><CatalogStatus />
    <CatalogOptions kind="transport" destination={destination} />
    <div className="editorial-note"><span>GOOD TO KNOW</span><p>A route estimate is a planning reference. Confirm schedules, road conditions and available seats with your operator before departure.</p></div></>;
}
export function ActivitiesView() {
  const t = useTrip(), p = t.plan;
  const [destination, setDestination] = useState(p?.trip.destination || '');
  return <>{p && <section className="activity-itinerary"><div className="section-toolbar"><div><p className="eyebrow">ALREADY IN YOUR CHAPTER</p><h2>Your days in {p.trip.destination}.</h2></div><Link href="/weather" className="text-action">View trip weather ↗</Link></div>{p.days.map(day => <div className="activity-day" key={day.date}><span className="activity-day-number">{String(day.day).padStart(2, '0')}</span><div><small>{formatDay(day.date)}</small><h3>{day.activity.name}</h3><p>{day.note}</p></div><strong>{money(day.activity.price)}<small>per person</small></strong></div>)}</section>}
    <div className="section-toolbar"><div><p className="eyebrow">FOLLOW YOUR CURIOSITY</p><h2>Small moments. Lasting memories.</h2></div><CatalogChooser destination={destination} setDestination={setDestination} /></div><CatalogStatus /><div className="experience-list">{t.inventory.filter(item => !destination || item.name === destination).flatMap(item => [...item.activities, ...(item.activity_options || [])].map((activity, i) => <article className="experience photo-experience" key={`${item.name}-${activity.name}`}><div className="experience-photo"><TravelImage art={activityArt(activity.name, item.name)} sizes="(max-width:600px) 90vw, 38vw" /><span>Generated visual concept</span></div><span className="experience-index">0{i + 1}</span><div><small>{item.name} · Sample activity</small><h3>{activity.name}</h3><p>Opening hours and local access have not been verified.</p></div><strong>{money(activity.price)}<small>per person / visit</small></strong></article>))}</div><ReviewedActivities destination={destination}/><p className="data-footnote">Itinerary activities use dated forecasts and explicit demo suitability labels. Adverse-policy dates prefer catalogued indoor demo options; missing weather remains uncertain. These labels do not verify supplier opening hours or road safety.</p></>;
}
export function EmptyTrip({ title = 'Your numbers start with a trip.', detail = 'Set a destination, dates and group budget. Your connected trip estimate will appear here.' }) {
  return <section className="empty-trip"><div className="empty-orbit" aria-hidden="true">↗</div><h2>{title}</h2><p>{detail}</p><Link href="/planner" className="primary">Create your trip ↗</Link></section>;
}
export function BudgetLedger({ plan }) {
  const colors = ['var(--primary)', 'var(--accent)', '#8d9e63', '#c2ccad'];
  return <div className="budget-ledger">{Object.entries(plan.costs).map(([category, value], index) => <div className="budget-line" key={category}><span className="budget-swatch" style={{ background: colors[index] }} /><div><strong>{category}</strong><small>{category === 'accommodation' ? `${plan.rooms} room(s) × ${plan.nights} nights` : category === 'transport' ? `${plan.trip.people} travellers · return from Islamabad` : category === 'activities' ? `${plan.days.length} dated activities · per-person fees` : `${plan.trip.people} travellers × ${plan.days.length} days · service allowance`}</small></div><strong>{money(value)}</strong></div>)}</div>;
}
export function CostView() {
  const { plan: p, stale } = useTrip();
  if (!p) return <EmptyTrip />;
  return <><div className="budget-hero"><div><p className="eyebrow">YOUR WHOLE-GROUP ESTIMATE</p><h2>{money(p.total)}</h2><p>{p.trip.people} travellers · {p.rooms} rooms · {p.nights} nights · {p.trip.destination}</p></div><div className={`budget-balance ${!p.within_budget ? 'over' : ''}`}><span>{p.within_budget ? 'ROOM LEFT TO WANDER' : 'OVER YOUR BUDGET'}</span><strong>{money(Math.abs(p.remaining))}</strong><small>Group budget: {money(p.trip.budget)}</small></div></div>
    {stale && <p className="stale" role="status">This is your previous estimate. Regenerate the changed brief before using these costs.</p>}
    <div className="budget-composition"><section><div className="section-toolbar"><h2>Where the budget goes.</h2><span className="status-pill">Server-calculated · PKR</span></div><div className="budget-spectrum" aria-hidden="true">{Object.values(p.costs).map((value, index) => <span key={index} style={{ flexGrow: value || 0, background: ['var(--primary)', 'var(--accent)', '#8d9e63', '#c2ccad'][index] }} />)}</div><BudgetLedger plan={p} /><div className="budget-total"><span>Total estimated cost</span><strong>{money(p.total)}</strong></div></section><aside className="budget-assumptions"><p className="eyebrow">READ THE SMALL PRINT</p><h3>A clear starting point.</h3><p>Stay: {money(p.hotel.nightly_price)} / room / night. Transport: {money(p.transport.return_price)} return / person.</p><p>Fictional sample inventory and estimated fees. Local transfers and unlisted extras are excluded.</p><p>Keep a separate buffer and confirm current supplier prices before travelling.</p><Link href="/planner" className="text-action">Adjust your trip ↗</Link></aside></div><RealPriceCheck /></>;
}
export function PaymentsView() {
  const { plan: p, stale } = useTrip();
  return <><ol className="checkout-steps"><li className="active"><span>01</span>Review your trip</li><li><span>02</span>Demo payment</li><li><span>03</span>Receipt</li></ol><div className="checkout-composition"><section className="checkout-review"><p className="eyebrow">YOUR TRAVEL SUMMARY</p>{p ? <><h2>{p.trip.destination}, here’s the plan.</h2><p>{p.trip.start_date} → {p.trip.end_date} · {p.trip.people} travellers · {p.nights} nights</p><div className="checkout-selections"><div><small>STAY</small><strong>{p.hotel.name}</strong></div><div><small>RETURN TRAVEL</small><strong>{p.transport.name}</strong></div></div><BudgetLedger plan={p} /></> : <EmptyTrip title="First, a trip worth looking forward to." detail="Build a trip to review its dates, travel details and group estimate here." />}
      <div className="payment-method"><span className="method-mark">↗</span><div><strong>Demo payment</strong><p>No money will be charged; no supplier booking will be made.</p></div><span className="status-pill">Preview</span></div></section><aside className="checkout-summary"><div className="checkout-destination-photo"><TravelImage art={destinationArt(p?.trip.destination)} /><span>YOUR NEXT CHAPTER</span></div><p className="eyebrow">BEFORE THE NEXT STEP</p><h3>{p ? money(p.total) : 'Your trip total'}</h3><p>{p ? 'Sample estimate for the whole group.' : 'Available after you generate a trip.'}</p><hr /><h4>Your saved trip is the starting point.</h4><p>Confirm your saved snapshot to issue a stored demo receipt.</p>{stale && <p className="over">Your brief has changed. Update the itinerary first.</p>}<DemoCheckout /><p className="small">No card, wallet or bank details are collected.</p><Link href={p ? '/cost' : '/planner'} className="text-action">{p ? 'Review your estimate' : 'Build a trip'} ↗</Link></aside></div></>;
}
export function InvoicingView() { return <DemoReceipts />; }
