import { formatDay, money } from '../lib/trip.mjs';
import WeatherPanel from './weather-panel';
import PdfDownload from './pdf-download';
import {useTrip} from './trip-provider';

function PlanningDecisions({ planning }) {
  if (!planning) return null;
  return <details className="agent-decisions"><summary>How your trip was chosen</summary><p>{planning.explanation}</p><p>Cheapest feasible demo baseline: <strong>{money(planning.cheapest_feasible_total)}</strong>. {planning.budget_adjusted ? 'The over-budget proposal was replaced with this lower-cost baseline.' : 'The final itinerary may retain variety above the lowest-cost baseline.'}</p><div className="agent-ranking-grid">{[['Stays · full-group stay cost',planning.ranked_stays],['Transport · full-group return cost',planning.ranked_transport]].map(([title, rows]) => <section key={title}><h4>{title}</h4><ol>{rows.map(r => <li key={r.id}><strong>{r.name} — {money(r.group_subtotal)}</strong><p>{r.reason}</p></li>)}</ol></section>)}</div><p>{planning.activity_decisions.filter(d => d.restricted).length} date(s) restricted to indoor-labelled demo activities by forecast policy.</p>{planning.cautions.map(note => <p className="small" key={note}>{note}</p>)}</details>;
}

function CostLedger({ plan }) {
  return <aside className={`ledger${plan.within_budget ? '' : ' is-over'}`} aria-label="Travel budget"><div><p className="eyebrow">THE BIG PICTURE</p><h3>A little clarity. A lot more freedom.</h3>
    <p className="estimate">{money(plan.total)}</p><p className="small">Sample estimate · whole group</p><p className={`budget-state${plan.within_budget ? '' : ' over'}`}>{money(Math.abs(plan.remaining))} {plan.within_budget ? 'left in your budget' : 'over your budget'}</p>
    <label htmlFor="budget-progress" className="screen-reader">Estimated budget used</label><progress id="budget-progress" max="100" value={Math.min(100, plan.total / plan.trip.budget * 100)} aria-valuetext={`${Math.round(plan.total / plan.trip.budget * 100)} percent of budget; ${plan.within_budget ? 'within budget' : 'over budget'}`} />
    <div className="costs">{Object.entries(plan.costs).map(([category, cost]) => <div className="cost-row" key={category}><span>{category}</span><strong>{money(cost)}</strong></div>)}</div></div>
    <div><details><summary>What goes into this estimate?</summary><p>{plan.rooms} room(s) × {plan.nights} nights at {money(plan.hotel.nightly_price)} per room/night. Return transport: {money(plan.transport.return_price)} per person. Activity fees apply per person, per day. Meals use the service’s per-person daily allowance.</p></details><p className="ledger-foot">Your budget: {money(plan.trip.budget)}. Selected room capacity: up to {plan.hotel.room_capacity || 2} people each. Local transfers and unlisted extras are excluded; leave a separate buffer.</p></div>
    <WeatherPanel plan={plan} />
  </aside>;
}
export default function PlanResults({ plan, stale, headingRef }) {
  const trip=useTrip();
  return <section className="body-column" id="results" aria-labelledby="result-title"><div className="trip-cover"><div><p className="section-label">{plan.recommendation_tier?`${plan.recommendation_tier.toUpperCase()} / SELECTED SAMPLE ITINERARY`:'YOUR NEXT ADVENTURE / SAMPLE ITINERARY'}</p><h2 id="result-title" tabIndex={-1} ref={headingRef}>Notes from {plan.trip.destination}.</h2><p>{plan.trip.people} traveller(s) · {plan.rooms} room(s) · {plan.trip.start_date} to {plan.trip.end_date}</p><div className="route"><span>ISLAMABAD</span><hr aria-hidden="true" /><span>{plan.trip.destination.toUpperCase()}</span></div></div><div className="cover-note"><span className="big">{String(plan.days.length).padStart(2, '0')}</span><small>days / {plan.nights} nights</small></div></div>
    <div className="result-heading"><div><h3>Your trip, taking shape.</h3><p className="compact-budget">{money(plan.total)} estimated · {plan.within_budget ? 'within budget' : `${money(Math.abs(plan.remaining))} over budget`}</p></div><div className="document-actions"><PdfDownload kind="itinerary" id={trip.resultRef?.id} ownerUid={trip.resultRef?.ownerUid} disabled={stale}/><button type="button" className="secondary" disabled={stale} onClick={() => window.print()}>Print itinerary</button></div></div>
    {stale && <p className="stale" role="status">Previous itinerary — your brief or request has changed. Build again before using these costs.</p>}
    <p className="quiet-note"><strong>A starting point, not a booking.</strong> {plan.notice}</p>
    {plan.generation && <p className="generation-note"><strong>{plan.generation.method === 'gemini' ? 'AI-assisted arrangement' : 'Sample planning rules'}</strong> · {plan.generation.message.replace(/Gemini/gi, 'The AI model')}</p>}
    <PlanningDecisions planning={plan.planning} />
    <div className="result-grid"><div><div className="days">{plan.days.map(day => <article className="day" key={day.date}><span className="day-index">{String(day.day).padStart(2, '0')}</span><div><p className="day-date">{formatDay(day.date)}</p><h3>{day.activity.name}</h3><p>{day.note}</p><details><summary>Planning notes</summary><p>This is a sample sequence, not a timed route. Check opening hours, journey times and local conditions. Activities may repeat when the sample catalog runs out.</p></details><div className="day-meta"><span>Sample activity estimate</span><strong>{money(day.activity.price)} / person</strong></div></div></article>)}</div>
      <div className="option-grid"><article className="option"><p className="eyebrow">A PLACE TO LAND</p><h3>{plan.hotel.name}</h3><p>{plan.rooms} room(s) × {plan.nights} nights. Room type and availability are unverified.</p><span className="small">{money(plan.hotel.nightly_price)} / room / night</span></article><article className="option"><p className="eyebrow">THE WAY THERE & BACK</p><h3>{plan.transport.name}</h3><p>Return bus estimate from Islamabad. Seats and schedules are not confirmed; local transfers are excluded.</p><span className="small">{money(plan.transport.return_price)} return / person</span></article></div></div><CostLedger plan={plan} />
    </div>
  </section>;
}
