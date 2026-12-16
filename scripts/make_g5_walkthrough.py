"""Readable, local-only screenshot walkthrough of the verified browser run."""
import json,html
from pathlib import Path

def main():
    proof=json.loads(Path('Docs/g5-live-browser.json').read_text())
    assert proof['response_mocks'] is False and proof['cancellation_persisted_after_reload']
    steps=[
        ('01-quote-review.png','Quote review','Exact dates, adults, rooms, supplier terms aur itemized total review huay. Teen acknowledgements ke baghair approval disabled rahi.'),
        ('02-user-approved-not-submitted.png','User approval','User ne exact quote approve ki. Is stage par koi booking request create nahi hui; submission alag action hai.'),
        ('03-request-pending.png','Request pending','Submit karne par request supplier-confirmation pending rahi. Koi room/seat reserve ya payment collect nahi hui.'),
        ('04-awaiting-supplier.png','Supplier contacted','Manual supplier contact record hua. Contact ko reservation confirmation nahi maana gaya.'),
        ('05-partial-supplier-confirmation.png','Trip incomplete','Sirf ek supplier ka acknowledgement record hua. Doosra pending raha, is liye poora trip incomplete hi dikhaya gaya.'),
        ('06-cancellation-pending.png','Cancellation pending','Customer ne withdrawal ki. Uncontacted service close hui; confirmed supplier ki cancellation abhi pending rahi. Late confirmation backend ne reject ki.'),
        ('07-cancelled-after-supplier-evidence.png','Request cancelled','Supplier cancellation evidence record hone ke baad request cancelled hui. Browser reload ke baad bhi yehi status raha.'),
        ('08-mobile-cancelled.png','Mobile / print','Mobile layout overflow ke baghair load hua. Print check aur cancellation PDF bhi generate hui.'),
    ]
    for filename,_,_ in steps:assert Path('Docs/design/g5-live',filename).exists()
    entries=json.dumps([{'file':f,'title':t,'caption':c} for f,t,c in steps],ensure_ascii=False)
    buttons=''.join(f'<button type="button" data-step="{i}" aria-pressed="{str(i==0).lower()}">{i+1}. {html.escape(t)}</button>' for i,(_,t,_) in enumerate(steps))
    page='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Roamify G5 — verified browser walkthrough</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f4f7f2;color:#153a30;font:16px/1.65 system-ui,sans-serif}main{max-width:1340px;margin:auto;padding:36px 24px}header{display:flex;justify-content:space-between;gap:20px;align-items:start}h1{font-size:clamp(28px,4vw,48px);line-height:1.15;margin:12px 0}h2{font-size:24px;margin:0}small{letter-spacing:.15em}.badge{background:#214f3c;color:white;border-radius:30px;padding:9px 18px;white-space:nowrap}.notice{padding:20px 24px;border:1px solid #b6cdbb;border-radius:18px;background:#e8f1e3;margin:24px 0}.facts{display:flex;flex-wrap:wrap;gap:12px}.facts span{border:1px solid #cbd8ce;padding:5px 13px;border-radius:25px}nav{display:flex;flex-wrap:wrap;gap:9px;margin:25px 0}button{border:1px solid #9fb6a7;border-radius:22px;background:white;color:#153a30;padding:10px 16px;cursor:pointer;font:inherit;font-size:14px}button[aria-pressed=true]{background:#214f3c;color:white}button:focus-visible,a:focus-visible{outline:3px solid #5b8c40;outline-offset:3px}.caption{padding:25px;background:white;border:1px solid #cbd8ce;border-radius:20px 20px 0 0}.caption p{margin:10px 0 0}.frame{height:72vh;overflow:auto;background:#fff;border:1px solid #cbd8ce;border-top:0;border-radius:0 0 20px 20px}.frame img{width:100%;height:auto;display:block}.frame img.mobile{width:min(390px,100%);margin:auto}footer{margin:22px 0;color:#476052;font-size:14px}a{color:inherit} @media(max-width:650px){main{padding:22px 12px}header{display:block}.badge{display:inline-block;margin-top:10px}.caption{padding:18px}nav button{font-size:12px}.frame{height:65vh}}</style>
<main><header><div><small>ROAMIFY · LOCAL BROWSER VERIFICATION</small><h1>Review → approve → track → cancel.</h1></div><span class="badge">Browser checks passed</span></header>
<div class="notice"><strong>Test scope:</strong> Actual localhost backend, Firebase authentication aur Firestore use huay. Supplier offers isolated aur clearly synthetic thay. Koi actual supplier contact, real reservation ya payment nahi ki gayi. Production mein fake quotes publish nahi huay.</div>
<div class="facts"><span>No API response mocks</span><span>Customer records untouched</span><span>Supplier evidence required</span><span>No Windows screen capture</span></div><nav aria-label="Verification steps">BUTTONS</nav>
<section class="caption"><h2 id="title"></h2><p id="description"></p></section><div class="frame" tabindex="0" aria-label="Browser screenshot; scroll to inspect the full page"><img id="screen" alt=""></div>
<footer>Verified: DATE · <a href="g5-cancellation-print.pdf">Cancellation print PDF</a> · <a href="../../g5-live-browser.json">Full check results</a><p>Google-provider link aur original do saved trips preserved. Live Gemini brief aur Open-Meteo checks passed separately. Real customer requests still require genuine complete supplier quotes.</p></footer></main>
<script>const steps=STEPS;function show(i){const s=steps[i];document.getElementById('title').textContent=(i+1)+'. '+s.title;document.getElementById('description').textContent=s.caption;const image=document.getElementById('screen');image.src=s.file;image.alt=s.title+' — actual browser screenshot from the isolated test';image.className=i===7?'mobile':'';document.querySelector('.frame').scrollTop=0;document.querySelectorAll('[data-step]').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.step)===i)));}document.querySelectorAll('[data-step]').forEach(b=>b.addEventListener('click',()=>show(Number(b.dataset.step))));show(0);</script></html>'''
    page=page.replace('BUTTONS',buttons).replace('DATE',html.escape(proof['completed_at'])).replace('STEPS',entries)
    Path('Docs/design/g5-live/walkthrough.html').write_text(page,encoding='utf-8')
    print('Local-only G5 screenshot walkthrough created.')

if __name__=='__main__':main()
