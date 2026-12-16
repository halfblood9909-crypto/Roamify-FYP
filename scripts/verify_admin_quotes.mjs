import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import assert from 'node:assert/strict';
const fixtures=JSON.parse(readFileSync('.local/admin-browser-fixture.json','utf8'));
const b=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
const result={realFirebase:true,productionPublishedSyntheticPrices:false};let stage='login';
async function login(d){const c=await b.newContext({viewport:{width:1360,height:1000}}),p=await c.newPage();let token;
 p.on('response',async r=>{try{if(r.url().includes('accounts:signInWithPassword')&&r.ok())token=(await r.json()).idToken;}catch{}});
 await p.goto('http://localhost:3001/login');await p.locator('#account-email').fill(d.email);await p.locator('#account-password').fill(d.password);await p.getByRole('button',{name:'Sign in to my account',exact:true}).click();await p.getByRole('heading',{name:'You’re signed in.'}).waitFor();return {c,p,get token(){return token;}};
}
try{
 const admin=await login(fixtures.find(d=>d.role==='admin')),p=admin.p;await p.goto('http://localhost:3001/admin/quotes');await p.getByRole('heading',{name:'New quote draft',exact:true}).waitFor();result.adminAccess=true;
 await p.getByLabel(/^Reviewed listing/).selectOption({index:1});await p.getByLabel('Supplier name',{exact:true}).fill('QA unknown-price draft — remove after check');const date=d=>new Date(Date.now()+d*86400000).toISOString().slice(0,10);await p.getByLabel('Start / outward / visit date',{exact:true}).fill(date(3));await p.getByLabel('End / return / last visit date',{exact:true}).fill(date(5));
 await p.getByLabel('Supplier display amount',{exact:true}).fill('1234.56');await p.getByLabel('Adults in quoted group',{exact:true}).fill('3');assert.equal(await p.getByLabel('Supplier display amount',{exact:true}).inputValue(),'');result.scopeChangeClearsOldPrice=true;
 const saved=p.waitForResponse(r=>r.url().endsWith('/api/admin/quotes')&&r.request().method()==='POST');await p.getByRole('button',{name:'Save draft',exact:true}).click();const r=await saved;assert.equal(r.status(),201);const d=await r.json();assert.equal(d.total_minor,null);assert.equal(d.quote.pricing.display_amount_minor,null);result.unknownDraftSaved=true;
 await p.getByRole('checkbox',{name:/I reviewed the real supplier evidence/}).check();const publishing=p.waitForResponse(r=>r.url().endsWith('/review'));await p.getByRole('button',{name:'Review and publish',exact:true}).click();assert.equal((await publishing).status(),422);result.unknownPublicationRejected=true;
 await p.reload();const card=p.locator('.real-source-card').filter({hasText:'QA unknown-price draft'});await card.getByRole('button',{name:'Open quote',exact:true}).click();await p.getByRole('heading',{name:'Edit quote · revision 1',exact:true}).waitFor();result.reloadReopen=true;
 await p.getByRole('button',{name:'View audit history',exact:true}).click();await p.getByText('Revision 1 · create',{exact:true}).waitFor();result.auditVisible=true;
 mkdirSync('Docs/design/admin-quotes',{recursive:true});await p.screenshot({path:'Docs/design/admin-quotes/desktop.png'});await p.setViewportSize({width:390,height:844});assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await p.screenshot({path:'Docs/design/admin-quotes/mobile.png'});result.mobile=true;
 stage='regular-access';const regular=await login(fixtures.find(d=>d.role==='regular'));await regular.p.goto('http://localhost:3001/admin/quotes');await regular.p.getByRole('alert').filter({hasText:'Administrator access required.'}).waitFor();assert.equal((await regular.c.request.get('http://localhost:3001/api/admin/quotes',{headers:{Authorization:'Bearer '+regular.token}})).status(),403);result.regularUserDenied=true;
 assert.equal((await regular.c.request.get('http://localhost:3001/api/admin/quotes')).status(),401);result.unsignedDenied=true;
 writeFileSync('Docs/admin-quotes-browser.json',JSON.stringify(result,null,2));console.log('Live admin/regular access, unknown-price draft, blocked publication, reload, audit and mobile checks passed.');
}catch(e){console.error('Admin browser check failed at',stage,'('+e.name+')');process.exitCode=1;}
finally{await b.close();const cleaned=spawnSync('.venv/Scripts/python.exe',['-m','scripts.admin_browser_fixture','cleanup'],{encoding:'utf8'});if(cleaned.status!==0){console.error('Private fixture cleanup requires attention.');process.exitCode=1;}else console.log(cleaned.stdout.trim());}
