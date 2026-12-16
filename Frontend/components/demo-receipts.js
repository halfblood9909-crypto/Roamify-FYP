'use client';
import {useEffect,useRef,useState} from 'react';
import Link from 'next/link';
import {useAuth} from './auth-provider';
import {useTrip} from './trip-provider';
import {confirmDemoReceipt,listDemoReceipts} from '../lib/api.mjs';
import {money} from '../lib/trip.mjs';
import PdfDownload from './pdf-download';
const notice='DEMO — NO PAYMENT COLLECTED — NO SUPPLIER BOOKING';
export function DemoCheckout(){
 const auth=useAuth(),t=useTrip(),[ack,setAck]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[receipt,setReceipt]=useState(null),retry=useRef(null),sequence=useRef(0);
 const uid=auth.user?.uid,ref=t.resultRef;
 useEffect(()=>{sequence.current++;setAck(false);setReceipt(null);setError('');setBusy(false);retry.current=null;},[uid,ref?.id]);
 async function confirm(){
  if(busy||!ack||!ref?.savedId||t.stale)return;
  const seq=++sequence.current;setBusy(true);setError('');
  try{
   const token=await auth.token(uid);retry.current ||= crypto.randomUUID();
   const r=await confirmDemoReceipt({saved_id:ref.savedId,expected_revision:ref.revision,demo_acknowledged:true},{token,key:retry.current});
   if(seq===sequence.current)setReceipt({...r,ownerUid:uid});
  }catch(e){if(seq===sequence.current)setError(e.message);}finally{if(seq===sequence.current)setBusy(false);}
 }
 if(auth.status==='loading')return <p role="status">Connecting your account…</p>;
 if(!uid||auth.user?.isAnonymous)return <Link className="primary" href="/login">Sign in to confirm a demo trip ↗</Link>;
 if(!ref?.savedId)return <div><p>Open a saved trip before creating its demo receipt.</p><Link href="/saved-trips" className="text-action">Choose a saved trip ↗</Link></div>;
 if(t.stale||!t.plan?.within_budget)return <p role="status">Update your trip and resolve its budget before confirming.</p>;
 if(receipt?.ownerUid===uid)return <div role="status"><h4>Demo trip confirmed.</h4><p>{notice}</p><p>Receipt {receipt.receipt_id.slice(0,12)} · {money(receipt.total)}</p><Link href="/invoicing" className="primary">Open receipts ↗</Link></div>;
 return <div><label className="demo-ack"><input type="checkbox" checked={ack} onChange={e=>setAck(e.target.checked)}/>I understand this is a demo. No money is collected and no supplier booking is made.</label><button className="primary" disabled={!ack||busy} onClick={confirm}>{busy?'Confirming demo…':'Confirm demo trip'}</button>{error&&<p role="alert">{error}</p>}<p className="small">{notice}</p></div>;
}
export function DemoReceipts(){
 const auth=useAuth(),uid=auth.user?.uid,[rows,setRows]=useState([]),[owner,setOwner]=useState(null),[cursor,setCursor]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[attempt,setAttempt]=useState(0),seq=useRef(0);
 useEffect(()=>{const controller=new AbortController();seq.current++;setRows([]);setOwner(uid);setCursor(null);if(auth.status==='ready'&&uid&&!auth.user.isAnonymous)load(null,false,controller.signal);return()=>{seq.current++;controller.abort();};},[uid,auth.status,attempt]);
 async function load(next,append,signal){const n=++seq.current;setBusy(true);setError('');try{const token=await auth.token(uid),data=await listDemoReceipts(next,{token,signal});if(n===seq.current){setOwner(uid);setRows(old=>append?[...old,...data.items]:data.items);setCursor(data.next_cursor);}}catch(e){if(n===seq.current)setError(e.message);}finally{if(n===seq.current)setBusy(false);}}
 if(auth.status==='loading')return <p role="status">Connecting your account…</p>;
 if(!uid||auth.user?.isAnonymous)return <Link className="primary" href="/login">Sign in to view your receipts ↗</Link>;
 const visible=owner===uid?rows:[];
 return <section aria-label="Stored demo receipts"><div className="invoice-intro"><div><p className="eyebrow">YOUR DEMO RECEIPTS</p><h2>A record of your next chapter.</h2><p>{notice}</p></div><span className="invoice-monogram" aria-hidden="true">r.</span></div>{busy&&<p role="status">Loading receipts…</p>}{error&&<div role="alert"><p>{error}</p><button onClick={()=>setAttempt(x=>x+1)}>Retry receipts</button></div>}{!busy&&!error&&!visible.length&&<div className="register-empty"><h3>No demo receipts yet.</h3><p>Open a saved trip and confirm its demo details.</p><Link href="/payments">Review demo confirmation ↗</Link></div>}{visible.map(r=><article className="estimate-document demo-receipt" key={r.receipt_id}><div className="document-header"><div><p className="eyebrow">STORED DEMO RECEIPT</p><h2>roamify.</h2></div><div className="document-actions"><PdfDownload kind="receipt" id={r.receipt_id} ownerUid={owner}/><button className="secondary" onClick={()=>window.print()}>Print demo receipts</button></div></div><h3>{r.plan.trip.destination}</h3>{r.plan.recommendation_tier&&<p>Selected plan: {r.plan.recommendation_tier.toUpperCase()}</p>}<p>Reference: {r.receipt_id}<br/>Issued: {new Date(r.issued_at).toLocaleString()}<br/>{r.plan.trip.start_date} → {r.plan.trip.end_date} · {r.plan.trip.people} travellers</p><p>{r.plan.hotel.name}<br/>{r.plan.transport.name}</p>{Object.entries(r.plan.costs).map(([name,value])=><div className="budget-line" key={name}><span>{name}</span><strong>{money(value)}</strong></div>)}<div className="budget-total"><span>Original demo estimate · PKR</span><strong>{money(r.total)}</strong></div><p className="document-notice">{r.notice}</p><p className="small">Original saved snapshot. Sample prices; local transfers and unlisted extras excluded. This receipt records demo confirmation only.</p></article>)}{cursor&&<button disabled={busy} onClick={()=>load(cursor,true)}>Load more receipts</button>}</section>;
}
