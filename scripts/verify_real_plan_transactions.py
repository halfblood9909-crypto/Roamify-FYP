"""Real Firestore priced-plan checks in isolated QA collections only."""
import json
from pathlib import Path
from datetime import datetime,timezone,timedelta
from uuid import uuid4
from unittest.mock import patch
from fastapi.testclient import TestClient
from Backend.main import app
from Backend.security.identity import signed_identity,Identity
from Backend.repositories.saved_trips import get_saved_repository,digest
from Backend.test_real_costing import record,request
from Backend.api.admin_quotes import references

def main():
    actual=get_saved_repository().client;prefix='qa_real_plans_'+uuid4().hex;ids=[];results=[];uid='qa-plan-owner'
    class Isolated:
        def collection(self,name):
            assert name in ('supplier_quotes','real_plan_results')
            return actual.collection(prefix+'_'+name)
        def transaction(self,**kw):return actual.transaction(**kw)
    isolated=Isolated()
    def saved(owner):return actual.collection(prefix+'_owners').document(digest(owner)).collection('trips')
    try:
        refs=references();stay=next(r['id'] for r in refs if r['kind']=='stay' and r['destination']=='Hunza');bus=next(r['id'] for r in refs if r['kind']=='transport' and r['destination']=='Hunza')
        rows=[record(uuid4().hex,base=price) for price in (10000,20000,30000)]+[record(uuid4().hex,'transport')]
        for id,d in rows:
            d['quote']['listing_id']=bus if d['quote']['category']=='transport' else stay
            # Changing reference is test setup, not a production supplier review.
            isolated.collection('supplier_quotes').document(id).set(d);ids.append(id)
        with patch('Backend.api.real_plans.db',return_value=isolated),patch('Backend.api.real_plans.collection',side_effect=saved),patch('Backend.api.real_trips.collection',side_effect=saved):
            app.dependency_overrides[signed_identity]=lambda:Identity(uid=uid,anonymous=False)
            c=TestClient(app);body=request().model_dump(mode='json');h={'Idempotency-Key':'real-plan-isolated-key-12345'}
            r=c.post('/api/real/plans',json=body,headers=h);assert r.status_code==200,r.text;d=r.json();id=d['result_set_id'];results.append(id)
            assert [p['total_minor'] for p in d['plans']]==[38000,48000,58000]
            Path('Docs/real-plan-ui-fixture.json').write_text(json.dumps(d,indent=2),encoding='utf-8')
            assert c.post('/api/real/plans',json=body,headers=h).json()['result_set_id']==id
            r=c.post('/api/real/plans/'+id+'/save',json={'tier':'economy'});assert r.status_code==201,r.text;saved_id=r.json()['id']
            assert c.post('/api/real/plans/'+id+'/save',json={'tier':'economy'}).json()['id']==saved_id
            opened=c.get('/api/real/saved-trips/'+saved_id).json();assert opened['kind']=='quoted_plan';assert opened['quote_status']=='current';assert opened['plan']['total_minor']==38000
            assert c.post('/api/real/plans/'+id+'/save',json={'tier':'premium','total_minor':1}).status_code==422
            app.dependency_overrides[signed_identity]=lambda:Identity(uid='other-qa-owner',anonymous=False)
            assert c.post('/api/real/plans/'+id+'/save',json={'tier':'premium'}).status_code==404
            assert c.get('/api/real/saved-trips/'+saved_id).status_code==404
            app.dependency_overrides[signed_identity]=lambda:Identity(uid=uid,anonymous=False)
            hotel=next(v for v in d['plans'][0]['components'] if v['category']=='stay')
            isolated.collection('supplier_quotes').document(hotel['quote_id']).update({'status':'revoked','revision':2})
            opened=c.get('/api/real/saved-trips/'+saved_id).json();assert opened['quote_status']=='expired_or_changed';assert opened['plan']['total_minor']==38000
            assert c.post('/api/real/plans',json=body,headers=h).status_code==409
            assert c.post('/api/real/plans/'+id+'/save',json={'tier':'premium'}).status_code==201
            isolated.collection('supplier_quotes').document(ids[-1]).update({'quote.valid_until':(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()})
            assert c.post('/api/real/plans/'+id+'/save',json={'tier':'standard'}).status_code==409
            Path('Docs/real-plan-transactions.json').write_text(json.dumps({'isolatedRealFirestore':True,'productionSyntheticQuotes':False,'threeCanonicalTotals':[38000,48000,58000],
                'idempotentCompareAndSave':True,'saveAndReopenQuotedPlan':True,'browserPricesRejected':True,'crossOwnerRejected':True,'revocationDetectedOnReopen':True,'savedHistoricalPricePreserved':True,'cachedStaleSetRejected':True,'expiredQuoteRejectedOnSave':True},indent=2),encoding='utf-8')
            print('Isolated canonical three-plan costing, save/reopen, idempotency, ownership and quote-revocation checks passed.')
    finally:
        app.dependency_overrides.clear()
        assert prefix.startswith('qa_real_plans_')
        for id in ids:isolated.collection('supplier_quotes').document(id).delete(timeout=5)
        for id in results:isolated.collection('real_plan_results').document(id).delete(timeout=5)
        for owner in [uid,'other-qa-owner']:
            for doc in saved(owner).stream(timeout=10):doc.reference.delete(timeout=5)
        print('Only isolated QA quotes, plan results and saved snapshots removed.')

if __name__=='__main__':main()
