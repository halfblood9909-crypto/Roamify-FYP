import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import {randomBytes} from 'node:crypto';
import {writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
const b=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
const users=JSON.parse((await import('node:fs')).existsSync('.local/saved-trips-check-users.json')?(await import('node:fs')).readFileSync('.local/saved-trips-check-users.json','utf8'):'[]'),evidence={realFirebase:true};
function date(offset){return new Date(Date.now()+offset*86400000).toISOString().slice(0,10);}
async function account(){
 const c=await b.newContext(),p=await c.newPage();p.on('pageerror',e=>console.log('Browser error:',e.message));let token;
 const email=`roamify-saves-check-${Date.now()}-${randomBytes(3).toString('hex')}@example.test`;
 p.on('response',async r=>{try{if(r.url().includes('identitytoolkit.googleapis.com')&&r.ok()){const d=await r.json();if(d.idToken){token=d.idToken;if(!users.some(u=>u.uid===d.localId)){users.push({uid:d.localId,email});writeFileSync('.local/saved-trips-check-users.json',JSON.stringify(users));}}}}catch{}});
 await p.goto('http://localhost:3001/login');await p.getByRole('button',{name:'Create account',exact:true}).click();
 await p.locator('#account-email').fill(email);await p.locator('#account-password').fill(randomBytes(20).toString('hex'));await p.getByRole('button',{name:'Create my account',exact:true}).click();await p.getByRole('heading',{name:'You’re signed in.'}).waitFor({timeout:30000});
 return {c,p,get token(){return token;}};
}
try{
 const a=await account(),p=a.p;const extra=await a.c.newPage();await extra.goto('http://localhost:3001/login');await extra.getByRole('heading',{name:'You’re signed in.'}).waitFor();await extra.close();evidence.crossTabLogin=true;await p.goto('http://localhost:3001/planner');await p.getByRole('button',{name:'Save trip',exact:true}).waitFor();
 await p.getByLabel(/^Destination/).selectOption('Hunza').catch(async e=>{console.log((await p.locator('body').innerText()).replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+/gi,'[email]').slice(-1800));throw e;});await p.getByLabel('Departure',{exact:true}).fill(date(3));await p.getByLabel('Return',{exact:true}).fill(date(5));await p.getByLabel('Travellers',{exact:true}).fill('3');await p.getByLabel('Whole-group budget · PKR',{exact:true}).fill('100000');
 const saved=p.waitForResponse(r=>r.url().endsWith('/api/real/saved-trips')&&r.request().method()==='POST');await p.getByRole('button',{name:'Save trip',exact:true}).click();const response=await saved;if(response.status()!==201)console.log('Save validation:',await response.text());assert.equal(response.status(),201);const d=await response.json();assert.equal(d.total,null);assert.equal(d.kind,'trip_requirements');
 await p.getByRole('status').filter({hasText:'Saved to Firebase'}).waitFor();evidence.save=true;
 await p.goto('http://localhost:3001/saved-trips');await p.reload();await p.getByRole('heading',{name:'Hunza trip',exact:true}).waitFor();evidence.reloadList=true;
 await p.getByRole('button',{name:'Open trip',exact:true}).click();await p.waitForURL('**/planner');assert.equal(await p.getByLabel(/^Destination/).inputValue(),'Hunza');assert.equal(await p.getByLabel('Travellers',{exact:true}).inputValue(),'3');assert.equal(await p.getByLabel('Whole-group budget · PKR',{exact:true}).inputValue(),'100000');evidence.reopen=true;await p.getByLabel('Whole-group budget · PKR',{exact:true}).fill('110000');const resave=p.waitForResponse(r=>r.url().endsWith('/api/real/saved-trips')&&r.request().method()==='POST');await p.getByRole('button',{name:'Save trip',exact:true}).click();assert.equal((await resave).status(),201);evidence.editedReopenedTripSaved=true;
 const h={Authorization:'Bearer '+a.token,'Idempotency-Key':'acceptance-retry-key-1234'},body={title:'Retry trip',trip:d.trip};
 const first=await a.c.request.post('http://localhost:3001/api/real/saved-trips',{headers:h,data:body});assert.equal(first.status(),201);
 const again=await a.c.request.post('http://localhost:3001/api/real/saved-trips',{headers:h,data:body});assert.equal((await again.json()).id,(await first.json()).id);evidence.idempotent=true;
 assert.equal((await a.c.request.post('http://localhost:3001/api/real/saved-trips',{headers:h,data:{...body,title:'Different'}})).status(),409);
 assert.equal((await a.c.request.post('http://localhost:3001/api/real/saved-trips',{headers:h,data:{...body,total:1}})).status(),422);evidence.browserTotalsRejected=true;
 const other=await account();assert.equal((await other.c.request.get('http://localhost:3001/api/real/saved-trips/'+d.id,{headers:{Authorization:'Bearer '+other.token}})).status(),404);evidence.otherOwnerRejected=true;
 const list=await other.c.request.get('http://localhost:3001/api/real/saved-trips',{headers:{Authorization:'Bearer '+other.token}});assert.deepEqual((await list.json()).items,[]);
 assert.equal((await a.c.request.get('http://localhost:3001/api/real/saved-trips')).status(),401);evidence.unauthenticatedRejected=true;
 await p.setViewportSize({width:390,height:844});await p.goto('http://localhost:3001/saved-trips');await p.getByRole('heading',{name:'Hunza trip',exact:true}).first().waitFor();assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));evidence.mobile=true;
 writeFileSync('Docs/real-saved-trips-browser.json',JSON.stringify(evidence,null,2));console.log('Live Firebase saved-trip save/reload/reopen, retries, input boundaries, owner isolation and mobile checks passed.');
}finally{await b.close();const cleaned=spawnSync('.venv/Scripts/python.exe',['-m','scripts.cleanup_real_save_checks'],{encoding:'utf8'});if(cleaned.status!==0)throw new Error('Acceptance-test cleanup failed; inspect the private .local manifest.');console.log(cleaned.stdout.trim());}
