"""Operator-only role bootstrap. Browser users cannot grant administrator roles."""
import argparse
from datetime import datetime,timezone
from firebase_admin import auth
from Backend.settings import get_settings
from Backend.security.identity import admin_app
from Backend.repositories.saved_trips import get_saved_repository,digest

def main():
    p=argparse.ArgumentParser();p.add_argument('--email',required=True);p.add_argument('--action',choices=['grant','revoke'],required=True);args=p.parse_args()
    s=get_settings();u=auth.get_user_by_email(args.email,app=admin_app(s.firestore_project_id,s.firebase_auth_emulator_host))
    if args.action=='grant' and (u.disabled or not u.email_verified):raise RuntimeError('Only an enabled, verified account may be granted admin access.')
    ref=get_saved_repository().client.collection('admin_roles').document(digest(u.uid))
    ref.set({'uid':u.uid,'enabled':args.action=='grant','updated_at':datetime.now(timezone.utc)})
    print('Administrator role '+('granted.' if args.action=='grant' else 'revoked.'))

if __name__=='__main__':main()
