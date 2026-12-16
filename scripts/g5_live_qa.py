"""Disposable real-API G5 browser backend; uniquely isolated Firestore records only."""
import json,sys
from pathlib import Path
from typing import Annotated
from uuid import uuid4
from fastapi import FastAPI,Depends,HTTPException
from fastapi.responses import JSONResponse
from Backend.security.identity import signed_identity,current_identity,Identity
from Backend.repositories.saved_trips import get_saved_repository,digest,StorageUnavailable
from Backend.repositories.manual_bookings import BookingRepository
from Backend.api import real_plans,real_trips,manual_bookings
from Backend.api.admin_quotes import references
from Backend.test_real_costing import record,request

MANIFEST=Path('.local/g5-live-qa.json')
NAMES=('supplier_quotes','real_plan_results','booking_reviews','booking_requests','booking_intents')

def prepare():
    if MANIFEST.exists():raise RuntimeError('Existing G5 QA manifest needs cleanup before another run.')
    accounts=json.loads(Path('.local/admin-browser-fixture.json').read_text())
    prefix='qa_g5_live_'+uuid4().hex
    manifest={'prefix':prefix,'uids':[a['uid'] for a in accounts],'planning':request().model_dump(mode='json')}
    MANIFEST.write_text(json.dumps(manifest),encoding='utf-8')
    actual=get_saved_repository().client;refs=references()
    for kind,amount,label in [('stay',10000,'Economy hotel'),('stay',20000,'Standard hotel'),('stay',30000,'Premium hotel'),('transport',10000,'Return transport')]:
        id,d=record(uuid4().hex,kind,amount)
        d['quote'].update(listing_id=next(r['id'] for r in refs if r['kind']==kind and r['destination']=='Hunza'),supplier='SYNTHETIC QA ONLY — '+label,
            supplier_terms='SYNTHETIC QA ONLY. Exact listed group, dates and services; no actual supplier booking.',
            payment_terms='SYNTHETIC QA ONLY. No advance payment required; no payment is performed.',
            cancellation_terms='SYNTHETIC QA ONLY. Cancellation requires recorded supplier acknowledgement; no real fees.',booking_terms_confirmed=True)
        actual.collection(prefix+'_supplier_quotes').document(id).set(d)
    print('Isolated G5 QA offers prepared; no production offers published.')

def cleanup():
    if not MANIFEST.exists():return
    m=json.loads(MANIFEST.read_text());prefix=m['prefix']
    if not prefix.startswith('qa_g5_live_') or len(prefix)!=43:raise RuntimeError('Unsafe QA cleanup target.')
    actual=get_saved_repository().client
    def remove(ref):
        for col in ref.collections():
            for doc in list(col.stream(timeout=20)):remove(doc.reference)
        ref.delete(timeout=10)
    for name in NAMES:
        for doc in list(actual.collection(prefix+'_'+name).stream(timeout=20)):remove(doc.reference)
    for uid in m['uids']:remove(actual.collection(prefix+'_owners').document(digest(uid)))
    MANIFEST.unlink();print('Only this run’s isolated G5 records removed.')

def application():
    m=json.loads(MANIFEST.read_text());actual=get_saved_repository().client;prefix=m['prefix']
    if not prefix.startswith('qa_g5_live_'):raise RuntimeError('Invalid isolated QA prefix.')
    class Isolated:
        def collection(self,name):
            if name not in NAMES:raise RuntimeError('Production collection access rejected by QA adapter.')
            return actual.collection(prefix+'_'+name)
        def transaction(self,**kw):return actual.transaction(**kw)
    db=Isolated();repo=BookingRepository(db)
    real_plans.db=lambda:db
    manual_bookings.get_booking_repository=lambda:repo
    real_plans.collection=real_trips.collection=lambda uid:actual.collection(prefix+'_owners').document(digest(uid)).collection('trips')
    app=FastAPI(title='Isolated G5 QA — no supplier execution',docs_url=None,redoc_url=None)
    def qa_identity(identity:Annotated[Identity,Depends(current_identity)]):
        if identity.anonymous or identity.uid not in m['uids']:raise HTTPException(403,detail='Only this run’s disposable verified test identities are allowed.')
        return identity
    app.dependency_overrides[signed_identity]=qa_identity
    app.include_router(real_plans.router);app.include_router(real_trips.router);app.include_router(manual_bookings.router)
    @app.get('/health')
    def health():return {'status':'ready','isolated_qa':True}
    @app.exception_handler(StorageUnavailable)
    def unavailable(_,error):return JSONResponse(status_code=503,content={'detail':'Isolated QA storage unavailable.'})
    return app

if __name__=='__main__':
    if sys.argv[1]=='prepare':prepare()
    elif sys.argv[1]=='cleanup':cleanup()
    elif sys.argv[1]=='serve':
        import uvicorn
        uvicorn.run(application(),host='127.0.0.1',port=8002,access_log=False)
