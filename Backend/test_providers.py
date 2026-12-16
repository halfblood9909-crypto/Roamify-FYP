"""Provider contracts use mocked HTTP; no key, quota or network required."""
import json
import os
import unittest
from datetime import date, timedelta
from unittest.mock import patch
import httpx
from Backend.weather import forecast
from Backend.gemini import arrange
from Backend.catalog import catalog
from Backend.main import TripRequest, create_plan
from Backend.test_fixtures import unavailable_forecast


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 10, 26)
        self.start = self.today + timedelta(days=1)
        self.end = self.start + timedelta(days=2)
        self.trip = TripRequest.model_construct(destination='Hunza', start_date=self.start, end_date=self.end, people=3, budget=80000)
        env = patch.dict(os.environ, {'GEMINI_API_KEY': 'test-key', 'GEMINI_MODEL': 'gemini-3.8-flash', 'WEATHER_ENABLED': 'true'})
        env.start(); self.addCleanup(env.stop)
        self.destination = catalog.destination('Hunza')
        self.selection = {'stay_id': 'hunza-stay-01', 'transport_id': 'hunza-transport-01', 'activity_ids': ['hunza-activity-01', 'hunza-activity-02', 'hunza-activity-03']}

    def client(self, handler):
        client = httpx.Client(transport=httpx.MockTransport(handler))
        self.addCleanup(client.close)
        return client

    def weather_body(self):
        return {'daily_units': {'temperature_2m_min': '°C', 'temperature_2m_max': '°C', 'precipitation_probability_max': '%'},
                'daily': {'time': [str(self.start + timedelta(days=i)) for i in range(3)], 'weather_code': [0, 61, 3],
                          'temperature_2m_min': [4, 5, 6], 'temperature_2m_max': [15, 16, 17], 'precipitation_probability_max': [0, 80, None]}}

    def gemini_response(self, proposal):
        return httpx.Response(200, json={'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': json.dumps(proposal)}]}}]})

    def test_forecast_dates_units_source_and_null_rain(self):
        def handler(request):
            self.assertEqual(request.url.params['timezone'], 'Asia/Karachi')
            self.assertEqual(request.url.params['forecast_days'], '16')
            return httpx.Response(200, json=self.weather_body())
        result = forecast('Hunza', self.start, self.end, today=self.today, client=self.client(handler))
        self.assertEqual(result['status'], 'available')
        self.assertEqual(result['days'][1]['condition'], 'Rain / showers')
        self.assertIsNone(result['days'][2]['precipitation_probability'])
        self.assertTrue(result['fetched_at'])
        self.assertEqual(result['missing_dates'], [])

    def test_partial_null_and_outside_window(self):
        body = self.weather_body()
        body['daily']['temperature_2m_max'][1] = None
        result = forecast('Hunza', self.start, self.end, today=self.today, client=self.client(lambda _: httpx.Response(200, json=body)))
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['missing_dates'], [str(self.start + timedelta(days=1))])
        result = forecast('Hunza', self.today + timedelta(days=16), self.today + timedelta(days=18), today=self.today,
                          client=self.client(lambda _: self.fail('Out-of-range trips must not call the provider')))
        self.assertEqual(result['status'], 'outside_forecast_range')
        self.assertEqual(result['days'], [])

    def test_weather_outage_and_malformed_data_never_invent_temperatures(self):
        for response in (httpx.Response(503), httpx.Response(200, json={}), httpx.Response(200, text='not json')):
            with self.subTest(response=response):
                result = forecast('Hunza', self.start, self.end, today=self.today, client=self.client(lambda _: response))
                self.assertEqual(result['status'], 'unavailable')
                self.assertEqual(result['days'], [])
        def timeout(request): raise httpx.ReadTimeout('private provider error', request=request)
        self.assertEqual(forecast('Hunza', self.start, self.end, today=self.today, client=self.client(timeout))['days'], [])

    def test_gemini_validated_ids_and_secret_header(self):
        def handler(request):
            self.assertNotIn('test-key', str(request.url))
            self.assertEqual(request.headers['x-goog-api-key'], 'test-key')
            body = json.loads(request.content)
            self.assertIn('responseFormat', body['generationConfig'])
            return self.gemini_response(self.selection)
        proposal, generation = arrange(self.trip, self.destination, {'days': []}, client=self.client(handler))
        self.assertEqual(proposal, self.selection)
        self.assertEqual(generation['method'], 'gemini')

    def test_hallucinations_prices_and_missing_days_fall_back_after_one_repair(self):
        for change in ({'stay_id': 'invented'}, {'activity_ids': ['lahore-activity-01'] * 3}, {'price': 1}, {'activity_ids': []}):
            calls = []
            def handler(request):
                calls.append(request)
                return self.gemini_response(self.selection | change)
            proposal, generation = arrange(self.trip, self.destination, {}, client=self.client(handler))
            self.assertIsNone(proposal)
            self.assertEqual(generation['status'], 'fallback')
            self.assertEqual(len(calls), 2)

    def test_repair_can_recover_and_provider_failure_does_not_retry(self):
        replies = [self.gemini_response(self.selection | {'total': 1}), self.gemini_response(self.selection)]
        proposal, _ = arrange(self.trip, self.destination, {}, client=self.client(lambda _: replies.pop(0)))
        self.assertEqual(proposal, self.selection)
        calls = []
        def denied(request):
            calls.append(request)
            return httpx.Response(429, text='private provider error')
        proposal, generation = arrange(self.trip, self.destination, {}, client=self.client(denied))
        self.assertIsNone(proposal)
        self.assertNotIn('private', generation['message'])
        self.assertEqual(len(calls), 1)

    def test_no_key_means_no_request(self):
        with patch.dict(os.environ, {'GEMINI_API_KEY': ''}):
            proposal, generation = arrange(self.trip, self.destination, {}, client=self.client(lambda _: self.fail('No key')))
        self.assertIsNone(proposal)
        self.assertEqual(generation['status'], 'not_configured')

    def test_assisted_plan_recalculates_catalog_prices_in_selected_order(self):
        proposal = self.selection | {'activity_ids': ['hunza-activity-01'] * 3}
        with patch('Backend.services.planning.forecast', side_effect=unavailable_forecast), patch('Backend.services.planning.arrange', return_value=(proposal, {'method': 'gemini', 'status': 'assisted', 'model': 'test-model', 'message': 'Validated AI arrangement', 'catalog_validated': True})):
            plan = create_plan(self.trip)
        self.assertEqual(plan['costs']['activities'], 4500)
        self.assertEqual(plan['total'], 74000)
        self.assertEqual(plan['total'], sum(plan['costs'].values()))
        self.assertEqual(plan['days'][0]['activity']['price'], 500)
