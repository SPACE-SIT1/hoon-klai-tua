import base64
import json
import unittest
from unittest.mock import patch
from poc.member_config import public_config


def jwt(role):
    payload = base64.urlsafe_b64encode(json.dumps({'role': role}).encode()).decode().rstrip('=')
    return 'eyJ.' + payload + '.signature'


class MemberConfigTest(unittest.TestCase):
    def config(self, **overrides):
        env = {'MEMBER_ENABLED':'1', 'MEMBER_SUPABASE_URL':'https://member.supabase.co',
               'MEMBER_SUPABASE_ANON_KEY':jwt('anon'), 'VERCEL_ENV':'production'}
        env.update(overrides)
        with patch.dict('os.environ', env, clear=True):
            return public_config()

    def test_public_anon_key_only(self):
        self.assertIsNotNone(self.config())
        self.assertIsNone(self.config(MEMBER_SUPABASE_ANON_KEY=jwt('service_role')))
        self.assertIsNone(self.config(MEMBER_SUPABASE_ANON_KEY='secret'))
        self.assertIsNone(self.config(MEMBER_ENABLED='0'))

    def test_rejects_unsafe_urls_and_staging_in_production(self):
        for url in ('http://member.supabase.co', 'https://member.supabase.co/path',
                    'https://user@member.supabase.co', 'https://evil.test',
                    'https://tlruncmxzosragtmrdld.supabase.co'):
            self.assertIsNone(self.config(MEMBER_SUPABASE_URL=url), url)
        self.assertIsNone(self.config(I3_SUPABASE_URL='https://member.supabase.co'))
        self.assertIsNotNone(self.config(VERCEL_ENV='preview', MEMBER_SUPABASE_URL='https://tlruncmxzosragtmrdld.supabase.co'))

if __name__ == '__main__':
    unittest.main()
