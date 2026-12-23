import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import assert from 'node:assert/strict';
const b=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
try{
 const p=await b.newPage({viewport:{width:1440,height:1024},deviceScaleFactor:.65});
 p.on('pageerror',e=>console.log(e.message));
 await p.goto('http://localhost:3001/planner');
 const f=p.locator('#trip-details form').first();
 await f.locator('select').selectOption('Hunza');
 const start=await f.getByLabel('Departure').getAttribute('min');
 const end=new Date(Date.parse(start)+86400000).toISOString().slice(0,10);
 await f.getByLabel('Departure').fill(start);await f.getByLabel('Return').fill(end);
 await f.getByLabel('Travellers').fill('2');await f.getByLabel('Whole-group budget').fill('200000');
 const wait=p.waitForResponse(r=>r.url().includes('/api/demo/hunza/agents'),{timeout:250000});
 await f.getByText('Generate 3 plans with Compass').click();
 await p.getByText(/Compass is planning your trip/).waitFor();
 assert.equal(await p.locator('#comparison li').count(),7);
 assert.equal(await p.locator('article:has(h3),#days').count(),0);
 assert.equal(await p.locator('#comparison span[aria-hidden=true]').evaluate(el=>getComputedStyle(el).animationName!=='none'),true);
 const response=await wait;
 console.log(start,end,response.status());
 const events=(await response.text()).trim().split('\n').map(JSON.parse);
 if(events.at(-1).error)throw Error(events.at(-1).error);
 const result=events.at(-1).result;
 assert.equal(result.agents.length,7);
 await p.getByText('Roamify Compass · 3 validated demo plans').waitFor();
 const cards=p.locator('[data-compass=true]>article');
 assert.equal(await cards.count(),3);
 assert(await cards.evaluateAll(nodes=>nodes.every(el=>getComputedStyle(el).animationName!=='none')));
 for(const plan of result.plans){
  assert.equal(plan.costs.Hotel,plan.nightly);
  assert.equal(plan.costs.Meals,4*plan.mealsPerPersonDay);
  assert.deepEqual(plan.days.map(d=>d.date),[start,end]);
  console.log(plan.name,plan.total,plan.days.map(d=>d.activity));
  await p.getByRole('button',{name:'View '+plan.name+' itinerary'}).click();
  await p.getByRole('heading',{name:plan.name+' itinerary'}).waitFor();
 }
 await p.locator('#comparison').locator('..').screenshot({path:'.local/inline-hunza.png'});
 await p.setViewportSize({width:390,height:844});
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 await f.getByLabel('Travellers').fill('3');assert.equal(await p.locator('#comparison').count(),0);
 await f.getByText('Quick comparison').click();
 await p.locator('[data-compass=false]>article').first().waitFor();
 assert.equal(await p.locator('[data-compass=false]>article').count(),3);
 assert.equal(await p.locator('#comparison li').count(),0);
 assert.equal(await f.getByRole('button',{name:'Check real quote readiness'}).count(),0);
 console.log('Passed');
}finally{await b.close()}
