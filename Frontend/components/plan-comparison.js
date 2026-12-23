'use client';
import {useTrip} from './trip-provider';
import {money} from '../lib/trip.mjs';
const labels={economy:'Economy',standard:'Standard',premium:'Premium'};
export default function PlanComparison(){
 const t=useTrip(),set=t.recommendations;
 if(!set)return t.comparisonError?<p role="alert">{t.comparisonError}</p>:null;
 return <section id="plan-options" className="plan-comparison" aria-label="Compare three trip plans">
  <p className="eyebrow">ONE DESTINATION. THREE WAYS TO GO.</p><h2 tabIndex={-1} ref={!t.plan?t.headingRef:undefined}>Find your kind of journey.</h2>
  <p>{set.trip.destination} · {set.trip.people} travellers · {set.trip.start_date} → {set.trip.end_date}</p>
  <p className="small">{set.notice} Sample prices; cost bands do not guarantee service quality or luxury.</p>
  {t.stale&&<p role="status" className="stale">Your brief changed. Generate again before choosing an alternative.</p>}
  <div className="comparison-grid">{set.options.map((o,index)=>{
   const p=o.plan,selected=t.resultRef?.id===o.result_id;
   return <article key={o.result_id} className={`comparison-card ${o.tier}${selected?' chosen':''}`}>
    <div className="comparison-card-top"><span>0{index+1} / {labels[o.tier]}</span>{selected&&<span className="status-pill">Selected</span>}</div>
    <h3>{labels[o.tier]}</h3><p className="comparison-price">{money(p.total)}</p><p className={p.within_budget?'budget-state':'budget-state over'}>{p.within_budget?`${money(p.remaining)} left in your budget`:`${money(-p.remaining)} over budget`}</p>
    <p className="small">Whole-group demo estimate · {p.nights} nights</p><h4>{p.hotel.name}</h4><p>{p.rooms} room(s) · {p.transport.name}</p>
    <dl>{Object.entries(p.costs).map(([name,value])=><div key={name}><dt>{name}</dt><dd>{money(value)}</dd></div>)}</dl>
    <details><summary>View {labels[o.tier]} details</summary><ol>{p.days.map(day=><li key={day.date}><strong>{day.date}</strong> · {day.activity.name}</li>)}</ol><p className="small">{p.generation.message.replace(/Gemini/gi, 'The AI model')}</p></details>
    <button className={selected?'secondary':'primary'} aria-pressed={selected} disabled={t.stale||t.phase==='pending'} onClick={()=>t.chooseRecommendation(o.tier)}>{selected?`${labels[o.tier]} selected`:`Choose ${labels[o.tier]}`}</button>
   </article>;
  })}{set.unavailable_tiers.map(tier=><article className="comparison-card unavailable" key={tier}><h3>{labels[tier]}</h3><p>No additional distinct valid price level is available. No plan or price has been invented.</p></article>)}</div>
  {!t.plan&&<p role="status">Choose one plan to open its full itinerary, save it or download a PDF.</p>}
 </section>;
}
