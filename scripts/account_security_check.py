"""Private fixtures for a disposable real-Firebase account; never prints links."""
from pathlib import Path
import json,secrets,sys
from firebase_admin import auth
from Backend.settings import get_settings
from Backend.security.identity import admin_app

def main():
    s=get_settings();app=admin_app(s.firestore_project_id,'')
    path=Path('.local/account-security-check.json')
    if sys.argv[1]=='prepare':
        if path.exists():raise RuntimeError('Clean the earlier acceptance fixture first.')
        email='roamify-security-check-'+secrets.token_hex(8)+'@example.test'
        password=secrets.token_urlsafe(24)+'9!aA'
        user=auth.create_user(email=email,password=password,email_verified=False,app=app)
        path.write_text(json.dumps({'uid':user.uid,'email':email,'password':password}),encoding='utf-8')
        data=json.loads(path.read_text())
        data['verifyLink']=auth.generate_email_verification_link(email,app=app)
        data['resetLink']=auth.generate_password_reset_link(email,app=app)
        path.write_text(json.dumps(data),encoding='utf-8');print('Private disposable account fixtures prepared.')
    elif sys.argv[1]=='cleanup':
        if not path.exists():return
        d=json.loads(path.read_text());u=auth.get_user(d['uid'],app=app)
        if u.email!=d['email'] or not u.email.startswith('roamify-security-check-') or not u.email.endswith('@example.test'):
            raise RuntimeError('Refusing cleanup outside the disposable account.')
        auth.delete_user(u.uid,app=app);path.unlink();print('Disposable security account and private action links removed.')

if __name__=='__main__':main()
