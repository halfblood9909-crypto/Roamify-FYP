"""M1 boundary tests: real contracts/services, with provider I/O isolated."""
from copy import deepcopy
from datetime import date, timedelta
import os
import unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from pydantic import ValidationError
from Backend.main import app
from Backend.clock import today_in_pakistan
from Backend.catalog import catalog, Catalog
from Backend.schemas.trip import TripRequest
from Backend.schemas.catalog import Stay, Transport, Activity
from Backend.schemas.providers import Forecast, Generation
from Backend.schemas.plan import PlanV1, to_v1
from Backend.services.planning import build_plan
from Backend.services.costing import calculate_costs
from Backend.settings import get_settings, ConfigurationError
from Backend.gemini import arrange
from Backend.weather import forecast
from Backend.test_fixtures import unavailable_forecast, SAMPLE_GENERATION


class FoundationTests(unittest.TestCase):
    def setUp(self):
        start = today_in_pakistan() + timedelta(days=1)
        self.body = dict(destination='Hunza', start_date=str(start), end_date=str(start + timedelta(days=2)), people=3, budget=80000)
        self.trip = TripRequest.model_validate(self.body)
        self.client = TestClient(app)
        weather = patch('Backend.services.planning.forecast', side_effect=unavailable_forecast)
        self.mock_weather = weather.start(); self.addCleanup(weather.stop)
        ai = patch('Backend.services.planning.arrange', return_value=(None, SAMPLE_GENERATION))
        self.mock_ai = ai.start(); self.addCleanup(ai.stop)

    def test_integer_fields_reject_coercion_before_provider_calls(self):
        for field in ('people', 'budget'):
            for value in (True, False, 1.0, 1.5, '3', None):
                with self.subTest(field=field, value=value):
                    response = self.client.post('/api/plan', json=self.body | {field: value})
                    self.assertEqual(response.status_code, 422)
                    self.assertIn(field, response.json()['detail'][0]['loc'])
        self.mock_weather.assert_not_called()
        self.mock_ai.assert_not_called()

    def test_date_errors_remain_linked_and_strict(self):
        cases = [('start_date', '2026-02-30'), ('start_date', '2026-11-01T12:00:00Z'),
                 ('start_date', 1793059200), ('start_date', '2020-01-01'),
                 ('end_date', self.body['start_date']),
                 ('end_date', str(self.trip.start_date + timedelta(days=15)))]
        for field, value in cases:
            with self.subTest(field=field, value=value):
                response = self.client.post('/api/plan', json=self.body | {field: value})
                self.assertEqual(response.status_code, 422)
                self.assertIn(field, response.json()['detail'][0]['loc'])

    def test_today_and_limits_follow_pakistan_business_date(self):
        with patch('Backend.schemas.trip.today_in_pakistan', return_value=date(2026, 10, 28)):
            for nights in (1, 14):
                trip = TripRequest(destination='Hunza', start_date='2026-10-28', end_date=str(date(2026, 10, 28) + timedelta(days=nights)), people=20, budget=10000000)
                self.assertEqual(trip.people, 20)
            with self.assertRaises(ValidationError):
                TripRequest.model_validate(self.body | {'start_date': '2026-10-27', 'end_date': '2026-10-29'})

    def test_unknown_input_and_validation_values_are_not_reflected(self):
        response = self.client.post('/api/plan', json=self.body | {'total': 'private-sentinel-value'})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn('private-sentinel-value', response.text)
        self.assertNotIn('input', response.json()['detail'][0])

    def test_pure_costing_uses_capacity_group_and_zero_fees(self):
        destination = catalog.destination('Hunza')
        hotel = Stay.model_validate(destination['hotel'] | {'room_capacity': 4})
        transport = Transport.model_validate(destination['transport'])
        activities = [Activity.model_validate(item) for item in destination['activities']]
        trip = TripRequest.model_validate(self.body | {'people': 5})
        costs = calculate_costs(trip, hotel, transport, activities)
        self.assertEqual(costs.rooms, 2)
        self.assertEqual(costs.total, 116000)
        self.assertEqual(costs.costs.meals, 22500)
        self.assertFalse(costs.within_budget)
        zero = [Activity.model_validate(item.model_dump() | {'price': 0}) for item in activities]
        self.assertEqual(calculate_costs(trip, hotel, transport, zero).costs.activities, 0)
        with self.assertRaises(ValueError):
            calculate_costs(trip, hotel, transport, activities[:2])
        self.mock_weather.assert_not_called(); self.mock_ai.assert_not_called()

    def test_bad_catalog_prices_capacity_units_and_ownership_fail(self):
        for change in ({'nightly_price': True}, {'nightly_price': -1}, {'nightly_price': 1.5}, {'room_capacity': 0}):
            records = catalog.destinations()
            records[0]['hotel'].update(change)
            with self.subTest(change=change), self.assertRaises(ValidationError):
                Catalog(records)
        records = catalog.destinations()
        records[0]['transport']['provenance']['price_unit'] = 'room_night'
        with self.assertRaises(ValidationError): Catalog(records)
        records = catalog.destinations()
        records[0]['activities'][0]['id'] = 'lahore-activity-01'
        with self.assertRaises(ValidationError): Catalog(records)

    def test_response_contract_rejects_tampered_totals_and_days(self):
        plan = to_v1(build_plan(self.trip))
        for change in ({'total': 1}, {'rooms': plan['rooms']+1}, {'remaining': 1}, {'within_budget': False}, {'nights': 1}):
            with self.subTest(change=change), self.assertRaises(ValidationError):
                PlanV1.model_validate(plan | change)
        duplicate = deepcopy(plan)
        duplicate['days'][1]['date'] = duplicate['days'][0]['date']
        with self.assertRaises(ValidationError): PlanV1.model_validate(duplicate)

    def test_forecast_coverage_nulls_and_generation_status_are_validated(self):
        plan = to_v1(build_plan(self.trip))
        self.assertIsNone(plan['forecast']['fetched_at'])
        self.assertEqual(plan['forecast']['days'], [])
        broken = deepcopy(plan)
        broken['forecast']['missing_dates'].pop()
        with self.assertRaises(ValidationError): PlanV1.model_validate(broken)
        broken = deepcopy(plan)
        broken['forecast']['missing_dates'][1] = broken['forecast']['missing_dates'][0]
        with self.assertRaises(ValidationError): Forecast.model_validate(broken['forecast'])
        with self.assertRaises(ValidationError):
            Generation.model_validate(SAMPLE_GENERATION | {'method': 'gemini'})

    def test_request_ids_and_incomplete_output_fail_safely(self):
        first = self.client.get('/api/health')
        second = self.client.post('/api/plan', json=self.body | {'budget': False})
        for response in (first, second):
            self.assertRegex(response.headers['X-Request-ID'], r'^[a-f0-9]{32}$')
        self.assertNotEqual(first.headers['X-Request-ID'], second.headers['X-Request-ID'])
        self.mock_weather.side_effect = None
        self.mock_weather.return_value = {'message': 'private-sentinel-value'}
        with self.assertLogs('roamify.api', level='ERROR') as captured:
            response = self.client.post('/api/plan', json=self.body)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['error']['code'], 'PLAN_VALIDATION_FAILED')
        self.assertEqual(response.json()['error']['request_id'], response.headers['X-Request-ID'])
        self.assertNotIn('private-sentinel-value', response.text + ''.join(captured.output))

    def test_v1_shape_and_openapi_use_typed_models(self):
        response = self.client.post('/api/plan', json=self.body)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['trip'], self.body)
        self.assertEqual(data['total'], 71000)
        self.assertEqual(data['amount_unit'], 'whole_rupees')
        self.assertEqual(set(data['costs']), {'accommodation', 'transport', 'activities', 'meals'})
        self.assertIsNone(data['forecast']['fetched_at'])
        schema = self.client.get('/openapi.json').json()
        self.assertIn('PlanV1', schema['components']['schemas'])
        self.assertIn('Forecast', schema['components']['schemas'])
        self.assertEqual(schema['paths']['/api/plan']['post']['responses']['200']['content']['application/json']['schema']['$ref'], '#/components/schemas/PlanV1')

    def test_final_response_validation_also_returns_safe_request_id(self):
        with patch('Backend.main.to_v1', return_value={'total': 'private-sentinel-value'}), self.assertLogs('roamify.api', level='ERROR'):
            response = self.client.post('/api/plan', json=self.body)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('private-sentinel-value', response.text)
        self.assertEqual(response.json()['error']['request_id'], response.headers['X-Request-ID'])

    def test_configuration_is_validated_without_secret_values(self):
        with patch.dict(os.environ, {'GEMINI_API_KEY': 'private-sentinel-value', 'GEMINI_MODEL': 'gemini-3.5-flash-lite', 'WEATHER_ENABLED': 'false'}):
            settings = get_settings()
            self.assertFalse(settings.weather_enabled)
            self.assertNotIn('private-sentinel-value', repr(settings))
        for change in ({'WEATHER_ENABLED': 'private-sentinel-value'}, {'GEMINI_MODEL': '../private-sentinel-value'}):
            with patch.dict(os.environ, change), self.assertRaises(ConfigurationError) as caught:
                get_settings()
            self.assertNotIn('private-sentinel-value', str(caught.exception))
        with patch.dict(os.environ, {'WEATHER_ENABLED': 'invalid'}), self.assertRaises(ConfigurationError):
            with TestClient(app): pass

    def test_provider_codes_preserve_fallback_and_never_expose_provider_body(self):
        with patch.dict(os.environ, {'GEMINI_API_KEY': 'test-key', 'GEMINI_MODEL': 'gemini-3.5-flash-lite'}):
            for status, code in [(429, 'GEMINI_RATE_LIMIT'), (403, 'GEMINI_AUTH_ERROR'), (404, 'GEMINI_MODEL_NOT_FOUND'), (503, 'GEMINI_UNAVAILABLE')]:
                with self.subTest(status=status), httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(status, text='private-sentinel-value'))) as client:
                    selection, generation = arrange(self.trip, catalog.destination('Hunza'), {}, client=client)
                    self.assertIsNone(selection)
                    self.assertEqual(generation['code'], code)
                    self.assertNotIn('private-sentinel-value', str(generation))
        def timeout(request): raise httpx.ReadTimeout('private-sentinel-value', request=request)
        with patch.dict(os.environ, {'WEATHER_ENABLED': 'true'}), httpx.Client(transport=httpx.MockTransport(timeout)) as client:
            result = forecast('Hunza', self.trip.start_date, self.trip.end_date, today=self.trip.start_date, client=client)
        self.assertEqual(result['code'], 'WEATHER_TIMEOUT')
        self.assertEqual(result['days'], [])
