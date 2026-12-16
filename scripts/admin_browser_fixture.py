"""Temporary verified test identities; no customer account modifications."""
from pathlib import Path
import json,secrets,sys
from firebase_admin import auth
from Backend.settings import get_settings
from Backend.security.identity import admin_app
from Backend.repositories.saved_trips import get_saved_repository,digest
P=Path('.local/admin-browser-fixture.json')
def main():
    s=get_settings();a=admin_app(s.firestore_project_id,'');db=get_saved_repository().client
    if sys.argv[1]=='prepare':
        if P.exists():raise RuntimeError('Clean existing fixture first.')
        data=[]
        for role in ['admin','regular']:
            email='roamify-admin-check-'+role+'-'+secrets.token_hex(6)+'@example.test';password=secrets.token_urlsafe(24)+'aA9!'
            u=auth.create_user(email=email,password=password,email_verified=True,app=a);data.append({'uid':u.uid,'email':email,'password':password,'role':role});P.write_text(json.dumps(data),encoding='utf-8')
            if role=='admin':db.collection('admin_roles').document(digest(u.uid)).set({'uid':u.uid,'enabled':True})
        print('Private browser fixtures prepared.')
    elif sys.argv[1]=='cleanup':
        if not P.exists():return
        from google.cloud.firestore_v1.base_query import FieldFilter
        for d in json.loads(P.read_text()):
            u=auth.get_user(d['uid'],app=a)
            if u.email!=d['email'] or not u.email.startswith('roamify-admin-check-') or not u.email.endswith('@example.test'):raise RuntimeError('Cleanup target is not a test account.')
            for q in db.collection('supplier_quotes').where(filter=FieldFilter('created_by','==',u.uid)).stream(timeout=10):
                if q.to_dict()['status']!='draft':raise RuntimeError('Refusing unexpected non-draft production quote cleanup.')
                for e in q.reference.collection('events').stream(timeout=10):e.reference.delete(timeout=5)
                q.reference.delete(timeout=5)
            for trip in db.collection('real_trip_owners').document(digest(u.uid)).collection('trips').stream(timeout=10):trip.reference.delete(timeout=5)
            # G4 shares the existing queue; remove only these test owners' jobs
            # and their private checkpoint trees, never another user's queue.
            def remove_tree(ref):
                for child_collection in ref.collections():
                    for child in list(child_collection.stream(timeout=20)):remove_tree(child.reference)
                ref.delete(timeout=5)
            for job in list(db.collection('plan_jobs').where(filter=FieldFilter('owner_uid','==',u.uid)).stream(timeout=20)):
                if job.to_dict().get('mode')!='agent_plan':raise RuntimeError('Unexpected non-agent test job; refusing cleanup.')
                remove_tree(job.reference)
            db.collection('job_admission').document(digest(['agent',u.uid])).delete(timeout=5)
            for name in ('real_agent_runs','real_plan_results'):
                for doc in db.collection(name).where(filter=FieldFilter('owner_uid','==',u.uid)).stream(timeout=10):doc.reference.delete(timeout=5)
            db.collection('admin_roles').document(digest(u.uid)).delete(timeout=5);auth.delete_user(u.uid,app=a)
        P.unlink();print('Temporary admin/regular identities, roles and only their unknown-price drafts removed.')
if __name__=='__main__':main()
