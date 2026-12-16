"""Catalog contract, API boundaries and pinned planning snapshots."""
from copy import deepcopy
from datetime import timedelta
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from Backend.main import app
from Backend.catalog import catalog, Catalog
from Backend.repositories.catalog_repository import JsonCatalogRepository, CatalogUnavailable
from Backend.import_catalog import validated_file
from Backend.settings import get_settings, ConfigurationError
from Backend.schemas.trip import TripRequest
from Backend.clock import today_in_pakistan
from Backend.services.planning import build_plan
from Backend.test_fixtures import unavailable_forecast, SAMPLE_GENERATION


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(os.environ, {'CATALOG_BACKEND': 'json', 'FIRESTORE_EMULATOR_HOST': '', 'SAVED_TRIPS_ENABLED':'false','FIREBASE_AUTH_EMULATOR_HOST':''})
        self.environment.start(); self.addCleanup(self.environment.stop)
        self.records = catalog.destinations()
        self.client = TestClient(app)

    def test_json_snapshot_is_detached_from_disk_and_callers(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'catalog.json'
            path.write_text(json.dumps(self.records), encoding='utf-8')
            repository = JsonCatalogRepository(path)
            first = repository.snapshot()
            old = first.destination('Hunza')['hotel']['nightly_price']
            changed = deepcopy(self.records); changed[0]['hotel']['nightly_price'] += 100
            path.write_text(json.dumps(changed), encoding='utf-8')
            second = repository.snapshot()
            self.assertNotEqual(first.revision, second.revision)
            self.assertEqual(first.destination('Hunza')['hotel']['nightly_price'], old)
            returned = first.destinations(); returned[0]['hotel']['nightly_price'] = 0
            self.assertEqual(first.destination('Hunza')['hotel']['nightly_price'], old)
            with self.assertRaises(CatalogUnavailable): repository.snapshot(first.revision)

    def test_import_rejects_bad_batch_before_publication(self):
        mutations = [lambda r: r.append(r[0]),
                     lambda r: r[0]['hotel'].update(room_capacity=0),
                     lambda r: r[0]['hotel']['provenance'].update(price_unit='person_visit'),
                     lambda r: r[0]['activities'][0].update(id='lahore-activity-99'),
                     lambda r: r[0]['hotel'].update(nightly_price=True),
                     lambda r: r.pop()]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'bad.json'
            for mutate in mutations:
                records = deepcopy(self.records); mutate(records)
                path.write_text(json.dumps(records), encoding='utf-8')
                with self.assertRaises((ValueError, TypeError)): validated_file(path)

    def test_explicit_storage_config_and_safe_unavailable_response(self):
        for change in ({'CATALOG_BACKEND':'typo'}, {'CATALOG_BACKEND':'firestore','FIRESTORE_PROJECT_ID':''},
                       {'FIRESTORE_PROJECT_ID':'production-project','FIRESTORE_EMULATOR_HOST':'127.0.0.1:8080'}):
            with patch.dict(os.environ, change), self.assertRaises(ConfigurationError): get_settings()
        with patch('Backend.catalog.get_catalog_repository') as factory:
            factory.return_value.snapshot.side_effect = CatalogUnavailable('private-sentinel')
            response = self.client.get('/api/v2/catalog/stays')
            self.assertEqual(response.status_code, 503)
            self.assertNotIn('private-sentinel', response.text)
            self.assertEqual(self.client.get('/api/health/ready').status_code, 503)
            self.assertEqual(self.client.get('/api/health/live').status_code, 200)

    def test_catalog_filters_pagination_and_cursor_scope(self):
        page = self.client.get('/api/v2/catalog/activities?destination_id=hunza&source_type=sample&limit=2').json()
        self.assertEqual(len(page['items']), 2)
        self.assertEqual(page['inventory_status'], 'sample')
        self.assertTrue(all(row['destination_id'] == 'hunza' for row in page['items']))
        query = {'destination_id':'hunza','source_type':'sample','limit':2,'cursor':page['next_cursor']}
        last = self.client.get('/api/v2/catalog/activities', params=query).json()
        self.assertEqual(len(last['items']), 2); self.assertIsNone(last['next_cursor'])
        self.assertNotEqual(page['items'][0]['record']['id'], last['items'][0]['record']['id'])
        self.assertEqual(self.client.get('/api/v2/catalog/stays', params=query).status_code, 422)
        for params in ({'destination_id':'unknown'}, {'limit':51}, {'limit':0}, {'cursor':'bad!'}, {'unexpected':'x'}):
            self.assertEqual(self.client.get('/api/v2/catalog/stays', params=params).status_code, 422)

    def test_changed_revision_invalidates_cursor_and_retains_v1_shape(self):
        page = self.client.get('/api/v2/catalog/stays?limit=1').json()
        records = deepcopy(self.records); records[0]['hotel']['nightly_price'] += 1
        with patch('Backend.api.catalog.catalog.snapshot', return_value=Catalog(records)):
            self.assertEqual(self.client.get('/api/v2/catalog/stays', params={'cursor':page['next_cursor']}).status_code, 409)
        legacy = self.client.get('/api/destinations').json()
        self.assertEqual(legacy, self.records)
        for kind in ('stays','transport','activities'):
            self.assertEqual(self.client.get('/api/v2/catalog/'+kind).status_code, 200)

    def test_one_snapshot_for_entire_generation_even_if_repository_changes(self):
        snapshot = Catalog(self.records)
        start = today_in_pakistan() + timedelta(days=1)
        trip = TripRequest(destination='Hunza', start_date=start, end_date=start+timedelta(days=2), people=3, budget=80000)
        with patch('Backend.services.planning.catalog.snapshot', return_value=snapshot) as read, \
             patch('Backend.services.planning.forecast', side_effect=unavailable_forecast), \
             patch('Backend.services.planning.arrange', return_value=(None, SAMPLE_GENERATION)):
            result = build_plan(trip)
        read.assert_called_once()
        self.assertEqual(result.catalog_revision, snapshot.revision)
        self.assertEqual(result.total, 71000)


@unittest.skipUnless(os.getenv('RUN_FIRESTORE_INTEGRATION')=='1', 'Run explicitly against the local Firestore emulator.')
class FirestoreIntegrationTests(unittest.TestCase):
    def setUp(self):
        from Backend.repositories.firestore_catalog import FirestoreCatalogRepository
        settings = get_settings()
        if not settings.firestore_project_id.startswith('demo-'):
            self.fail('Emulator tests require an isolated demo project.')
        self.repository = FirestoreCatalogRepository(settings.firestore_project_id, settings.firestore_database,
                                                     settings.firestore_emulator_host)
        # Isolated project per test run; do not delete existing data.
        self.records = JsonCatalogRepository(Path(__file__).resolve().parents[1]/'Data'/'destinations.json').snapshot().destinations()

    def test_publication_immutability_invalid_batch_and_compare_and_swap(self):
        from Backend.repositories.firestore_catalog import RevisionConflict
        revision = self.repository.publish(self.records)
        self.assertEqual(self.repository.publish(self.records), revision)
        first = self.repository.snapshot()
        changed = deepcopy(self.records); changed[0]['hotel']['nightly_price'] += 100
        with self.assertRaises(RevisionConflict): self.repository.publish(changed)
        bad = deepcopy(changed); bad[0]['hotel']['room_capacity'] = 0
        with self.assertRaises(ValueError): self.repository.publish(bad, revision)
        self.assertEqual(self.repository.snapshot().revision, revision)
        newer = self.repository.publish(changed, revision)
        self.assertNotEqual(newer, revision)
        self.assertEqual(self.repository.snapshot(revision).destinations(), first.destinations())
        self.assertEqual(self.repository.snapshot().revision, newer)
        # Same repository contract as JSON, now exercised over real emulator gRPC.
        self.assertEqual(first.destinations(), self.records)
        from Backend.repositories.catalog_repository import get_catalog_repository
        with patch.dict(os.environ, {'CATALOG_BACKEND':'firestore'}):
            self.assertEqual(get_catalog_repository().snapshot().revision, newer)
            with TestClient(app) as client:
                ready = client.get('/api/health/ready').json()
                self.assertEqual(ready['catalog_backend'], 'firestore')
                self.assertEqual(client.get('/api/destinations').status_code, 200)
                self.assertEqual(client.get('/api/v2/catalog/activities').status_code, 200)
