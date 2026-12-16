export class ApiError extends Error {
  constructor(message, { status = 0, fields = {} } = {}) {
    super(message); this.name = 'ApiError'; this.status = status; this.fields = fields;
  }
}
export function normalizeApiError(status, body) {
  if (status === 422 && Array.isArray(body?.detail)) {
    const fields = {};
    for (const item of body.detail) {
      const field = item.loc?.find(part => ['destination', 'start_date', 'end_date', 'budget', 'people', 'stay_id', 'transport_id'].includes(part));
      const message = typeof item.msg === 'string' ? item.msg.replace(/^Value error, /, '') : 'Check this value.';
      if (field && !fields[field]) fields[field] = message;
      else if (!field) fields._form = message;
    }
    return new ApiError('Some trip details need another look.', { status, fields });
  }
  const message = status === 429 ? 'Too many requests. Please wait a moment before trying again.'
    : status === 401 ? 'Sign in again to access your trips.'
      : status === 403 ? 'Create an account or sign in before saving trips.'
        : status === 404 ? 'This trip is unavailable or does not belong to your account.'
          : status === 409 ? 'The request is still running or your saved list changed. Please refresh and retry.'
    : status >= 500 ? 'The planning service is temporarily unavailable. Your trip details are still here.'
      : 'We could not complete this request. Please try again.';
  return new ApiError(message, { status });
}
async function request(path, { signal, body, token, key, method } = {}) {
  let response;
  try {
    response = await fetch(path, { method: method || (body ? 'POST' : 'GET'), signal, cache:'no-store',
      headers:{...(body?{'Content-Type':'application/json'}:{}),...(token?{Authorization:`Bearer ${token}`} : {}),...(key?{'Idempotency-Key':key}:{})},
      ...(body ? { body: JSON.stringify(body) } : {}) });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError('Could not connect to the planning service. Your trip details have been kept.');
  }
  let data;
  if(response.status===204) return null;
  try { data = await response.json(); }
  catch { throw new ApiError('The planning service returned an unreadable response. Please try again.', { status: response.status }); }
  if (!response.ok) throw normalizeApiError(response.status, data);
  return data;
}
export const getDestinations = signal => request('/api/destinations', { signal });
export const generatePlan = (trip, signal) => request('/api/plan', { signal, body: trip });
export const getForecast = (query, signal) => request(`/api/weather?${new URLSearchParams(query)}`, { signal });
export const generateResult=(trip,options)=>request('/api/v2/results',{...options,body:trip});
export const saveResult=(body,options)=>request('/api/v2/saved-plans',{...options,body});
export const listSaved=(cursor,options)=>request('/api/v2/saved-plans'+(cursor?`?cursor=${encodeURIComponent(cursor)}`:''),options);
export const openSaved=(id,options)=>request(`/api/v2/saved-plans/${encodeURIComponent(id)}`,options);
export const removeSaved=(id,options)=>request(`/api/v2/saved-plans/${encodeURIComponent(id)}`,{...options,method:'DELETE'});

export async function generateJobResult(trip, options) {
  const storageKey='roamify-job:'+options.uid;
  let pending;
  try { pending=JSON.parse(sessionStorage.getItem(storageKey)); } catch {}
  const mode=options.mode||'single';
  if (!pending || pending.key!==options.key || (pending.mode||'single')!==mode) {
    const job=await request('/api/v2/plan-jobs',{...options,body:{trip,...(mode!=='single'?{mode}:{})}});
    pending={id:job.id,key:options.key,trip,mode};
    try {sessionStorage.setItem(storageKey,JSON.stringify(pending));} catch {}
  }
  options.onJob?.(pending.id);
  while(true) {
    const job=await request(`/api/v2/plan-jobs/${pending.id}`,options);
    options.onProgress?.(job.state==='queued'?'Queued for planning.':`Planning your trip · attempt ${job.attempt}`);
    if(job.state==='succeeded') {
      const result=await request(job.recommendation_set_id?`/api/v2/recommendations/${job.recommendation_set_id}`:`/api/v2/results/${job.result_id}`,options);
      try {sessionStorage.removeItem(storageKey);} catch {}
      return result;
    }
    if(job.state==='failed'||job.state==='cancelled') {
      try {sessionStorage.removeItem(storageKey);} catch {}
      const error=new ApiError(job.state==='cancelled'?'Generation cancelled.':'Generation could not finish. Please try again.');error.terminalJob=true;throw error;
    }
    await new Promise((resolve,reject)=>{
      const abort=()=>{clearTimeout(timer);reject(new DOMException('Aborted','AbortError'));};
      const timer=setTimeout(()=>{options.signal?.removeEventListener('abort',abort);resolve();},1500);
      if(options.signal?.aborted) abort(); else options.signal?.addEventListener('abort',abort,{once:true});
    });
  }
}
export const cancelJob=(id,options)=>request(`/api/v2/plan-jobs/${id}/cancel`,{...options,method:'POST'});
export const readRecommendations=(id,options)=>request(`/api/v2/recommendations/${encodeURIComponent(id)}`,options);

export const confirmDemoReceipt=(body,options)=>request('/api/v2/demo-receipts',{...options,body});
export const listDemoReceipts=(cursor,options)=>request('/api/v2/demo-receipts'+(cursor?`?cursor=${encodeURIComponent(cursor)}`:''),options);
export const readDemoReceipt=(id,options)=>request(`/api/v2/demo-receipts/${encodeURIComponent(id)}`,options);

export const extractTravelBrief=(body,options)=>request("/api/v2/assistant/brief",{...options,body});
export const askItinerary=(body,options)=>request("/api/v2/assistant/question",{...options,body});

export const realPriceReferences=(destination,options)=>request(`/api/v2/pricing/references?destination=${encodeURIComponent(destination)}`,options);
export const checkRealPrices=(body,options)=>request("/api/v2/pricing/estimate",{...options,body});

export async function fetchPrivatePdf(kind,id,{token,signal}={}) {
  if(!['itinerary','receipt'].includes(kind)||!/^[a-f0-9]{32}$/.test(id))throw new ApiError('Open a server-generated trip or receipt first.');
  let response;
  try{response=await fetch(`/api/v2/${kind==='itinerary'?'results':'demo-receipts'}/${id}/pdf`,{signal,cache:'no-store',headers:{Authorization:`Bearer ${token}`}});}
  catch(error){if(signal?.aborted)throw error;throw new ApiError('Could not download the PDF. Please try again.');}
  if(!response.ok){let data;try{data=await response.json();}catch{}throw normalizeApiError(response.status,data);}
  if(!response.headers.get('content-type')?.startsWith('application/pdf'))throw new ApiError('The server did not return a PDF. Please retry.');
  const bytes=await response.arrayBuffer();
  if(bytes.byteLength>8_000_000||new TextDecoder().decode(bytes.slice(0,5))!=='%PDF-')throw new ApiError('The PDF response could not be verified.');
  return new Blob([bytes],{type:'application/pdf'});
}
