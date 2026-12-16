'use client';
import { accountErrorMessage as message } from '../lib/auth-errors.mjs';
import { createContext, useContext, useEffect, useRef, useState } from 'react';

export const AuthContext=createContext({status:'disabled',enabled:false,user:null,mode:null,error:'',token:async()=>null});
export const useAuth=()=>useContext(AuthContext);

export default function AuthProvider({children}) {
  const [state,setState]=useState({status:'loading',enabled:false,user:null,mode:null,error:''});
  const client=useRef(null);
  useEffect(()=>{
    let disposed=false,unsubscribe,creating=false;
    const controller=new AbortController(); const timer=setTimeout(()=>controller.abort(),8000);
    fetch('/api/v2/auth/config',{signal:controller.signal,cache:'no-store'}).then(async response=>{
      if(!response.ok) throw new Error('Account service unavailable.');
      return response.json();
    }).then(async config=>{
      if(disposed) return;
      if(!config.enabled) { setState({status:'disabled',enabled:false,user:null,mode:null,error:''}); return; }
      const {connectAccounts}=await import('../lib/firebase-auth.mjs');
      const service=await connectAccounts(config); if(disposed) return;
      client.current=service;
      unsubscribe=service.observe(async user=>{
        if(disposed) return;
        if(user) { setState({status:'ready',enabled:true,user,mode:config.mode,socialProviders:config.social_providers||{},error:''}); return; }
        if(config.mode==='cloud') { setState({status:'ready',enabled:true,user:null,mode:config.mode,socialProviders:config.social_providers||{},error:''}); return; }
        setState({status:'loading',enabled:true,user:null,mode:config.mode,error:''});
        if(!creating) {
          creating=true;
          let guestTimer;
          try { await Promise.race([service.guest(),new Promise((_,reject)=>{guestTimer=setTimeout(()=>reject(new Error('Account connection timed out.')),8000);})]); }
          catch { if(!disposed) setState({status:'error',enabled:true,user:null,mode:config.mode,error:'Account connection unavailable. You can still build a guest preview.'}); }
          finally {clearTimeout(guestTimer);creating=false;}
        }
      });
    }).catch(()=>{ if(!disposed) setState({status:'error',enabled:false,user:null,mode:null,error:'Account saving is offline. Guest planning is still available.'}); })
      .finally(()=>clearTimeout(timer));
    return()=>{disposed=true;controller.abort();clearTimeout(timer);unsubscribe?.();};
  },[]);
  async function action(kind,email,password) {
    if(!client.current) throw new Error('Account service is not ready. Please retry shortly.');
    try { return await client.current[kind](email,password); }
    catch(error) { throw new Error(message(error)); }
  }
  const value={...state,token:uid=>client.current?.token(uid),login:(email,password)=>action('login',email,password),
    register:(email,password)=>action('register',email,password),social:(provider,mode)=>action('social',provider,mode),logout:()=>action('logout'),
    sendVerification:()=>action('sendVerification'),refreshVerification:()=>action('refreshVerification'),
    resetEmail:email=>action('resetEmail',email),inspectAction:(mode,code)=>action('inspectAction',mode,code),
    verifyEmailCode:code=>action('verifyEmailCode',code),confirmReset:(code,password)=>action('confirmReset',code,password)};
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
