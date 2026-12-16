import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
try{
 const p=await browser.newPage({viewport:{width:1440,height:1100}});
 await p.goto(pathToFileURL(resolve('Docs/design/g5-live/walkthrough.html')).href);
 const buttons=p.locator('[data-step]');assert.equal(await buttons.count(),8);
 for(let i=0;i<8;i++){await buttons.nth(i).click();await p.waitForFunction(()=>{const i=document.getElementById('screen');return i.complete&&i.naturalWidth>0;});assert.equal(await buttons.nth(i).getAttribute('aria-pressed'),'true');}
 await buttons.nth(6).click();await p.waitForFunction(()=>{const i=document.getElementById('screen');return i.complete&&i.naturalWidth>0;});
 await p.locator('.frame').evaluate(e=>{e.scrollTop=280;});
 await p.screenshot({path:'Docs/design/g5-live/walkthrough-preview.png'});
 console.log('All eight walkthrough screenshots loaded; local review gallery and preview verified.');
}finally{await browser.close();}
