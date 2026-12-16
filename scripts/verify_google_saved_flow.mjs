import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import assert from 'node:assert/strict';
import {mkdirSync,writeFileSync} from 'node:fs';
const b=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:false,slowMo:350});
const c=await b.newContext({viewport:{width:1360,height:900}}),p=await c.newPage();
const evidence={realGoogleLogin:false,headless:false,windowsCaptureUsed:false};let token;
const date=d=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Karachi'}).format(new Date(Date.now()+d*86400000));
p.on('response',async r=>{try{if(r.url().includes('identitytoolkit.googleapis.com')&&r.ok()){const d=await r.json();if(d.idToken)token=d.idToken;}}catch{}});
mkdirSync('Docs/design/google-saved-flow',{recursive:true});
try{
 await p.goto('http://localhost:3001/login');console.log('Waiting for your Google sign-in in the visible Edge window.');
 await p.getByRole('heading',{name:'You’re signed in.'}).waitFor({timeout:600000});
 assert(token,'No real sign-in token observed');
 const parts=JSON.parse(Buffer.from(token.split('.')[1],'base64url').toString());assert.equal(parts.firebase.sign_in_provider,'google.com');
 const me=await c.request.get('http://localhost:3001/api/v2/auth/me',{headers:{Authorization:'Bearer '+token}});assert.equal(me.status(),200);assert.equal((await me.json()).anonymous,false);evidence.realGoogleLogin=true;evidence.backendGoogleTokenVerified=true;console.log('Real Google identity accepted by backend.');
 await p.getByRole('link',{name:'Return to your trip ↗',exact:true}).click();await p.getByRole('button',{name:'Save trip',exact:true}).waitFor();
 const budget=120000+Math.floor(Math.random()*9000),edited=budget+10000;
 await p.getByLabel('Describe your trip',{exact:true}).fill(`${date(3)} se ${date(5)} tak Hunza ka trip, 3 persons, total group budget ${budget} PKR.`);
 const ai=p.waitForResponse(r=>r.url().endsWith('/api/real/brief')&&r.request().method()==='POST');await p.getByRole('button',{name:'Understand my trip',exact:true}).click();const air=await ai;assert(air.ok());assert.equal((await air.json()).brief.destination,'Hunza');evidence.liveGemini=true;
 // Review explicitly before saving the real account's test requirements.
 await p.getByLabel(/^Destination/).selectOption('Hunza');await p.getByLabel('Departure',{exact:true}).fill(date(3));await p.getByLabel('Return',{exact:true}).fill(date(5));await p.getByLabel('Travellers',{exact:true}).fill('3');await p.getByLabel('Whole-group budget · PKR',{exact:true}).fill(String(budget));
 async function save(){const done=p.waitForResponse(r=>r.url().endsWith('/api/real/saved-trips')&&r.request().method()==='POST');await p.getByRole('button',{name:'Save trip',exact:true}).click();const r=await done;assert.equal(r.status(),201);const d=await r.json();assert.equal(d.total,null);await p.getByRole('status').filter({hasText:'Saved to Firebase'}).waitFor();return d;}
 const original=await save();evidence.saved=true;console.log('Trip saved to real Firestore.');
 await p.getByRole('link',{name:'Saved trips',exact:true}).click();await p.reload();
 const card=p.locator('.real-source-card').filter({hasText:'Budget PKR '+budget.toLocaleString('en-US')});await card.getByRole('button',{name:'Open trip',exact:true}).click();await p.waitForURL('**/planner');assert.equal(await p.getByLabel('Whole-group budget · PKR',{exact:true}).inputValue(),String(budget));evidence.reopenedAfterReload=true;
 await p.getByLabel('Whole-group budget · PKR',{exact:true}).fill(String(edited));const revised=await save();assert.notEqual(revised.id,original.id);evidence.editedAndResaved=true;
 await p.getByRole('link',{name:'Saved trips',exact:true}).click();await p.reload();const revisedCard=p.locator('.real-source-card').filter({hasText:'Budget PKR '+edited.toLocaleString('en-US')});await revisedCard.getByRole('button',{name:'Open trip',exact:true}).click();await p.waitForURL('**/planner');assert.equal(await p.getByLabel('Whole-group budget · PKR',{exact:true}).inputValue(),String(edited));evidence.reopenedEditedCopy=true;
 await p.locator('.real-trip-form').first().screenshot({path:'Docs/design/google-saved-flow/reopened.png'});
 await p.getByRole('link',{name:'Weather',exact:true}).click();const weather=p.waitForResponse(r=>r.url().includes('/api/weather?'));await p.getByRole('button',{name:'Get live weather',exact:true}).click();const w=await(await weather).json();assert(['available','partial'].includes(w.status));evidence.liveWeather=w.status;
 await p.getByRole('link',{name:'Saved trips',exact:true}).click();await p.locator('.real-source-card').filter({hasText:'Budget PKR '+edited.toLocaleString('en-US')}).waitFor();
 evidence.originalBudget=budget;evidence.editedBudget=edited;evidence.savedAsSeparateSnapshots=true;
 writeFileSync('Docs/google-saved-flow-browser.json',JSON.stringify(evidence,null,2));console.log('PASS: Google login, live Gemini, save/reload/reopen/edit/resave/reopen and live weather. Original and edited requirements remain in your account. Browser left open.');
}catch(e){console.log('Browser flow did not complete:',e.message);writeFileSync('Docs/google-saved-flow-browser.json',JSON.stringify({...evidence,error:e.message},null,2));}
await new Promise(resolve=>b.on('disconnected',resolve));
