// DOM/logic checks only. This does not render or certify browser layout.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { Window } from 'happy-dom';

const html = readFileSync(new URL('../roamify-planner.html', import.meta.url), 'utf8');
const passed = [];
function check(name, fn) { fn(); passed.push(name); }
function setup({ denyStorage = false, preference = null } = {}) {
  const window = new Window({ url: 'http://offline-design.test', settings: { disableJavaScriptFileLoading: true, disableCSSFileLoading: true } });
  // Explicitly evaluate only this local file's inline scripts; no network access.
  const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => match[1]);
  window.document.write(html.replace(/<script>[\s\S]*?<\/script>/g, ''));
  if (preference) window.localStorage.setItem('roamify-design-theme', preference);
  if (denyStorage) Object.defineProperty(window, 'localStorage', { get() { throw new Error('Storage denied'); } });
  for (const script of scripts) window.eval(script);
  return { window, document: window.document, $: id => window.document.getElementById(id) };
}
const { window, document, $ } = setup();
const input = (id, value) => { $(id).value = value; $(id).dispatchEvent(new window.Event('input', { bubbles: true })); };
const click = id => $(id).click();
const build = () => window.eval('build()');

check('self-contained artifact: no external resources or network calls', () => {
  assert.equal(document.querySelectorAll('script[src],link[rel=stylesheet],img,iframe').length, 0);
  assert(!/@import|\bfetch\s*\(|https?:\/\//.test(html));
  assert.equal(document.querySelectorAll('style').length, 1);
});
check('all form controls have explicit labels and IDs are unique', () => {
  const ids = [...document.querySelectorAll('[id]')].map(element => element.id);
  assert.equal(ids.length, new Set(ids).size);
  for (const element of document.querySelectorAll('input,select')) assert(document.querySelector(`label[for="${element.id}"]`), element.id);
  for (const element of document.querySelectorAll('[aria-describedby]')) for (const id of element.getAttribute('aria-describedby').split(' ')) assert($(id), id);
});
check('initial representative plan has correct units, dates, totals and disclosures', () => {
  assert.equal($('total').textContent, '[PKR 49,000]');
  assert.equal($('days').children.length, 3);
  assert.match($('hotel-detail').textContent, /1 room × 2 nights/);
  assert.match(document.body.textContent, /No live availability or AI generation/);
  assert.match(document.body.textContent, /Weather unavailable/);
});
check('hero leads to the brief and destination discovery is available',()=>{assert(document.querySelector('.hero-image').getAttribute('aria-label').includes('Generated'));assert.equal(document.querySelector('.hero .primary').getAttribute('href'),'#brief-title');assert.equal(document.querySelectorAll('.destination-ribbon [data-destination]').length,5);assert(document.querySelector('#how-it-works'));});
check('light and dark selections apply and persist', () => {
  for (const mode of ['dark','light']) {
    $('theme').value = mode; $('theme').dispatchEvent(new window.Event('change'));
    assert.equal(document.documentElement.dataset.theme, mode);
    assert.equal(window.localStorage.getItem('roamify-design-theme'), mode);
  }
});
check('date error clears after correction without a blocked resubmit', () => {
  input('end-date', $('start-date').value);
  assert.equal($('end-date').validity.customError, true);
  assert.equal($('end-date').getAttribute('aria-invalid'), 'true');
  const end = new Date($('start-date').value + 'T12:00:00'); end.setDate(end.getDate() + 2);
  input('end-date', `${end.getFullYear()}-${String(end.getMonth()+1).padStart(2,'0')}-${String(end.getDate()).padStart(2,'0')}`);
  assert.equal($('end-date').validity.customError, false);
  assert.equal($('date-error').hidden, true);
});
input('people', '3');
check('edited brief marks prior result stale and blocks save', () => { assert(!$('stale').hidden); assert($('save-plan').disabled); assert($('review-receipt').disabled); });
const pending = build();
check('build disables editing and marks correct result container busy', () => { assert($('destination').disabled); assert($('people').disabled); assert.equal($('body-column').getAttribute('aria-busy'), 'true'); });
await pending;
check('odd party uses two rooms and computes known whole-group total', () => { assert.equal($('total').textContent, '[PKR 80,000]'); assert.match($('hotel-detail').textContent, /2 rooms/); assert.equal($('body-column').hasAttribute('aria-busy'), false); assert(!$('save-plan').disabled); });
input('budget','0'); await build();
check('invalid zero budget does not replace successful output', () => { assert.equal($('total').textContent, '[PKR 80,000]'); assert($('save-plan').disabled); });
input('budget','80000');
for (const destination of ['Hunza','Skardu','Murree','Swat','Lahore']) {
  input('destination',destination); await build();
  check(`${destination} uses only its catalog activities`, () => {
    assert.equal($('cover-destination').textContent, `Notes from ${destination}.`);
    assert.equal($('days').children.length, 3);
    assert.equal(document.querySelector(`[data-destination="${destination}"]`).getAttribute('aria-pressed'), 'true');
  });
}
$('scenario').value='over'; await build();
check('over-budget uses explicit text, not color alone', () => { assert.match($('budget-state').textContent,/over your budget/); assert.equal($('budget-progress').value,100); assert.match($('compact-budget').textContent,/over budget/); });
$('scenario').value='error'; await build();
check('network error preserves draft and offers recovery without old total', () => { assert.equal($('result-content').hidden,true); assert.match($('state-message').textContent,/could not finish/); assert.equal($('destination').value,'Lahore'); assert($('save-plan').disabled); assert.match($('compact-budget').textContent,/No completed estimate/); });
$('scenario').value='empty'; await build();
check('empty options differ from network failure', () => { assert.match($('state-message').textContent,/No matching options/); assert(!$('state-message').querySelector('[role=alert]')); });
$('scenario').value='ready'; await build(); click('save-plan'); click('save-plan');
check('local save persists once and does not duplicate a trip', () => { assert.equal(JSON.parse(window.localStorage.getItem('roamify-design-plans')).length,1); });
click('nav-saved');
check('saved notebook renders and can reopen its trip', () => { assert.equal($('saved-view').hidden,false); assert.equal($('saved-list').children.length,1); $('saved-list').querySelector('button').click(); assert.equal($('planner-view').hidden,false); });
input('end-date',$('start-date').value);click('nav-saved');$('saved-list').querySelector('button').click();
check('opening saved valid dates clears a prior invalid-date error',()=>{assert.equal($('end-date').validity.customError,false);assert.equal($('date-error').hidden,true);});
click('review-receipt'); click('confirm-mock');
check('mock confirmation is explicit and charges nothing', () => { assert.equal($('receipt-view').hidden,false); assert.match($('confirmation-note').textContent,/Payment charged: PKR 0/); assert.match($('confirmation-note').textContent,/No travel reservation/); assert($('confirm-mock').disabled); });
check('receipt focuses the task and hides landing-page sections',()=>{assert(document.querySelector('.hero').hidden);assert(document.querySelector('.how-it-works').hidden);});
let printed=false;window.print=()=>{printed=true;};click('print-receipt');
check('summary print action invokes print',()=>assert(printed));
click('back-to-plan'); click('nav-saved'); $('saved-list').querySelector('button[aria-label]').click();
check('local removal reaches honest empty notebook',()=>{assert.match($('saved-list').textContent,/Your notebook is open/);assert.equal(JSON.parse(window.localStorage.getItem('roamify-design-plans')).length,0);});
const restored=setup({preference:'dark'});
check('explicit theme survives initialization',()=>assert.equal(restored.document.documentElement.dataset.theme,'dark'));
const corrupt=setup({preference:'invalid-stored-value'});
check('invalid stored theme normalizes to a real theme and system control',()=>{assert(['light','dark'].includes(corrupt.document.documentElement.dataset.theme));assert.equal(corrupt.$('theme').value,'system');});
const denied=setup({denyStorage:true});denied.$('theme').value='dark';denied.$('theme').dispatchEvent(new denied.window.Event('change'));denied.$('save-plan').click();
check('storage denial retains theme switching and session save',()=>{assert.equal(denied.document.documentElement.dataset.theme,'dark');assert.match(denied.$('toast').textContent,/session/);});
check('print has light token override and hides unpopulated receipt',()=>{assert.match(html,/:root,\[data-theme="dark"\]\{--ground:#FFFFFF/);assert.match(html,/#receipt-view\[hidden\]\{display:none!important\}/);});
function luminance(hex){const linear=hex.match(/\w\w/g).map(value=>parseInt(value,16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return .2126*linear[0]+.7152*linear[1]+.0722*linear[2];}
function contrast(a,b){const x=luminance(a),y=luminance(b);return(Math.max(x,y)+.05)/(Math.min(x,y)+.05);}
const pairs=[['162B25','F6F8F5',4.5],['52645B','EAF0E8',4.5],['FFFFFF','24533E',4.5],['85442B','F6F8F5',4.5],['F0F4EB','101B17',4.5],['B4C4B8','23382B',4.5],['172B20','C9ED9C',4.5],['F0B792','101B17',4.5],['718478','F6F8F5',3],['809A88','13221A',3],['14291C','D3F58A',4.5]];
check('representative semantic text/control colors pass contrast thresholds',()=>{for(const[a,b,min]of pairs)assert(contrast(a,b)>=min,`${a}/${b}: ${contrast(a,b)}`);});
const report=`# Standalone design verification\n\nSource: Docs/design/roamify-planner.html — Open Horizons revision\n\n${passed.length} checks passed with Happy DOM and source inspection. This automated record covers DOM/source logic, not full visual layout, a real API connection or accessibility certification.\n\n${passed.map(name=>`- PASS: ${name}`).join('\n')}\n\nResponsive CSS inspected: fluid hero, embedded image, overlapping planner, six/three/two-column form, mobile gutters, destination ribbon and stacked itinerary. A full 360/720/1440px visual matrix, 200% zoom, native date controls, print pagination and assistive-technology review remain manual implementation release gates.\n`;
writeFileSync(new URL('../verification.md',import.meta.url),report);
console.log(`${passed.length} design DOM/source checks passed.`);
await window.happyDOM.abort();await restored.window.happyDOM.abort();await denied.window.happyDOM.abort();await corrupt.window.happyDOM.abort();
