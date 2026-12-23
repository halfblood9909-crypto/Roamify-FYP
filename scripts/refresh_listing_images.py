"""Local illustrative photos, explicitly mapped by reviewed listing ID."""
import json,urllib.request,concurrent.futures
from pathlib import Path

HOTELS='''1566073771259-6a8506099945 1582719478250-c89cae4dc85b 1566665797739-1674de7a421a 1542314831-068cd1dbfeeb 1571896349842-33c89424de2d 1520250497591-112f2f40a3f4 1455587734955-081b22074882 1578683010236-d716f9a3f461 1564013799919-ab600027ffc6 1600210492486-724fe5c67fb0 1611892440504-42a792e24d32 1590490360182-c33d57733427 1584132967334-10e028bd69f7 1596394516093-501ba68a0ba6 1591088398332-8a7791972843 1551882547-ff40c63fe5fa 1512918728675-ed5a9ecdebfd 1445019980597-93fa8acb246c 1564501049412-61c2a3083791 1618773928121-c32242e63f39 1613977257363-707ba9348227 1600607687939-ce8a6c25118c 1600566753086-00f18fb6b3ea 1600047509807-ba8f99d2cdde 1600607687920-4e2a09cf159d'''.split()
TRAVEL='''1500530855697-b586d89ba3ee 1501785888041-af3ef285b470 1464822759023-fed622ff2c3b 1470770841072-f978cf4d019e 1469474968028-56623f02e42e 1441974231531-c6227db76b6e 1472396961693-142e6e269027 1519681393784-d120267933ba 1454496522488-7a8e488e8606 1433086966358-54859d0ed716 1426604966848-d7adac402bff 1501854140801-50d01698950b 1473448912268-2022ce9509d8 1447752875215-b2761acb3c5d 1470252649378-9c29740c9fa8 1448375240586-882707db888b 1465146344425-f00d5f5c8f07 1462275646964-a0e3386b89fa 1500534623283-312aade485b7 1518837695005-2083093ee35b 1470071459604-3b5ec3a7fe05 1418065460487-3e41a6c84dc5 1439853949212-09789c239e1f 1441716844725-09cedc13a4e7 1501785888041-af3ef285b470 1486870591958-9b9d0d1dda99 1464207687429-7505649dae38 1482192596544-9eb780fc7f66 1475924156734-496f6cac6ec1 1511497584788-876760111969 1439066615861-d1af74d74000 1468581264429-2548ef9eb732 1500534314209-a25ddb2bd429 1505765050516-f72dcac9c60e 1493246507139-91e8fad9978e 1476514525535-07fb3b4ae5f1 1444090542259-0af8fa96557e 1490750967868-88aa4486c946 1510784722466-f2aa9c52fff6 1483728642387-6c3bdd6c93e5 1511300636408-a63a89df3482'''.split()

def main():
    with urllib.request.urlopen('http://127.0.0.1:8000/api/real/catalog',timeout=15) as r:catalog=json.load(r)
    folder=Path('Frontend/public/images/listings');folder.mkdir(parents=True,exist_ok=True)
    rows=[r for d in catalog for r in d['records']];hotels=[r for r in rows if r['kind']=='stay'];other=[r for r in rows if r['kind']!='stay']
    existing=json.loads(Path('Frontend/lib/listing-images.json').read_text()) if Path('Frontend/lib/listing-images.json').exists() else {}
    jobs=[]
    for records,pool in [(hotels,HOTELS),(other,TRAVEL)]:
        assert len(records)<=len(pool)
        for r,photo in zip(records,pool):jobs.append((r,existing.get(r['id'],{}).get('source') or 'https://images.unsplash.com/photo-'+photo+'?auto=format&fit=crop&w=900&q=80'))
    def download(job):
        r,url=job;file=folder/(r['id']+'.jpg')
        try:
            with urllib.request.urlopen(url,timeout=35) as response:data=response.read()
            if not data.startswith(b'\xff\xd8'):raise ValueError('Not JPEG')
            file.write_bytes(data)
            return r['id'],{'src':'/images/listings/'+file.name,'source':url,'illustrative':True}
        except Exception:return r['id'],None
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:results=dict(pool.map(download,jobs))
    missing=[id for id,v in results.items() if not v]
    manifest={id:v for id,v in results.items() if v}
    Path('Frontend/lib/listing-images.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    Path('Docs/listing-images-check.json').write_text(json.dumps({'downloaded':len(manifest),'failed':missing,'illustrative_not_actual_property_photos':True},indent=2))
    print(json.dumps({'downloaded':len(manifest),'failed':missing}))

if __name__=='__main__':main()
