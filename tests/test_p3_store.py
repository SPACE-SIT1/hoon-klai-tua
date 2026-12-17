import json
import os
import unittest
from unittest.mock import patch

from poc import p3_store


class _FakeResponse:
    def __init__(self, payload, status=200):
        self._body = json.dumps(payload).encode('utf-8')
        self.status = status

    def read(self, _limit=None):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class P3StoreTest(unittest.TestCase):
    def _preview_env(self):
        return {
            'VERCEL_ENV': 'preview',
            'I3_ENABLED': '1',
            'I3_SUPABASE_URL': 'https://example.supabase.co',
            'I3_SUPABASE_ANON_KEY': 'sb_publishable_test_key',
        }

    def test_dashboard_disabled_on_production(self):
        with patch.dict(os.environ, {'VERCEL_ENV': 'production', 'I3_ENABLED': '1',
                                     'I3_SUPABASE_URL': 'https://example.supabase.co',
                                     'I3_SUPABASE_ANON_KEY': 'sb_publishable_test_key'}, clear=True):
            with self.assertRaises(p3_store.AuthError) as ctx:
                p3_store.get_dashboard()
            self.assertEqual(ctx.exception.status, 503)

    def test_save_portfolio_validates_and_upserts_or_deletes(self):
        calls = []

        def fake_open(req, timeout=8):
            body = json.loads(req.data.decode()) if req.data else None
            calls.append((req.get_method(), req.full_url, body))
            if req.full_url.endswith('/auth/v1/user'):
                return _FakeResponse({'id': 'user-123', 'email': 'pilot@example.com'})
            if req.get_method() == 'POST':
                return _FakeResponse([body])
            return _FakeResponse([])

        with patch.dict(os.environ, self._preview_env(), clear=True):
            with self.assertRaises(ValueError):
                p3_store.save_portfolio({'HTTP_AUTHORIZATION': 'Bearer jwt'}, {'symbol': 'INVALID', 'shares': 10}, opener=fake_open)
            saved = p3_store.save_portfolio(
                {'HTTP_AUTHORIZATION': 'Bearer jwt'},
                {'symbol': 'cpall', 'shares': 100, 'note': 'สาขาเยอะ'},
                opener=fake_open,
            )
            self.assertEqual(saved['symbol'], 'CPALL')
            self.assertEqual(saved['shares'], 100)

            deleted = p3_store.save_portfolio({'HTTP_AUTHORIZATION': 'Bearer jwt'}, {'symbol': 'cpall', 'shares': 0}, opener=fake_open)
            self.assertTrue(deleted['deleted'])
            self.assertEqual(calls[-1][0], 'DELETE')

    def test_save_program_generates_code_and_validates_level(self):
        def fake_open(req, timeout=8):
            body = json.loads(req.data.decode()) if req.data else None
            if req.full_url.endswith('/auth/v1/user'):
                return _FakeResponse({'id': 'user-123', 'email': 'pilot@example.com'})
            if req.get_method() == 'GET':
                return _FakeResponse([])
            return _FakeResponse([body])

        with patch.dict(os.environ, self._preview_env(), clear=True):
            with self.assertRaises(ValueError):
                p3_store.save_program({'HTTP_AUTHORIZATION': 'Bearer jwt'}, {'customerLevel': 'vip'}, opener=fake_open)
            res = p3_store.save_program(
                {'HTTP_AUTHORIZATION': 'Bearer jwt'},
                {'joined': True, 'generateCode': True, 'addFriend': True, 'customerLevel': 'starter'},
                opener=fake_open,
            )
            self.assertTrue(res['joined'])
            self.assertTrue(res['referral_code'].startswith('HKT-'))
            self.assertEqual(res['friends_count'], 1)
            self.assertEqual(res['customer_level'], 'starter')

    def test_get_dashboard_returns_summary(self):
        seen_since = []

        def fake_open(req, timeout=8):
            return _FakeResponse({'workspaces': 3, 'bookings_total': 2, 'bookings_open': 1, 'stock_votes': 4})

        def fake_stats(since=None):
            seen_since.append(since)
            return {'views': 42}

        with patch.dict(os.environ, self._preview_env(), clear=True):
            res = p3_store.get_dashboard(opener=fake_open, stats_fn=fake_stats)
            self.assertEqual(res['staging']['workspaces'], 3)
            self.assertEqual(res['stats']['views'], 42)
            self.assertEqual(res['period'], 'all')
            self.assertIsNone(seen_since[-1])
            self.assertIn('fetchedAt', res)

            res7 = p3_store.get_dashboard(days='7', opener=fake_open, stats_fn=fake_stats)
            self.assertEqual(res7['period'], '7d')
            self.assertIsNotNone(res7['since'])
            self.assertEqual(seen_since[-1], res7['since'])

            res30 = p3_store.get_dashboard(days='30', opener=fake_open, stats_fn=fake_stats)
            self.assertEqual(res30['period'], '30d')
            self.assertIsNotNone(res30['since'])

            with self.assertRaises(ValueError):
                p3_store.get_dashboard(days='999', opener=fake_open, stats_fn=fake_stats)


if __name__ == '__main__':
    unittest.main()
