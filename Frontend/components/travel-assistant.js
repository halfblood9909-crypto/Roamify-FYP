'use client';
import {useEffect,useRef,useState} from 'react';
import {useTrip} from './trip-provider';
import {useAuth} from './auth-provider';
import {extractTravelBrief,askItinerary} from '../lib/api.mjs';
import {money} from '../lib/trip.mjs';
export default function TravelAssistant(){
 const t=useTrip(),auth=useAuth(),uid=auth.user?.uid;
 const [mode,setMode]=useState('brief'),[message,setMessage]=useState(''),[brief,setBrief]=useState(null),[reply,setReply]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const active=useRef(null),sequence=useRef(0),owner=useRef(uid);
 useEffect(()=>{owner.current=uid;sequence.current++;active.current?.abort();setBrief(null);setReply('');setMessage('');setError('');setBusy(false);},[uid]);
 useEffect(()=>{sequence.current++;active.current?.abort();setReply('');setError('');setBusy(false);},[t.resultRef?.id,mode]);
 useEffect(()=>()=>{sequence.current++;active.current?.abort();},[]);
 async function send(e){
  e.preventDefault();if(busy||!message.trim()||!uid)return;
  const n=++sequence.current,controller=new AbortController();active.current=controller;setBusy(true);setError('');setReply('');
  const timer=setTimeout(()=>controller.abort(),22000);
  try{
   const token=await auth.token(uid),body=mode==='brief'?{message:message.trim(),...(brief?{brief}:{})}:{question:message.trim(),result_id:t.resultRef?.id};
   const data=await (mode==='brief'?extractTravelBrief:askItinerary)(body,{token,signal:controller.signal});
   if(n!==sequence.current||owner.current!==uid)return;
   if(mode==='brief'){setBrief(data.brief);setReply(data.message);}else setReply(data.answer+'\n\n'+data.notice);
  }catch(e){if(n===sequence.current)setError(controller.signal.aborted?'Assistant took too long. Retry, or use the trip form.':e.message);}
  finally{clearTimeout(timer);if(n===sequence.current){setBusy(false);active.current=null;}}
 }
 const ready=brief&&['destination','start_date','end_date','people','budget'].every(k=>brief[k]!=null);
 return <section className="travel-assistant" aria-label="Roamify Compass travel assistant"><div className="section-toolbar"><div><p className="eyebrow">A LITTLE HELP ALONG THE WAY</p><h2>Tell us your kind of trip.</h2></div><span className="status-pill">Roamify Compass</span></div><p>English, Urdu or Roman Urdu mein likhein. Trip details review karein; prices backend calculate karega.</p><div className="assistant-tabs"><button type="button" aria-pressed={mode==='brief'} onClick={()=>setMode('brief')}>Plan in your words</button><button type="button" aria-pressed={mode==='question'} onClick={()=>setMode('question')}>Ask about this itinerary</button></div>{mode==='question'&&<p className="small">Answers use your original server-owned itinerary. {t.stale?'Your brief has changed; answers refer to the previous generated trip.':''}</p>}<form onSubmit={send}><label htmlFor="assistant-message">{mode==='brief'?'Describe your trip':'Your itinerary question'}</label><textarea id="assistant-message" maxLength={1500} rows={3} value={message} onChange={e=>setMessage(e.target.value)} placeholder={mode==='brief'?'15 November 2026 se 2 nights, 3 log, Hunza, total budget 80000 PKR':'Hotel aur transport ka total kitna hai?'}/><button className="primary" disabled={busy||auth.status!=='ready'||!uid||!message.trim()||(mode==='question'&&!t.resultRef)}>{busy?'Thinking…':mode==='brief'?'Understand my trip ↗':'Ask assistant ↗'}</button></form>{!uid&&<p>Account connection is needed for the assistant. The regular trip form remains available.</p>}{mode==='question'&&!t.resultRef&&<p>Choose one comparison plan, or open a saved trip, to ask itinerary questions.</p>}{error&&<p role="alert" className="over">{error}</p>}{reply&&<div className="assistant-reply" role="status">{reply}</div>}{mode==='brief'&&ready&&<div className="assistant-brief"><h3>Review your trip brief.</h3><p>{brief.destination} · {brief.start_date} → {brief.end_date}<br/>{brief.people} travellers · {money(brief.budget)} whole-group budget</p><button className="primary" disabled={busy||t.phase==='pending'} onClick={()=>t.submit({preventDefault(){}},brief)}>Build this trip ↗</button><p className="small">This starts the three-option planner when account services are available. Use the form below to adjust details.</p></div>}</section>;
}
