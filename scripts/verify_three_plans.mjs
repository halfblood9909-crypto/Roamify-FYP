import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import assert from 'node:assert/strict';
import {mkdirSync,writeFileSync} from 'node:fs';
mkdirSync('Docs/design/three-plans',{recursive:true});
const show=process.argv.includes('--show');let completed=false;
const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:!show});
const context=await browser.newContext({viewport:{width:1600,height:1050},acceptDownloads:true});
const page=await context.newPage(),base='http://localhost:3001';
const evidence={headless:!show,windowsCaptureUsed:false};
try{
 const email=`three-plans-${Date.now()}@example.test`,password='Demo-'+crypto.randomUUID();
 const signup=await context.request.post('http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:signUp?key=demo-key',{data:{email,password,returnSecureToken:true}});assert(signup.ok());
 const token=(await signup.json()).idToken,headers={Authorization:'Bearer '+token};
 await page.goto(base+'/login');await page.getByLabel('Email',{exact:true}).fill(email);await page.getByLabel('Password',{exact:true}).fill(password);await page.getByRole('button',{name:'Sign in to my account',exact:true}).click();await page.getByRole('heading',{name:'You’re signed in.'}).waitFor();
 await page.goto(base+'/planner');const date=d=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Karachi'}).format(new Date(Date.now()+d*86400000));
 await page.locator('#destination').selectOption('Hunza');await page.locator('#start_date').fill(date(3));await page.locator('#end_date').fill(date(5));await page.locator('#people').fill('3');await page.locator('#budget').fill('100000');
 const setResponse=page.waitForResponse(r=>r.url().includes('/api/v2/recommendations/')&&r.request().method()==='GET',{timeout:120000});
 await page.getByRole('button',{name:'Build my trip ↗',exact:true}).click();const set=await(await setResponse).json();
 const region=page.getByRole('region',{name:'Compare three trip plans'});await region.waitFor({timeout:120000});assert.equal(set.options.length,3);assert.equal(await page.locator('#result-title').count(),0);
 const totals=set.options.map(o=>o.plan.total);assert(totals[0]<totals[1]&&totals[1]<totals[2]);
 await region.screenshot({path:'Docs/design/three-plans/desktop.png'});
 await page.reload();await region.waitFor();assert.equal(await page.locator('#result-title').count(),0);evidence.comparisonReloadBeforeSelection=true;
 for(const option of set.options){
  const label=option.tier[0].toUpperCase()+option.tier.slice(1);
  await page.getByRole('button',{name:'Choose '+label,exact:true}).click();await page.locator('#result-title').waitFor();
  await page.getByRole('button',{name:'Save trip',exact:true}).click();await page.getByRole('link',{name:'View saved trips ↗',exact:true}).waitFor();
  const download=page.waitForEvent('download');await page.getByRole('button',{name:'Download itinerary PDF',exact:true}).click();await(await download).saveAs(`Docs/design/three-plans/${option.tier}.pdf`);
  await page.goto(base+'/cost');await page.getByText(label.toUpperCase()+' selected',{exact:true}).waitFor();
  assert((await page.locator('.module-cost').innerText()).includes('PKR '+option.plan.total.toLocaleString('en-US')));
  await page.goto(base+'/planner');await region.waitFor();
 }
 evidence.selectionSavePdfAndCostAllTiers=true;
 await page.goto(base+'/saved-trips');await page.locator('.saved-trip-card').first().waitFor();assert.equal(await page.locator('.saved-trip-card').count(),3);await page.locator('.saved-trip-grid').screenshot({path:'Docs/design/three-plans/saved-trips.png'});
 evidence.reopenedTiers=[];
 for(const option of set.options){
  const label=option.tier[0].toUpperCase()+option.tier.slice(1);
  await page.locator('.saved-trip-card').filter({hasText:'Hunza '+label+' trip'}).getByRole('button',{name:'Open saved trip',exact:true}).click();await page.locator('#result-title').waitFor();
  assert((await page.locator('#results').innerText()).includes(option.tier.toUpperCase()+' / SELECTED SAMPLE ITINERARY'));
  assert((await page.locator('.compact-budget').innerText()).includes('PKR '+option.plan.total.toLocaleString('en-US')));
  evidence.reopenedTiers.push(option.tier);await page.goto(base+'/saved-trips');await page.locator('.saved-trip-card').first().waitFor();
 }
 await page.goto(base+'/planner');await region.waitFor();

 await page.setViewportSize({width:390,height:844});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await region.screenshot({path:'Docs/design/three-plans/mobile.png'});await page.locator('#appearance').selectOption('dark');assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await region.screenshot({path:'Docs/design/three-plans/mobile-dark.png'});await page.locator('#appearance').selectOption('light');
 await page.goto(base+'/payments');await page.getByLabel('I understand this is a demo. No money is collected and no supplier booking is made.',{exact:true}).check();await page.getByRole('button',{name:'Confirm demo trip',exact:true}).click();await page.getByRole('heading',{name:'Demo trip confirmed.',exact:true}).waitFor();
 await page.goto(base+'/invoicing');const receiptDownload=page.waitForEvent('download');await page.getByRole('button',{name:'Download receipt PDF',exact:true}).click();await(await receiptDownload).saveAs('Docs/design/three-plans/premium-receipt.pdf');
 const receipts=await context.request.get(base+'/api/v2/demo-receipts',{headers});const receipt=(await receipts.json()).items[0];assert.equal(receipt.total,totals[2]);assert.equal(receipt.plan.recommendation_tier,'premium');evidence.premiumReceiptMatches=true;
 await page.goto(base+'/saved-trips');await page.locator('.saved-trip-card').filter({hasText:'Hunza Standard trip'}).getByRole('button',{name:'Open saved trip',exact:true}).click();await page.locator('#result-title').waitFor();assert((await page.locator('#results').innerText()).includes('STANDARD / SELECTED SAMPLE ITINERARY'));evidence.savedStandardReopened=true;
 await page.getByRole('button',{name:'Ask about this itinerary',exact:true}).click();await page.locator('#assistant-message').fill('What is the total cost of this trip?');
 const qaResponse=page.waitForResponse(r=>r.url().endsWith('/api/v2/assistant/question')&&r.request().method()==='POST');await page.getByRole('button',{name:'Ask assistant ↗',exact:true}).click();const qa=await qaResponse;
 assert.equal(qa.request().postDataJSON().result_id,set.options[1].result_id);assert(qa.ok());await page.locator('.assistant-reply').waitFor();assert((await page.locator('.assistant-reply').innerText()).includes(totals[1].toLocaleString('en-US')));evidence.selectedStandardAssistantVerified=true;
 const other=await context.request.post('http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:signUp?key=demo-key',{data:{returnSecureToken:true}});assert(other.ok());
 const denied=await context.request.get(base+'/api/v2/recommendations/'+set.recommendation_set_id,{headers:{Authorization:'Bearer '+(await other.json()).idToken}});assert.equal(denied.status(),404);evidence.crossOwnerDenied=true;
 const original=await context.request.get(base+'/api/v2/results/'+set.options[1].result_id,{headers});assert.deepEqual((await original.json()).plan,set.options[1].plan);
 evidence.totals=totals;evidence.weather=set.options[0].plan.forecast.status;evidence.aiProposal=set.ai_proposal;evidence.generation=set.options.map(o=>({tier:o.tier,status:o.plan.generation.status}));evidence.mobileOverflow=false;
 writeFileSync('Docs/three-plan-browser.json',JSON.stringify(evidence,null,2));completed=true;console.log('Three distinct plans, reload, every selection/save/PDF/cost, premium receipt and saved Standard reopening passed.');
}catch(error){await page.screenshot({path:'Docs/design/three-plans/failure.png'});console.error((await page.locator('body').innerText()).slice(-2500));throw error;}finally{if(show&&completed){await page.setViewportSize({width:1440,height:1000});await page.goto(base+'/planner');await page.getByRole('region',{name:'Compare three trip plans'}).waitFor();await page.locator('#plan-options').scrollIntoViewIfNeeded();console.log('VISIBLE_DEMO_READY: Browser left open with three plans and saved demo trips. Close the browser when finished.');await new Promise(resolve=>browser.once('disconnected',resolve));}else await browser.close();}
