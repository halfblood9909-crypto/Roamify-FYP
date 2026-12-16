import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import assert from 'node:assert/strict';
const fixture=JSON.parse(readFileSync('Docs/real-plan-ui-fixture.json','utf8'));
const account=JSON.parse(readFileSync('.local/admin-browser-fixture.json','utf8')).find(d=>d.role==='regular');
const b=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
const c=await b.newContext({viewport:{width:1360,height:1000}}),p=await c.newPage();let stage='login';
const evidence={realFirebaseLogin:true,productionEmptyQuoteCheck:false,positiveUiUsesSyntheticContract:true,productionSyntheticPublishedPrices:false};
try{
 await p.goto('http://localhost:3001/login');await p.locator('#account-email').fill(account.email);await p.locator('#account-password').fill(account.password);await p.getByRole('button',{name:'Sign in to my account',exact:true}).click();await p.getByRole('heading',{name:'You’re signed in.'}).waitFor();
 await p.goto('http://localhost:3001/planner');await p.getByRole('button',{name:'Save trip',exact:true}).waitFor();
 await p.getByLabel(/^Destination/).selectOption(fixture.trip.destination);await p.getByLabel('Departure',{exact:true}).fill(fixture.trip.start_date);await p.getByLabel('Return',{exact:true}).fill(fixture.trip.end_date);await p.getByLabel('Travellers',{exact:true}).fill(String(fixture.trip.people));await p.getByLabel('Whole-group budget · PKR',{exact:true}).fill(String(fixture.trip.budget));await p.getByLabel('Requested rooms',{exact:true}).fill('2');await p.getByLabel('Departure city for quoted route',{exact:true}).fill('Islamabad');await p.getByRole('checkbox',{name:/All travellers are adults/}).check();
 stage='real-empty-registry';let response=p.waitForResponse(r=>r.url().endsWith('/api/real/plans')&&r.request().method()==='POST');await p.getByRole('button',{name:'Compare published plans',exact:true}).click();const real=await response;assert.equal(real.status(),200);const empty=await real.json();assert.equal(empty.status,'incomplete');assert(empty.plans.every(v=>v.total_minor===null));evidence.productionEmptyQuoteCheck=true;
 // Positive display contracts come from the separately verified isolated Firestore run.
 await p.route('**/api/real/plans',async route=>{assert(route.request().headers().authorization);await route.fulfill({json:fixture});});
 stage='three-tier-display';response=p.waitForResponse(r=>r.url().endsWith('/api/real/plans')&&r.request().method()==='POST');await p.getByRole('button',{name:'Compare published plans',exact:true}).click();await response;
 for(const tier of ['Economy','Standard','Premium']){await p.getByRole('button',{name:'Select '+tier,exact:true}).click();await p.locator('.real-quoted-detail').getByRole('heading',{name:tier+' · quoted plan',exact:true}).waitFor();}
 evidence.allThreeSelectable=true;await p.getByRole('button',{name:'Select Standard',exact:true}).click();
 const id='a'.repeat(32),saved={id,title:'SYNTHETIC Hunza Standard plan',trip:fixture.trip,request:fixture.request,kind:'quoted_plan',plan:fixture.plans[1],saved_at:new Date().toISOString(),quote_status:'current'};
 await p.route('**/api/real/plans/*/save',async route=>{assert.deepEqual(route.request().postDataJSON(),{tier:'standard'});await route.fulfill({status:201,json:{id,saved:true}});});
 await p.route('**/api/real/saved-trips',async route=>{assert.equal(route.request().method(),'GET');await route.fulfill({json:{items:[{...saved,quote_status:'saved_snapshot'}],next_cursor:null}});});
 await p.route('**/api/real/saved-trips/'+id,async route=>route.fulfill({json:saved}));
 await p.getByRole('button',{name:'Save selected quoted plan',exact:true}).click();await p.getByRole('status').filter({hasText:'Selected quoted plan saved privately.'}).waitFor();
 await p.getByRole('link',{name:'Saved trips',exact:true}).click();await p.getByRole('button',{name:'Open trip',exact:true}).click();await p.waitForURL('**/planner');await p.getByRole('heading',{name:'Standard · quoted plan',exact:true}).waitFor();evidence.quotedSnapshotRenderingAndReopen=true;
 await p.getByRole('link',{name:'Cost & Budget',exact:true}).click();await p.waitForURL('**/cost');await p.getByRole('heading',{name:'Standard · quoted plan',exact:true}).waitFor();evidence.costPage=true;
 mkdirSync('Docs/design/real-quoted-plans',{recursive:true});await p.locator('.real-quoted-detail').screenshot({path:'Docs/design/real-quoted-plans/quoted-plan.png'});
 await p.setViewportSize({width:390,height:844});assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));evidence.mobile=true;
 writeFileSync('Docs/real-plan-ui-browser.json',JSON.stringify(evidence,null,2));console.log('Real empty-registry response and synthetic-contract tier selection, snapshot display/open, cost page and mobile checks passed.');
}catch(e){console.error('Real-plan UI check failed at',stage,'('+e.name+')',String(e.message).replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+/gi,'[email]').slice(0,2000));process.exitCode=1;}
finally{await b.close();const clean=spawnSync('.venv/Scripts/python.exe',['-m','scripts.admin_browser_fixture','cleanup'],{encoding:'utf8'});if(clean.status!==0){console.error('Private test identity cleanup requires attention.');process.exitCode=1;}else console.log(clean.stdout.trim());}
