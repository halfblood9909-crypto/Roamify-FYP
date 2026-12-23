'use client';
import {useEffect,useRef,useState} from 'react';
import {useBannerRotation} from './use-banner-rotation';
import {useAuth} from './auth-provider';
import ManualBookings from './manual-bookings';
import LocalAccountCheck from './local-account-check';
import AccountAction from './account-action';
import AdminQuotes,{AdminQuoteLink} from './admin-quotes';
import TravelAgentPlanner from './travel-agent-planner';
import {QuotedPlanSnapshot} from './real-quoted-plans';
import Link from 'next/link';
import {BannerImage} from './banner-image';
import ListingPhoto,{Credit} from './listing-photo';
import verifiedPhotos from '../lib/verified-listing-images.json';
import {usePathname,useRouter} from 'next/navigation';
import RealSavedTrips,{SaveRealTrip} from './real-saved-trips';
import {modules} from '../lib/modules.mjs';
import AppearanceSelect from './appearance-select';
import {LoginPage} from './account-pages';
import {demos} from '../lib/demo-datasets';
import HunzaPlans from '../app/demo/hunza-plans';
import DailyWeather from './daily-weather';
import {getForecast} from '../lib/api.mjs';
import {todayInPakistan} from '../lib/trip.mjs';

const pageTitles={activities:'Make room for discovery.',weather:'Follow the forecast.',cost:'A little clarity goes a long way.',payments:'Your next chapter, considered.',invoicing:'Every detail, together.'};
const covers={
 activities:['lahore-reviewed-fort','Lahore Fort · Lahore'],
 weather:['hunza-reviewed-passu','Passu Glacier · Hunza'],
 cost:['skardu-reviewed-satpara','Satpara Lake · Skardu'],
 payments:['lahore-reviewed-shalimar','Shalimar Gardens · Lahore'],
 invoicing:['lahore-reviewed-shahi-hammam','Shahi Hammam · Lahore']
};

const heritage = [covers.activities,covers.payments,covers.invoicing];
const desert = ['skardu-reviewed-katpana','Katpana Desert · Skardu'];
const bannerPhotos = {
 activities:[covers.activities, ['murree-reviewed-patriata','Patriata · Murree'], ['hunza-reviewed-altit','Altit Fort · Hunza'], desert],
 weather:[covers.weather, ['murree-reviewed-kashmir-point','Kashmir Point · Murree'], ['hunza-reviewed-attabad','Attabad Lake · Hunza']],
 cost:[covers.cost, ['murree-reviewed-mall-road','Mall Road · Murree'], desert],
 payments:[covers.payments,covers.activities,covers.invoicing],
 invoicing:[covers.invoicing,covers.payments,covers.activities],
};
const journeys = [
 {src:'/images/mountain-coach.png',alt:'A coach following a winding lakeside road toward snowy peaks'},
 {src:'/images/mountain-road-v1.png',alt:'A bus travelling along a mountain river'},

];

const featuredStays = [
 ['hunza-reviewed-serena', 'Hunza Serena Hotel'],
 ['skardu-reviewed-pc-legacy', 'PC Legacy Skardu'],
 ['murree-reviewed-pc-bhurban', 'Pearl Continental Bhurban'],
 ['swat-reviewed-hotel-one', 'Hotel One Swat'],
 ['lahore-reviewed-hotel-one-mall', 'Hotel One The Mall Lahore'],
];

function AccommodationBanner(){
 const [index,move] = useBannerRotation('accommodation',featuredStays.length);
 const [id,name] = featuredStays[index];
 const photo = verifiedPhotos[id];
 return <section className="real-module-image stay-hero" aria-label="Featured hotels">
  <BannerImage src={photo.src} alt={photo.alt} sizes="(max-width: 900px) 1250px, 100vw"/>
  <div className="stay-intro">
   <p className="eyebrow">Accommodation</p>
   <h1>Wake up<br/><em>somewhere new.</em></h1>
   <a href="#places-to-stay">Explore stays <span aria-hidden="true">↓</span></a>
  </div>
  <div className="stay-hero-controls">
   <div aria-live="polite"><a href={photo.source_page} target="_blank" rel="noreferrer">{name} ↗</a></div>
   <div className="gallery-controls">
    <button type="button" aria-label="Previous hotel" onClick={()=>move(-1)}>←</button>
    <button type="button" aria-label="Next hotel" onClick={()=>move(1)}>→</button>
   </div>
  </div>
 </section>;
}

function TransportationBanner(){
 const [index] = useBannerRotation('transportation',journeys.length);
 const photo = journeys[index];
 return (
  <section className="real-module-image stay-hero road-hero">
   <BannerImage src={photo.src} alt={photo.alt} sizes="(max-width: 900px) 1100px, 100vw"/>
   <div className="stay-intro">
    <p className="eyebrow">Transportation</p>
    <h1>Take the<br/><em>scenic route.</em></h1>
    <a href="#travel-options">Explore rides <span aria-hidden="true">↓</span></a>
   </div>
  </section>
 );
}

function CollectionBanner({kind}){
 const slides = bannerPhotos[kind] || heritage;
 const [index] = useBannerRotation(kind,slides.length);
 const [id,label] = slides[index];
 const photo = verifiedPhotos[id];
 if(!bannerPhotos[kind])return (
  <div className="real-module-image compact-banner">
   <BannerImage src={photo.src} alt={photo.alt} sizes="100vw"/>
   <a href={photo.source_page} target="_blank" rel="noreferrer">{label} ↗</a>
  </div>
 );
 return <div className={'real-module-image collection-'+kind}>
  <BannerImage src={photo.src} alt={photo.alt} sizes="(max-width: 900px) 1024px, 1440px"/>
  <div className="real-banner-copy">
   <p className="eyebrow">ROAMIFY &nbsp; / &nbsp; {kind.toUpperCase()}</p>
   <h1>{pageTitles[kind]}</h1>
   <a href={photo.source_page} target="_blank" rel="noreferrer">{label} ↗</a>{photo.author&&<span> · {photo.author}<Credit photo={photo}/></span>}
  </div>
 </div>;
}

const landscapes=[
 ['hunza-reviewed-attabad','Attabad Lake · Hunza'],
 ['skardu-reviewed-satpara','Satpara Lake · Skardu'],
 ['hunza-reviewed-passu','Passu Glacier · Hunza']
];
function PlannerGallery({path}){
 const [index,move] = useBannerRotation(path,landscapes.length);
 const [id,label]=landscapes[index],photo=verifiedPhotos[id];
 return <section className="real-hero real-photo-hero"><BannerImage src={photo.src} alt={photo.alt} sizes="(max-width: 900px) 1450px, 1480px"/><p className="eyebrow">YOUR NEXT CHAPTER STARTS HERE</p><h1>Go a little further.<br/><em>Feel a little more.</em></h1><p>Find your kind of escape. Bring your dates, your people and your budget — we’ll help you explore the possibilities.</p><a className="hero-plan-link" href="#trip-details">Find your next adventure <span>↗</span></a><div className="hero-location-note">
  <div aria-live="polite"><strong>{label}</strong><br/>
   <a href={photo.source_page} target="_blank" rel="noreferrer">{photo.author||'GB Tourism'} ↗</a><Credit photo={photo}/>
  </div>
  <div className="gallery-controls">
   <button type="button" aria-label="Previous landscape" onClick={()=>move(-1)}>←</button>
   <span>0{index+1} / 0{landscapes.length}</span>
   <button type="button" aria-label="Next landscape" onClick={()=>move(1)}>→</button>
  </div>
 </div></section>;
}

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
 const [presentation,setPresentation]=useState(null);
 const [brief,setBrief]=useState({destination:'',start_date:'',end_date:'',people:'',budget:''}),[filter,setFilter]=useState('');
 const nights=(Date.parse(brief.end_date)-Date.parse(brief.start_date))/86400000;
 const demo=demos[brief.destination];
 const canDemo=demo&&nights>=1&&nights<=3;
 const [error,setError]=useState(''),[busy,setBusy]=useState(false),[message,setMessage]=useState(''),[aiNote,setAiNote]=useState('');
 const [weather,setWeather]=useState(null),[quoteView,setQuoteView]=useState(null),[agentView,setAgentView]=useState(null);
 useEffect(()=>{if(auth.status==='loading')return;if(lastOwner.current!==undefined&&lastOwner.current!==owner){setBrief({destination:'',start_date:'',end_date:'',people:'',budget:''});setWeather(null);setMessage('');setAiNote('');setError('');setQuoteView(null);setAgentView(null);}lastOwner.current=owner;},[owner,auth.status]);
 useEffect(()=>{let live=true;call('/api/real/catalog').then(d=>{if(live){setCatalog(d);setCatalogError('');}}).catch(()=>{if(live)setCatalogError('Source listings could not load.');});return()=>{live=false;};},[retry]);
 function change(field,value){setPresentation(null);setQuoteView(null);setAgentView(null);setBrief(b=>({...b,[field]:value}));setWeather(null);setError('');}
 function generateDemoPlans(event){
  event.preventDefault();
  if(busy||!canDemo)return;
  setError('');
  setPresentation({trip:{...brief},id:Date.now(),preview:event.nativeEvent.submitter?.value==='preview'});
 }
 async function extract(e){e.preventDefault();if(busy)return;setBusy(true);setError('');setAiNote('');try{
  const d=await call('/api/real/brief',{message});const b=d.brief||d;
  setBrief(previous=>({...previous,...Object.fromEntries(['destination','start_date','end_date','people','budget'].filter(k=>b[k]!=null).map(k=>[k,String(b[k])]))}));
  setQuoteView(null);setAgentView(null);setAiNote('Trip details extracted by AI. Review the form; this is not a priced itinerary.');
 }catch(e){setError(e.message);}finally{setBusy(false);}}
 async function forecast(e){e.preventDefault();if(busy)return;setBusy(true);setError('');setWeather(null);try{
  setWeather(await getForecast({destination:brief.destination,start_date:brief.start_date,end_date:brief.end_date}));
 }catch(e){setError(e.message);}finally{setBusy(false);}}
 const destinations=<label>Destination<select required value={brief.destination} onChange={e=>change('destination',e.target.value)}><option value="">Choose a destination</option>{catalog.map(d=><option key={d.name}>{d.name}</option>)}</select></label>;
 const dates=<><label>Departure<input type="date" required min={todayInPakistan()} value={brief.start_date} onChange={e=>change('start_date',e.target.value)}/></label><label>Return<input type="date" required min={brief.start_date||todayInPakistan()} value={brief.end_date} onChange={e=>change('end_date',e.target.value)}/></label></>;
 const listings=()=>{
  const target={accommodation:'stay',transportation:'transport',activities:'activity'}[kind];
  const rows=catalog.filter(d=>!filter||d.name===filter).flatMap(d=>d.records.filter(r=>r.kind===target).map(r=>({...r,destination:d.name})));
  // Keep every supplier visible, with a compact directory for unpictured listings.
  const illustrated=rows.filter(r=>verifiedPhotos[r.id]);
  const directory=rows.filter(r=>!verifiedPhotos[r.id]);
  function listing(r){
   const detailsUrl=r.kind==='activity'?r.source_url:null;
   return <article key={r.id} className="real-source-card">
    <ListingPhoto id={r.id} kind={r.kind} destination={r.destination} detailsUrl={detailsUrl} name={r.name}/>
    <h3>{detailsUrl?<a href={detailsUrl} target="_blank" rel="noreferrer">{r.name}</a>:r.name}</h3>
    <p className="small">Price and availability unconfirmed</p>
    <footer><a className="text-action" href={r.source_url} target="_blank" rel="noreferrer">{detailsUrl?'More Details':'View source'} ↗</a>
     {r.reviewed_on&&<small>Reviewed {r.reviewed_on}</small>}</footer>
   </article>;
  }
  return <section className="collection" id={kind==='accommodation'?'places-to-stay':kind==='transportation'?'travel-options':undefined}>
   <div className="collection-heading">
    <h2>{kind==='accommodation'?'Places to stay':kind==='transportation'?'Travel options':'Things to do'}</h2>
    <label className="real-filter">Browse destination<select value={filter} onChange={e=>setFilter(e.target.value)}><option value="">All destinations</option>{catalog.map(d=><option key={d.name}>{d.name}</option>)}</select></label>
   </div>
   {!!illustrated.length&&<div className="real-source-grid">{illustrated.map(listing)}</div>}
   {!!directory.length&&<div className="collection-directory">
    <h2>Supplier &amp; place directory</h2>
    <p>These listings are awaiting verified photos.</p>
    <div className="real-source-grid">{directory.map(listing)}</div>
   </div>}
  </section>;
 };
 return <div className="real-site"><header className="real-header"><Link href="/" className="wordmark">roamify</Link><Link href="/saved-trips">Saved trips</Link><Link href="/login">Your account ↗</Link><Link href="/booking-requests">Booking requests</Link><AdminQuoteLink/><AppearanceSelect/></header>
  <nav className="real-nav" aria-label="Travel modules">{modules.map(m=><Link key={m.key} href={m.path} aria-current={kind===m.key?'page':undefined}>{m.label}</Link>)}</nav>
  <main className="real-main"><LocalAccountCheck prepare={trip=>{setBrief(Object.fromEntries(Object.entries(trip).map(([k,v])=>[k,String(v)])));setError('');}} navigate={path=>router.push(path)} showWeather={setWeather}/>{catalogError&&<div role="alert"><p>{catalogError}</p><button onClick={()=>setRetry(n=>n+1)}>Retry listings</button></div>}
   {kind==='accommodation' ? <AccommodationBanner/> :
    kind==='transportation' ? <TransportationBanner/> :
    kind!=='planner' && <CollectionBanner key={path} kind={kind || path}/>}
   {kind==='planner'&&<><PlannerGallery key={path} path={path}/><div className="real-editorial-strip"><Link href={demo?`/demo?destination=${brief.destination}`:"/demo"} className="text-action">{brief.destination||"Hunza"} demo · Compare 3 plans ↗</Link><span>AI-assisted planning</span><span>Live weather insights</span><span>Your journey, saved</span></div>
    <section id="trip-details" className="real-trip-form"><h2>Where are we off to?</h2><form onSubmit={generateDemoPlans}><div className="real-form-grid">{destinations}{dates}<label>Travellers<input type="number" required min="1" max="20" step="1" value={brief.people} onChange={e=>change('people',e.target.value)}/></label><label>Whole-group budget · PKR<input type="number" required min="1" max="10000000" step="1" value={brief.budget} onChange={e=>change('budget',e.target.value)}/></label></div>{demo&&<p className="small">{canDemo?`${brief.destination} demo · Demo rates · Live ${brief.destination} forecast when available. Edit travellers or budget and generate again.`:'Choose 1–3 nights for the Roamify Compass demo. Other lengths use the real supplier flow.'}</p>}
      {demo&&<div className="planner-plan-actions">{demo.examples.map(example=><button key={example.name} type="button" className="secondary" onClick={()=>{change('people',String(example.people));change('budget',String(example.budget))}}>{example.name} · {example.people} · PKR {example.budget.toLocaleString('en-US')}</button>)}</div>}
      {canDemo&&<div className="planner-plan-actions">
       <button className="primary" value="demo" disabled={busy}>Generate 3 plans with Compass ↗</button>
       <button className="secondary" value="preview" disabled={busy}>Quick comparison · No AI</button>
      </div>}</form><SaveRealTrip trip={{...brief,people:Number(brief.people),budget:Number(brief.budget)}}/>
     </section>
     {presentation&&JSON.stringify(presentation.trip)===JSON.stringify(brief)&&<HunzaPlans dataset={demo} key={presentation.id} trip={presentation.trip} preview={presentation.preview}/>}
     <TravelAgentPlanner onRestore={trip=>{setBrief(Object.fromEntries(['destination','start_date','end_date','people','budget'].map(k=>[k,String(trip[k])])));setError('');setQuoteView(null);setAgentView(null);}} trip={brief} opened={agentView?.owner===owner?agentView:null} onSelected={v=>setQuoteView(v?{...v,owner}:null)}/>
     {quoteView?.saved&&quoteView.owner===owner&&<QuotedPlanSnapshot plan={quoteView.plan} quoteStatus={quoteView.quote_status}/>}
    <section className="real-trip-form"><h2>Tell us your kind of trip.</h2><p>English, Urdu or Roman Urdu. AI can understand your request; it cannot confirm supplier prices or bookings.</p><form onSubmit={extract}><label>Describe your trip<textarea required maxLength={1500} rows={3} value={message} onChange={e=>setMessage(e.target.value)}/></label><button className="primary" disabled={busy||!capabilities.ai_brief}>{busy?'Understanding…':'Understand my trip'}</button></form>{aiNote&&<p role="status">{aiNote}</p>}</section></>}
   {['accommodation','transportation','activities'].includes(kind)&&listings()}
   {kind==='weather'&&<section className="real-trip-form"><p className="eyebrow">LIVE OPEN-METEO FORECAST</p><h1>Weather along the way.</h1><form onSubmit={forecast}><div className="real-form-grid">{destinations}{dates}</div><button className="primary" disabled={busy||!catalog.length}>{busy?'Loading forecast…':'Get live weather'}</button></form>{weather&&<div role="status"><h2>{weather.location}</h2><p>{weather.message}</p><p className="small">Source: {weather.source} · Observed: {weather.fetched_at||'Not available'}</p><DailyWeather days={weather.days}/>{weather.missing_dates.length>0&&<p>No forecast for: {weather.missing_dates.join(', ')}</p>}<p>Forecasts do not confirm road safety or venue opening.</p></div>}</section>}
   {kind==='cost'&&quoteView&&quoteView.owner===owner?<QuotedPlanSnapshot plan={quoteView.plan} quoteStatus={quoteView.quote_status}/>:kind==='cost'&&<section className="real-unavailable"><h1>Clear costs start with complete quotes.</h1><p>Select a complete quoted plan in Trip Planner to see itemized supplier charges, budget fit and expiry.</p><h2>No quoted plan selected</h2><p>No assumed meal allowance, fabricated admission fee or fictional hotel amount is added.</p><Link className="primary" href="/planner">Check your trip requirements ↗</Link></section>}
   {kind==='payments'&&<section className="real-unavailable"><h1>Payments are not available yet.</h1><p>A real payment provider and a confirmed payable quote are required. No card or bank details are collected.</p><button className="primary" disabled>Payment unavailable</button></section>}
   {kind==='invoicing'&&<section className="real-unavailable"><h1>Receipts follow verified transactions.</h1><p>Roamify has collected no payment and cannot issue a paid invoice. Manual supplier acknowledgements and references appear in Booking requests. Historical test receipts are not presented as invoices.</p></section>}
   {path==='/booking-requests'&&<ManualBookings/>}{path==='/admin/booking-requests'&&<ManualBookings admin/>}{path==='/admin/quotes'&&<AdminQuotes/>}
   {path==='/account-action'&&<AccountAction/>}
   {path==='/login'&&(capabilities.authentication?<LoginPage/>:<section className="real-unavailable"><h1>Your travel account.</h1><p>Production account services have not been connected. Registration and saved trips are not available yet.</p><div className="social-signin-buttons"><button className="social-button google" disabled>Sign up with Google</button></div><p>Google sign-in requires provider configuration.</p></section>)}
   {path==='/saved-trips'&&<RealSavedTrips onOpen={d=>{setBrief(Object.fromEntries(['destination','start_date','end_date','people','budget'].map(k=>[k,String(d.trip[k])])));setWeather(null);setError('');setQuoteView(d.kind==='quoted_plan'?{...d,saved:true,owner}:null);setAgentView(d.kind==='agent_itinerary'?{...d,owner}:null);setAiNote(d.kind==='agent_itinerary'?'Saved AI itinerary opened as a historical snapshot. Run the agents again for current weather and quotes.':d.kind==='quoted_plan'?'Saved quoted plan opened. Review the quote-status notice; no booking is confirmed.':'Saved trip requirements opened. Review dates before checking live services; no price or booking is confirmed.');router.push('/planner');}}/>}
   {error&&<p className="real-error" role="alert">{error}</p>}
  </main></div>;
}
