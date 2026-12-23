import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from Backend.api.saved_trips import auth_config

class SocialAuthConfigTests(unittest.TestCase):
    def config(self,local):
        return SimpleNamespace(saved_trips_enabled=True,firestore_emulator_host='',firebase_auth_emulator_host='127.0.0.1:9099' if local else '',
            firestore_project_id='demo-roamify' if local else 'roamify-live',firebase_web_api_key='public-web-key')

    def test_local_providers_are_explicitly_demo(self):
        with patch('Backend.product_mode.product_mode',return_value='sample'), patch('Backend.api.saved_trips.get_settings',return_value=self.config(True)):
            self.assertEqual(auth_config()['social_providers'],{'google':True,'demo':True})

    def test_cloud_is_opt_in_and_never_includes_provider_secrets(self):
        for google,apple in [('false','false'),('true','false'),('true','true')]:
            with patch.dict(os.environ,{'FIREBASE_GOOGLE_ENABLED':google,'FIREBASE_APPLE_ENABLED':apple}),patch('Backend.api.saved_trips.get_settings',return_value=self.config(False)):
                data=auth_config()
                self.assertEqual(data['social_providers'],{'google':google=='true','demo':False})
                self.assertEqual(set(data['social_providers']),{'google','demo'})
