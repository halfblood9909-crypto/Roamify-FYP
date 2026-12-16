'use client';
import { createContext, useContext, useEffect, useRef, useState } from 'react';
import { generatePlan, generateResult, generateJobResult, cancelJob, saveResult, getDestinations, readRecommendations } from '../lib/api.mjs';
import { adaptDestinations, adaptPlan, adaptInventory, adaptResult, adaptRecommendations } from '../lib/plan-adapter.mjs';
import { useAuth } from './auth-provider';
import { requestFromDraft, tripSignature, validateTrip } from '../lib/trip.mjs';
import { readTripSession, writeTripSession } from '../lib/trip-session.mjs';
const TripContext = createContext(null);

function usePlanningState(persist) {
  const auth=useAuth(), identityUid=auth.user?.uid || null;
  const [draft, setDraft] = useState({ destination: '', start_date: '', end_date: '', people: '2', budget: '80000' });
  const [destinations, setDestinations] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [hydrated, setHydrated] = useState(!persist);
  const [catalogStatus, setCatalogStatus] = useState('loading'), [catalogError, setCatalogError] = useState('');
  const [catalogAttempt, setCatalogAttempt] = useState(0);
  const [errors, setErrors] = useState({}), [requestError, setRequestError] = useState('');
  const [phase, setPhase] = useState('idle'), [slow, setSlow] = useState(false);
  const [plan, setPlan] = useState(null), [needsRefresh, setNeedsRefresh] = useState(false);
  const [recommendations,setRecommendations]=useState(null),[comparisonRef,setComparisonRef]=useState(null),[comparisonError,setComparisonError]=useState('');
  const comparisonSequence=useRef(0);
  const [announcement, setAnnouncement] = useState('');
  const [resultRef,setResultRef]=useState(null),[saveStatus,setSaveStatus]=useState('idle'),[saveError,setSaveError]=useState('');
  const lastIdentity=useRef(null),generationRetry=useRef(null),saveRetry=useRef(null),saveSequence=useRef(0),saveActive=useRef(null);
  const activeJob=useRef(null);
  const active = useRef(null), requestKey = useRef(0), errorRef = useRef(null), headingRef = useRef(null);

  useEffect(() => {
    let disposed = false;
    const controller = new AbortController(), timeout = setTimeout(() => controller.abort(), 12000);
    setCatalogStatus('loading'); setCatalogError('');
    getDestinations(controller.signal).then(data => {
      const items = adaptDestinations(data);
      if (!disposed) setInventory(adaptInventory(data));
      return items;
    }).then(items => {
      if (disposed) return;
      setDestinations(items); setCatalogStatus('ready');
      setDraft(current => ({ ...current, destination: items.some(item => item.name === current.destination) ? current.destination : (items[0]?.name || '') }));
    }).catch(error => {
      if (disposed) return;
      setCatalogStatus('error'); setDestinations([]); setInventory([]);
      setCatalogError(controller.signal.aborted ? 'The destination service took too long to respond. Please retry.' : error.message);
    }).finally(() => clearTimeout(timeout));
    return () => { disposed = true; clearTimeout(timeout); controller.abort(); };
  }, [catalogAttempt]);
  useEffect(() => () => { requestKey.current += 1; active.current?.abort(); }, []);
  useEffect(() => { if (Object.keys(errors).length) errorRef.current?.focus(); }, [errors]);
  useEffect(() => { if (phase === 'success') headingRef.current?.focus(); }, [phase, plan]);

  function cancelRequest(message = 'Request cancelled. Your trip details are still here.') {
    if(activeJob.current) {
      const job=activeJob.current; activeJob.current=null;
      auth.token(job.uid).then(token=>cancelJob(job.id,{token})).catch(()=>{});
      try {sessionStorage.removeItem('roamify-job:'+job.uid);} catch {}
    }
    generationRetry.current=null;requestKey.current += 1; active.current?.abort(); active.current = null;
    setPhase('idle'); setSlow(false); setAnnouncement(message);
  }
  function change(field, value) {
    if(!hydrated||auth.status==='loading')return;
    if (active.current) cancelRequest('The trip brief changed. Build again when you are ready.');
    setDraft(current => ({ ...current, ...(field === 'destination' && current.destination !== value ? { stay_id: '', transport_id: '' } : {}), [field]: value }));
    setErrors(current => { const next = { ...current }; delete next[field]; delete next._form; return next; });
    setRequestError('');
  }
  function selectDestination(name) {
    change('destination', name);
    document.getElementById('destination')?.focus();
    document.getElementById('planner')?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
  }
  function chooseOption(field, destination, id) {
    if (active.current) cancelRequest('The travel option changed. Build again when you are ready.');
    setDraft(current => ({ ...current, ...(current.destination !== destination ? { stay_id: '', transport_id: '' } : {}), destination, [field]: id }));
    setErrors({}); setRequestError('');
  }
  useEffect(()=>{
    const previous=lastIdentity.current;
    if((previous && previous!==identityUid) || ((resultRef||comparisonRef) && (resultRef||comparisonRef).ownerUid!==identityUid && auth.status!=='loading')) {
      cancelRequest('Account changed. Private trip preview cleared.'); saveSequence.current+=1;saveActive.current?.abort();
      setPlan(null);setResultRef(null);setRecommendations(null);setComparisonRef(null);setNeedsRefresh(false);setSaveStatus('idle');setSaveError('');
      setDraft({destination:'',start_date:'',end_date:'',people:'2',budget:'80000'});
    }
    lastIdentity.current=identityUid;
  },[identityUid,auth.status]);
  async function submit(event, assistantBrief = null) {
    event.preventDefault();
    if (active.current || catalogStatus !== 'ready' || !hydrated || auth.status==='loading') return;
    const submittedDraft=assistantBrief || draft;
    const validation = validateTrip(submittedDraft, destinations);
    setErrors(validation); setRequestError('');
    if (Object.keys(validation).length) return;
    if(assistantBrief) setDraft({...assistantBrief,people:String(assistantBrief.people),budget:String(assistantBrief.budget)});
    const trip = requestFromDraft(submittedDraft), key = ++requestKey.current, controller = new AbortController();
    active.current = controller;
    let timedOut = false;
    const timeout = setTimeout(() => { timedOut = true; controller.abort(); }, 260000);
    const slowTimer = setTimeout(() => { if (key === requestKey.current) setSlow(true); }, 8000);
    setPhase('pending'); setSlow(false); setNeedsRefresh(true); setAnnouncement('Preparing your itinerary.');
    try {
      saveSequence.current+=1; saveActive.current?.abort(); setSaveStatus('idle');setSaveError('');
      let result,reference=null;
      if(auth.enabled && auth.status==='ready' && identityUid) {
        const signature=identityUid+tripSignature(trip);
        if(generationRetry.current?.signature!==signature) generationRetry.current={signature,key:crypto.randomUUID(),mode:'three_plans'};
        const token=await auth.token(identityUid);
        const raw=await generateJobResult(trip,{token,uid:identityUid,key:generationRetry.current.key,signal:controller.signal,onJob:id=>{activeJob.current={id,uid:identityUid};},onProgress:setAnnouncement,mode:generationRetry.current.mode||'three_plans'});
        if(raw.recommendation_set_id){
          const set=adaptRecommendations(raw);
          if(key!==requestKey.current)return;
          if(tripSignature(set.trip)!==tripSignature(trip))throw new Error('The comparison does not match your trip.');
          setRecommendations({...set,ownerUid:identityUid});setComparisonRef({id:set.recommendation_set_id,ownerUid:identityUid});setComparisonError('');
          setPlan(null);setResultRef(null);setNeedsRefresh(false);setPhase('success');setAnnouncement('Your comparison is ready. Choose Economy, Standard or Premium.');
          generationRetry.current=null;activeJob.current=null;return;
        }
        const envelope=adaptResult(raw);
        setRecommendations(null);setComparisonRef(null);
        result=envelope.plan; reference={id:envelope.result_id,revision:envelope.revision,ownerUid:identityUid};
        generationRetry.current=null;activeJob.current=null;
      } else result = adaptPlan(await generatePlan(trip, controller.signal));
      if (key !== requestKey.current) return;
      if (tripSignature(result.trip) !== tripSignature(trip)) throw new Error('The returned plan does not match your trip. Please retry.');
      setPlan(result);setResultRef(reference); setNeedsRefresh(false); setPhase('success'); setAnnouncement(`Your ${result.trip.destination} itinerary is ready.`);
    } catch (error) {
      if (key !== requestKey.current) return;
      if(error.status===404 || error.terminalJob) {generationRetry.current=null;activeJob.current=null;}
      setPhase('error');
      if (error.fields && Object.keys(error.fields).length) setErrors(error.fields);
      else setRequestError(timedOut ? 'The service took too long to respond. Your details are still here; try again.' : error.message);
      setAnnouncement('The itinerary could not be updated. Your trip details have been kept.');
    } finally {
      clearTimeout(timeout); clearTimeout(slowTimer);
      if (key === requestKey.current) { active.current = null; setSlow(false); }
    }
  }
  useEffect(()=>{
    if(!persist || !hydrated || auth.status!=='ready' || !identityUid || catalogStatus!=='ready' || active.current) return;
    try {
      const pending=JSON.parse(sessionStorage.getItem('roamify-job:'+identityUid));
      if(pending?.trip && tripSignature(requestFromDraft(draft))===tripSignature(pending.trip)) {
        generationRetry.current={signature:identityUid+tripSignature(pending.trip),key:pending.key,mode:pending.mode||'single'};
        submit({preventDefault(){}});
      }
    } catch {}
  },[hydrated,auth.status,identityUid,catalogStatus]);
  const stale = Boolean((recommendations||plan) && (needsRefresh || tripSignature(draft) !== tripSignature((recommendations||plan).trip))); 

  useEffect(() => {
    if (!persist || auth.status==='loading' || hydrated) return;
    try {
      const stored = readTripSession(window.sessionStorage);
      if (stored && (!stored.resultRef || stored.resultRef.ownerUid===identityUid) && (!stored.comparisonRef||stored.comparisonRef.ownerUid===identityUid)) {
        setComparisonRef(stored.comparisonRef||null);setDraft(stored.draft); setPlan(stored.plan);setResultRef(stored.resultRef || null); setNeedsRefresh(stored.needsRefresh);
        if(stored.resultRef?.savedId) setSaveStatus('saved');
      }
    } catch { /* Planning still works without browser storage. */ }
    setHydrated(true);
  }, [persist,auth.status,identityUid,hydrated]);
  useEffect(() => {
    if (persist && hydrated) {
      try { writeTripSession(window.sessionStorage, { draft, plan, needsRefresh, resultRef, comparisonRef }); } catch { /* Storage access may be blocked. */ }
    }
  }, [persist, hydrated, draft, plan, needsRefresh,resultRef,comparisonRef]);
  function clearTrip() {
    cancelRequest('Trip preview cleared.');saveSequence.current+=1;saveActive.current?.abort(); setPlan(null);setResultRef(null);setRecommendations(null);setComparisonRef(null);setSaveStatus('idle');setSaveError(''); setNeedsRefresh(false);
  }
  async function saveTrip() {
    if(!identityUid || auth.user.isAnonymous || stale || !resultRef || resultRef.ownerUid!==identityUid || saveStatus==='saving') return;
    const signature=identityUid+resultRef.id+resultRef.revision;
    if(saveRetry.current?.signature!==signature) saveRetry.current={signature,key:crypto.randomUUID()};
    const sequence=++saveSequence.current,controller=new AbortController();saveActive.current=controller;
    const timeout=setTimeout(()=>controller.abort(),12000);
    setSaveStatus('saving');setSaveError('');
    try {
      const token=await auth.token(identityUid);
      const saved=await saveResult({result_id:resultRef.id,expected_revision:resultRef.revision},{token,key:saveRetry.current.key,signal:controller.signal});
      if(sequence!==saveSequence.current) return;
      if(!/^[a-f0-9]{32}$/.test(saved.saved_id)) throw new Error('The saved-trip reference could not be verified.');
      setResultRef(current=>({...current,savedId:saved.saved_id}));setSaveStatus('saved');setAnnouncement('Your trip is saved to your account.');
    } catch(error) { if(sequence===saveSequence.current) {setSaveStatus('error');setSaveError(controller.signal.aborted?'Saving took too long. Retry to check the same save request.':error.message);} }
    finally {clearTimeout(timeout);if(sequence===saveSequence.current) saveActive.current=null;}
  }
  function restoreSaved(value,ownerUid) {
    if(ownerUid!==identityUid) throw new Error('Your account changed. Open the trip again.');
    setRecommendations(null);setComparisonRef(null);const data=adaptResult(value);cancelRequest('Saved trip opened.');
    const p=data.plan;
    if(/^[a-f0-9]{32}$/.test(data.recommendation_set_id||''))setComparisonRef({id:data.recommendation_set_id,ownerUid});
    setDraft({...p.trip,people:String(p.trip.people),budget:String(p.trip.budget)});setPlan(p);setNeedsRefresh(false);
    setResultRef({id:data.result_id,revision:data.revision,ownerUid,savedId:data.saved_id});setSaveStatus('saved');setSaveError('');setPhase('success');
    setAnnouncement('Original saved trip opened. Its prices and weather retain their original dates.');
  }
  function chooseRecommendation(tier){
    if(stale||phase==='pending'||recommendations?.ownerUid!==identityUid)return;
    const chosen=recommendations.options.find(o=>o.tier===tier);if(!chosen)return;
    saveSequence.current++;saveActive.current?.abort();saveRetry.current=null;
    setPlan(chosen.plan);setResultRef({id:chosen.result_id,revision:chosen.revision,ownerUid:identityUid});
    setSaveStatus('idle');setSaveError('');setAnnouncement(`${tier} plan selected. All trip pages now use this option.`);
  }
  useEffect(()=>{
    const n=++comparisonSequence.current,runKey=requestKey.current,controller=new AbortController();
    if(!comparisonRef||recommendations?.recommendation_set_id===comparisonRef.id||auth.status!=='ready'||comparisonRef.ownerUid!==identityUid)return;
    const timer=setTimeout(()=>controller.abort(),12000);
    auth.token(identityUid).then(token=>readRecommendations(comparisonRef.id,{token,signal:controller.signal})).then(raw=>{
      if(n===comparisonSequence.current&&runKey===requestKey.current){setRecommendations({...adaptRecommendations(raw),ownerUid:identityUid});setComparisonError('');}
    }).catch(()=>{if(n===comparisonSequence.current)setComparisonError('Comparison could not reopen or has expired. Your selected saved trip can still be opened separately.');}).finally(()=>clearTimeout(timer));
    return()=>{comparisonSequence.current++;clearTimeout(timer);controller.abort();};
  },[comparisonRef?.id,identityUid,auth.status]);
  function syncSavedReference(resultId,savedId) {
    if(resultRef?.id!==resultId || resultRef.ownerUid!==identityUid) return;
    saveSequence.current+=1;saveActive.current?.abort();saveRetry.current=null;
    setResultRef(current=>{const next={...current};if(savedId)next.savedId=savedId;else delete next.savedId;return next;});
    setSaveStatus(savedId?'saved':'idle');setSaveError('');
  }
  useEffect(()=>()=>{saveSequence.current+=1;saveActive.current?.abort();},[]);
  const privateRef=resultRef||comparisonRef;
  const hidden=Boolean(privateRef&&(auth.status==='loading'||privateRef.ownerUid!==identityUid));
  return { draft:hidden?{destination:'',start_date:'',end_date:'',people:'2',budget:'80000'}:draft, destinations, inventory, catalogStatus:(!hydrated||auth.status==='loading')?'loading':catalogStatus, catalogError, errors, requestError,
    phase, slow, recommendations:hidden?null:recommendations,comparisonError,chooseRecommendation,plan:hidden?null:plan, stale, announcement, errorRef, headingRef, hydrated,resultRef:hidden?null:resultRef,saveStatus,saveError,saveTrip,restoreSaved,syncSavedReference,
    retryCatalog: () => setCatalogAttempt(value => value + 1), change, chooseOption, selectDestination, submit, cancelRequest, clearTrip };
}
export function TripProvider({ children, persist = false }) {
  const value = usePlanningState(persist);
  return <TripContext.Provider value={value}>{children}</TripContext.Provider>;
}
export function TripScope({ children }) {
  const existing = useContext(TripContext);
  return existing ? children : <TripProvider>{children}</TripProvider>;
}
export function useTrip() {
  const value = useContext(TripContext);
  if (!value) throw new Error('TripProvider is required.');
  return value;
}
