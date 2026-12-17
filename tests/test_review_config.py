import unittest
from unittest.mock import patch
from tests.test_poc import call

class ReviewConfigTest(unittest.TestCase):
    def test_closed_by_default(self):
        with patch.dict('os.environ', {}, clear=True):
            code, body = call('GET', '/api/i3/config')
        self.assertEqual(code, 503)
        self.assertEqual(body['status'], 'unavailable')

    def test_enabled_only_on_preview_with_isolated_public_config(self):
        env = {'VERCEL_ENV':'preview', 'I3_ENABLED':'1', 'I3_SUPABASE_URL':'https://staging.supabase.co', 'I3_SUPABASE_ANON_KEY':'sb_publishable_test'}
        with patch.dict('os.environ', env, clear=True):
            code, body = call('GET', '/api/i3/config')
        self.assertEqual((code, body['url'], body['anonKey']), (200, 'https://staging.supabase.co', 'sb_publishable_test'))
        with patch.dict('os.environ', {**env, 'VERCEL_ENV':'production'}, clear=True):
            self.assertEqual(call('GET', '/api/i3/config')[0], 503)

    def test_untrusted_url_or_secret_key_rejected(self):
        env = {'VERCEL_ENV':'preview', 'I3_ENABLED':'1', 'I3_SUPABASE_URL':'http://attacker.test', 'I3_SUPABASE_ANON_KEY':'public'}
        with patch.dict('os.environ', env, clear=True):
            self.assertEqual(call('GET', '/api/i3/config')[0], 503)
        with patch.dict('os.environ', {**env, 'I3_SUPABASE_URL':'https://staging.supabase.co', 'I3_SUPABASE_ANON_KEY':'sb_secret_example'}, clear=True):
            self.assertEqual(call('GET', '/api/i3/config')[0], 503)

    def test_review_admin_script_is_served(self):
        code, body = call('GET', '/review.js')
        self.assertEqual(code, 200)
        self.assertIn(b'reviewPage', body)

    def test_i3_published_closed_by_default_and_returns_items_on_preview(self):
        import io, json
        with patch.dict('os.environ', {}, clear=True):
            self.assertEqual(call('GET', '/api/i3/published', query='company=cpall')[0], 503)

        class _Resp:
            def __init__(self, data): self._b = io.BytesIO(data)
            def read(self, n=-1): return self._b.read(n)
            def __enter__(self): return self
            def __exit__(self, *_): return False

        env = {'VERCEL_ENV': 'preview', 'I3_ENABLED': '1',
               'I3_SUPABASE_URL': 'https://staging.supabase.co', 'I3_SUPABASE_ANON_KEY': 'sb_publishable_test'}
        sample = [{'id': '1', 'companyId': 'cpall', 'body': 'ข้อเท็จจริง', 'reviewedBy': 'reviewer', 'publishedBy': 'publisher'}]
        with patch.dict('os.environ', env, clear=True), \
                patch('poc.review_auth.urlopen', return_value=_Resp(json.dumps(sample).encode())):
            code, body = call('GET', '/api/i3/published', query='company=cpall')
        self.assertEqual(code, 200)
        self.assertEqual(body['items'][0]['reviewedBy'], 'reviewer')
