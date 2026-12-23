'use client';
import {useState,useEffect,useRef} from 'react';
import Image from 'next/image';
import {BannerImage} from '../../components/banner-image';
import {demos} from '../../lib/demo-datasets';
import data from '../../public/hunza-demo.json';
import photos from '../../lib/verified-listing-images.json';
import {planHunza} from '../../lib/hunza-demo.mjs';
import {getForecast} from '../../lib/api.mjs';
import {money,todayInPakistan} from '../../lib/trip.mjs';
import {Landscape} from '../../components/daily-weather';
import {useBannerRotation} from '../../components/use-banner-rotation';
import {weatherScene} from '../../lib/weather-scene.mjs';
import s from './demo.module.css';

const standalone=false;
const roles=['supervisor','accommodation','transport','weather','activities','itinerary','budget'];
const initial={people:data.defaultPeople,budget:data.defaultBudget};
const listing=(city,id)=>photos[city.toLowerCase()+'-reviewed-'+id];
const views=['attabad','passu','altit'];

function DemoBanner({nights,destination,views}){
 const [index]=useBannerRotation('demo',views.length);
 const image=listing(destination,views[index]);
 return <section className={s.hero}>
  <BannerImage src={image.src} alt={image.alt} sizes="100vw"/>
  <div><span>FYP DEMO &nbsp; / &nbsp; ISLAMABAD ROUND TRIP</span>
   <h1>Your trip to <em>{destination}.</em></h1>
   <p>{nights} {nights===1?'night':'nights'} · Demo rates · {standalone?'Offline · No forecast':'Open-Meteo forecast'} · No booking</p>
  </div>
  <small><a href={image.source_page}>{image.author||(destination==='Hunza'?'GB Tourism':'Photo source')}</a>
   {image.license&&<> · <a href={`https://creativecommons.org/licenses/by-sa/${image.license}/`}>CC BY-SA {image.license}</a></>}
  </small>
 </section>;
}
function addDays(start,offset){
 return new Date(Date.parse(start)+offset*86400000).toISOString().slice(0,10);
}

export default function Demo({trip=null,preview=false,dataset=data,onDestination}={}){
 const destination=dataset.destination;
 const photo=id=>listing(destination,id);
 const groupInput=trip?{people:Number(trip.people),budget:Number(trip.budget)}:initial;
 const [today,setToday]=useState('');
 const [departure,setDeparture]=useState(trip?.start_date||'');
 const [duration,setDuration]=useState(3);
 const nights=trip?(Date.parse(trip.end_date)-Date.parse(trip.start_date))/86400000:duration;
 const calendar=Array.from({length:nights+1},(_,i)=>departure?addDays(departure,i):'');
 const end=calendar.at(-1);
 const abort=useRef(null);
 const [forecast,setForecast]=useState(null);
 const [loading,setLoading]=useState(!standalone);
 const [reload,setReload]=useState(0);
 const [draft,setDraft]=useState(groupInput);
 const [request,setRequest]=useState(groupInput);
 useEffect(()=>{
  const now=todayInPakistan();
  setToday(now);
  if(!trip)setDeparture(now);
  const timer=trip?setTimeout(()=>{
   document.getElementById('comparison')?.scrollIntoView({block:'start'});
   if(!preview)generate(groupInput);
  },0):null;
  return ()=>{clearTimeout(timer);abort.current?.abort()};
 },[]);
 useEffect(()=>{
  if(!departure||standalone|| (trip&&!preview&&reload===0))return;
  const controller=new AbortController();
  const timer=setTimeout(()=>controller.abort(),12000);
  let active=true;
  setLoading(true);
  getForecast({destination,start_date:departure,end_date:end},controller.signal)
   .then(f=>{if(active)setForecast(f)})
   .catch(()=>{if(active)setForecast(null)})
   .finally(()=>{clearTimeout(timer);if(active)setLoading(false)});
  return ()=>{active=false;clearTimeout(timer);controller.abort()};
 },[destination,departure,end,reload]);
 const [selected,setSelected]=useState(null);
 const [focus,setFocus]=useState('heritage');
 const [result,setResult]=useState(null);
 const [busy,setBusy]=useState(Boolean(trip&&!preview));
 const [quick,setQuick]=useState(standalone||preview);
 const [events,setEvents]=useState([]);
 const [error,setError]=useState('');
 const [snapshot,setSnapshot]=useState(null);
 const live=result?.forecast||snapshot||forecast;
 const missing=calendar.filter(date=>!live?.days.some(d=>d.date===date));
 const comparison=busy?null:result||(quick?planHunza(dataset,request.people,request.budget,calendar,live):null);
 const {plans=[],recommended}=comparison||{};
 const statuses=roles.map(role=>events.filter(e=>e.role===role&&!e.tool).at(-1)?.status||'waiting');
 function editGroup(next){
  clearAI();setSelected(null);setDraft(next);
  const people=Number(next.people),budget=Number(next.budget);
  if(Number.isInteger(people)&&people>=1&&people<=20&&Number.isInteger(budget)&&budget>=1&&budget<=10000000)setRequest({people,budget});
 }
 function changeDates(start,count){
  if(!standalone)setLoading(Boolean(start));
  clearAI();setForecast(null);setDeparture(start);setDuration(count);setSelected(null);
 }
 function clearAI(){setSnapshot(null);setResult(null);setEvents([]);setError('')}
 async function generate(group){
  if(abort.current)return;
  setQuick(false);
  abort.current=new AbortController();
  const timer=setTimeout(()=>abort.current.abort(),255000);
  setBusy(true);
  try{
   const response=await fetch('/api/demo/hunza/agents',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({...group,destination,focus,start_date:departure,end_date:end}),signal:abort.current.signal});
   if(response.status===422)throw new Error('Check the trip dates, travellers and budget.');
   if(!response.ok)throw new Error('Roamify Compass is unavailable. Use Start-Roamify.cmd and open localhost:3001/demo.');
   const reader=response.body.pipeThrough(new TextDecoderStream()).getReader();
   let buffer='';
   while(true){
    const {done,value}=await reader.read();
    if(done)throw new Error('Connection interrupted. Retry the AI run.');
    buffer+=value;
    const lines=buffer.split('\n');buffer=lines.pop();
    for(const line of lines){
     if(!line.trim())continue;
     const event=JSON.parse(line);
     if(event.forecast){setLoading(false);setForecast(event.forecast);setSnapshot(event.forecast);continue}
     if(event.error)throw new Error('AI run stopped · '+event.error.replaceAll('_',' '));
     if(event.result){
      if(event.result.mode!=='gemini_demo'||event.result.plans?.length!==3||event.result.agents?.length!==roles.length||
        !roles.every(role=>event.result.agents.some(agent=>agent.role===role)))throw new Error('Incomplete AI response.');
      setResult(event.result);return;
     }
     setEvents(previous=>[...previous,event]);
    }
   }
  }catch(e){setError(e.message||'Unable to reach Roamify Compass.')}
  finally{clearTimeout(timer);abort.current=null;setBusy(false);setLoading(false)}
 }
 const current=plans.find(p=>p.name===(selected||recommended))||plans[0];
 const dirty=Number(draft.people)!==request.people||Number(draft.budget)!==request.budget;
 function submit(e){
  e.preventDefault();
  const group={people:Number(draft.people),budget:Number(draft.budget)};
  clearAI();setRequest(group);
  if(!standalone&&e.nativeEvent.submitter?.value!=='local')generate(group);
  else setQuick(true);
  setSelected(null);
  document.getElementById('comparison').scrollIntoView({block:'start'});
 }
 return <div className={s.page}>
  {!trip&&<>
  <header><a href="/planner" className={s.logo}>roamify</a><a href={`/${destination.toLowerCase()}-demo.json`} download>Download dataset ↓</a><a href="/planner">Live planner ↗</a></header>
  <DemoBanner nights={nights} destination={destination} views={dataset.views||views}/>
  <div className={s.presets} aria-label="Example groups">
   {dataset.examples.map(example=><button key={example.name} disabled={busy} onClick={()=>editGroup({people:example.people,budget:example.budget})}>
    {example.name} · {example.people} · {money(example.budget)}
   </button>)}
  </div>
  <form onSubmit={submit} aria-busy={busy}>
   {onDestination&&<label>Destination<select value={destination} disabled={busy} onChange={e=>onDestination(e.target.value)}>{Object.keys(demos).map(city=><option key={city}>{city}</option>)}</select></label>}
   <label>{destination} departure<input type="date" value={departure} min={today} max="9999-12-28" required disabled={busy} onChange={e=>changeDates(e.target.value,duration)}/></label>
   <label>Length of stay<select value={duration} disabled={busy} onChange={e=>changeDates(departure,Number(e.target.value))}>{[1,2,3].map(n=><option key={n} value={n}>{n} {n===1?'night':'nights'}</option>)}</select></label>
   <label>Travellers<input disabled={busy} type="number" min="1" max="20" required value={draft.people} onChange={e=>{editGroup({...draft,people:e.target.value})}}/></label>
   <label>Group budget · PKR<input disabled={busy} type="number" min="1" max="10000000" required value={draft.budget} onChange={e=>{editGroup({...draft,budget:e.target.value})}}/></label>
   {!standalone&&<label>AI preference<select disabled={busy} value={focus} onChange={e=>{setFocus(e.target.value);clearAI()}}>
    <option value="heritage">Local heritage</option><option value="photography">Photography</option><option value="food">Local food</option><option value="value">Lower activity fees</option>
   </select></label>}
   <div className={s.actions}>
    {!standalone&&<button value="ai" disabled={busy}>{busy?'Compass is planning…':'Generate with Compass ↗'}</button>}
    <button value="local" disabled={busy}>Generate 3 plans · {standalone?"Offline":"Quick comparison"}</button>
   </div>
  </form>
  </>}
  <section className={s.run} id="comparison" aria-live="polite">
   {busy?<div className={s.planning}>
    <span className={s.spinner} aria-hidden="true"/>
    <div><strong>Compass is planning your trip to {destination}…</strong>
     <p>{statuses.filter(status=>status==='completed').length} of {roles.length} agents complete</p>
    </div>
   </div>:<>
   {trip&&<><h2>{destination} · {trip.start_date} → {trip.end_date}</h2>
    <p>Islamabad round trip · {nights} {nights===1?'night':'nights'} · Demo prices · No booking.</p>
    {nights<3&&<p>Short trip · Activities on travel days depend on arrival and departure times. Confirm road access and travel time separately.</p>}
    <div className={s.actions}>
     <label>AI preference<select disabled={busy} value={focus} onChange={e=>{clearAI();setFocus(e.target.value)}}>
      <option value="heritage">Local heritage</option><option value="photography">Photography</option><option value="food">Local food</option><option value="value">Lower activity fees</option>
     </select></label>
     <button disabled={busy} onClick={()=>{clearAI();setSelected(null);generate(request)}}>{busy?'Compass is planning…':'Regenerate with Compass'}</button>
    </div>
   </>}
   {comparison&&<strong>{result?'Roamify Compass · 3 validated demo plans':'Local calculation · No AI result'}</strong>}
   {!standalone&&!error&&<p>{result?'Demo rates. Select a plan to inspect its activities.':'Choose a preference, then generate with Compass. Allow 2–4 minutes. Weather follows your trip dates.'}</p>}
   <div className={s.outlook}>
    {standalone?<p>Offline · No live forecast. Indoor activities are provisional.</p>:loading&&!snapshot?<p>Checking {destination} weather…</p>:<>
     {live?.days.length>0&&<p><a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo ↗</a> · {live.location} · {live.days.length}/{calendar.length} dates · Retrieved {new Date(live.fetched_at).toLocaleString('en-GB',{timeZone:'Asia/Karachi'})} PKT</p>}
     {missing.length>0&&<p>Forecast unavailable for {missing.join(', ')}. Indoor options are provisional. {live?.message}</p>}
     <button disabled={busy||!departure} onClick={()=>{clearAI();setForecast(null);setReload(n=>n+1)}}>Refresh forecast</button>
    </>}
   </div>
   {error&&<p role="alert">{error} Retry Compass or choose Quick comparison separately.</p>}
   </>}
   {(busy||result)&&<ol>{roles.map((role,index)=>{
    const status=result?'completed':statuses[index];
    return <li key={role} data-state={status}>{role} · {status}</li>
   })}</ol>}
   {!busy&&result&&<details><summary>Inspect agent tool calls</summary>
    {result.agents.map(a=><p key={a.role}><b>{a.role}</b> · {a.tool_calls.map(t=>t.tool+' ('+t.status+')').join(' → ')}</p>)}
   </details>}
  </section>
  {comparison&&<>
  <div className={s.heading}>
   <h2>Compare your plans</h2>
   <span>{request.people} travellers · {money(request.budget)} group budget</span>
  </div>
  <p role="status">{dirty?'Enter valid whole numbers. Showing the last valid group.':recommended?recommended+' is the highest tier within budget.':'All three plans exceed this budget.'}</p>
  <div className={s.cards} data-compass={Boolean(result)}>
   {plans.map(p=><article key={p.name} data-active={current.name===p.name}>
    <div className={s.picture}><Image src={photo(p.photo).src} alt={photo(p.photo).alt} fill sizes="(max-width: 800px) 100vw, 420px" quality={90}/>
     <a href={photo(p.photo).source_page}>Photo source ↗</a></div>
    <div className={s.body}>
     <h3>{p.name}</h3><strong>{money(p.total)}</strong>
     <p className={s.balance} data-over={p.balance<0}>{money(Math.abs(p.balance))} {p.balance<0?'over budget':'left'}</p>
     <p>{p.hotel} · {p.rooms} {p.rooms===1?'room':'rooms'}</p><p>{p.transport} · {p.units} {p.capacity===1?'ticket(s)':'vehicle(s)'}</p>
     <p className={s.share}>≈ {money(Math.round(p.total/request.people))} per person</p>
     <dl>{Object.entries(p.costs).map(([category,amount])=><div key={category}><dt>{category}</dt><dd>{money(amount)}</dd></div>)}</dl>
     <button aria-pressed={current.name===p.name} onClick={()=>{setSelected(p.name);document.getElementById('days').scrollIntoView({block:'start'});}}>View {p.name} itinerary ↓</button>
    </div>
   </article>)}
  </div>
  <div id="days" className={s.heading}><h2>{current.name} itinerary</h2><strong aria-live="polite">{money(current.total)} · group total</strong></div>
  <p>Activities follow the forecast for {destination==='Hunza'?'Karimabad, Hunza':destination}. Check road access and opening times separately.</p>
  <div className={s.days}>{current.days.map((d,i)=><article key={i}>
   <Landscape kind={weatherScene(d.weather.code)}/>
   <div className={s.body}>
    <strong>Day {i+1} · {calendar[i]}</strong>
    {d.weather.code==null?<p>{loading&&!snapshot?'Checking forecast…':'Forecast unavailable'}</p>:<>
     <p>{d.weather.name}</p><p>{d.weather.low_c}°C to {d.weather.high_c}°C</p>
     {d.weather.precipitation_probability!=null&&<p>Precipitation {d.weather.precipitation_probability}%</p>}
    </>}
    <small>{d.setting} · {d.route}</small>
    <h4>{d.activity}</h4>
    <p>{d.price?money(d.price)+' for the group':'Included'}</p>
    {d.weather.indoor&&<p>{d.setting==='Travel'?'Check road conditions before departure.':d.weather.code==null?'Indoor backup only.':'Indoor choice due to '+d.weather.name.toLowerCase()+'.'}</p>}
   </div>
  </article>)}</div>
  <details><summary>How the {current.name} total is calculated</summary>
   <p>{current.rooms} rooms × {nights} {nights===1?'night':'nights'} × {money(current.nightly)}. Two travellers per room.</p>
   <p>{current.units} return {current.capacity===1?'tickets':'vehicles'} × {money(current.returnRate)}. Local transfers cost {money(current.localPerGroup)} per group of up to three.</p>
   <p>{request.people} travellers × {nights+1} days × {money(current.mealsPerPersonDay)} for meals. Activity prices above are group amounts.</p>
   <p>All amounts are fictional, inclusive demo assumptions. Indoor visits still depend on access and opening hours. {result?'Compass agents select options from the dataset. The backend calculates prices.':'This preview uses local rules.'}</p>
  </details>
  </>}
  {!trip&&!busy&&<footer><button onClick={()=>{clearAI();setQuick(standalone);setFocus('heritage');changeDates(today,3);setReload(n=>n+1);setSelected(null);setDraft(initial);setRequest(initial);window.scrollTo(0,0)}}>Reset demo</button><a href="#comparison">Back to comparison ↑</a></footer>}
 </div>;
}
