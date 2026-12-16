import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import assert from 'node:assert/strict';
import {writeFileSync} from 'node:fs';
const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});const page=await browser.newPage({viewport:{width:1440,height:1000}});const results=[];
try{
 for(const [route,kind,selector,label] of [['/accommodation','stays','.catalog-stay','Stay listing type'],['/transportation','transport','.transport-row','Transport listing type'],['/activities','activities','.reviewed-activity',null]]){
  await page.goto('http://localhost:3001'+route);
  await page.getByLabel('Browse destination',{exact:true}).waitFor();
  if(label)await page.getByLabel(label,{exact:true}).selectOption('curated');
  for(const dest of ['Hunza','Skardu','Murree','Swat','Lahore']){
   await page.getByLabel('Browse destination',{exact:true}).selectOption(dest);
   await page.locator(selector).first().waitFor();const count=await page.locator(selector).count();assert.equal(count,kind==='transport'?(dest==='Lahore'?4:3):5);
   const r=await page.request.get(`http://localhost:3001/api/v2/catalog/${kind}?source_type=curated&destination_id=${dest.toLowerCase()}`);assert(r.ok());assert.equal((await r.json()).items.length,count);
   await page.setViewportSize({width:390,height:844});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await page.setViewportSize({width:1440,height:1000});results.push({destination:dest,kind,count});
  }
 }
 await page.goto('http://localhost:3001/activities');await page.getByLabel('Browse destination',{exact:true}).selectOption('Swat');await page.locator('.reviewed-activity').first().waitFor();await page.locator('section[aria-label="Reviewed real activities"]').screenshot({path:'Docs/design/reviewed-activities.png'});
 await page.setViewportSize({width:390,height:844});await page.locator('.reviewed-activity').first().screenshot({path:'Docs/design/reviewed-activity-mobile.png'});
 writeFileSync('Docs/reviewed-dataset-browser.json',JSON.stringify({headless:true,windowsCaptureUsed:false,checks:results},null,2));console.log('All 15 destination/kind pairs and mobile overflow checks passed.');
}finally{await browser.close();}
