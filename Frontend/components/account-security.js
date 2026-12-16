'use client';
import {useEffect,useState} from 'react';
import {useAuth} from './auth-provider';

export function EmailVerification(){
 const auth=useAuth(),[busy,setBusy]=useState(false),[note,setNote]=useState(''),[error,setError]=useState(''),[cooldown,setCooldown]=useState(0);
 useEffect(()=>{if(!cooldown)return;const t=setTimeout(()=>setCooldown(n=>Math.max(0,n-1)),1000);return()=>clearTimeout(t);},[cooldown]);
 async function run(refresh){if(busy)return;setBusy(true);setError('');setNote('');try{
  if(refresh){const verified=await auth.refreshVerification();setNote(verified?'Email verified.':'Not verified yet. Open the latest verification email, then check again.');}
  else{await auth.sendVerification();setCooldown(60);setNote('Verification email requested. Check your inbox and spam folder, open the link, then check verification here.');}
 }catch(e){setError(e.message);}finally{setBusy(false);}}
 if(!auth.user||auth.user.isAnonymous)return null;
 return <div className="account-security"><h3>Email verification</h3>{auth.user.emailVerified?<p role="status">Email verified ✓</p>:<><p>Your email is not verified yet.</p><button type="button" className="secondary" disabled={busy||cooldown>0} onClick={()=>run(false)}>{cooldown?`Resend in ${cooldown}s`:'Send verification email'}</button><button type="button" className="text-action" disabled={busy} onClick={()=>run(true)}>I verified my email — check again</button></>}{note&&<p role="status">{note}</p>}{error&&<p role="alert">{error}</p>}</div>;
}

export function ForgotPassword({onBack}){
 const auth=useAuth(),[email,setEmail]=useState(''),[busy,setBusy]=useState(false),[sent,setSent]=useState(false),[error,setError]=useState(''),[cooldown,setCooldown]=useState(0);
 useEffect(()=>{if(!cooldown)return;const t=setTimeout(()=>setCooldown(n=>Math.max(0,n-1)),1000);return()=>clearTimeout(t);},[cooldown]);
 async function submit(e){e.preventDefault();if(busy||cooldown)return;setBusy(true);setError('');setSent(false);try{await auth.resetEmail(email.trim());setSent(true);setCooldown(60);}catch(e){setError(e.message);}finally{setBusy(false);}}
 return <section className="account-card"><h2>Reset your password.</h2><p>Enter your account email. The reset link opens a secure Firebase password reset page.</p><form onSubmit={submit}><label className="field" htmlFor="reset-email">Email<input id="reset-email" type="email" required autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)}/></label><button className="primary" disabled={busy||cooldown>0}>{busy?'Requesting…':cooldown?`Request again in ${cooldown}s`:'Send password reset email'}</button></form>{sent&&<p role="status">If an eligible account exists, a reset email has been requested. Check your inbox and spam folder.</p>}{error&&<p role="alert">{error}</p>}<button className="text-action" type="button" disabled={busy} onClick={onBack}>Back to sign in</button></section>;
}
