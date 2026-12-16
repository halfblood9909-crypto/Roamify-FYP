"""Server-authorized, revisioned quote review and audit trail."""
from datetime import datetime,timezone
from typing import Annotated,Literal
from uuid import uuid4
from fastapi import APIRouter,Depends,HTTPException,Header,Query
from pydantic import Field
from google.cloud import firestore
from Backend.security.identity import signed_identity,Identity
from Backend.repositories.saved_trips import get_saved_repository,digest,StorageUnavailable
from Backend.schemas.trip import Contract
from Backend.schemas.admin_quote import AdminQuoteDraft
from Backend.schemas.supplier_quote import timestamp
from Backend.api.real_product import real_catalog

router=APIRouter(prefix='/api/admin',tags=['supplier quote administration'])
def db():return get_saved_repository().client
def admin_identity(identity:Annotated[Identity,Depends(signed_identity)]):
    try:role=db().collection('admin_roles').document(digest(identity.uid)).get(timeout=5).to_dict()
    except Exception:raise HTTPException(503,detail='Admin authorization is temporarily unavailable.') from None
    if not role or role.get('enabled') is not True or role.get('uid')!=identity.uid:raise HTTPException(403,detail='Administrator access required.')
    return identity

def safe(fn):
    try:return fn()
    except HTTPException:raise
    except Exception:raise StorageUnavailable('Quote storage unavailable.') from None

def references():
    rows=[dict(r,destination=d['name']) for d in real_catalog() for r in d['records']]
    # Service types, not invented suppliers. The administrator supplies the actual
    # company, confirmation and evidence when quoting these previously missing costs.
    for d in real_catalog():
        for kind,label in [('meal','Supplier-confirmed full-trip meals'),('transfer','Supplier-confirmed full-trip local transfers')]:
            rows.append({'id':d['name'].lower()+'-supplier-'+kind,'name':label,'kind':kind,'destination':d['name']})
    return rows
def validate_reference(body):
    if not any(r['id']==body.listing_id and r['kind']==body.category and r['destination']==body.destination for r in references()):
        raise HTTPException(422,detail='Choose a reviewed supplier reference matching category and destination.')
    activities={r['id'] for r in references() if r['kind']=='activity' and r['destination']==body.destination}
    if not set(body.covered_activity_ids)<=activities:raise HTTPException(422,detail='Package activity IDs must be reviewed references in this destination.')

def envelope(id,d):
    effective=d['status']
    deadline=AdminQuoteDraft.model_validate(d['quote']).effective_until()
    if effective=='published' and deadline and timestamp(deadline)<=datetime.now(timezone.utc):effective='expired'
    return {'id':id,'revision':d['revision'],'status':effective,'quote':d['quote'],
        'total_minor':d.get('total_minor') if effective=='published' else None,
        'updated_at':d['updated_at'].isoformat(),'evidence_sha256':d.get('evidence_sha256'),'effective_until':deadline,
        'verified_by_admin':bool(d.get('reviewed_by')),'revoke_reason':d.get('revoke_reason')}

class Edit(Contract):
    expected_revision:Annotated[int,Field(ge=1)]
    quote:AdminQuoteDraft
class Review(Contract):
    expected_revision:Annotated[int,Field(ge=1)]
    action:Literal['publish','revoke']
    attestation:bool=False
    reason:Annotated[str,Field(max_length=1000)]=''

@router.get('/me')
def me(identity:Annotated[Identity,Depends(admin_identity)]):return {'admin':True}
@router.get('/references')
def refs(identity:Annotated[Identity,Depends(admin_identity)]):return {'items':references()}

@router.post('/quotes',status_code=201)
def create(body:AdminQuoteDraft,identity:Annotated[Identity,Depends(admin_identity)],
    key:Annotated[str,Header(alias='Idempotency-Key',pattern=r'^[a-zA-Z0-9_-]{16,128}$')]):
    validate_reference(body)
    def operation():
        client=db();ref=client.collection('supplier_quotes').document(digest([identity.uid,key])[:32]);data=body.model_dump()
        @firestore.transactional
        def commit(tx):
            old=ref.get(transaction=tx).to_dict()
            if old:
                if old['create_hash']!=digest(data):raise HTTPException(409,detail='Retry key belongs to a different quote.')
                return envelope(ref.id,old)
            d={'quote':data,'create_hash':digest(data),'revision':1,'status':'draft','created_by':identity.uid,'updated_at':datetime.now(timezone.utc),'total_minor':None}
            tx.create(ref,d);tx.create(ref.collection('events').document('1'),{'action':'create','actor':identity.uid,'snapshot':d})
            return envelope(ref.id,d)
        return commit(client.transaction(max_attempts=3))
    return safe(operation)

@router.get('/quotes')
def listing(identity:Annotated[Identity,Depends(admin_identity)],cursor:Annotated[str|None,Query(pattern=r'^[a-f0-9]{32}$')]=None):
    def operation():
        c=db().collection('supplier_quotes');q=c.order_by('__name__')
        if cursor:
            s=c.document(cursor).get(timeout=5)
            if not s.exists:raise HTTPException(400,detail='Refresh the quote list.')
            q=q.start_after(s)
        docs=list(q.limit(21).stream(timeout=10))
        return {'items':[envelope(d.id,d.to_dict()) for d in docs[:20]],'next_cursor':docs[19].id if len(docs)>20 else None}
    return safe(operation)

def mutate(id,identity,revision,transform,action):
    def operation():
        client=db();ref=client.collection('supplier_quotes').document(id)
        @firestore.transactional
        def commit(tx):
            old=ref.get(transaction=tx).to_dict()
            if not old:raise HTTPException(404,detail='Quote not found.')
            if old['revision']!=revision:raise HTTPException(409,detail='Quote changed. Reload before reviewing or editing.')
            d=transform(dict(old));d.update(revision=revision+1,updated_at=datetime.now(timezone.utc))
            tx.set(ref,d);tx.create(ref.collection('events').document(str(revision+1)),{'action':action,'actor':identity.uid,'snapshot':d})
            return envelope(id,d)
        return commit(client.transaction(max_attempts=3))
    return safe(operation)

@router.post('/quotes/{id}/edit')
def edit(id:Annotated[str,Field(pattern=r'^[a-f0-9]{32}$')],body:Edit,identity:Annotated[Identity,Depends(admin_identity)]):
    validate_reference(body.quote)
    def change(d):
        d.update(quote=body.quote.model_dump(),status='draft',total_minor=None,reviewed_by=None,evidence_sha256=None,revoke_reason=None)
        return d
    return mutate(id,identity,body.expected_revision,change,'edit')

@router.post('/quotes/{id}/review')
def review(id:Annotated[str,Field(pattern=r'^[a-f0-9]{32}$')],body:Review,identity:Annotated[Identity,Depends(admin_identity)]):
    def change(d):
        if body.action=='publish':
            if not body.attestation:raise HTTPException(422,detail='Confirm that the actual supplier quote and full group scope were checked.')
            q=AdminQuoteDraft.model_validate(d['quote']);validate_reference(q)
            try:total=q.reviewed_total()
            except ValueError as e:raise HTTPException(422,detail=str(e)) from None
            d.update(status='published',total_minor=total,reviewed_by=identity.uid,evidence_sha256=digest(q.evidence),revoke_reason=None)
        else:
            if len(body.reason.strip())<10:raise HTTPException(422,detail='Provide a meaningful revocation reason.')
            d.update(status='revoked',total_minor=None,revoke_reason=body.reason)
        return d
    return mutate(id,identity,body.expected_revision,change,body.action)

@router.get('/quotes/{id}/history')
def history(id:Annotated[str,Field(pattern=r'^[a-f0-9]{32}$')],identity:Annotated[Identity,Depends(admin_identity)]):
    def operation():
        ref=db().collection('supplier_quotes').document(id)
        if not ref.get(timeout=5).exists:raise HTTPException(404,detail='Quote not found.')
        docs=list(ref.collection('events').order_by('snapshot.revision',direction=firestore.Query.DESCENDING).limit(20).stream(timeout=10))
        return {'items':[{'action':v.to_dict()['action'],**envelope(id,v.to_dict()['snapshot'])} for v in docs]}
    return safe(operation)
