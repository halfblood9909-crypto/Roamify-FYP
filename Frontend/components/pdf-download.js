'use client';
import {useEffect,useRef,useState} from 'react';
import {useAuth} from './auth-provider';
import {fetchPrivatePdf} from '../lib/api.mjs';

export default function PdfDownload({kind,id,ownerUid,disabled=false}){
 const auth=useAuth(),uid=auth.user?.uid,[busy,setBusy]=useState(false),[error,setError]=useState('');
 const sequence=useRef(0),active=useRef(null);
 useEffect(()=>{sequence.current++;active.current?.abort();setBusy(false);setError('');return()=>{sequence.current++;active.current?.abort();};},[uid,id,kind,ownerUid,disabled]);
 const permitted=auth.status==='ready'&&uid&&uid===ownerUid&&id&&!disabled;
 async function download(){
  if(!permitted||busy)return;
  const n=++sequence.current,controller=new AbortController();active.current=controller;setBusy(true);setError('');
  const timer=setTimeout(()=>controller.abort(),15000);
  try{
   const token=await auth.token(uid);
   if(n!==sequence.current||controller.signal.aborted)return;
   const blob=await fetchPrivatePdf(kind,id,{token,signal:controller.signal});
   if(n!==sequence.current||controller.signal.aborted)return;
   const url=URL.createObjectURL(blob),link=document.createElement('a');
   link.href=url;link.download=`roamify-${kind==='itinerary'?'itinerary':'demo-receipt'}-${id.slice(0,12)}.pdf`;
   document.body.appendChild(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }catch(e){if(n===sequence.current)setError(controller.signal.aborted?'PDF download timed out. Please retry.':e.message);}
  finally{clearTimeout(timer);if(n===sequence.current)setBusy(false);}
 }
 return <span className="pdf-download"><button type="button" className="secondary" disabled={!permitted||busy} onClick={download}>{busy?'Preparing PDF…':kind==='itinerary'?'Download itinerary PDF':'Download receipt PDF'}</button>{error&&<span role="alert">{error}</span>}</span>;
}
