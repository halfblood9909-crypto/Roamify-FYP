"""Run with: .venv/Scripts/python.exe -m unittest Backend.test_api"""
import unittest
from unittest.mock import patch
from Backend.test_fixtures import unavailable_forecast, SAMPLE_GENERATION
from datetime import date, timedelta
from fastapi.testclient import TestClient
from Backend.main import app


class PlannerTests(unittest.TestCase):
    def setUp(self):
        weather = patch('Backend.services.planning.forecast', side_effect=unavailable_forecast)
        weather.start()
        self.addCleanup(weather.stop)
        ai = patch('Backend.services.planning.arrange', return_value=(None, SAMPLE_GENERATION))
        ai.start()
        self.addCleanup(ai.stop)
        self.client = TestClient(app)
        start = date.today() + timedelta(days=1)
        self.trip = dict(destination="Hunza", start_date=str(start), end_date=str(start + timedelta(days=2)), budget=80000, people=3)

    def test_costs_include_rooms_nights_people_and_meals(self):
        response = self.client.post('/api/plan', json=self.trip)
        self.assertEqual(response.status_code, 200)
        plan = response.json()
        self.assertEqual(plan['rooms'], 1)
        self.assertEqual(plan['costs']['accommodation'], 17000)
        self.assertEqual(plan['total'], 71000)
        self.assertEqual(len(plan['days']), 3)
        self.assertTrue(plan['within_budget'])

    def test_low_budget_is_reported_honestly(self):
        self.trip['budget'] = 1
        plan = self.client.post('/api/plan', json=self.trip).json()
        self.assertFalse(plan['within_budget'])
        self.assertLess(plan['remaining'], 0)

    def test_invalid_inputs(self):
        for change in ({'destination': 'Unknown'}, {'people': 0}, {'budget': 0}, {'end_date': self.trip['start_date']}, {'start_date': '2020-01-01'}):
            with self.subTest(change=change):
                self.assertEqual(self.client.post('/api/plan', json=self.trip | change).status_code, 422)

    def test_all_destinations_work(self):
        destinations = self.client.get('/api/destinations').json()
        self.assertEqual(len(destinations), 5)
        for destination in destinations:
            self.assertEqual(self.client.post('/api/plan', json=self.trip | {'destination': destination['name']}).status_code, 200)
