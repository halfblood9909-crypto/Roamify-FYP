import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import {mkdirSync,writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';

mkdirSync('output/pdf',{recursive:true});mkdirSync('Docs/design/pdf',{recursive:true});
const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
const context=await browser.newContext({viewport:{width:1440,height:1000},acceptDownloads:true});
const page=await context.newPage(),base='http://localhost:3001';
try{
 const email=`pdf-${Date.now()}@example.test`,password='Demo-'+crypto.randomUUID();
 const signup=await context.request.post('http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:signUp?key=demo-key',{data:{email,password,returnSecureToken:true}});assert(signup.ok());
 const token=(await signup.json()).idToken,headers={Authorization:'Bearer '+token,'Idempotency-Key':crypto.randomUUID()};
 const date=days=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Karachi'}).format(new Date(Date.now()+days*86400000));
 const resultResponse=await context.request.post(base+'/api/v2/results',{headers,data:{destination:'Hunza',start_date:date(3),end_date:date(5),people:3,budget:1000000},timeout:40000});assert(resultResponse.ok());const result=await resultResponse.json();
 const saved=await context.request.post(base+'/api/v2/saved-plans',{headers:{...headers,'Idempotency-Key':crypto.randomUUID()},data:{result_id:result.result_id,expected_revision:result.revision}});assert(saved.ok());
 await page.goto(base+'/login');await page.getByLabel('Email',{exact:true}).fill(email);await page.getByLabel('Password',{exact:true}).fill(password);await page.getByRole('button',{name:'Sign in to my account',exact:true}).click();await page.getByRole('heading',{name:'You’re signed in.'}).waitFor();
 await page.getByRole('link',{name:'Open saved trips ↗',exact:true}).click();await page.getByRole('button',{name:'Open saved trip',exact:true}).click();await page.locator('#result-title').waitFor();
 const itineraryDownload=page.waitForEvent('download');await page.getByRole('button',{name:'Download itinerary PDF',exact:true}).click();const itinerary=await itineraryDownload;await itinerary.saveAs('output/pdf/roamify-itinerary.pdf');assert.equal(await itinerary.failure(),null);
 await page.setViewportSize({width:390,height:844});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await page.locator('.result-heading').screenshot({path:'Docs/design/pdf/mobile-download-actions.png'});
 await page.goto(base+'/payments');await page.getByLabel('I understand this is a demo. No money is collected and no supplier booking is made.',{exact:true}).check();await page.getByRole('button',{name:'Confirm demo trip',exact:true}).click();await page.getByRole('heading',{name:'Demo trip confirmed.',exact:true}).waitFor();
 await page.goto(base+'/invoicing');await page.getByRole('button',{name:'Download receipt PDF',exact:true}).waitFor();
 const receiptDownload=page.waitForEvent('download');await page.getByRole('button',{name:'Download receipt PDF',exact:true}).click();const receipt=await receiptDownload;await receipt.saveAs('output/pdf/roamify-demo-receipt.pdf');assert.equal(await receipt.failure(),null);
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 const original=await context.request.get(base+'/api/v2/results/'+result.result_id,{headers});assert.deepEqual((await original.json()).plan,result.plan);
 const receipts=await context.request.get(base+'/api/v2/demo-receipts',{headers});assert(receipts.ok());assert.equal((await receipts.json()).items[0].total,result.plan.total);
 writeFileSync('Docs/pdf-download-browser.json',JSON.stringify({headless:true,windowsCaptureUsed:false,itineraryDownloaded:true,receiptDownloaded:true,originalSnapshotUnchanged:true,receiptTotalMatches:true,mobileOverflow:false,generation:result.plan.generation.status,weather:result.plan.forecast.status},null,2));
 console.log('Actual itinerary/receipt PDF downloads, saved snapshot, demo confirmation and mobile controls passed.');
}catch(error){await page.screenshot({path:'Docs/design/pdf/failure.png'});console.error((await page.locator('body').innerText()).slice(-1500));throw error;}finally{await browser.close();}
