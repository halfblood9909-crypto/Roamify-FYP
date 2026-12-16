"""Actual Firestore transactions in an isolated QA collection, never real quotes."""
import json
from uuid import uuid4
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from Backend.main import app
from Backend.test_admin_quotes import fixture
from Backend.api.admin_quotes import admin_identity,references
from Backend.security.identity import signed_identity,Identity
from Backend.repositories.saved_trips import get_saved_repository

def main():
    actual=get_saved_repository().client;namespace='qa_supplier_quotes_'+uuid4().hex;created=[]
    class Isolated:
        def collection(self,name):
            assert name=='supplier_quotes'
            return actual.collection(namespace)
        def transaction(self,**kw):return actual.transaction(**kw)
    app.dependency_overrides[admin_identity]=lambda:Identity(uid='isolated-qa-admin',anonymous=False)
    app.dependency_overrides[signed_identity]=lambda:Identity(uid='isolated-qa-admin',anonymous=False)
    try:
        with patch('Backend.api.admin_quotes.db',return_value=Isolated()),patch('Backend.api.manual_quote_lookup.db',return_value=Isolated()):
            c=TestClient(app);q=fixture();q['listing_id']=next(r['id'] for r in references() if r['kind']=='stay' and r['destination']=='Hunza')
            h={'Idempotency-Key':'isolated-admin-check-123456'}
            draft=q|{'pricing':{'display_amount_minor':None}}
            r=c.post('/api/admin/quotes',json=draft,headers=h);assert r.status_code==201,r.text;d=r.json();created.append(d['id']);assert d['total_minor'] is None
            assert c.post('/api/admin/quotes',json=draft,headers=h).json()['id']==d['id']
            assert c.post('/api/admin/quotes',json=q,headers=h).status_code==409
            path='/api/admin/quotes/'+d['id']
            assert c.post(path+'/review',json={'expected_revision':1,'action':'publish','attestation':True}).status_code==422
            r=c.post(path+'/edit',json={'expected_revision':1,'quote':q});assert r.status_code==200,r.text
            r=c.post(path+'/review',json={'expected_revision':2,'action':'publish','attestation':True});assert r.status_code==200,r.text;assert r.json()['total_minor']==10500
            body={**{k:q[k] for k in ('destination','category','listing_id','start_date','end_date','people','rooms','room_type')},'visitor_category':'domestic','adults_only_confirmed':True}
            r=c.post('/api/real/supplier-quotes/match',json=body);assert r.status_code==200,r.text;assert len(r.json()['items'])==1;assert r.json()['total'] is None
            assert c.post(path+'/edit',json={'expected_revision':1,'quote':q}).status_code==409
            r=c.post(path+'/edit',json={'expected_revision':3,'quote':q});assert r.json()['status']=='draft'
            assert not c.post('/api/real/supplier-quotes/match',json=body).json()['items']
            assert c.post(path+'/review',json={'expected_revision':4,'action':'publish','attestation':True}).status_code==200
            r=c.post(path+'/review',json={'expected_revision':5,'action':'revoke','reason':'Synthetic isolated acceptance test completed.'});assert r.status_code==200,r.text
            assert not c.post('/api/real/supplier-quotes/match',json=body).json()['items']
            history=c.get(path+'/history').json()['items'];assert len(history)==6
            assert c.get('/api/admin/quotes').headers.get('Cache-Control')=='no-store'
            Path('Docs/admin-quote-transactions.json').write_text(json.dumps({'realFirestoreTransactions':True,'isolatedFromProductionQuotes':True,'unknownDraftRejectedForPublication':True,'idempotentCreate':True,'revisionConflictsRejected':True,'includedTaxNotDoubleCounted':True,'exactScopeMatch':True,'editUnpublishes':True,'revocationExcludesPrice':True,'auditRevisions':6},indent=2),encoding='utf-8')
            print('Isolated Firestore create/edit/publish/match/revoke, idempotency, conflicts and immutable audit passed.')
    finally:
        app.dependency_overrides.clear()
        assert namespace.startswith('qa_supplier_quotes_')
        for id in created:
            ref=actual.collection(namespace).document(id)
            for e in ref.collection('events').stream(timeout=10):e.reference.delete(timeout=5)
            ref.delete(timeout=5)
        print('Only isolated synthetic quote records removed; production registry unchanged.')

if __name__=='__main__':main()
