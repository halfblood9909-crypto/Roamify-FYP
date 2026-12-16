from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from Backend.main import app
from Backend.clock import today_in_pakistan
from Backend.services import weather_lookup
from Backend.test_fixtures import unavailable_forecast


class WeatherApiTests(TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.start = today_in_pakistan() + timedelta(days=1)
        self.end = self.start + timedelta(days=2)
        self.query = {'destination': 'Hunza', 'start_date': str(self.start), 'end_date': str(self.end)}
        with weather_lookup._lock: weather_lookup._cache.clear()

    def available(self, destination, start, end):
        data = unavailable_forecast(destination, start, end)
        data.update(status='available', fetched_at=datetime.now(timezone.utc).isoformat(), missing_dates=[],
                    message='Daily forecast.', code=None,
                    days=[{'date': str(start+timedelta(days=i)), 'code': 0, 'condition': 'Clear sky', 'low_c': 4, 'high_c': 15, 'precipitation_probability': None} for i in range((end-start).days+1)])
        return data

    def test_independent_forecast_is_cached_without_gemini(self):
        with patch('Backend.services.weather_lookup.forecast', side_effect=self.available) as provider, patch('Backend.services.planning.arrange') as ai:
            for _ in range(2):
                result = self.client.get('/api/weather', params=self.query)
                self.assertEqual(result.status_code, 200)
                self.assertEqual(len(result.json()['days']), 3)
                self.assertIsNone(result.json()['days'][0]['precipitation_probability'])
                self.assertTrue(result.headers['X-Request-ID'])
            provider.assert_called_once()
            ai.assert_not_called()

    def test_expired_cache_refetches_and_outages_are_not_cached(self):
        with patch('Backend.services.weather_lookup.forecast', side_effect=self.available) as provider:
            with patch('Backend.services.weather_lookup.monotonic', return_value=0): self.client.get('/api/weather', params=self.query)
            with patch('Backend.services.weather_lookup.monotonic', return_value=901): self.client.get('/api/weather', params=self.query)
            self.assertEqual(provider.call_count, 2)
        with weather_lookup._lock: weather_lookup._cache.clear()
        with patch('Backend.services.weather_lookup.forecast', side_effect=unavailable_forecast) as provider:
            for _ in range(2):
                self.assertEqual(self.client.get('/api/weather', params=self.query).json()['status'], 'unavailable')
            self.assertEqual(provider.call_count, 2)

    def test_invalid_query_rejected_before_provider(self):
        for change in ({'destination': 'Unknown'}, {'start_date': '2020-01-01'}, {'end_date': str(self.start-timedelta(days=1))}, {'end_date': str(self.start+timedelta(days=15))}, {'latitude': '0'}):
            with self.subTest(change=change), patch('Backend.services.weather_lookup.forecast') as provider:
                response = self.client.get('/api/weather', params=self.query | change)
                self.assertEqual(response.status_code, 422)
                provider.assert_not_called()

    def test_single_day_and_outside_window_remain_valid_states(self):
        with patch('Backend.services.weather_lookup.forecast', side_effect=self.available):
            response = self.client.get('/api/weather', params=self.query | {'end_date': str(self.start)})
            self.assertEqual(len(response.json()['days']), 1)
        with patch('Backend.weather.httpx.Client') as network:
            future = today_in_pakistan()+timedelta(days=30)
            response = self.client.get('/api/weather', params=self.query | {'start_date': str(future), 'end_date': str(future)})
            self.assertEqual(response.json()['status'], 'outside_forecast_range')
            network.assert_not_called()
