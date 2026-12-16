'use client';
import {useEffect,useRef,useState} from 'react';
import Link from 'next/link';
import {useAuth} from './auth-provider';

async function request(path,token,{body,key,signal}={}){
 const r=await fetch('/api/real/saved-trips'+path,{method:body?'POST':'GET',cache:'no-store',signal,
 headers:{Authorization:'Bearer '+token,...(body?{'Content-Type':'application/json','Idempotency-Key':key}:{})},...(body?{body:JSON.stringify(body)}:{})});
 const d=await r.json();if(!r.ok)throw new Error(typeof d.detail==='string'?d.detail:r.status===422?'Check destination, future dates, travellers and budget before saving.':'Saved trips are unavailable. Please retry.');return d;
}
export function SaveRealTrip({trip}){
 const auth=useAuth(),uid=auth.user&&!auth.user.isAnonymous?auth.user.uid:null;
 return uid?<SaveForOwner key={uid} auth={auth} uid={uid} trip={trip}/>:<p><Link href="/login">Sign in to save your trip requirements ↗</Link></p>;
}
function SaveForOwner({auth,uid,trip}){
 const [state,setState]=useState({}),retry=useRef(null),controller=useRef(null),active=useRef(true);
 const payload=JSON.stringify({title:`${trip.destination||'My'} trip`,trip});
 useEffect(()=>{setState({});controller.current?.abort();},[payload]);
 useEffect(()=>{active.current=true;return()=>{active.current=false;controller.current?.abort();};},[]);
 async function save(){
  if(state.busy)return;const c=new AbortController();controller.current=c;setState({busy:true});
  if(retry.current?.payload!==payload)retry.current={payload,key:crypto.randomUUID()};
  try{const token=await auth.token(uid);if(c.signal.aborted||!active.current)return;
   const d=await request('',token,{body:JSON.parse(payload),key:retry.current.key,signal:c.signal});
   if(active.current&&!c.signal.aborted)setState({saved:d});
  }catch(e){if(active.current&&!c.signal.aborted)setState({error:e.message});}
 }
 return <div className="real-save-control"><p>Save these requirements privately to your account. This does not confirm prices or a booking.</p><button className="secondary" type="button" onClick={save} disabled={state.busy||Boolean(state.saved)}>{state.busy?'Saving…':state.saved?'Trip saved':'Save trip'}</button>{state.saved&&<p role="status">Saved to Firebase. <Link href="/saved-trips">Open saved trips ↗</Link></p>}{state.error&&<p role="alert">{state.error}</p>}</div>;
}
export default function RealSavedTrips({onOpen}){
 const auth=useAuth(),uid=auth.user&&!auth.user.isAnonymous?auth.user.uid:null;
 return <section><h1>Your saved trips.</h1><p>Your private requirements, AI itineraries and quoted-plan snapshots. Open a quoted plan to recheck expiry and supplier revisions.</p>{auth.status==='loading'?<p>Connecting your account…</p>:uid?<OwnerTrips key={uid} auth={auth} uid={uid} onOpen={onOpen}/>:<Link href="/login">Sign in to view saved trips ↗</Link>}</section>;
}
function OwnerTrips({auth,uid,onOpen}){
 const [state,setState]=useState({items:[],loading:true}),[attempt,setAttempt]=useState(0),active=useRef(true),controller=useRef(null);
 useEffect(()=>{active.current=true;return()=>{active.current=false;controller.current?.abort();};},[]);
 useEffect(()=>{load();return()=>controller.current?.abort();},[attempt]);
 async function load(cursor){
  controller.current?.abort();const c=new AbortController();controller.current=c;setState(s=>({...s,loading:true,error:''}));
  try{const token=await auth.token(uid);if(c.signal.aborted)return;const d=await request(cursor?'?cursor='+encodeURIComponent(cursor):'',token,{signal:c.signal});
   if(active.current&&!c.signal.aborted)setState(s=>({items:cursor?[...s.items,...d.items]:d.items,cursor:d.next_cursor,loading:false}));
  }catch(e){if(active.current&&!c.signal.aborted)setState(s=>({...s,loading:false,error:e.message}));}
 }
 async function open(id){
  controller.current?.abort();const c=new AbortController();controller.current=c;setState(s=>({...s,opening:id,error:''}));
  try{const token=await auth.token(uid);if(c.signal.aborted)return;const d=await request('/'+id,token,{signal:c.signal});if(active.current&&!c.signal.aborted)onOpen(d);}
  catch(e){if(active.current&&!c.signal.aborted)setState(s=>({...s,opening:null,error:e.message}));}
 }
 return <>{state.error&&<p role="alert">{state.error} <button onClick={()=>setAttempt(n=>n+1)}>Retry</button></p>}{state.loading&&<p role="status">Loading saved trips…</p>}{!state.loading&&!state.items.length&&!state.error&&<p>No saved trips yet. <Link href="/planner">Plan and save a trip ↗</Link></p>}<div className="real-source-grid">{state.items.map(d=><article className="real-source-card" key={d.id}><h2>{d.title}</h2><p>{d.trip.start_date} → {d.trip.end_date}</p><p>{d.trip.people} travellers · Budget PKR {d.trip.budget.toLocaleString()}</p>{d.kind==='quoted_plan'?<><p>Saved {d.plan.tier} quote: PKR {(d.plan.total_minor/100).toLocaleString(undefined,{minimumFractionDigits:2})}</p><p>Historical quote snapshot; expiry/availability is rechecked when opened.</p></>:<p>{d.kind==='agent_itinerary'?'Saved provisional AI itinerary · rerun to refresh sources.':'Trip total: not confirmed'}</p>}<p className="small">Saved {new Date(d.saved_at).toLocaleDateString()}</p><button className="primary" disabled={Boolean(state.opening)||state.loading} onClick={()=>open(d.id)}>{state.opening===d.id?'Opening…':'Open trip'}</button></article>)}</div>{state.cursor&&<button disabled={state.loading||Boolean(state.opening)} onClick={()=>load(state.cursor)}>Load more trips</button>}</>;
}
