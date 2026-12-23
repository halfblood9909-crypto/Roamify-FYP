'use client';
import {useEffect,useState} from 'react';
import {usePathname} from 'next/navigation';
import AuthProvider from './auth-provider';
import RealApplication from './real-application';

export default function RuntimeGate({children,route}){
 // The presentation has no credentials, live supplier data, or service dependencies.
 const pathname=usePathname();
 return pathname==='/demo'?route:<ConnectedApp>{children}</ConnectedApp>;
}

function ConnectedApp({children}){
 const [config,setConfig]=useState(null),[error,setError]=useState(false),[attempt,setAttempt]=useState(0);
 useEffect(()=>{const c=new AbortController(),timer=setTimeout(()=>c.abort(),8000);setError(false);
  fetch('/api/real/capabilities',{signal:c.signal,cache:'no-store'}).then(r=>{if(!r.ok)throw new Error();return r.json();}).then(d=>{
   if(!['real','sample'].includes(d.mode))throw new Error();setConfig(d);
  }).catch(()=>{if(!c.signal.aborted)setError(true);else setError(true);}).finally(()=>clearTimeout(timer));return()=>{clearTimeout(timer);c.abort();};
 },[attempt]);
 if(error)return <main className="shell account-page"><h1>Roamify</h1><p>The service connection is unavailable. No unverified plans or prices are being shown.</p><button className="primary" onClick={()=>setAttempt(n=>n+1)}>Retry connection</button></main>;
 if(!config)return <main className="shell account-page"><h1>Roamify</h1><p role="status">Connecting travel services…</p></main>;
 return config.mode==='sample'?children:<AuthProvider><RealApplication capabilities={config}/></AuthProvider>;
}
