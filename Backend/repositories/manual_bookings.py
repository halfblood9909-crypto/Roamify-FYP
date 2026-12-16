"""Immutable quote approvals and audited manual booking requests. No supplier sends/payments."""
from datetime import timedelta
import copy,json,random,time
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from google.api_core.exceptions import Aborted
from fastapi import HTTPException
from Backend.repositories.saved_trips import get_saved_repository,digest,now
from Backend.api.real_plans import fence
from Backend.services.manual_booking import (hash_review,validate_snapshot,intent_key,NOTICES,POLICY_VERSION,aggregate_request,LABELS,TERMINAL,confirmation_allowed)
from Backend.schemas.supplier_quote import timestamp

class BookingRepository:
    def __init__(self,client):self.client=client
    def reviews(self,id):return self.client.collection('booking_reviews').document(id)
    def requests(self,id):return self.client.collection('booking_requests').document(id)
    def transaction(self,fn):
        for attempt in range(4):
            try:return firestore.transactional(fn)(self.client.transaction(max_attempts=1))
            except (Aborted,ValueError) as e:
                if not isinstance(e,Aborted) and not isinstance(e.__cause__,Aborted):raise
                if attempt==3:raise
                time.sleep(random.uniform(.05,.2)*(attempt+1))

    def owned(self,d,uid):
        if not d or d['owner_uid']!=uid:raise HTTPException(404,detail='Booking record not found.')
        return d

    def event(self,tx,ref,d,kind,uid,public_note='',component_id=None,private=None):
        event={'revision':d['revision'],'at':now().isoformat(),'kind':kind,'actor_uid':uid,'public_note':public_note,'component_id':component_id}
        if private:event['private']=private
        # Reverse revision IDs give newest-first history using the default name index.
        tx.create(ref.collection('events').document(str(1000001-d['revision']).zfill(8)),event)

    def fresh(self,tx,d):
        if hash_review(d['request'],d['plan'])!=d['review_hash']:return False,['The recorded review changed; obtain a new quote review.']
        try:
            records=fence(self.client,tx,d['plan']['components'])
            missing=validate_snapshot(d['request'],d['plan'],records)
            return True,missing
        except (HTTPException,ValueError):return False,['A quote expired, changed or was revoked. Compare current quotes and approve a fresh review.']

    def review_view(self,id,d,valid,missing):
        state=d['state'] if valid else 'needs_requote'
        if valid and missing:state='needs_information'
        return {'id':id,'revision':d['revision'],'state':state,'review_hash':d['review_hash'],'policy_version':d['policy_version'],
            'request':d['request'],'plan':d['plan'],'notices':d['notices'],'created_at':d['created_at'].isoformat(),
            'approved_at':d['approved_at'].isoformat() if d.get('approved_at') else None,'request_id':d.get('request_id'),
            'quote_valid':valid,'missing':missing,'can_approve':valid and not missing and d['state']=='awaiting_approval',
            'can_submit':valid and not missing and d['state']=='approved','payment_state':'not_collected'}

    def create_review(self,uid,key,body):
        ref=self.reviews(digest([uid,'quote-review',key])[:32]);source=self.client.collection('real_plan_results').document(body.result_set_id)
        input_hash=digest(body.model_dump())
        def commit(tx):
            old=ref.get(transaction=tx).to_dict();canonical=source.get(transaction=tx).to_dict()
            if old:
                self.owned(old,uid)
                if old['input_hash']!=input_hash:raise HTTPException(409,detail='Review retry key belongs to a different selection.')
                valid,missing=self.fresh(tx,old);return self.review_view(ref.id,old,valid,missing)
            self.owned(canonical,uid)
            result=canonical['result'];plan=next((p for p in result['plans'] if p['tier']==body.tier),None)
            if not plan or plan['status']!='available':raise HTTPException(422,detail='A complete verified quoted plan is required; unknown prices cannot be approved.')
            records=fence(self.client,tx,plan['components']);missing=validate_snapshot(result['request'],plan,records)
            d={'owner_uid':uid,'input_hash':input_hash,'result_set_id':body.result_set_id,'request':result['request'],'plan':plan,
                'review_hash':hash_review(result['request'],plan),'policy_version':POLICY_VERSION,'notices':NOTICES,
                'revision':1,'state':'needs_information' if missing else 'awaiting_approval','created_at':now()}
            if len(json.dumps(d,default=str).encode())>850000:raise HTTPException(422,detail='Quote review is too large.')
            tx.create(ref,d);self.event(tx,ref,d,'review_created',uid)
            return self.review_view(ref.id,d,True,missing)
        return self.transaction(commit)

    def get_review(self,uid,id):
        def read(tx):
            d=self.owned(self.reviews(id).get(transaction=tx).to_dict(),uid);valid,missing=self.fresh(tx,d)
            return self.review_view(id,d,valid,missing)
        return self.transaction(read)

    def invalidate(self,tx,ref,d,uid):
        if d['state']!='needs_requote':
            d.update(state='needs_requote',revision=d['revision']+1,approval_invalidated_at=now())
            tx.set(ref,d);self.event(tx,ref,d,'approval_invalidated',uid,'Quote changed or expired. Fresh review and approval required.')
        return {'invalidated':True}

    def approve(self,uid,id,body):
        if not (body.scope_and_total_accepted and body.supplier_terms_read and body.manual_request_understood):raise HTTPException(422,detail='Read and explicitly accept scope, amount, supplier terms and the manual-request notice.')
        ref=self.reviews(id)
        def commit(tx):
            d=self.owned(ref.get(transaction=tx).to_dict(),uid)
            if body.review_hash!=d['review_hash']:raise HTTPException(409,detail='Review version changed. Reopen the exact quote before approving.')
            valid,missing=self.fresh(tx,d)
            if not valid:return self.invalidate(tx,ref,d,uid)
            if missing:raise HTTPException(422,detail='Supplier booking/payment/cancellation terms are incomplete. Approval is blocked.')
            if d.get('approved_hash')==body.review_hash and d['state'] in ('approved','submitted'):return self.review_view(id,d,valid,missing)
            if body.expected_revision!=d['revision'] or d['state']!='awaiting_approval':raise HTTPException(409,detail='Review changed or is not approvable. Reopen it.')
            d.update(state='approved',revision=d['revision']+1,approved_hash=body.review_hash,approved_at=now(),approved_by=uid)
            tx.set(ref,d);self.event(tx,ref,d,'quote_approved',uid,'Customer approved this exact quote version. No reservation or payment was made.')
            return self.review_view(id,d,True,[])
        result=self.transaction(commit)
        if result.get('invalidated'):raise HTTPException(409,detail='Quote changed or expired. Approval was invalidated; compare and approve a fresh quote.')
        return result

    def submit(self,uid,id,body):
        ref=self.reviews(id);target=self.requests(digest(['manual-request',id])[:32])
        def commit(tx):
            d=self.owned(ref.get(transaction=tx).to_dict(),uid)
            if body.review_hash!=d['review_hash'] or d.get('approved_hash')!=body.review_hash:raise HTTPException(409,detail='Approve the exact reviewed quote before submitting.')
            old=target.get(transaction=tx).to_dict()
            gate=self.client.collection('booking_intents').document(intent_key(uid,d['request']))
            pointer=gate.get(transaction=tx).to_dict()
            active=self.requests(pointer['request_id']).get(transaction=tx).to_dict() if pointer else None
            if old:return {'id':target.id,'state':self.owned(old,uid)['state']}
            if body.expected_revision!=d['revision'] or d['state']!='approved':raise HTTPException(409,detail='The reviewed approval is no longer current.')
            valid,missing=self.fresh(tx,d)
            if not valid:return self.invalidate(tx,ref,d,uid)
            if missing:raise HTTPException(422,detail='Complete supplier terms are required before requesting a reservation.')
            if active and active['state'] not in TERMINAL:raise HTTPException(409,detail={'code':'BOOKING_REQUEST_ACTIVE','request_id':pointer['request_id'],'message':'An existing request for this trip scope needs resolution before another is submitted.'})
            t=now();request={'owner_uid':uid,'review_id':id,'review_hash':d['review_hash'],'approved_at':d['approved_at'],
                'request':d['request'],'plan':d['plan'],'state':'submitted','revision':1,'created_at':t,'updated_at':t,
                'payment_state':'not_collected','components':[{'component_id':c['quote_id'],'supplier':c['supplier'],'category':c['category'],
                    'status':'pending','supplier_reference':None,'observed_at':None} for c in d['plan']['components']]}
            tx.create(target,request);tx.set(gate,{'request_id':target.id,'owner_uid':uid})
            d.update(state='submitted',revision=d['revision']+1,request_id=target.id)
            tx.set(ref,d);self.event(tx,ref,d,'request_submitted',uid)
            self.event(tx,target,request,'request_received',uid,'Manual request received. No supplier reservation or payment is confirmed.')
            return {'id':target.id,'state':'submitted'}
        result=self.transaction(commit)
        if result.get('invalidated'):raise HTTPException(409,detail='Quote changed or expired. Fresh review and approval are required.')
        return result

    def request_view(self,id,d,valid=True,missing=None,detail=True):
        state=aggregate_request(d,valid and not missing) if detail else d['state']
        out={'id':id,'state':state,'status_label':LABELS[state],'revision':d['revision'],'trip':d['request']['trip'],
            'tier':d['plan']['tier'],'approved_total_minor':d['plan']['total_minor'],'currency':'PKR',
            'created_at':d['created_at'].isoformat(),'updated_at':d['updated_at'].isoformat(),'payment_state':'not_collected',
            'all_supplier_confirmations_recorded':state=='supplier_confirmed','quote_valid':valid if detail else None,'missing':missing or []}
        if detail:out.update(request=d['request'],plan=d['plan'],review_id=d['review_id'],review_hash=d['review_hash'],components=d['components'],
            approved_at=d['approved_at'].isoformat(),cancel_requested_at=d['cancel_requested_at'].isoformat() if d.get('cancel_requested_at') else None)
        return out

    def get_request(self,uid,id,admin=False):
        def read(tx):
            d=self.requests(id).get(transaction=tx).to_dict()
            if not d:raise HTTPException(404,detail='Booking request not found.')
            if not admin:self.owned(d,uid)
            valid,missing=self.fresh(tx,d)
            return self.request_view(id,d,valid,missing)
        return self.transaction(read)

    def list_requests(self,uid,cursor=None,admin=False):
        rows=self.client.collection('booking_requests');query=rows.order_by('__name__')
        if not admin:query=query.where(filter=FieldFilter('owner_uid','==',uid))
        if cursor:
            start=rows.document(cursor).get(timeout=5)
            if not start.exists or (not admin and start.to_dict()['owner_uid']!=uid):raise HTTPException(400,detail='Refresh the request list.')
            query=query.start_after(start)
        docs=list(query.limit(21).stream(timeout=10))
        return {'items':[self.request_view(d.id,d.to_dict(),detail=False) for d in docs[:20]],'next_cursor':docs[19].id if len(docs)>20 else None}

    def events(self,uid,id,admin=False):
        d=self.requests(id).get(timeout=5).to_dict()
        if not d:raise HTTPException(404,detail='Booking request not found.')
        if not admin:self.owned(d,uid)
        docs=list(self.requests(id).collection('events').order_by('__name__').limit(51).stream(timeout=10))
        keys=('revision','at','kind','public_note','component_id')
        return {'items':[v.to_dict() if admin else {k:v.to_dict().get(k) for k in keys} for v in docs[:50]],'older_events_available':len(docs)>50}

    def withdraw(self,uid,id,body):
        ref=self.requests(id)
        def commit(tx):
            d=self.owned(ref.get(transaction=tx).to_dict(),uid)
            if d.get('cancel_requested_at') or d['state'] in TERMINAL:
                valid,missing=self.fresh(tx,d);return self.request_view(id,d,valid,missing)
            if body.expected_revision!=d['revision']:raise HTTPException(409,detail='Request changed. Reload before requesting cancellation.')
            d['cancel_requested_at']=now()
            for c in d['components']:
                if c['status']=='pending':c['status']='cancelled'
            d.update(state=aggregate_request(d),revision=d['revision']+1,updated_at=now())
            tx.set(ref,d);self.event(tx,ref,d,'cancellation_requested',uid,'Customer requested withdrawal. Contacted/confirmed services need actual supplier cancellation responses.')
            return self.request_view(id,d)
        return self.transaction(commit)

    def record_supplier(self,uid,id,body):
        ref=self.requests(id);command_hash=digest([uid,body.model_dump()])
        def commit(tx):
            d=ref.get(transaction=tx).to_dict()
            if not d:raise HTTPException(404,detail='Booking request not found.')
            if d.get('last_command_hash')==command_hash:
                valid,missing=self.fresh(tx,d);return self.request_view(id,d,valid,missing)
            if d['revision']!=body.expected_revision or d['review_hash']!=body.review_hash:raise HTTPException(409,detail='Request or approval version changed. Reload before recording supplier facts.')
            if d['state'] in TERMINAL:raise HTTPException(409,detail='This request is already closed.')
            c=next((v for v in d['components'] if v['component_id']==body.component_id),None)
            if not c:raise HTTPException(422,detail='Choose a supplier component in the approved request.')
            if not body.actual_supplier_response or not body.supplier_reference.strip() or len(body.evidence.strip())<30:raise HTTPException(422,detail='Actual supplier contact/response, reference and substantive evidence are required.')
            observed=timestamp(body.observed_at)
            if observed>now()+timedelta(minutes=2) or observed<d['created_at']-timedelta(minutes=2):raise HTTPException(422,detail='Record an actual response time within this request history, not a future timestamp.')
            if d.get('cancel_requested_at') and body.action not in ('cancelled','unavailable'):raise HTTPException(409,detail='Cancellation is pending. Do not create or confirm new reservations.')
            if c['status'] in ('cancelled','unavailable'):raise HTTPException(409,detail='This supplier component is closed; obtain a new reviewed offer.')
            if body.action=='confirmed' and not confirmation_allowed(body):raise HTTPException(422,detail='Availability or a payment-pending promise is not a final reservation. Confirm exact approved terms and every supplier condition with actual evidence.')
            if c['status']=='confirmed' and body.action not in ('cancelled',):raise HTTPException(409,detail='An existing reservation requires actual cancellation/reconciliation; do not overwrite it.')
            valid,missing=self.fresh(tx,d)
            status=body.action
            if body.action=='confirmed' and (not valid or missing):status='requires_review'
            c.update(status=status,supplier_reference=body.supplier_reference,observed_at=body.observed_at)
            d.update(revision=d['revision']+1,updated_at=now(),last_command_hash=command_hash)
            d['state']=aggregate_request(d,valid and not missing)
            tx.set(ref,d)
            note=body.public_note or ('Supplier response requires fresh quote review; no new confirmation is accepted.' if status=='requires_review' else '')
            self.event(tx,ref,d,'supplier_'+status,uid,note,body.component_id,body.model_dump())
            return self.request_view(id,d,valid,missing)
        return self.transaction(commit)

def get_booking_repository():return BookingRepository(get_saved_repository().client)
