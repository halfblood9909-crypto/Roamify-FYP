import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import {writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const b=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
try{
 const p=await b.newPage({viewport:{width:1360,height:1000},deviceScaleFactor:0.75});
 p.on('pageerror', e=>console.log(e.message));
 await p.goto('http://localhost:3001/demo');
 await p.getByRole('button',{name:/Family/}).click();
 await p.getByLabel('Group budget').fill('235000');
 await p.getByLabel('AI preference').selectOption('photography');
 const response=p.waitForResponse(r=>r.url().includes('/api/demo/hunza/agents'),{timeout:255000});
 await p.getByRole('button',{name:'Generate with Compass'}).click();
 const res=await response;
 console.log('stream',res.status());
 if(!res.ok())throw new Error((await res.text()).slice(0,200));
 const events=(await res.text()).trim().split('\n').map(JSON.parse);
 const {result,error}=events.at(-1);
 if(error)throw new Error(error);
 console.log(result.forecast.status,result.forecast.days.map(d=>d.code));
 assert.equal(result.agents.length,7);
 assert(result.agents[3].tool_calls.some(t=>t.tool==='read_open_meteo_forecast'));
 assert(result.forecast.days.length>0);
 assert.deepEqual(result.plans.map(x=>x.name),['Economy','Standard','Premium']);
 for(const plan of result.plans){
  assert.equal(plan.rooms,2);
  assert.equal(plan.balance,235000-plan.total);
  assert.equal(plan.costs.Meals,16*plan.mealsPerPersonDay);
  for(const day of plan.days){
   const observed=result.forecast.days.find(d=>d.date===day.date);
   assert.equal(day.weather.code,observed?.code);
   if(day.setting!=='Travel')assert.equal(day.setting,observed?.code<=3?'Outdoor':'Indoor');
  }
  assert.equal(plan.total,Object.values(plan.costs).reduce((a,b)=>a+b,0));
  console.log(plan.name,plan.total,plan.days[1].activity,plan.days[2].activity);
 }
 await p.getByText('Roamify Compass · 3 validated demo plans').waitFor();
 await p.getByText('Inspect agent tool calls').click();
 assert.equal(await p.locator('[data-state=completed]').count(),7);
 await p.screenshot({path:'.local/gemini-hunza.png',fullPage:true});
 writeFileSync('.local/gemini-hunza-browser.json',JSON.stringify(result,null,2));
 await p.getByLabel('Travellers').fill('6');
 await p.getByText('Local calculation · No AI result').waitFor();
 console.log('PASS');
}finally{await b.close()}
