import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from Backend.main import app
from Backend.security.identity import signed_identity,Identity

class LocalVerificationTests(unittest.TestCase):
    def tearDown(self):app.dependency_overrides.clear()

    def test_requires_identity(self):
        self.assertEqual(TestClient(app).post('/api/real/local-verification',json={}).status_code,401)

    def test_report_is_loopback_only_and_does_not_write_for_remote_clients(self):
        app.dependency_overrides[signed_identity]=lambda:Identity(uid='owner',anonymous=False)
        body={k:True for k in ('google','backend_identity','saved','reopened','edited_resaved','reopened_edit','gemini','weather')}
        with patch('pathlib.Path.write_text') as write:
            r=TestClient(app,client=('203.0.113.10',1234)).post('/api/real/local-verification',json=body)
            self.assertEqual(r.status_code,404)
            write.assert_not_called()

    def test_report_rejects_personal_or_token_fields(self):
        app.dependency_overrides[signed_identity]=lambda:Identity(uid='owner',anonymous=False)
        self.assertEqual(TestClient(app).post('/api/real/local-verification',json={'token':'not-a-real-token'}).status_code,422)
