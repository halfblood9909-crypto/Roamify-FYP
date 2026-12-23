"""Collect labelled candidates from exact official source pages; never auto-publish."""
import json,re,urllib.request,concurrent.futures,html
from pathlib import Path
from urllib.parse import urljoin

def fetch(url):
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req,timeout=18) as response:return response.read()

def images(url):
    try:
        s=fetch(url).decode('utf-8','replace');rows=[]
        for tag in re.findall(r'<img\b[^>]*>',s,re.I):
            attrs=dict((k.lower(),html.unescape(v)) for k,_,v in re.findall(r'([\w-]+)\s*=\s*([\"\x27])(.*?)\2',tag,re.S))
            src=attrs.get('data-lazy-src') or attrs.get('data-src') or attrs.get('src','')
            if src and not src.startswith('data:'):rows.append({'url':urljoin(url,src),'alt':attrs.get('alt','')})
        return url,rows
    except Exception as e:return url,{'error':type(e).__name__}

def main():
    with urllib.request.urlopen('http://127.0.0.1:8000/api/real/catalog') as r:catalog=json.load(r)
    urls={r['source_url'] for d in catalog for r in d['records'] if not r['source_url'].endswith('.pdf')}
    home=Path('.local/pc-home.html').read_text(encoding='utf-8')
    urls.update(re.findall(r'href=[\"\x27](https://www.pchotels.com/hotel-and-resort/[^\"\x27]+)',home))
    urls.update(['https://natco.gov.pk/gallery','https://daewoo.com.pk/','https://faisalmovers.com/blogs/with-faisal-movers-indulge-in-luxurious-comfort-with-premium-buses/'])
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:result=dict(pool.map(images,sorted(urls)))
    Path('.local/exact-photo-pages.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    for url,rows in result.items():
        if isinstance(rows,list):
            useful=[r for r in rows if not any(x in r['url'].lower() for x in ['.svg','logo','icon','facebook','cross.png'])]
            print(url,json.dumps(useful[:5],ensure_ascii=True))

if __name__=='__main__':main()
