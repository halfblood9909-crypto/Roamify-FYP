import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import assert from 'node:assert/strict';
import {weatherScene} from '../Frontend/lib/weather-scene.mjs';
const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
try{
 const page=await browser.newPage({viewport:{width:1440,height:1000},reducedMotion:'no-preference'});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://localhost:3001/weather');
 const form=page.locator('form').filter({hasText:'Get live weather'});
 await form.locator('select').selectOption('Hunza');
 const fields=form.locator('input[type=date]');
 const start=await fields.first().getAttribute('min');
 const day=n=>new Date(Date.parse(start)+n*86400000).toISOString().slice(0,10);
 await fields.first().fill(start);
 await fields.last().fill(day(3));
 const request=page.waitForResponse(r=>r.url().includes('/api/weather?'));
 await form.locator('button').click();
 const live=await (await request).json();
 console.log('live',live.status,live.days.map(d=>d.code));
 const scenes=page.locator('[data-weather]');
 if(live.days.length){
  await scenes.first().waitFor();
  assert.deepEqual(await scenes.evaluateAll(xs=>xs.map(x=>x.dataset.weather)),live.days.map(d=>weatherScene(d.code)));
  await scenes.first().locator('../..').screenshot({path:'.local/weather-live.png'});
 }
 const codes=[0,2,3,45,53,65,71,95];
 const conditions=['Clear sky','Partly cloudy','Overcast','Fog','Drizzle / freezing drizzle','Rain / showers','Snow / snow showers','Thunderstorm'];
 await page.route('**/api/weather?*',route=>route.fulfill({json:{...live,status:'available',message:'Weather animation test',missing_dates:[],days:codes.map((code,i)=>({code,date:day(i),condition:conditions[i],high_c:18,low_c:5,precipitation_probability:i===3?null:0}))}}));
 await fields.last().fill(day(7));
 await form.locator('button').click();
 await scenes.nth(7).waitFor();
 assert.deepEqual(await scenes.evaluateAll(xs=>xs.map(x=>x.dataset.weather)),['sunny','partly','cloudy','fog','drizzle','rain','snow','storm']);
 assert(await scenes.evaluateAll(xs=>xs.every(x=>x.getAnimations({subtree:true}).some(a=>a.playState==='running'))));
 await page.getByRole('button',{name:'Pause animations'}).click();
 assert(await scenes.evaluateAll(xs=>xs.every(x=>x.getAnimations({subtree:true}).every(a=>a.playState==='paused'))));
 await scenes.first().locator('../..').screenshot({path:'.local/weather-scenes.png'});
 await page.getByRole('button',{name:'Play animations'}).click();
 await page.setViewportSize({width:390,height:844});
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 await page.emulateMedia({reducedMotion:'reduce'});
 assert.equal(await scenes.first().evaluate(x=>x.getAnimations({subtree:true}).length),0);
 assert.deepEqual(errors,[]);
 console.log('All eight animation fixtures, pause, mobile and reduced motion passed.');
}finally{await browser.close()}
