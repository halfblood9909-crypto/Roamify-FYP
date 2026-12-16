import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import assert from 'node:assert/strict';
const base='http://localhost:3001',fixtures=JSON.parse(readFileSync('.local/admin-browser-fixture.json','utf8'));
const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
const evidence={realFirebase:true,realGemini:true,headless:true,windowsCaptureUsed:false};
mkdirSync('Docs/design/g4',{recursive:true});
function python(args){const r=spawnSync('.venv/Scripts/python.exe',args,{encoding:'utf8',timeout:60000});if(r.status!==0)throw new Error('Owned-worker verification helper failed: '+(r.stdout||r.stderr).slice(-600));return r.stdout.trim();}
async function login(role){const context=await browser.newContext(),page=await context.newPage(),f=fixtures.find(f=>f.role===role);let token;
 page.on('response',async r=>{try{if(r.url().includes('identitytoolkit.googleapis.com')&&r.ok()){const d=await r.json();if(d.idToken)token=d.idToken;}}catch{}});
 await page.goto(base+'/login');await page.locator('#account-email').fill(f.email);await page.locator('#account-password').fill(f.password);await page.getByRole('button',{name:'Sign in to my account',exact:true}).click();await page.getByRole('heading',{name:'You’re signed in.'}).waitFor({timeout:30000});return {context,page,get token(){return token;}};
}
const date=n=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Karachi'}).format(new Date(Date.now()+n*86400000));
async function until(fn,timeout=60000){const end=Date.now()+timeout;while(Date.now()<end){const d=await fn();if(d)return d;await new Promise(r=>setTimeout(r,1200));}throw new Error('Verification condition timed out.');}
let a;
async function status(id){const r=await a.context.request.get(base+'/api/real/agent-plan/'+id,{headers:{Authorization:'Bearer '+a.token},timeout:20000});assert.equal(r.status(),200);return r.json();}
try{
 a=await login('regular');const p=a.page;await p.goto(base+'/planner');await p.getByLabel(/^Destination/).selectOption('Hunza');await p.getByLabel('Departure',{exact:true}).fill(date(2));await p.getByLabel('Return',{exact:true}).fill(date(4));await p.getByLabel('Travellers',{exact:true}).fill('3');await p.getByLabel('Whole-group budget · PKR',{exact:true}).fill('100000');
 await p.getByLabel('AI requested rooms').fill('2');await p.getByLabel('AI departure city').fill('Islamabad');await p.getByLabel('Itinerary pace').selectOption('relaxed');await p.getByLabel('Travel preferences').fill('Relaxed culture trip, no invented prices or opening hours.');await p.getByLabel('All travellers are adults; child pricing is not assumed.').check();
 let posted=0;p.on('request',r=>{if(r.method()==='POST'&&r.url().endsWith('/api/real/agent-plan'))posted++;});
 const response=p.waitForResponse(r=>r.url().endsWith('/api/real/agent-plan')&&r.request().method()==='POST');await p.getByRole('button',{name:'Run Hunza AI agents',exact:true}).click();const created=await response;assert.equal(created.status(),202);const job=await created.json(),id=job.run_id;evidence.acceptedAsBackgroundJob=true;
 const checkpoint=await until(async()=>{const j=await status(id);if(j.state==='failed')throw new Error('Run failed before checkpoint: '+j.error_code);return j.state==='running'&&j.completed_agents.includes('supervisor')?j:false;},180000);
 assert(checkpoint.tool_progress.some(t=>t.tool==='inspect_requirements'&&t.status==='returned'));evidence.liveToolProgress=true;
 await p.locator('.agent-progress').screenshot({path:'Docs/design/g4/before-worker-kill.png'});
 console.log(python(['-m','scripts.g4_worker_check',id]));evidence.liveWorkerKilled=true;
 const count=posted;await p.reload();await p.getByRole('heading',{name:'Hunza AI run · running',exact:true}).waitFor({timeout:30000});assert.equal(await p.getByLabel(/^Destination/).inputValue(),'Hunza');assert.equal(await p.getByLabel('AI requested rooms').inputValue(),'2');assert.equal(posted,count);evidence.reloadDidNotCreateDuplicate=true;
 await p.locator('.agent-progress').screenshot({path:'Docs/design/g4/reloaded-pending.png'});
 // The launcher watchdog, not this test, must restart the killed worker.
 const recovered=await until(async()=>{const j=await status(id);return j.attempt>=2?j:false;},90000);evidence.reclaimedAfterLeaseExpiry=recovered.attempt>=2;
 const final=await until(async()=>{const j=await status(id);if(j.state==='failed')throw new Error('Agent worker failed: '+j.error_code);return j.state==='succeeded'?j:false;},540000);
 const proof=JSON.parse(readFileSync('.local/g4-worker-kill-proof.json','utf8'));const restarted=JSON.parse(readFileSync('.local/processes.json','utf8')).find(e=>e.name==='worker');assert(restarted&&(restarted.pid!==proof.worker_pid||restarted.created_at!==proof.worker_created_at));evidence.automaticWorkerRestart=true;assert.equal(final.result.agents.length,7);for(const role of proof.completed_agents){assert.equal(final.progress.filter(e=>e.agent===role&&e.status==='running').length,1,'Completed '+role+' was repeated');}
 assert(final.result.costing.plans.every(p=>p.total_minor===null));evidence.completedCheckpointsReused=proof.completed_agents;evidence.allSevenAgentsCompleted=true;evidence.unknownPricesPreserved=true;evidence.weather=final.result.forecast.status;
 await p.getByRole('heading',{name:'Hunza · your provisional itinerary',exact:true}).waitFor({timeout:30000});await p.locator('.travel-agents').screenshot({path:'Docs/design/g4/recovered-result.png'});
 const save=p.waitForResponse(r=>r.url().endsWith('/'+id+'/save'));await p.getByRole('button',{name:'Save AI itinerary',exact:true}).click();assert.equal((await save).status(),201);await p.getByRole('button',{name:'AI itinerary saved',exact:true}).waitFor();
 await p.goto(base+'/saved-trips');await p.reload();await p.getByRole('heading',{name:'Hunza AI itinerary',exact:true}).waitFor();await p.getByRole('button',{name:'Open trip',exact:true}).click();await p.waitForURL('**/planner');await p.getByRole('heading',{name:'Hunza · your provisional itinerary',exact:true}).waitFor();evidence.savedResultReopened=true;
 await p.setViewportSize({width:390,height:844});assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await p.locator('.travel-agents').screenshot({path:'Docs/design/g4/mobile.png'});evidence.mobile=true;await p.setViewportSize({width:1440,height:1000});
 // Start a second real read-only run and cancel while the worker is active.
 await p.getByLabel(/^Destination/).selectOption('Murree');const cancelCreated=p.waitForResponse(r=>r.url().endsWith('/api/real/agent-plan')&&r.request().method()==='POST');await p.getByRole('button',{name:'Run Murree AI agents',exact:true}).click();const cancelId=(await(await cancelCreated).json()).run_id;
 await until(async()=>{const j=await status(cancelId);return j.state==='running'?j:false;},30000);
 const cancelling=p.waitForResponse(r=>r.url().endsWith('/'+cancelId+'/cancel'));await p.getByRole('button',{name:'Cancel AI run',exact:true}).click();const cancelled=await(await cancelling).json();assert.equal(cancelled.state,'cancelled');await p.getByRole('heading',{name:'Murree AI run · cancelled',exact:true}).waitFor();
 await new Promise(r=>setTimeout(r,10000));const after=await status(cancelId);assert.equal(after.state,'cancelled');assert.equal(after.result,null);assert.deepEqual(after.completed_agents,cancelled.completed_agents);assert.deepEqual(after.tool_progress,cancelled.tool_progress);evidence.liveCancellationStopsPublication=true;
 await p.reload();await p.getByRole('heading',{name:'Murree AI run · cancelled',exact:true}).waitFor();assert.equal((await status(cancelId)).state,'cancelled');evidence.cancelledRunNotResumed=true;await p.locator('.agent-progress').screenshot({path:'Docs/design/g4/cancelled.png'});
 const other=await login('admin');const headers={Authorization:'Bearer '+other.token};for(const endpoint of ['/'+id,'/'+id+'/cancel','/'+id+'/retry']){const r=endpoint.endsWith('/cancel')||endpoint.endsWith('/retry')?await other.context.request.post(base+'/api/real/agent-plan'+endpoint,{headers,data:{}}):await other.context.request.get(base+'/api/real/agent-plan'+endpoint,{headers});assert.equal(r.status(),404);}evidence.ownerIsolation=true;
 writeFileSync('Docs/g4-live-browser.json',JSON.stringify({...evidence,checked_at:new Date().toISOString()},null,2));console.log('G4 live worker-kill/recovery, reload resume, real Gemini completion, saved reopen and cancellation passed.');
}finally{await browser.close();}
