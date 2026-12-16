'use client';
import {useEffect,useRef,useState} from 'react';
import {useAuth} from './auth-provider';

// Explicit localhost QA URL only. Uses the current browser's real Firebase session.
// No token, email or UID is written to its result acknowledgement.
export default function LocalAccountCheck({prepare,navigate,showWeather}){
 const auth=useAuth(),started=useRef(false),[enabled,setEnabled]=useState(false),[lines,setLines]=useState([]),[signing,setSigning]=useState(false),[loginError,setLoginError]=useState('');
 useEffect(()=>{setEnabled(['localhost','127.0.0.1'].includes(location.hostname)&&new URLSearchParams(location.search).get('verify')==='google-trip');},[]);
 useEffect(()=>{
  if(!enabled||auth.status!=='ready'||started.current)return;
  if(!auth.user||auth.user.isAnonymous){setLines(['Sign in with Google in this browser, then reopen this verification link.']);return;}
  started.current=true;setLines([]);let cancelled=false;
  const uid=auth.user.uid,results={google:false,backend_identity:false,saved:false,reopened:false,edited_resaved:false,reopened_edit:false,gemini:false,weather:false};
  const log=text=>{if(!cancelled)setLines(s=>[...s,text]);};
  const check=(condition,message)=>{if(!condition)throw new Error(message);};
  async function api(path,body,key){
   if(cancelled)throw new Error('Check stopped.');
   const token=await auth.token(uid);
   const r=await fetch(path,{method:body?'POST':'GET',cache:'no-store',signal:AbortSignal.timeout(30000),headers:{Authorization:'Bearer '+token,...(body?{'Content-Type':'application/json'}:{}),...(key?{'Idempotency-Key':key}:{})},...(body?{body:JSON.stringify(body)}:{})});
   const d=await r.json();if(!r.ok)throw new Error(typeof d.detail==='string'?d.detail:'Service check failed ('+r.status+').');return d;
  }
  async function until(fn){const end=Date.now()+30000;while(Date.now()<end){if(cancelled)throw new Error('Check stopped.');if(fn())return;await new Promise(r=>setTimeout(r,100));}throw new Error('The expected browser view did not appear.');}
  async function openCard(title){
   navigate('/saved-trips');
   await until(()=>[...document.querySelectorAll('.real-source-card')].some(c=>c.querySelector('h2')?.textContent===title));
   const card=[...document.querySelectorAll('.real-source-card')].find(c=>c.querySelector('h2')?.textContent===title);card.querySelector('button').click();
   await until(()=>location.pathname==='/planner');
  }
  (async()=>{
   try{
    log('Checking this browser’s Google identity…');
    const token=await auth.token(uid),raw=token.split('.')[1].replace(/-/g,'+').replace(/_/g,'/'),claims=JSON.parse(atob(raw.padEnd(Math.ceil(raw.length/4)*4,'=')));
    check(claims.firebase?.sign_in_provider==='google.com','This session uses another provider. Use Google sign-in for this check.');results.google=true;
    const me=await api('/api/v2/auth/me');check(me.uid===uid&&!me.anonymous,'Backend did not accept this Google identity.');results.backend_identity=true;log('Google session accepted by backend.');
    const date=n=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Karachi'}).format(new Date(Date.now()+n*86400000));
    const trip={destination:'Hunza',start_date:date(3),end_date:date(5),people:3,budget:125000};
    const ai=await api('/api/real/brief',{message:`${trip.start_date} se ${trip.end_date} tak Hunza, 3 persons, total group budget 125000 PKR.`});check(ai.brief?.destination==='Hunza'&&ai.total===null,'Live AI did not return the expected unpriced requirements.');results.gemini=true;log('Live Gemini response passed.');
    prepare(trip);navigate('/planner');
    const suffix=Date.now().toString(36),title='Browser check · Hunza '+suffix;
    const saved=await api('/api/real/saved-trips',{title,trip},crypto.randomUUID());check(saved.total===null,'An unconfirmed price was returned.');results.saved=true;log('Trip saved in your real Firebase account.');
    const reopened=await api('/api/real/saved-trips/'+saved.id);check(Object.keys(trip).every(k=>reopened.trip[k]===trip[k]),'Original saved requirements changed.');
    await openCard(title);await until(()=>document.querySelector('input[type="number"][max="10000000"]')?.value==='125000');results.reopened=true;log('Saved list → Open trip passed in this browser.');
    const edited={...trip,budget:135000};prepare(edited);const editedTitle=title+' · edited';
    const updated=await api('/api/real/saved-trips',{title:editedTitle,trip:edited},crypto.randomUUID());check(updated.id!==saved.id,'Edited copy was not saved.');results.edited_resaved=true;
    await openCard(editedTitle);await until(()=>document.querySelector('input[type="number"][max="10000000"]')?.value==='135000');results.reopened_edit=true;log('Edited budget 125,000 → 135,000 PKR; resave and reopen passed.');
    const forecast=await api('/api/weather?'+new URLSearchParams({destination:trip.destination,start_date:trip.start_date,end_date:trip.end_date}));check(['available','partial'].includes(forecast.status),'Live weather was unavailable.');results.weather=true;prepare(edited);showWeather(forecast);navigate('/weather');log('Live weather passed. Original and edited requirements remain saved; no booking or price confirmed.');
    await api('/api/real/local-verification',results);log('All checks passed. You can open both copies from Saved trips.');
   }catch(e){log('Check stopped: '+e.message);try{await api('/api/real/local-verification',results);}catch{}}
  })();
  // The root remains mounted while the check navigates between module routes.
  return()=>{cancelled=true;};
 },[enabled,auth.status,auth.user?.uid]);
 if(!enabled)return null;
 return <section className="real-unavailable" aria-label="Local Google account verification"><h2>Live account check</h2><p>This localhost check saves two clearly labelled trip requirements in your account.</p>{!auth.user&&auth.status==='ready'&&<><p>This tab is signed out. Sign in here once; checks will start automatically.</p><button className="primary" disabled={signing||!auth.socialProviders?.google} onClick={async()=>{setSigning(true);setLoginError('');try{await auth.social('google','login');}catch(e){setLoginError(e.message);}finally{setSigning(false);}}}>{signing?'Signing in…':'Continue with Google and run checks'}</button></>}{loginError&&<p role="alert">{loginError}</p>}<ol aria-live="polite">{lines.map((s,i)=><li key={i}>{s}</li>)}</ol></section>;
}
