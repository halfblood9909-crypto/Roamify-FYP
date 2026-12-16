"""One controlled real-inbox acceptance check, isolated from Google accounts."""
import json,secrets,sys,re
from pathlib import Path
from datetime import datetime,timezone
import httpx
from firebase_admin import auth
from Backend.settings import get_settings
from Backend.security.identity import admin_app

PRIVATE=Path('.local/inbox-email-check.json')
REPORT=Path('Docs/firebase-inbox-check.json')

def main():
    s=get_settings();app=admin_app(s.firestore_project_id,'');operation=sys.argv[1]
    def persist(d):PRIVATE.write_text(json.dumps(d),encoding='utf-8')
    def send(kind,d):
        with httpx.Client(timeout=25,trust_env=False) as c:
            payload={'requestType':kind,'continueUrl':'http://localhost:3001/login'}
            if kind=='VERIFY_EMAIL':
                login=c.post('https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword',params={'key':s.firebase_web_api_key},json={'email':d['email'],'password':d['password'],'returnSecureToken':True})
                if not login.is_success:raise RuntimeError('Test-account login failed; no email sent.')
                payload['idToken']=login.json()['idToken']
            else:payload['email']=d['email']
            # Mark before network I/O: a timeout is not permission to send again.
            marker='verificationSend' if kind=='VERIFY_EMAIL' else 'resetSend'
            if marker in d:raise RuntimeError('A request was already attempted. Inspect status before retrying.')
            d[marker]={'attemptedAt':datetime.now(timezone.utc).isoformat(),'accepted':False};persist(d)
            response=c.post('https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode',params={'key':s.firebase_web_api_key},json=payload)
            error=re.match(r'^[A-Z_]+',str(response.json().get('error',{}).get('message','')))
            d[marker].update({'httpStatus':response.status_code,'accepted':response.is_success,'error':error.group() if error else None});persist(d)
            print(marker+': '+json.dumps(d[marker]))
    if operation=='prepare-send-verification':
        if PRIVATE.exists():raise RuntimeError('An inbox test already exists. Use status; no duplicate email sent.')
        email=sys.argv[2]
        if not re.fullmatch(r'[a-zA-Z0-9._-]+\+roamifytest[a-zA-Z0-9]+@gmail\.com',email):raise RuntimeError('Use an explicit isolated Gmail test alias.')
        try:auth.get_user_by_email(email,app=app)
        except auth.UserNotFoundError:pass
        else:raise RuntimeError('This alias already exists; existing account left unchanged.')
        password=secrets.token_urlsafe(32)+'9!aA'
        u=auth.create_user(email=email,password=password,email_verified=False,app=app)
        d={'uid':u.uid,'email':email,'password':password,'initialPasswordUpdatedAt':u._data.get('passwordUpdatedAt')};persist(d)
        send('VERIFY_EMAIL',d)
    else:
        d=json.loads(PRIVATE.read_text(encoding='utf-8'));u=auth.get_user(d['uid'],app=app)
        if u.email!=d['email'] or '+roamifytest' not in u.email or any(p.provider_id=='google.com' for p in u.provider_data):
            raise RuntimeError('Refusing to modify an existing Google account.')
        if operation in ('send-reset','resend-reset'):
            if not u.email_verified:raise RuntimeError('Verification is not complete; reset email not sent.')
            if operation=='resend-reset':
                previous=d.get('resetSend')
                if not previous:raise RuntimeError('No earlier reset request exists. Use send-reset.')
                elapsed=(datetime.now(timezone.utc)-datetime.fromisoformat(previous['attemptedAt'])).total_seconds()
                if elapsed<60:raise RuntimeError('Wait before requesting another reset email.')
                d.setdefault('resetSendHistory',[]).append(previous)
                d.pop('resetSend')
                d['userReportedResetLinkProblem']=True
            d.setdefault('beforeResetPasswordUpdatedAt',u._data.get('passwordUpdatedAt'))
            persist(d);send('PASSWORD_RESET',d)
        elif operation!='status':raise RuntimeError('Unsupported operation.')
    u=auth.get_user(d['uid'],app=app)
    r={'separateTestAccount':True,'verificationRequest':d.get('verificationSend'),'verifiedInFirebase':u.email_verified,
       'resetRequest':d.get('resetSend'),'passwordChangedAfterResetRequest':bool(d.get('beforeResetPasswordUpdatedAt') and float(u._data.get('passwordUpdatedAt',0))>float(d['beforeResetPasswordUpdatedAt'])),
       'verificationInboxReceiptUserConfirmed':d.get('verificationInboxReceiptUserConfirmed',False),
       'resetInboxReceiptUserConfirmed':d.get('resetInboxReceiptUserConfirmed',False),
       'inboxReceiptUserConfirmed':bool(d.get('verificationInboxReceiptUserConfirmed') and d.get('resetInboxReceiptUserConfirmed'))}
    REPORT.write_text(json.dumps(r,indent=2),encoding='utf-8');print(json.dumps(r,indent=2))

if __name__=='__main__':
    try:main()
    except Exception as e:
        # Never print HTTP exceptions containing query API keys or private fixtures.
        print(str(e) if isinstance(e,RuntimeError) else 'Inbox check could not complete ('+type(e).__name__+').')
        sys.exit(1)
