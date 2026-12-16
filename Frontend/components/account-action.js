'use client';
import {useEffect,useRef,useState} from 'react';
import Link from 'next/link';
import {useAuth} from './auth-provider';

export default function AccountAction(){
 const auth=useAuth(),link=useRef(null),[status,setStatus]=useState('loading'),[mode,setMode]=useState(''),[error,setError]=useState(''),[password,setPassword]=useState(''),[confirm,setConfirm]=useState('');
 useEffect(()=>{
  if(!link.current){const q=new URLSearchParams(window.location.search);link.current={mode:q.get('mode'),code:q.get('oobCode')};window.history.replaceState(window.history.state,'',window.location.pathname);}
  if(auth.status==='loading')return;
  let active=true;const {mode,code}=link.current;setMode(mode||'');
  if(!auth.enabled||!code||!['verifyEmail','resetPassword'].includes(mode)){setError('This link is invalid or incomplete. Request a new email.');setStatus('error');return;}
  auth.inspectAction(mode,code).then(()=>{if(active)setStatus('ready');}).catch(e=>{if(active){setError(e.message);setStatus('error');}});
  return()=>{active=false;};
 },[auth.status,auth.enabled]);
 async function submit(e){e.preventDefault();if(status!=='ready')return;setError('');
  if(mode==='resetPassword'&&(password.length<8||password!==confirm)){setError(password.length<8?'Choose a password with at least 8 characters.':'Passwords do not match.');return;}
  setStatus('busy');try{
   if(mode==='verifyEmail')await auth.verifyEmailCode(link.current.code);
   else{await auth.confirmReset(link.current.code,password);setPassword('');setConfirm('');}
   link.current.code=null;setStatus('success');
  }catch(e){setPassword('');setConfirm('');setError(e.message);setStatus('error');}
 }
 return <section className="account-card"><h1>{mode==='resetPassword'?'Choose a new password.':'Verify your email.'}</h1>{status==='loading'&&<p role="status">Checking your secure link…</p>}{error&&<p role="alert">{error}</p>}{status==='success'?<><p role="status">{mode==='resetPassword'?'Password reset complete. Sign in with your new password.':'Email verification complete.'}</p><Link className="primary" href="/login">Return to your account ↗</Link></>:status==='ready'||status==='busy'?<form onSubmit={submit}>{mode==='resetPassword'?<><label className="field">New password<input type="password" required minLength={8} autoComplete="new-password" value={password} onChange={e=>setPassword(e.target.value)}/></label><label className="field">Confirm new password<input type="password" required minLength={8} autoComplete="new-password" value={confirm} onChange={e=>setConfirm(e.target.value)}/></label></>:<p>Confirm that you want to verify the email associated with this secure link.</p>}<button className="primary" disabled={status==='busy'}>{status==='busy'?'Completing…':mode==='resetPassword'?'Set new password':'Confirm email verification'}</button></form>:status==='error'?<Link href="/login">Return to sign in and request a new email ↗</Link>:null}</section>;
}
