'use client';
import {useEffect,useRef,useState} from 'react';
import Link from 'next/link';
import {useAuth} from './auth-provider';
import {QuoteReviewLink} from './quote-review-link';
import {QuotedPlanSnapshot} from './real-quoted-plans';

export function AgentItinerary({result,historical=false}){
 const destination=result.destination||result.request?.planning?.trip?.destination||'Your trip';
 const names=Object.fromEntries((result.references||[]).map(r=>[r.id,r]));
 if(result.status==='needs_details')return <p role="status">{result.question}</p>;
 return <div className="agent-result"><h3>{destination} · your provisional itinerary</h3>{historical&&<p className="real-error">Saved historical itinerary. Run the agents again for current weather and quotes.</p>}<p>{result.itinerary.notice}</p><p>Suggested hotel reference: {names[result.itinerary.hotel_reference_id]?.name||'Not selected'}<br/>Suggested route reference: {names[result.itinerary.transport_reference_id]?.name||'Not selected'}</p><p>These references are suggestions. Any priced tier below lists its own actual supplier components.</p>
  <ol className="agent-days">{result.itinerary.days.map(d=><li key={d.date}><strong>{d.date}</strong><h4>{d.activity_name||'Activity needs confirmation'}</h4><p>{d.pace} pace · opening hours, travel time, access and availability need confirmation.</p>{d.source_url&&<a href={d.source_url} target="_blank" rel="noreferrer">Activity source ↗</a>}</li>)}</ol>
  <p>Weather: {result.forecast?.message||result.forecast?.status}. Source: {result.forecast?.source||'unavailable'} · fetched {result.forecast?.fetched_at||'unknown'}. A forecast does not confirm site access or road safety.</p>
  <details><summary>See actual AI agent tools</summary>{result.agents.map((a,i)=><article key={i}><h4>{a.role} · {a.model_calls} Gemini turns</h4><ul>{a.tool_calls.map((t,j)=><li key={j}>{t.tool} · {t.status}</li>)}</ul></article>)}</details>
  <p>{result.notice}</p>
 </div>;
}
const destinations=['Hunza','Skardu','Murree','Swat','Lahore'];
const roles=['supervisor','accommodation','transport','weather','activities','itinerary','budget'];
const terminal=state=>['succeeded','failed','cancelled'].includes(state);
const tripKey=t=>JSON.stringify([t?.destination,t?.start_date,t?.end_date,Number(t?.people),Number(t?.budget)]);
const requestKey=r=>JSON.stringify([tripKey(r.planning.trip),Number(r.planning.rooms),r.planning.origin.trim(),r.planning.visitor_category,r.planning.adults_only_confirmed,r.notes,r.pace,r.avoid_strenuous]);
const storageKey=uid=>'roamify-agent-run:'+uid;
function storedRef(uid){try{return JSON.parse(localStorage.getItem(storageKey(uid))||'null');}catch{return null;}}
function remember(uid,id,dismissed=false){try{localStorage.setItem(storageKey(uid),JSON.stringify({id,dismissed}));}catch{}}

export default function TravelAgentPlanner({trip,opened,onSelected,onRestore}){
 const auth=useAuth(),uid=auth.user&&!auth.user.isAnonymous?auth.user.uid:null;
 if(!uid&&!destinations.includes(trip.destination))return null;
 return <section className="real-trip-form hunza-agents travel-agents"><p className="eyebrow">GEMINI + VERIFIED TOOLS · {trip.destination?.toUpperCase()||'YOUR TRIP'}</p><h2>Let the agents plan your journey.</h2><p>Supervisor → accommodation → transport → weather → activities → itinerary → validated costing. Source-backed suggestions, with prices only from complete published quotes.</p>{uid?<OwnerWorkspace key={uid} auth={auth} uid={uid} trip={trip} opened={opened} onSelected={onSelected} onRestore={onRestore}/>:<Link href="/login">Sign in to run and save an AI itinerary ↗</Link>}</section>;
}

function OwnerWorkspace({auth,uid,trip,opened,onSelected,onRestore}){
 const [rooms,setRooms]=useState(''),[origin,setOrigin]=useState(''),[visitor,setVisitor]=useState('domestic'),[adults,setAdults]=useState(false),[notes,setNotes]=useState(''),[pace,setPace]=useState('balanced'),[avoid,setAvoid]=useState(false);
 const [job,setJob]=useState(null),[discovering,setDiscovering]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState(''),[pollError,setPollError]=useState(''),[pollEpoch,setPollEpoch]=useState(0),[restored,setRestored]=useState(false),[saved,setSaved]=useState(false),[selected,setSelected]=useState(null),[quoteSaved,setQuoteSaved]=useState(false);
 const active=useRef(true),actionController=useRef(null),actionVersion=useRef(0),tripRef=useRef(trip),restoreRef=useRef(onRestore),retryKey=useRef(null),lastPayload=useRef(null);
 tripRef.current=trip;restoreRef.current=onRestore;
 const payload=JSON.stringify({planning:{trip:{...trip,people:Number(trip.people),budget:Number(trip.budget)},rooms:Number(rooms),origin:origin.trim(),visitor_category:visitor,adults_only_confirmed:adults},notes,pace,avoid_strenuous:avoid});
 const running=Boolean(job&&!terminal(job.state));
 const matching=Boolean(job?.request&&requestKey(job.request)===requestKey(JSON.parse(payload)));
 const result=job?.state==='succeeded'&&matching&&!opened?job.result:null;

 async function request(path,{body,key,signal}={}){
  const c=new AbortController(),abort=()=>c.abort();signal?.addEventListener('abort',abort,{once:true});if(signal?.aborted)c.abort();const timer=setTimeout(abort,20000);
  try{const token=await auth.token(uid);if(c.signal.aborted)throw new Error('Request cancelled.');const r=await fetch('/api/real/'+path,{method:body===undefined?'GET':'POST',cache:'no-store',signal:c.signal,headers:{Authorization:'Bearer '+token,...(body===undefined?{}:{'Content-Type':'application/json'}),...(key?{'Idempotency-Key':key}:{})},...(body===undefined?{}:{body:JSON.stringify(body)})});const d=await r.json();if(!r.ok)throw new Error(typeof d.detail==='string'?d.detail:d.detail?.message|| (r.status===422?'Review trip dates, travellers, rooms and departure city.':'AI trip service is unavailable. Your existing run is kept.'));return d;}
  catch(e){throw new Error(c.signal.aborted?'Connection timed out. Reconnect to your existing run; do not start a duplicate.':e.message);}finally{clearTimeout(timer);signal?.removeEventListener('abort',abort);}
 }
 function hydrate(r,restoreTrip=true){setRooms(String(r.planning.rooms));setOrigin(r.planning.origin);setVisitor(r.planning.visitor_category);setAdults(r.planning.adults_only_confirmed);setNotes(r.notes);setPace(r.pace);setAvoid(r.avoid_strenuous);if(restoreTrip)restoreRef.current?.(r.planning.trip);}
 function accept(d){setJob(d);remember(uid,d.run_id);setPollError('');}

 useEffect(()=>{active.current=true;return()=>{active.current=false;actionVersion.current++;actionController.current?.abort();};},[]);
 useEffect(()=>{const c=new AbortController();setDiscovering(true);
  (async()=>{try{const d=await request('agent-plan/current',{signal:c.signal});let run=d.run;const local=storedRef(uid);if(!run&&local?.id&&!local.dismissed)run=await request('agent-plan/'+local.id,{signal:c.signal});if(!active.current||c.signal.aborted)return;if(run&&!(local?.dismissed&&local.id===run.run_id)){accept(run);setRestored(run.state==='succeeded');if(!tripRef.current.destination)hydrate(run.request);}}
   catch(e){if(active.current&&!c.signal.aborted)setPollError(e.message);}finally{if(active.current&&!c.signal.aborted)setDiscovering(false);}})();return()=>c.abort();
 },[]);
 useEffect(()=>{if(!job||terminal(job.state))return;const c=new AbortController();let timer;
  async function tick(){const version=actionVersion.current;try{const d=await request('agent-plan/'+job.run_id,{signal:c.signal});if(!active.current||c.signal.aborted)return;if(version===actionVersion.current)accept(d);if(!terminal(d.state))timer=setTimeout(tick,d.poll_after_ms||1500);}
   catch(e){if(active.current&&!c.signal.aborted){setPollError(e.message);timer=setTimeout(tick,5000);}}}
  tick();return()=>{clearTimeout(timer);c.abort();};
 },[job?.run_id,job?.state,pollEpoch]);
 useEffect(()=>{if(lastPayload.current!==null&&lastPayload.current!==payload){setSelected(null);setSaved(false);setQuoteSaved(false);onSelected(null);}lastPayload.current=payload;},[payload]);
 useEffect(()=>{if(opened)hydrate(opened.request,false);},[opened?.id]);

 async function action(work){if(busy)return;const c=new AbortController();actionController.current=c;actionVersion.current++;setBusy(true);setError('');try{await work(c.signal,()=>active.current&&!c.signal.aborted);}catch(e){if(active.current&&!c.signal.aborted)setError(e.message);}finally{actionVersion.current++;if(active.current){setBusy(false);setPollEpoch(n=>n+1);}}}
 function run(e){e.preventDefault();if(running)return;action(async(signal,current)=>{if(retryKey.current?.payload!==payload)retryKey.current={payload,key:crypto.randomUUID()};const d=await request('agent-plan',{body:JSON.parse(payload),key:retryKey.current.key,signal});if(current()){accept(d);setRestored(false);setSaved(false);setSelected(null);setQuoteSaved(false);onSelected(null);retryKey.current=null;}});}
 function reconnect(){action(async(signal,current)=>{const d=await request('agent-plan/current',{signal});if(current()&&d.run){accept(d.run);if(!tripRef.current.destination)hydrate(d.run.request);}});}
 function control(which){action(async(signal,current)=>{const d=await request('agent-plan/'+job.run_id+'/'+which,{body:{},signal});if(current()){accept(d);setSaved(false);}});}
 function save(){action(async(signal,current)=>{await request('agent-plan/'+job.run_id+'/save',{body:{},signal});if(current())setSaved(true);});}
 function saveQuote(){action(async(signal,current)=>{await request('plans/'+result.costing.result_set_id+'/save',{body:{tier:selected.tier},signal});if(current())setQuoteSaved(true);});}
 function dismiss(){if(running)return;remember(uid,job.run_id,true);setJob(null);setSelected(null);setSaved(false);onSelected(null);}

 return <>{discovering&&<p role="status">Checking your saved AI run…</p>}{pollError&&<p className="real-error" role="alert">{pollError} <button type="button" disabled={busy} onClick={reconnect}>Reconnect to AI run</button></p>}
 {job&&<section className="agent-progress" aria-label="AI run progress"><h3>{job.request.planning.trip.destination} AI run · {job.state}</h3><p role="status">{job.recovering?'Worker connection lost. Waiting for lease recovery.':job.state==='queued'&&job.error_code?'Retry scheduled from the latest checkpoint.':job.state==='running'?'Planning continues in the background. Reloading will reconnect to this run.':job.state==='cancelled'?'Cancelled. No further agent steps will start; an in-flight provider call may finish.':job.state==='failed'?'The run stopped. Completed checkpoints are kept.':'Agent run finished. Review the provisional result below.'}</p><progress max="7" value={(job.completed_agents||[]).length} aria-label="Completed agent checkpoints"/><p>{(job.completed_agents||[]).length} of 7 agent checkpoints · attempt {job.attempt}</p>{job.attempt>1&&<p>Recovered from saved checkpoints; completed steps are reused unless their facts became stale.</p>}<ol>{roles.map(role=><li key={role}>{role}: {(job.completed_agents||[]).includes(role)?'checkpoint saved':job.stage===role&&job.state==='running'?'working':'waiting'}</li>)}</ol>{job.checkpoint_at&&<p className="small">Last checkpoint: {new Date(job.checkpoint_at).toLocaleString()}</p>}
 {(job.tool_progress||[]).length>0&&<details open><summary>Live agent tools</summary><ul>{job.tool_progress.map((t,i)=><li key={i}>{t.agent} · {t.tool} · {t.status}</li>)}</ul></details>}
 {!matching&&<p>This run belongs to different trip details. <button type="button" disabled={busy} onClick={()=>hydrate(job.request)}>Restore this AI trip</button></p>}
 {running?<button className="secondary" type="button" disabled={busy} onClick={()=>control('cancel')}>Cancel AI run</button>:<><button className="secondary" type="button" disabled={busy} onClick={dismiss}>Dismiss AI run</button>{job.can_retry&&<button className="primary" type="button" disabled={busy} onClick={()=>control('retry')}>Retry failed step</button>}</>}{job.error_code&&<p>Run status: {job.error_code}. No invented result or price was substituted.</p>}</section>}
 {destinations.includes(trip.destination)?<form onSubmit={run}><div className="real-form-grid"><label>AI requested rooms<input type="number" required min="1" max="20" value={rooms} onChange={e=>setRooms(e.target.value)}/></label><label>AI departure city<input required maxLength={200} value={origin} onChange={e=>setOrigin(e.target.value)}/></label><label>AI visitor category<select value={visitor} onChange={e=>setVisitor(e.target.value)}>{['domestic','student','foreign'].map(v=><option key={v}>{v}</option>)}</select></label><label>Itinerary pace<select value={pace} onChange={e=>setPace(e.target.value)}>{['relaxed','balanced','active'].map(v=><option key={v}>{v}</option>)}</select></label></div><label>Travel preferences<textarea rows={3} maxLength={1000} value={notes} onChange={e=>setNotes(e.target.value)} placeholder="What matters to your group?"/></label><label className="admin-check"><input type="checkbox" checked={avoid} onChange={e=>setAvoid(e.target.checked)}/>Avoid strenuous activities. Verified access/effort information is still required.</label><label className="admin-check"><input type="checkbox" required checked={adults} onChange={e=>setAdults(e.target.checked)}/>All travellers are adults; child pricing is not assumed.</label><button className="primary" disabled={busy||running}>{busy?'Connecting…':'Run '+trip.destination+' AI agents'}</button><p>Runs continue in the worker after reload. Source/provider limits may take several minutes. Editing this form does not change an already submitted run. No booking or payment tools are enabled.</p></form>:<p>Choose a destination and trip details above to start a new AI run.</p>}
 {error&&<p role="alert" className="real-error">{error} <button type="button" onClick={reconnect} disabled={busy}>Check existing AI run</button></p>}
 {result&&<><AgentItinerary result={result} historical={restored}/>{result.itinerary&&<button className="secondary" disabled={busy||saved} onClick={save}>{saved?'AI itinerary saved':'Save AI itinerary'}</button>}{saved&&<p role="status">AI itinerary saved privately. <Link href="/saved-trips">Open saved trips ↗</Link></p>}{result.costing&&<><h3>Validated supplier costing</h3><p>Missing quotes stay unknown. No reservation is confirmed.</p><div className="real-tier-grid">{result.costing.plans.map(p=><article className="real-source-card" key={p.tier}><h4>{p.tier[0].toUpperCase()+p.tier.slice(1)}</h4>{p.status==='available'?<><p>PKR {(p.total_minor/100).toLocaleString()} · {p.within_budget?'Within budget':'Above budget'}</p><button disabled={busy} onClick={()=>{setSelected(p);setQuoteSaved(false);onSelected({plan:p,quote_status:restored?'historical':'current',request:result.costing.request});}}>Select AI {p.tier}</button></>:<><strong>Total unknown</strong><ul>{p.missing.map(m=><li key={m}>{m}</li>)}</ul></>}</article>)}</div></>}{selected&&<><QuotedPlanSnapshot plan={selected} quoteStatus={restored?'historical':'current'}/><QuoteReviewLink resultSetId={result.costing.result_set_id} tier={selected.tier}/><button className="secondary" disabled={busy||quoteSaved} onClick={saveQuote}>{quoteSaved?'AI quoted plan saved':'Save AI quoted plan'}</button></>}</>}
 {!result&&opened&&<AgentItinerary result={opened.agent_result} historical/>}</>;
}
