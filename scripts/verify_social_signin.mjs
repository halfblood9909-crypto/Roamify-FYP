import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import assert from 'node:assert/strict';
import {mkdirSync,writeFileSync} from 'node:fs';
mkdirSync('Docs/design/social-signin',{recursive:true});
const b=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
const evidence={emulated:true,realProviderLoginTested:false,headless:true,windowsCaptureUsed:false,providers:[]};
try{
 for(const name of ['Google','Apple']){
  const context=await b.newContext({viewport:{width:1440,height:1000}}),p=await context.newPage();let guestUid,providerToken;
  p.on('response',async r=>{try{if(r.url().includes('/accounts:signUp')&&r.ok())guestUid=(await r.json()).localId;if(r.url().includes('/accounts:signInWithIdp')&&r.ok())providerToken=(await r.json()).idToken;}catch{}});
  await p.goto('http://localhost:3001/login');await p.getByRole('button',{name:'Create account',exact:true}).click();
  assert((await p.locator('.social-notice').innerText()).includes('simulated'));
  if(name==='Google')await p.locator('.account-card').screenshot({path:'Docs/design/social-signin/signup-desktop.png'});
  // Cancelling must keep the guest signed out of a member account.
  let popupEvent=p.waitForEvent('popup');await p.getByRole('button',{name:'Sign up with '+name,exact:true}).click();let popup=await popupEvent;await popup.waitForLoadState('domcontentloaded');await popup.close();
  await p.getByRole('alert').filter({hasText:'Sign-in was cancelled.'}).waitFor();assert.equal(await p.getByRole('heading',{name:'You’re signed in.'}).count(),0);
  popupEvent=p.waitForEvent('popup');await p.getByRole('button',{name:'Sign up with '+name,exact:true}).click();popup=await popupEvent;await popup.waitForLoadState('domcontentloaded');assert(['127.0.0.1','localhost'].includes(new URL(popup.url()).hostname));
  await popup.getByText('Add new account',{exact:true}).click();const email=`${name.toLowerCase()}-${Date.now()}@example.test`;await popup.locator('#email-input').fill(email);await popup.locator('#display-name-input').fill('Roamify demo');await popup.locator('#sign-in').click();
  await p.getByRole('heading',{name:'You’re signed in.'}).waitFor();assert(guestUid);assert(providerToken);
  const me=await context.request.get('http://localhost:3001/api/v2/auth/me',{headers:{Authorization:'Bearer '+providerToken}});assert(me.ok());const identity=await me.json();assert.equal(identity.uid,guestUid);assert.equal(identity.anonymous,false);
  await p.reload();await p.getByRole('heading',{name:'You’re signed in.'}).waitFor();
  evidence.providers.push({provider:name,signup:true,cancellation:true,guestUidPreserved:true,backendAccepted:true,reload:true});
  await p.getByRole('button',{name:'Sign out',exact:true}).click();await p.getByRole('button',{name:'Create account',exact:true}).waitFor();
  // Sign back into the same provider account without linking another identity.
  popupEvent=p.waitForEvent('popup');await p.getByRole('button',{name:'Sign in with '+name,exact:true}).click();popup=await popupEvent;await popup.waitForLoadState('domcontentloaded');await popup.getByText(email,{exact:true}).click();await p.getByRole('heading',{name:'You’re signed in.'}).waitFor();
  evidence.providers.at(-1).existingAccountSignin=true;
  await p.getByRole('button',{name:'Sign out',exact:true}).click();await p.getByRole('button',{name:'Create account',exact:true}).click();await p.setViewportSize({width:390,height:844});assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  if(name==='Apple')await p.locator('.account-card').screenshot({path:'Docs/design/social-signin/signup-mobile.png'});
  await context.close();
 }
 writeFileSync('Docs/social-signin-browser.json',JSON.stringify(evidence,null,2));console.log('Local Google/Apple signup, cancellation, guest linking, backend identity, reload and existing-account sign-in passed.');
}finally{await b.close()}
