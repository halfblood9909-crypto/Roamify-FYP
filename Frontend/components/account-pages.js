'use client';
import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useAuth } from './auth-provider';
import { useTrip } from './trip-provider';
import { listSaved, openSaved, removeSaved, saveResult } from '../lib/api.mjs';
import { money } from '../lib/trip.mjs';
import SocialSignIn from './social-signin';
import {EmailVerification,ForgotPassword} from './account-security';

export function AccountNav() {
  const auth=useAuth(),[error,setError]=useState('');
  return <nav className="account-nav" aria-label="Your account"><Link href="/planner">Plan a trip</Link><Link href="/saved-trips">Saved trips</Link><Link href="/login">{auth.user&&!auth.user.isAnonymous?'Your account':'Sign in'}</Link>{auth.mode==='local'&&<span>Local demo accounts</span>}{auth.user&&!auth.user.isAnonymous&&<button className="text-action" onClick={async()=>{try{await auth.logout();setError('');}catch(e){setError(e.message);}}}>Sign out</button>}{error&&<p role="alert">{error}</p>}</nav>;
}
export function AccountLabel() {
  const {user}=useAuth();
  return <span className="guest-label">{user&&!user.isAnonymous?'Signed in':'Guest preview'}</span>;
}
export function SaveTripControl() {
  const auth=useAuth(),t=useTrip();
  if(!t.plan) return null;
  return <section className="save-trip-control" aria-label="Save this trip"><div><h3>Keep this chapter.</h3><p>{t.resultRef?.savedId?'This original trip snapshot is saved to your account.':'Save this itinerary and reopen its original details later.'}</p></div><div>
    {auth.status==='loading'?<p role="status">Connecting your account…</p>:!auth.enabled||auth.status==='error'?<p>{auth.error||'Account saving is not configured. This is a guest preview.'}</p>:!auth.user||auth.user.isAnonymous?<Link className="primary" href="/login">Sign in to save ↗</Link>:!t.resultRef?<p>Build this trip again while signed in to create a server-owned snapshot.</p>:t.stale?<p>Update your changed trip before saving.</p>:t.saveStatus==='saved'?<Link className="text-action" href="/saved-trips">View saved trips ↗</Link>:<button className="primary" onClick={()=>t.saveTrip()} disabled={t.saveStatus==='saving'}>{t.saveStatus==='saving'?'Saving…':'Save trip'}</button>}
    {t.resultRef?.savedId&&<p className="small">Saved snapshot · Prices and forecasts retain their original dates. Build a new trip to refresh them.</p>}
    {t.saveError&&<p role="alert" className="over">{t.saveError}</p>}</div></section>;
}
function AccountShell({eyebrow,title,children}) {
  return <main className="account-page shell"><Link className="workspace-brand" href="/">roamify<span>OPEN HORIZONS</span></Link><p className="eyebrow">{eyebrow}</p><h1>{title}</h1>{children}</main>;
}
export function LoginPage() {
  const auth=useAuth();
  const [mode,setMode]=useState('login'),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState(''),[success,setSuccess]=useState('');
  const errorRef=useRef(null);
  useEffect(()=>{if(error)errorRef.current?.focus();},[error]);
  async function submit(e) {
    e.preventDefault();if(busy)return;setError('');setSuccess('');
    if(mode==='register'&&password.length<8){setError('Choose a password with at least 8 characters.');return;}
    setBusy(true);
    try{await auth[mode==='register'?'register':'login'](email.trim(),password);setPassword('');setSuccess(auth.mode==='cloud'?'You are signed in.':'You are signed in. Your saved trips are ready.');}
    catch(e){setError(e.message);}
    finally{setBusy(false);}
  }
  async function social(provider){
    if(busy)return;setError('');setSuccess('');setBusy(true);
    try{await auth.social(provider,mode);setPassword('');setSuccess(auth.mode==='cloud'?'You are signed in.':'You are signed in. Your saved trips are ready.');}
    catch(e){setError(e.message);}finally{setBusy(false);}
  }
  return <AccountShell eyebrow="YOUR TRAVEL ACCOUNT" title="Good trips are worth keeping."><p className="account-lead">{auth.mode==='cloud'?'Create your Roamify account or sign in securely with email or Google. You can save and reopen your trip requirements; supplier prices remain unconfirmed.':'Sign in to keep your itinerary, then come back to the same dates, choices and estimate.'}</p>{auth.mode==='local'&&<p className="message">Local demo accounts · Stored on this computer. Use a test email and a password you do not use elsewhere.</p>}
    {error&&<div className="message error" role="alert" ref={errorRef} tabIndex={-1}>{error}</div>}{success&&<p role="status">{success}</p>}
    {auth.status==='loading'?<p role="status">Connecting your account…</p>:auth.status==='error'||!auth.enabled?<div className="message"><p>{auth.error||'Accounts are not configured on this server.'}</p><Link href="/planner">Continue planning ↗</Link></div>:auth.user&&!auth.user.isAnonymous?<section className="account-card"><h2>You’re signed in.</h2><p>{auth.user.email}</p>{auth.mode==='cloud'&&<EmailVerification key={auth.user.uid}/>}<Link className="text-action" href="/saved-trips">Your saved trips ↗</Link>{auth.mode==='cloud'?<button className="secondary" onClick={async()=>{try{await auth.logout();setSuccess('');}catch(e){setError(e.message);}}}>Sign out</button>:<Link className="primary" href="/saved-trips">Open saved trips ↗</Link>}<Link className="text-action" href="/planner">Return to your trip ↗</Link></section>:mode==='forgot'?<ForgotPassword onBack={()=>{setMode('login');setError('');}}/>:<section className="account-card"><div className="account-tabs"><button disabled={busy} className={mode==='login'?'active':''} onClick={()=>{setMode('login');setError('');}}>Sign in</button><button disabled={busy} className={mode==='register'?'active':''} onClick={()=>{setMode('register');setError('');}}>Create account</button></div><SocialSignIn auth={auth} mode={mode} busy={busy} onSignIn={social}/><form onSubmit={submit}><label className="field" htmlFor="account-email">Email<input id="account-email" type="email" autoComplete="email" required value={email} onChange={e=>setEmail(e.target.value)} /></label><label className="field" htmlFor="account-password">Password<input id="account-password" type="password" autoComplete={mode==='register'?'new-password':'current-password'} required minLength={mode==='register'?8:1} value={password} onChange={e=>setPassword(e.target.value)} /></label><button className="primary" disabled={busy}>{busy?'Please wait…':mode==='register'?'Create my account':'Sign in to my account'}</button></form>{mode==='login'&&<button className="text-action" type="button" disabled={busy} onClick={()=>{setMode('forgot');setError('');setSuccess('');}}>Forgot password?</button>}<p className="small">{auth.mode==='cloud'?'Use your own email and a unique password. Google sign-in uses your Google account.':'Creating an account links your current guest session when possible. Signing into a different existing account clears the private preview; build again under that account.'}</p></section>}</AccountShell>;
}
export function SavedTripsPage() {
  const auth=useAuth(),t=useTrip(),router=useRouter(),uid=auth.user?.uid;
  const [state,setState]=useState({owner:null,items:[],cursor:null,status:'idle'}),[error,setError]=useState(''),[busy,setBusy]=useState(null),[undo,setUndo]=useState(null),[attempt,setAttempt]=useState(0);
  const sequence=useRef(0),active=useRef(null);
  useEffect(()=>{
    const key=++sequence.current;const controller=new AbortController();active.current=controller;
    setError('');setUndo(null);setBusy(null);setState({owner:uid,items:[],cursor:null,status:'loading'});
    if(auth.status!=='ready'||!uid||auth.user.isAnonymous) return()=>controller.abort();
    (async()=>{try{const token=await auth.token(uid);const data=await listSaved(null,{token,signal:controller.signal});if(key!==sequence.current)return;validateList(data);setState({owner:uid,items:data.items,cursor:data.next_cursor,status:'ready'});}catch(e){if(key===sequence.current&&!controller.signal.aborted){setError(e.message);setState({owner:uid,items:[],cursor:null,status:'error'});}}})();
    return()=>{controller.abort();sequence.current+=1;};
  },[uid,auth.status,auth.user?.isAnonymous,attempt]);
  function validateList(data){if(!Array.isArray(data?.items)||data.items.some(item=>!/^[a-f0-9]{32}$/.test(item.saved_id)||typeof item.title!=='string'||!Number.isSafeInteger(item.summary?.total)||typeof item.summary?.destination!=='string'))throw new Error('Saved trip list could not be verified.');}
  async function action(kind,item) {
    if(busy)return;const key=sequence.current;setBusy(item.saved_id);setError('');
    try{
      const token=await auth.token(uid);
      if(kind==='open'){const data=await openSaved(item.saved_id,{token,signal:active.current.signal});if(key!==sequence.current)return;t.restoreSaved(data,uid);router.push('/planner');}
      else{await removeSaved(item.saved_id,{token,signal:active.current.signal});if(key!==sequence.current)return;t.syncSavedReference(item.result_id,null);setState(current=>({...current,items:current.items.filter(r=>r.saved_id!==item.saved_id)}));setUndo(item);}
    }catch(e){if(key===sequence.current)setError(e.message);}finally{if(key===sequence.current)setBusy(null);}
  }
  async function more(){if(busy||!state.cursor)return;const key=sequence.current;setBusy('more');setError('');try{const token=await auth.token(uid);const data=await listSaved(state.cursor,{token,signal:active.current.signal});if(key!==sequence.current)return;validateList(data);setState(current=>({...current,items:[...current.items,...data.items],cursor:data.next_cursor}));}catch(e){if(key===sequence.current)setError(e.message);}finally{if(key===sequence.current)setBusy(null);}}
  async function undoRemove(){if(!undo||busy)return;const key=sequence.current;setBusy('undo');try{const token=await auth.token(uid);const saved=await saveResult({result_id:undo.result_id,expected_revision:undo.revision,title:undo.title},{token,key:crypto.randomUUID(),signal:active.current.signal});if(key===sequence.current){t.syncSavedReference(undo.result_id,saved.saved_id);setAttempt(n=>n+1);}}catch(e){if(key===sequence.current)setError(e.message);}finally{if(key===sequence.current)setBusy(null);}}
  const visible=state.owner===uid?state.items:[];
  return <AccountShell eyebrow="YOUR SAVED CHAPTERS" title="Pick up where you left off."><p className="account-lead">Open the original itinerary without generating it again. Prices and forecasts keep their original observation dates.</p>{auth.mode==='local'&&<p className="small">Local demo storage on this computer.</p>}{error&&<div role="alert" className="message error"><p>{error}</p><button className="secondary" onClick={()=>setAttempt(n=>n+1)}>Refresh saved trips</button></div>}
    {auth.status==='loading'?<p role="status">Connecting your account…</p>:!auth.enabled||auth.status==='error'?<p>{auth.error||'Saved trips are unavailable on this server.'}</p>:!auth.user||auth.user.isAnonymous?<section className="account-card"><h2>Your account keeps your trips together.</h2><Link className="primary" href="/login">Sign in to view saved trips ↗</Link></section>:<>{undo&&<div role="status" className="message">Trip removed from your saved list. <button className="text-action" onClick={undoRemove} disabled={Boolean(busy)}>Undo removal</button></div>}{state.status==='loading'?<p role="status">Loading your trips…</p>:visible.length?<div className="saved-trip-grid">{visible.map(item=><article className="saved-trip-card" key={item.saved_id}><p className="eyebrow">{item.summary.destination}</p><h2>{item.title}</h2><p>{item.summary.start_date} → {item.summary.end_date}</p><p>{item.summary.people} travellers · {money(item.summary.total)}</p><p className="small">Original sample estimate · No booking</p><button className="primary" onClick={()=>action('open',item)} disabled={Boolean(busy)}>{busy===item.saved_id?'Please wait…':'Open saved trip'}</button><button className="text-action" onClick={()=>action('remove',item)} disabled={Boolean(busy)}>Remove from saved trips</button></article>)}</div>:state.status==='ready'?<section className="account-card"><h2>Your next chapter is waiting.</h2><p>No trips saved yet. Build an itinerary, then choose Save trip.</p><Link className="primary" href="/planner">Plan a trip ↗</Link></section>:null}{state.cursor&&<button className="secondary" onClick={more} disabled={Boolean(busy)}>Load more trips</button>}</>}</AccountShell>;
}
