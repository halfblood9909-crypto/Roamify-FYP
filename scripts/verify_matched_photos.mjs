import {chromium} from '../Tools/node_modules/playwright/index.mjs';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import assert from 'node:assert/strict';
const manifest=JSON.parse(readFileSync('Frontend/lib/verified-listing-images.json','utf8'));
const b=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
const p=await b.newPage({viewport:{width:1440,height:1050}}),proof={pages:[],random_cross_listing_images:false};
mkdirSync('Docs/design/matched-photos',{recursive:true});
try{
 const catalogue=await(await p.request.get('http://localhost:3001/api/real/catalog')).json();
 const records=catalogue.flatMap(d=>d.records);
 assert.deepEqual(Object.keys(manifest).sort(),records.map(r=>r.id).sort());
 for(const {id} of records){
  const photo=manifest[id];
  if(id.includes('jinwheels'))assert(photo.alt.includes(id.endsWith('economy')?'Alto':'Corolla'));
  if(id.includes('rentka'))assert(photo.alt.includes('RentKA Toyota Corolla'));
 }
 for(const [page,kind] of [['accommodation','stay'],['transportation','transport'],['activities','activity']]){
  await p.goto('http://localhost:3001/'+page);await p.locator('.real-source-card').first().waitFor();
  const rows=records.filter(r=>r.kind===kind);assert.equal(await p.locator('.real-source-card').count(),rows.length);
  for(const r of rows){
   const card=p.locator('.real-source-card').filter({has:p.getByRole('heading',{name:r.name,exact:true})});
   const image=card.locator('.real-listing-image img');
   if(manifest[r.id]){
    assert.equal(await image.count(),1);await image.scrollIntoViewIfNeeded();
    await image.evaluate(i=>i.loading='eager');
    await p.waitForFunction(id=>{const i=[...document.querySelectorAll('.real-listing-image img')].find(i=>i.getAttribute('src')?.includes(id));return i?.complete&&i.naturalWidth>0;},r.id);
    const src=await image.getAttribute('src');assert.equal(new URL(src,"http://localhost:3001").searchParams.get("q"),"90");assert.equal(new URL(src,'http://localhost:3001').searchParams.get('url'),manifest[r.id].src);
    await image.click();
    const full=card.locator('dialog[open] img');
    await full.evaluate(i=>i.decode());
    assert.equal(await full.getAttribute('src'),manifest[r.id].src);
    assert.deepEqual(await full.evaluate(i=>[i.naturalWidth,i.naturalHeight]),[manifest[r.id].width,manifest[r.id].height]);
    await p.keyboard.press('Escape');
    await card.locator('dialog').waitFor({state:'hidden'});
    assert.equal(await card.getByRole('link',{name:'Photo source ↗',exact:true}).getAttribute('href'),manifest[r.id].source_page);
   }else{assert.equal(await image.count(),0);assert(await card.locator('.listing-photo-placeholder').isVisible());}
  }
  const before=await p.locator('.real-listing-image img').evaluateAll(xs=>xs.map(x=>x.getAttribute('src')));
  await p.reload();await p.locator('.real-source-card').first().waitFor();
  assert.deepEqual(await p.locator('.real-listing-image img').evaluateAll(xs=>xs.map(x=>x.getAttribute('src'))),before);
  await p.evaluate(()=>scrollTo(0,0));await p.screenshot({path:'Docs/design/matched-photos/'+page+'.png'});
  await p.setViewportSize({width:390,height:844});assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await p.setViewportSize({width:1440,height:1050});
  for(const destination of catalogue){
   await p.locator('.real-filter select').selectOption(destination.name);
   const ids=destination.records.filter(r=>r.kind===kind).map(r=>r.id);
   assert.deepEqual(await p.locator('[data-photo]').evaluateAll(xs=>xs.map(x=>x.dataset.photo)),ids);
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  }
  proof.pages.push({page,listings:rows.length,matched:rows.filter(r=>manifest[r.id]).length,destination_filters:true,reload_keeps_correct_subject:true,mobile:true});
 }
 await p.goto('http://localhost:3001/planner');await p.locator('.real-photo-hero img').waitFor();
 assert((await p.locator('.real-photo-hero img').getAttribute('src')).includes('hunza-reviewed-attabad'));
 await p.reload();
 await p.locator('.real-photo-hero img[src*="skardu-reviewed-satpara"]').waitFor();
 await p.getByLabel('Next landscape').click();
 await p.locator('.real-photo-hero img[src*="hunza-reviewed-passu"]').waitFor();
 await p.getByLabel('Previous landscape').click();
 await p.locator('.real-photo-hero img[src*="skardu-reviewed-satpara"]').waitFor();
 proof.gallery=true;
 proof.original_files_checked=true;
 proof.matched=Object.keys(manifest).length;proof.pending=records.length-proof.matched;
 writeFileSync('Docs/matched-photos-browser.json',JSON.stringify(proof,null,2));console.log('Matched place/property/operator photos, attribution, explicit placeholders, stable reload and mobile checks passed.');
}finally{await b.close();}
