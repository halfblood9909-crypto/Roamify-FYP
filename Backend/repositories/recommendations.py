from Backend.repositories.saved_trips import now,digest,missing,StorageUnavailable


def set_ref(saved,id):return saved.client.collection('recommendation_sets').document(id)


def read_set(saved,uid,id):
    data=set_ref(saved,id).get(timeout=5).to_dict()
    if not data or data['owner_uid']!=uid or data['expires_at']<=now():raise missing()
    if digest({'content':data['content'],'children':data['children']})!=data['revision']:raise StorageUnavailable('Recommendation integrity check failed.')
    options=[]
    for row in data['children']:
        child=saved.get_result(uid,row['result_id'])
        if child['revision']!=row['revision'] or child['plan'].get('recommendation_tier')!=row['tier']:
            raise StorageUnavailable('Recommendation child mismatch.')
        options.append({'tier':row['tier'],**child})
    return {k:v for k,v in data['content'].items() if k!='options'}|{'recommendation_set_id':id,'revision':data['revision'],
        'created_at':data['created_at'].isoformat(),'expires_at':data['expires_at'].isoformat(),'options':options}


def cleanup_sets(saved,*,apply=False,limit=100):
    """Delete expired comparison containers only; saved/receipt children survive."""
    from google.cloud import firestore
    from google.cloud.firestore_v1.base_query import FieldFilter
    count=0
    for doc in saved.client.collection('recommendation_sets').where(filter=FieldFilter('expires_at','<=',now())).limit(limit).stream(timeout=5):
        @firestore.transactional
        def remove(tx):
            data=doc.reference.get(transaction=tx).to_dict()
            if not data or data['expires_at']>now():return False
            if apply:tx.delete(doc.reference)
            return True
        count+=bool(remove(saved.client.transaction(max_attempts=3)))
    return count
