import unittest
from unittest.mock import patch
from Backend.test_fixtures import unavailable_forecast, SAMPLE_GENERATION
from pydantic import ValidationError
from Backend.catalog import catalog
from Backend.main import create_plan, TripRequest, today_in_pakistan
from datetime import timedelta


class CatalogTests(unittest.TestCase):
    def setUp(self):
        weather = patch('Backend.services.planning.forecast', side_effect=unavailable_forecast)
        weather.start()
        self.addCleanup(weather.stop)
        ai = patch('Backend.services.planning.arrange', return_value=(None, SAMPLE_GENERATION))
        ai.start()
        self.addCleanup(ai.stop)
        self.destination = catalog.destination('Hunza')
        self.selection = dict(stay_id='hunza-stay-01', transport_id='hunza-transport-01', activity_ids=['hunza-activity-01'] * 3)

    def test_rejects_invented_and_cross_destination_records(self):
        for change in ({'stay_id': 'invented'}, {'transport_id': 'lahore-transport-01'}, {'activity_ids': ['lahore-activity-01'] * 3}, {'activity_ids': []}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                catalog.resolve('Hunza', self.selection | change, 3)

    def test_rejects_model_prices_and_extra_fields(self):
        for field in ('price', 'total', 'nightly_price'):
            with self.subTest(field=field), self.assertRaises(ValidationError):
                catalog.resolve('Hunza', self.selection | {field: 1}, 3)

    def test_snapshot_cannot_be_mutated_by_callers(self):
        records = catalog.destinations()
        records[0]['hotel']['nightly_price'] = 1
        self.assertEqual(catalog.destination('Hunza')['hotel']['nightly_price'], 6500)

    def test_results_have_traceable_records_and_unchanged_totals(self):
        start = today_in_pakistan() + timedelta(days=1)
        for destination in catalog.destinations():
            plan = create_plan(TripRequest(destination=destination['name'], start_date=start, end_date=start + timedelta(days=2), people=3, budget=80000))
            self.assertEqual(plan['catalog_revision'], catalog.revision)
            self.assertEqual(plan['amount_unit'], 'whole_rupees')
            self.assertEqual(plan['total'], sum(plan['costs'].values()))
            for record in [plan['hotel'], plan['transport'], *(d['activity'] for d in plan['days'])]:
                self.assertTrue(record['id'].startswith(destination['id'] + '-'))
                self.assertEqual(record['provenance']['source_type'], 'sample')
                self.assertEqual(record['provenance']['availability'], 'unverified')
