import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import {mkdirSync,writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';
mkdirSync('Docs/design/real-product',{recursive:true});
const b=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
const p=await b.newPage({viewport:{width:1440,height:1000}}),base='http://localhost:3001';
const evidence={headless:true,windowsCaptureUsed:false,pages:[]};
try{
 const cap=await(await p.request.get(base+'/api/real/capabilities')).json();assert.equal(cap.mode,'real');assert.equal(cap.complete_quotes,false);assert.equal(cap.payments,false);assert.equal(cap.authentication,true);
 await p.goto(base+'/planner');await p.getByRole('heading',{name:'Real journeys. Clear decisions.'}).waitFor();
 const date=d=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Karachi'}).format(new Date(Date.now()+d*86400000));
 await p.getByLabel(/^Destination/).selectOption('Hunza');await p.getByLabel('Departure',{exact:true}).fill(date(3));await p.getByLabel('Return',{exact:true}).fill(date(5));await p.getByLabel('Travellers',{exact:true}).fill('3');await p.getByLabel('Whole-group budget · PKR',{exact:true}).fill('100000');
 const quoteResponse=p.waitForResponse(r=>r.url().endsWith('/api/real/plan')&&r.request().method()==='POST');await p.getByRole('button',{name:'Check real quote readiness',exact:true}).click();const quote=await(await quoteResponse).json();assert.equal(quote.total,null);assert.deepEqual(quote.plans,[]);await p.getByRole('heading',{name:'Complete quote scope required',exact:true}).waitFor();
 await p.locator('.real-main').screenshot({path:'Docs/design/real-product/planner.png'});evidence.noInventedPlansOrTotal=true;
 await p.getByLabel('Describe your trip',{exact:true}).fill(`${date(3)} se 2 nights Hunza, 3 log, total budget 100000 PKR`);const aiResponse=p.waitForResponse(r=>r.url().endsWith('/api/real/brief')&&r.request().method()==='POST');await p.getByRole('button',{name:'Understand my trip',exact:true}).click();const ai=await aiResponse;assert(ai.ok());const brief=await ai.json();assert.equal(brief.brief.destination,'Hunza');assert.equal(brief.total,null);evidence.liveAiBrief=true;
 await p.goto(base+'/weather');await p.getByLabel(/^Destination/).selectOption('Hunza');await p.getByLabel('Departure',{exact:true}).fill(date(3));await p.getByLabel('Return',{exact:true}).fill(date(5));const weatherResponse=p.waitForResponse(r=>r.url().includes('/api/weather?'));await p.getByRole('button',{name:'Get live weather',exact:true}).click();const weather=await(await weatherResponse).json();assert(['available','partial'].includes(weather.status));evidence.weather=weather.status;
 for(const path of ['/','/planner','/accommodation','/transportation','/activities','/weather','/cost','/payments','/invoicing','/login','/saved-trips']){
  await p.goto(base+path);await p.locator('.real-main').waitFor();assert(!/Fictional demo inventory|Sample estimate|Demo payment|Local demo accounts/.test(await p.locator('body').innerText()));
  if(path==='/accommodation'){await p.locator('.real-source-card').first().waitFor();assert((await p.locator('.real-source-card').count())>0);await p.locator('.real-main').screenshot({path:'Docs/design/real-product/hotels.png'});}
  if(path==='/payments')assert(await p.getByRole('button',{name:'Payment unavailable',exact:true}).isDisabled());
  if(path==='/login'){assert(await p.getByRole('button',{name:'Sign in with Google',exact:true}).isEnabled());assert(await p.getByRole('button',{name:'Sign in with Apple',exact:true}).isDisabled());}
  await p.setViewportSize({width:390,height:844});assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));evidence.pages.push(path);await p.setViewportSize({width:1440,height:1000});
 }
 const blocked=await p.request.post(base+'/api/v2/demo-receipts',{data:{}});assert.equal(blocked.status(),503);evidence.simulatedPaymentBlocked=true;
 const auth=await(await p.request.get(base+'/api/v2/auth/config')).json();assert.equal(auth.enabled,true);assert.equal(auth.mode,'cloud');assert.equal(auth.social_providers.demo,false);evidence.cloudAuthEnabled=true;
 writeFileSync('Docs/real-product-browser.json',JSON.stringify(evidence,null,2));console.log('Real-only pages, unknown totals, real AI brief/weather and blocked simulated payment and cloud authentication passed.');
}catch(e){await p.screenshot({path:'Docs/design/real-product/failure.png'});console.error((await p.locator('body').innerText()).slice(-1500));throw e;}finally{await b.close()}
