import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
import {planHunza} from '../Frontend/lib/hunza-demo.mjs';
import {readFileSync} from 'node:fs';
const d=JSON.parse(readFileSync('Frontend/public/hunza-demo.json','utf8'));
for(let people=1;people<=20;people++)for(const code of [0,1,2,3,45,48,51,63,71,82,86,95,99,null])for(const nights of [1,2,3]){
 const calendar=Array.from({length:nights+1},(_,i)=>String(i));
 const days=code==null?[]:calendar.map(date=>({date,code}));
 const {plans}=planHunza(d,people,1,calendar,{days});
 assert(plans[0].total<plans[1].total&&plans[1].total<plans[2].total);
 assert(plans.every(p=>p.days.filter(day=>day.setting!=='Travel').every(day=>day.setting===(code!=null&&code<=3?'Outdoor':'Indoor'))));
}
const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
try{
 for(const url of ['http://localhost:3001/demo',pathToFileURL('Docs/Roamify-Hunza-Offline.html').href]){
 const page=await browser.newPage({viewport:{width:1360,height:980},deviceScaleFactor:0.65});
 page.setDefaultTimeout(18000);
 page.on('pageerror',e=>console.log(e.message));
 const offline=url.startsWith('file');
 if(offline)await page.context().setOffline(true);
 await page.goto(url);
 if(offline)await page.getByText(/Offline · No live forecast/).waitFor();
 else await page.getByText(/Retrieved/).waitFor();
 assert.equal(await page.getByText(/Sample weather/i).count(),0);
 if(!offline)await page.getByRole('button',{name:/Generate 3 plans · Quick comparison/}).click();
 for(const example of d.examples){
  await page.getByRole('button',{name:new RegExp(example.name+' ·')}).click();
  assert.equal(await page.getByLabel('Travellers').inputValue(),String(example.people));
  assert.equal(await page.getByLabel('Group budget').inputValue(),String(example.budget));
  const totals=await page.locator('article:has(h3) strong').allTextContents();
  assert.equal(totals.length,3);
  console.log(example.name,totals);
 }
 await page.getByLabel('Travellers').fill('9');
 await page.getByLabel('Group budget').fill('1000');
 await page.getByText('All three plans exceed this budget.').waitFor();
 await page.getByLabel('Length of stay').selectOption('1');
 await page.getByText(/Generate 3 plans/).click();
 for(const name of ['Economy','Standard','Premium']){
  await page.getByRole('button',{name:'View '+name+' itinerary'}).click();
  await page.getByRole('heading',{name:name+' itinerary'}).waitFor();
 }
 assert.equal(await page.locator('article:has(h4)').count(),2);
 await page.getByText('Reset demo').click();
 await page.setViewportSize({width:390,height:844});
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 if(!offline){
  await page.getByLabel('Hunza departure').fill('2035-01-01');
  await page.getByText(/Forecast unavailable for 2035/).waitFor();
  assert.equal(await page.locator('[data-weather]').count(),0);
 }
 console.log('passed',url);
 await page.close();
 }
 const p=await browser.newPage();
 await p.goto('http://localhost:3001/planner');
 const f=p.locator('#trip-details form').first();
 await f.locator('select').selectOption('Hunza');
 const start=await f.getByLabel('Departure').getAttribute('min');
 await f.getByLabel('Departure').fill(start);
 await f.getByLabel('Return').fill(new Date(Date.parse(start)+86400000).toISOString().slice(0,10));
 await f.getByRole('button',{name:/Group · 7/}).click();
 await f.getByText('Quick comparison').click();
 await p.getByText(/Retrieved/).waitFor();
 await p.getByText(/7 travellers · PKR 550,000/).waitFor();
 console.log('Main planner passed');
}finally{await browser.close()}
