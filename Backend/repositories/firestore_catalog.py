"""Immutable small-catalog bundles with transactional active-revision publication."""
import json
import re
from google.cloud import firestore
from google.auth.credentials import AnonymousCredentials
from Backend.repositories.catalog_snapshot import Catalog
from Backend.repositories.catalog_repository import CatalogUnavailable


class RevisionConflict(ValueError):
    pass


class FirestoreCatalogRepository:
    def __init__(self, project, database='(default)', emulator_host='', client=None):
        # google-cloud-firestore consumes FIRESTORE_EMULATOR_HOST itself.
        # Settings validation restricts that environment to loopback/demo projects.
        self.client = client or firestore.Client(project=project, database=database,
                            credentials=AnonymousCredentials() if emulator_host else None)
        self.active = self.client.collection('catalog_state').document('active')

    def snapshot(self, revision=None):
        try:
            if revision is None:
                state = self.active.get(retry=None, timeout=5).to_dict() or {}
                revision = state.get('revision')
            if not isinstance(revision, str) or not re.fullmatch(r'[a-f0-9]{16}', revision):
                raise ValueError('No published catalog.')
            data = self.client.collection('catalog_revisions').document(revision).get(retry=None, timeout=5).to_dict()
            if not data or data.get('schema_version') != 1:
                raise ValueError('Missing catalog revision.')
            snapshot = Catalog(data['records'])
            if snapshot.revision != revision:
                raise ValueError('Catalog content hash mismatch.')
            return snapshot
        except Exception:
            raise CatalogUnavailable('Firestore catalog is unavailable or invalid.') from None

    def publish(self, records, expected_revision=None):
        # Validate the entire batch before any write or pointer change.
        snapshot = Catalog(records)
        normalized = snapshot.destinations()
        if len(json.dumps(normalized).encode('utf-8')) > 700_000:
            raise ValueError('Catalog bundle exceeds 700 KB; use a partitioned revision importer.')
        revision_ref = self.client.collection('catalog_revisions').document(snapshot.revision)

        @firestore.transactional
        def commit(transaction):
            state = self.active.get(transaction=transaction).to_dict() or {}
            existing = revision_ref.get(transaction=transaction).to_dict()
            current = state.get('revision')
            if current != expected_revision:
                # An exact retry of an already-published batch is harmless.
                if current == snapshot.revision and existing and existing.get('records') == normalized:
                    return snapshot.revision
                raise RevisionConflict('Active catalog changed; inspect it before publishing again.')
            if existing:
                if existing.get('records') != normalized or existing.get('schema_version') != 1:
                    raise ValueError('Immutable revision content conflict.')
            else:
                transaction.create(revision_ref, {'schema_version': 1, 'records': normalized,
                                                  'created_at': firestore.SERVER_TIMESTAMP})
            transaction.set(self.active, {'revision': snapshot.revision, 'updated_at': firestore.SERVER_TIMESTAMP})
            return snapshot.revision

        return commit(self.client.transaction(max_attempts=3))
