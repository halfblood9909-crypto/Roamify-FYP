'use client';
import {useEffect,useRef,useState} from 'react';
import {useAuth} from './auth-provider';
import ManualBookings from './manual-bookings';
import LocalAccountCheck from './local-account-check';
import AccountAction from './account-action';
import AdminQuotes,{AdminQuoteLink} from './admin-quotes';
import TravelAgentPlanner from './travel-agent-planner';
import RealQuotedPlans,{QuotedPlanSnapshot} from './real-quoted-plans';
import Link from 'next/link';
import Image from 'next/image';
import {usePathname,useRouter} from 'next/navigation';
import RealSavedTrips,{SaveRealTrip} from './real-saved-trips';
import {modules} from '../lib/modules.mjs';
import AppearanceSelect from './appearance-select';
import {LoginPage} from './account-pages';
import {getForecast} from '../lib/api.mjs';
import {todayInPakistan} from '../lib/trip.mjs';

async function call(path,body){
 const c=new AbortController(),timer=setTimeout(()=>c.abort(),25000);
 try{const r=await fetch(path,{method:body?'POST':'GET',cache:'no-store',signal:c.signal,...(body?{headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});const d=await r.json();
  if(!r.ok)throw new Error(typeof d.detail==='string'?d.detail:'Please check your trip details and try again.');return d;
 }catch(e){throw new Error(c.signal.aborted?'The request timed out. Please try again.':e.message);}finally{clearTimeout(timer);}
}

export default function RealApplication({capabilities}){
 const router=useRouter(),auth=useAuth(),owner=auth.user?.uid||null,lastOwner=useRef(undefined);
 const path=usePathname(),kind=path==='/'?'planner':modules.find(m=>m.path===path)?.key;
 const [catalog,setCatalog]=useState([]),[catalogError,setCatalogError]=useState(''),[retry,setRetry]=useState(0);
 const [brief,setBrief]=useState({destination:'',start_date:'',end_date:'',people:'',budget:''}),[filter,setFilter]=useState('');
 const [reply,setReply]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[message,setMessage]=useState(''),[aiNote,setAiNote]=useState('');
 const [weather,setWeather]=useState(null),[quoteView,setQuoteView]=useState(null),[agentView,setAgentView]=useState(null);
 useEffect(()=>{if(auth.status==='loading')return;if(lastOwner.current!==undefined&&lastOwner.current!==owner){setBrief({destination:'',start_date:'',end_date:'',people:'',budget:''});setReply(null);setWeather(null);setMessage('');setAiNote('');setError('');setQuoteView(null);setAgentView(null);}lastOwner.current=owner;},[owner,auth.status]);
 useEffect(()=>{let live=true;call('/api/real/catalog').then(d=>{if(live){setCatalog(d);setCatalogError('');}}).catch(()=>{if(live)setCatalogError('Source listings could not load.');});return()=>{live=false;};},[retry]);
 function change(field,value){setQuoteView(null);setAgentView(null);setBrief(b=>({...b,[field]:value}));setReply(null);setWeather(null);setError('');}
 async function check(e){e.preventDefault();if(busy)return;setBusy(true);setError('');try{
  setReply(await call('/api/real/plan',{...brief,people:Number(brief.people),budget:Number(brief.budget)}));
 }catch(e){setError(e.message);}finally{setBusy(false);}}
 async function extract(e){e.preventDefault();if(busy)return;setBusy(true);setError('');setAiNote('');try{
  const d=await call('/api/real/brief',{message});const b=d.brief||d;
  setBrief(previous=>({...previous,...Object.fromEntries(['destination','start_date','end_date','people','budget'].filter(k=>b[k]!=null).map(k=>[k,String(b[k])]))}));
  setReply(null);setQuoteView(null);setAgentView(null);setAiNote('Trip details extracted by AI. Review the form; this is not a priced itinerary.');
 }catch(e){setError(e.message);}finally{setBusy(false);}}
 async function forecast(e){e.preventDefault();if(busy)return;setBusy(true);setError('');setWeather(null);try{
  setWeather(await getForecast({destination:brief.destination,start_date:brief.start_date,end_date:brief.end_date}));
 }catch(e){setError(e.message);}finally{setBusy(false);}}
 const destinations=<label>Destination<select required value={brief.destination} onChange={e=>change('destination',e.target.value)}><option value="">Choose a destination</option>{catalog.map(d=><option key={d.name}>{d.name}</option>)}</select></label>;
 const dates=<><label>Departure<input type="date" required min={todayInPakistan()} value={brief.start_date} onChange={e=>change('start_date',e.target.value)}/></label><label>Return<input type="date" required min={brief.start_date||todayInPakistan()} value={brief.end_date} onChange={e=>change('end_date',e.target.value)}/></label></>;
 const listings=()=>{
  const target={accommodation:'stay',transportation:'transport',activities:'activity'}[kind];
  const rows=catalog.filter(d=>!filter||d.name===filter).flatMap(d=>d.records.filter(r=>r.kind===target).map(r=>({...r,destination:d.name})));
  return <section><p className="eyebrow">PUBLISHED SOURCE REFERENCES</p><h2>{kind==='accommodation'?'Find a place to stay.':kind==='transportation'?'Explore your travel options.':'Discover things to do.'}</h2><p>These listings identify real source references. Availability, inclusions and complete prices need confirmation.</p>
   <label className="real-filter">Browse destination<select value={filter} onChange={e=>setFilter(e.target.value)}><option value="">All destinations</option>{catalog.map(d=><option key={d.name}>{d.name}</option>)}</select></label>
   <div className="real-source-grid">{rows.map(r=><article key={r.id} className="real-source-card"><p className="eyebrow">{r.destination}</p><div className="real-listing-image"><Image src={kind==='accommodation'?'/images/pine-retreat-v1.png':kind==='transportation'?'/images/mountain-road-v1.png':'/images/lahore-courtyard-v1.png'} alt="" fill sizes="(max-width: 900px) 100vw, 33vw"/><small>Illustrative travel imagery</small></div><h3>{r.name}</h3><p>Complete price: not confirmed</p><p className="small">Current availability not confirmed.{r.reviewed_on?' Source reviewed '+r.reviewed_on+'.':''}</p><a className="text-action" href={r.source_url} target="_blank" rel="noreferrer">View source ↗</a></article>)}</div></section>;
 };
 return <div className="real-site"><header className="real-header"><Link href="/" className="wordmark">roamify</Link><Link href="/saved-trips">Saved trips</Link><Link href="/login">Your account ↗</Link><Link href="/booking-requests">Booking requests</Link><AdminQuoteLink/><AppearanceSelect/></header>
  <nav className="real-nav" aria-label="Travel modules">{modules.map(m=><Link key={m.key} href={m.path} aria-current={kind===m.key?'page':undefined}>{m.label}</Link>)}</nav>
  <main className="real-main"><LocalAccountCheck prepare={trip=>{setBrief(Object.fromEntries(Object.entries(trip).map(([k,v])=>[k,String(v)])));setReply(null);setError('');}} navigate={path=>router.push(path)} showWeather={setWeather}/>{catalogError&&<div role="alert"><p>{catalogError}</p><button onClick={()=>setRetry(n=>n+1)}>Retry listings</button></div>}
   {kind&&kind!=='planner'&&<div className="real-module-image"><Image src={kind==='accommodation'?'/images/pine-retreat-v1.png':kind==='transportation'?'/images/mountain-road-v1.png':kind==='activities'||kind==='invoicing'?'/images/lahore-courtyard-v1.png':'/images/roamify-hero.png'} alt="" fill sizes="(max-width: 900px) 100vw, 1400px"/><span>Pakistan · a little further</span></div>}{kind==='planner'&&<><section className="real-hero real-photo-hero"><Image src="/images/roamify-hero.png" alt="" fill sizes="(max-width: 900px) 100vw, 1400px" preload/><p className="eyebrow">OPEN HORIZONS</p><h1>Real journeys.<br/><em>Clear decisions.</em></h1><p>Share your destination, dates and group budget. Confirmed prices will only appear when complete supplier quotes are available.</p></section>
    <section className="real-trip-form"><h2>Where are we off to?</h2><form onSubmit={check}><div className="real-form-grid">{destinations}{dates}<label>Travellers<input type="number" required min="1" max="20" step="1" value={brief.people} onChange={e=>change('people',e.target.value)}/></label><label>Whole-group budget · PKR<input type="number" required min="1" max="10000000" step="1" value={brief.budget} onChange={e=>change('budget',e.target.value)}/></label></div><button className="primary" disabled={busy||!catalog.length}>{busy?'Checking…':'Check real quote readiness'}</button></form><SaveRealTrip trip={{...brief,people:Number(brief.people),budget:Number(brief.budget)}}/>
     {reply&&<div role="status" className="real-unavailable"><h3>Complete quote scope required</h3><p>{reply.message}</p><ul>{reply.missing.map(m=><li key={m}>{m}</li>)}</ul><strong>This requirements check does not calculate a trip total. Use quote comparison below.</strong></div>}
     </section><TravelAgentPlanner onRestore={trip=>{setBrief(Object.fromEntries(['destination','start_date','end_date','people','budget'].map(k=>[k,String(trip[k])])));setReply(null);setError('');setQuoteView(null);setAgentView(null);}} trip={brief} opened={agentView?.owner===owner?agentView:null} onSelected={v=>setQuoteView(v?{...v,owner}:null)}/><RealQuotedPlans trip={brief} onSelected={v=>setQuoteView(v?{...v,owner}:null)} openedSnapshot={quoteView?.saved&&quoteView.owner===owner?quoteView:null}/>
    <section className="real-trip-form"><h2>Tell us your kind of trip.</h2><p>English, Urdu or Roman Urdu. AI can understand your request; it cannot confirm supplier prices or bookings.</p><form onSubmit={extract}><label>Describe your trip<textarea required maxLength={1500} rows={3} value={message} onChange={e=>setMessage(e.target.value)}/></label><button className="primary" disabled={busy||!capabilities.ai_brief}>{busy?'Understanding…':'Understand my trip'}</button></form>{aiNote&&<p role="status">{aiNote}</p>}</section></>}
   {['accommodation','transportation','activities'].includes(kind)&&listings()}
   {kind==='weather'&&<section className="real-trip-form"><p className="eyebrow">LIVE OPEN-METEO FORECAST</p><h1>Weather along the way.</h1><form onSubmit={forecast}><div className="real-form-grid">{destinations}{dates}</div><button className="primary" disabled={busy||!catalog.length}>{busy?'Loading forecast…':'Get live weather'}</button></form>{weather&&<div role="status"><h2>{weather.location}</h2><p>{weather.message}</p><p className="small">Source: {weather.source} · Observed: {weather.fetched_at||'Not available'}</p><div className="real-source-grid">{weather.days.map(d=><article className="real-source-card" key={d.date}><h3>{d.date}</h3><p>{d.condition}</p><p>{d.low_c}–{d.high_c} °C</p><p>Rain chance: {d.precipitation_probability==null?'unknown':d.precipitation_probability+'%'}</p></article>)}</div>{weather.missing_dates.length>0&&<p>No forecast for: {weather.missing_dates.join(', ')}</p>}<p>Forecasts do not confirm road safety or venue opening.</p></div>}</section>}
   {kind==='cost'&&quoteView&&quoteView.owner===owner?<QuotedPlanSnapshot plan={quoteView.plan} quoteStatus={quoteView.quote_status}/>:kind==='cost'&&<section className="real-unavailable"><h1>Clear costs start with complete quotes.</h1><p>Select a complete quoted plan in Trip Planner to see itemized supplier charges, budget fit and expiry.</p><h2>No quoted plan selected</h2><p>No assumed meal allowance, fabricated admission fee or fictional hotel amount is added.</p><Link className="primary" href="/planner">Check your trip requirements ↗</Link></section>}
   {kind==='payments'&&<section className="real-unavailable"><h1>Payments are not available yet.</h1><p>A real payment provider and a confirmed payable quote are required. No card or bank details are collected.</p><button className="primary" disabled>Payment unavailable</button></section>}
   {kind==='invoicing'&&<section className="real-unavailable"><h1>Receipts follow verified transactions.</h1><p>Roamify has collected no payment and cannot issue a paid invoice. Manual supplier acknowledgements and references appear in Booking requests. Historical test receipts are not presented as invoices.</p></section>}
   {path==='/booking-requests'&&<ManualBookings/>}{path==='/admin/booking-requests'&&<ManualBookings admin/>}{path==='/admin/quotes'&&<AdminQuotes/>}
   {path==='/account-action'&&<AccountAction/>}
   {path==='/login'&&(capabilities.authentication?<LoginPage/>:<section className="real-unavailable"><h1>Your travel account.</h1><p>Production account services have not been connected. Registration and saved trips are not available yet.</p><div className="social-signin-buttons"><button className="social-button google" disabled>Sign up with Google</button><button className="social-button apple" disabled>Sign up with Apple</button></div><p>These options require real provider configuration. Simulated sign-in is disabled.</p></section>)}
   {path==='/saved-trips'&&<RealSavedTrips onOpen={d=>{setBrief(Object.fromEntries(['destination','start_date','end_date','people','budget'].map(k=>[k,String(d.trip[k])])));setReply(null);setWeather(null);setError('');setQuoteView(d.kind==='quoted_plan'?{...d,saved:true,owner}:null);setAgentView(d.kind==='agent_itinerary'?{...d,owner}:null);setAiNote(d.kind==='agent_itinerary'?'Saved AI itinerary opened as a historical snapshot. Run the agents again for current weather and quotes.':d.kind==='quoted_plan'?'Saved quoted plan opened. Review the quote-status notice; no booking is confirmed.':'Saved trip requirements opened. Review dates before checking live services; no price or booking is confirmed.');router.push('/planner');}}/>}
   {error&&<p className="real-error" role="alert">{error}</p>}
  </main><footer className="real-footer">Roamify · Real source references and live provider outputs. Unconfirmed prices remain unknown.</footer></div>;
}
