"""Build explicitly matched image assets from reviewed official source candidates."""
import json,re,base64,concurrent.futures,urllib.request,hashlib
from pathlib import Path
from io import BytesIO
from PIL import Image,ImageOps,ImageDraw
from scripts.collect_matched_photos import fetch

def main():
    pages=json.loads(Path('.local/exact-photo-pages.json').read_text());jobs={}
    with urllib.request.urlopen('http://127.0.0.1:8000/api/real/catalog') as r:catalog=json.load(r)
    listings={r['id']:r for d in catalog for r in d['records']}
    def add(id,url,page,caption,alt=None):
        jobs[id]={'image_url':url.replace('/public/index.php/storage/','/public/storage/'),'source_page':page,'caption':caption,'alt':alt or listings[id]['name'],'match':'official_source','reviewed_on':'2026-12-16'}
    # Property-specific hero images, not an unrelated image from the chain directory.
    pc={'hunza-reviewed-pc-legacy':'pc-legacy-hunza','hunza-reviewed-pc-attabad':'pearl-continental-hotel-attabad-lake','skardu-reviewed-pc-legacy':'pc-legacy-skardu','murree-reviewed-pc-bhurban':'pearl-continental-hotel-bhurban','murree-reviewed-cecil':'cecil-hotel-by-pearl-continental','murree-reviewed-hotel-one-bhurban':'hotel-one-bhurban','swat-reviewed-pc-malam-jabba':'pearl-continental-hotel-malam-jabba','swat-reviewed-hotel-one':'hotel-one-swat','lahore-reviewed-pc':'pearl-continental-hotel-lahore','lahore-reviewed-pc-airport':'pc-legacy-lahore-airport','lahore-reviewed-hotel-one-mall':'hotel-one-the-mall-lahore'}
    for id,slug in pc.items():
        page='https://www.pchotels.com/hotel-and-resort/'+slug
        hero=next((r for r in pages.get(page,[]) if isinstance(r,dict) and 'hero image' in r['alt'].lower()),None)
        if hero:add(id,hero['url'],page,'Property photo · PC Hospitality',hero['alt'])
    official=[
        ('hunza-reviewed-serena','https://image-tc.galaxy.tf/wijpeg-2njdxcwwaxhp9kohx9x8xxz2y/hunza-room.jpg?width=1000','https://www.serenahotels.com/hunza','Property photo · Hunza Serena'),
        ('skardu-reviewed-qayam-deluxe','https://qayamhospitality.com/wp-content/uploads/2025/01/Front-View-Qayam-Skardu.jpg','https://qayamhospitality.com/qayam-skardu/','Property exterior · Qayam Skardu; not a room guarantee'),
        ('swat-reviewed-swat-hotel-deluxe','https://www.swathotels.com/asset/images/r1.jpg','https://www.swathotels.com/room','Property room gallery · Swat Hotel; room allocation unconfirmed'),
        ('lahore-reviewed-faisal','https://faisalmovers.com/wp-content/uploads/2025/02/luxurious_banner.png','https://faisalmovers.com/blogs/with-faisal-movers-indulge-in-luxurious-comfort-with-premium-buses/','Operator fleet photo · Faisal Movers; assigned vehicle unconfirmed'),
    ]
    for row in official:add(*row)
    for id in ['hunza-reviewed-natco','skardu-reviewed-natco']:add(id,'https://natco.gov.pk/assets/natco/images/gallery/1.jpg','https://natco.gov.pk/gallery','Operator fleet photo · NATCO; assigned bus unconfirmed')
    for id in ['murree-reviewed-rentacarisb-sedan','lahore-reviewed-rentacarisb-sedan']:add(id,'https://rentacarisb.pk/wp-content/uploads/2023/07/New-Toyota-Corolla-Altis-main-large.jpg','https://rentacarisb.pk/cars/','Operator catalogue · Toyota Corolla; exact model unconfirmed')
    # These photos were explicitly found on their own property room pages.
    for id,page,needle,caption in [
        ('hunza-reviewed-horizon-twin','https://horizonhunza.com/rooms-suites/','3-780x439','Property room gallery · Horizon Hunza; room allocation unconfirmed'),
        ('skardu-reviewed-fivestar-twin','https://hotel5starandrestaurant.com/rooms/','IMG_2924','Property room gallery · Hotel FiveStar; room allocation unconfirmed'),
        ('murree-reviewed-shangrila-deluxe','https://shangrila.pk/murre/','Exactive-suit2','Property room gallery · Shangrila Murree; room type unconfirmed'),
        ('swat-reviewed-ramada-deluxe','https://ramadainnswat.com/rooms-2/','4.01.29','Property room gallery · Ramada Inn Kalam; room allocation unconfirmed'),
        ('swat-reviewed-shelton','https://kptourism.com/book-stay/8/?slug=shelton-rezidor-swat-fge2h','1741076294.494','Property listing photo · KP Tourism / Shelton Rezidor'),
    ]:
        row=next((r for r in pages.get(page,[]) if isinstance(r,dict) and needle in r['url']),None)
        if row:add(id,row['url'],page,caption)
    # The tourism CMS filenames contain the original named-place filename.
    gb={}
    for page,rows in pages.items():
        if 'district/id/' not in page or not isinstance(rows,list):continue
        for r in rows:
            try:name=base64.b64decode(re.search(r'meta(.*?)-\.',r['url']).group(1)).decode().lower()
            except Exception:continue
            gb[name]=(page,r['url'])
    for id,needle in [('hunza-reviewed-baltit','baltit-fort'),('hunza-reviewed-altit','altit fort'),('hunza-reviewed-attabad','attabad lake'),('hunza-reviewed-passu','passu_glacier'),('skardu-reviewed-kharpocho','kharpocho'),('skardu-reviewed-manthal','manthal'),('skardu-reviewed-satpara','sadpara'),('skardu-reviewed-kachura','lower_kachura')]:
        matched=next(((page,url) for name,(page,url) in gb.items() if needle in name),None)
        if matched:add(id,matched[1],matched[0],'Place photo · GB Tourism'+(' · Passu Glacier' if 'passu' in id else ' · Lower Kachura Lake' if 'kachura' in id else ''))
    for id,page,needle in [('swat-reviewed-butkara','https://doam.gov.pk/public/sites/3304','3304_396'),('swat-reviewed-shingardar','https://doam.gov.pk/public/sites/3323','3323_412'),('swat-reviewed-museum','https://kparchaeology.gkp.pk/swat-museum/','IMG_2340'),('swat-reviewed-amluk','https://kparchaeology.gkp.pk/amlukdara-stupa/','Amlukdara-1'),('swat-reviewed-chairlift','https://malamjabbaskiresort.com/shop/','Website-Image-2')]:
        row=next((r for r in pages.get(page,[]) if isinstance(r,dict) and needle in r['url']),None)
        if row:add(id,row['url'],page,'Place photo · '+('Malam Jabba Ski Resort' if 'chairlift' in id else 'Department of Archaeology'))
    # Match each WCLA monument image within the same named list item.
    s=Path('.local/photo-page-0.html').read_text(encoding='utf-8')
    for id,name in [('lahore-reviewed-fort','Lahore Fort'),('lahore-reviewed-badshahi','Badshahi'),('lahore-reviewed-wazir-khan','Wazir'),('lahore-reviewed-shahi-hammam','Shahi Hammam'),('lahore-reviewed-shalimar','Shalimar')]:
        block=next((v for v in re.findall(r'<li\b[^>]*>.*?</li>',s,re.S) if re.search(r'<h3[^>]*>[^<]*'+name,v,re.I)),None)
        if block:
            src=re.search(r'<img[^>]*src="([^"]+)"',block)
            if src:add(id,'https://walledcitylahore.gop.pk'+src.group(1),'https://walledcitylahore.gop.pk/monuments/','Place photo · Walled City of Lahore Authority')
    # Exact named room photos from the room listing's own HTML block.
    s=Path('.local/photo-page-1.html').read_text(encoding='utf-8')
    for id,slug in [('lahore-reviewed-nishat-twin','deluxe-twin'),('lahore-reviewed-nishat-king','executive-king-room')]:
        p=s.find('id="'+slug+'"');block=s[p:p+1500]
        urls=re.findall(r'data-lazy-src="(https://[^\"]+\.(?:jpg|png|jpeg))"',block)
        if urls:add(id,urls[-1],'https://nishathotels.com/room-listing/johar-town/','Room listing photo · The Nishat Johar Town')
    existing_path=Path('Frontend/lib/verified-listing-images.json')
    if existing_path.exists():
        for id,d in json.loads(existing_path.read_text(encoding='utf-8')).items():jobs[id]={k:v for k,v in d.items() if k not in ('src','sha256')}
    folder=Path('Frontend/public/images/matched');folder.mkdir(exist_ok=True)
    originals=json.loads(existing_path.read_text(encoding='utf-8')) if existing_path.exists() else {}
    def download(item):
        id,d=item
        if id in originals:
            original=originals[id]
            asset=Path('Frontend/public'+original['src'])
            if hashlib.sha256(asset.read_bytes()).hexdigest()!=original['sha256']:
                raise ValueError('Changed original: '+id)
            return id,original
        try:
            data=fetch(d['image_url']);im=Image.open(BytesIO(data));im.load()
            if im.width<180 or im.height<100:raise ValueError('Image too small')
            ext={'JPEG':'jpg','PNG':'png','WEBP':'webp'}[im.format]
            path=folder/(id+'-original.'+ext);path.write_bytes(data)
            d.update(width=im.width,height=im.height)
            return id,d|{'src':'/images/matched/'+path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
        except Exception:return id,None
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:result=dict(pool.map(download,jobs.items()))
    manifest={id:d for id,d in result.items() if d}
    Path('Frontend/lib/verified-listing-images.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    missing=[{'id':id,'name':r['name']} for id,r in listings.items() if id not in manifest]
    Path('Docs/matched-listing-photos.json').write_text(json.dumps({'matched':len(manifest),'total':len(listings),'unmatched':missing,'random_cross_listing_shuffle':False,'sources':manifest},indent=2),encoding='utf-8')
    sheet=Image.new('RGB',(1000,((len(manifest)+3)//4)*175),'white');draw=ImageDraw.Draw(sheet)
    for i,(id,d) in enumerate(manifest.items()):
        im=ImageOps.contain(Image.open('Frontend/public'+d['src']),(240,140));x=(i%4)*250;y=(i//4)*175;sheet.paste(im,(x,y));draw.text((x+3,y+142),id[:34],fill='black')
    sheet.save('.local/verified-photo-contact.jpg');print(json.dumps({'matched':len(manifest),'missing':missing},ensure_ascii=True))

if __name__=='__main__':main()
