"""Delete only acceptance users recorded by verify_real_saved_trips.mjs."""
import json
from pathlib import Path
from firebase_admin import auth, firestore
from Backend.settings import get_settings
from Backend.security.identity import admin_app
from Backend.repositories.saved_trips import digest

def cleanup():
    path=Path('.local/saved-trips-check-users.json')
    if not path.exists():return
    s=get_settings();app=admin_app(s.firestore_project_id,'');db=firestore.client(app=app)
    for record in json.loads(path.read_text(encoding='utf-8')):
        try:user=auth.get_user(record['uid'],app=app)
        except auth.UserNotFoundError:continue
        if (user.email!=record['email'] or not user.email.startswith('roamify-saves-check-')
                or not user.email.endswith('@example.test')):
            raise RuntimeError('Refusing to clean an account outside acceptance-test scope.')
        for doc in db.collection('real_trip_owners').document(digest(user.uid)).collection('trips').stream(timeout=10):
            doc.reference.delete(timeout=5)
        auth.delete_user(user.uid,app=app)
    path.unlink()
    print('Temporary acceptance accounts and their trip records removed.')

if __name__=='__main__':cleanup()
