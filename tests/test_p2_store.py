import json
import os
import unittest
from unittest.mock import patch

from poc import p2_store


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


class P2StoreTest(unittest.TestCase):
    def _preview_env(self):
        return {
            'VERCEL_ENV': 'preview',
            'I3_ENABLED': '1',
            'I3_SUPABASE_URL': 'https://example.supabase.co',
            'I3_SUPABASE_ANON_KEY': 'sb_publishable_test_key',
        }

    def test_config_disabled_on_production(self):
        with patch.dict(os.environ, {'VERCEL_ENV': 'production', 'I3_ENABLED': '1',
                                     'I3_SUPABASE_URL': 'https://example.supabase.co',
                                     'I3_SUPABASE_ANON_KEY': 'sb_publishable_test_key'}, clear=True):
            self.assertIsNone(p2_store.public_config())

    def test_config_enabled_on_preview(self):
        with patch.dict(os.environ, self._preview_env(), clear=True):
            cfg = p2_store.public_config()
            self.assertEqual(cfg, {'url': 'https://example.supabase.co', 'anonKey': 'sb_publishable_test_key'})

    def test_authenticate_requires_bearer_token(self):
        with patch.dict(os.environ, self._preview_env(), clear=True):
            with self.assertRaises(p2_store.AuthError) as ctx:
                p2_store.authenticate_user({})
            self.assertEqual(ctx.exception.status, 401)

    def test_save_workspace_validates_and_upserts(self):
        calls = []

        def fake_open(req, timeout=8):
            calls.append((req.get_method(), req.full_url, json.loads(req.data.decode()) if req.data else None))
            if req.full_url.endswith('/auth/v1/user'):
                return _FakeResponse({'id': 'user-123', 'email': 'pilot@example.com'})
            return _FakeResponse([json.loads(req.data.decode())])

        with patch.dict(os.environ, self._preview_env(), clear=True):
            with self.assertRaises(ValueError):
                p2_store.save_workspace({'HTTP_AUTHORIZATION': 'Bearer jwt-1'}, {'level': 'guru'}, opener=fake_open)

            saved = p2_store.save_workspace(
                {'HTTP_AUTHORIZATION': 'Bearer jwt-1'},
                {'watch': ['cpall'], 'journal': {'ex1': 'note'}, 'level': 'intermediate'},
                opener=fake_open,
            )
            self.assertEqual(saved['level'], 'intermediate')
            self.assertEqual(calls[-1][0], 'POST')
            self.assertIn('/rest/v1/p2_workspaces', calls[-1][1])
            self.assertEqual(calls[-1][2]['user_id'], 'user-123')

    def test_save_prefs_logs_channel_consent_changes(self):
        calls = []

        def fake_open(req, timeout=8):
            body = json.loads(req.data.decode()) if req.data else None
            calls.append((req.get_method(), req.full_url, body))
            if req.full_url.endswith('/auth/v1/user'):
                return _FakeResponse({'id': 'user-123', 'email': 'pilot@example.com'})
            if 'p2_alert_prefs' in req.full_url and req.get_method() == 'GET':
                return _FakeResponse([{'web': False, 'line': False, 'email': False, 'freq': 'weekly'}])
            if 'p2_alert_prefs' in req.full_url and req.get_method() == 'POST':
                return _FakeResponse([body])
            if 'p2_consent_logs' in req.full_url and req.get_method() == 'POST':
                return _FakeResponse(body)
            return _FakeResponse([])

        with patch.dict(os.environ, self._preview_env(), clear=True):
            with self.assertRaises(ValueError):
                p2_store.save_prefs({'HTTP_AUTHORIZATION': 'Bearer jwt-1'}, {'freq': 'hourly'}, opener=fake_open)

            res = p2_store.save_prefs(
                {'HTTP_AUTHORIZATION': 'Bearer jwt-1'},
                {'web': True, 'line': False, 'email': False, 'research': True, 'freq': 'daily'},
                opener=fake_open,
            )
            self.assertTrue(res['prefs']['web'])
            consent_posts = [c for c in calls if 'p2_consent_logs' in c[1] and c[0] == 'POST']
            self.assertEqual(len(consent_posts), 1)
            self.assertEqual(consent_posts[0][2], [{'user_id': 'user-123', 'channel': 'web', 'granted': True}])

    def test_create_and_cancel_booking(self):
        calls = []

        def fake_open(req, timeout=8):
            body = json.loads(req.data.decode()) if req.data else None
            calls.append((req.get_method(), req.full_url, body))
            if req.full_url.endswith('/auth/v1/user'):
                return _FakeResponse({'id': 'user-123', 'email': 'pilot@example.com'})
            if req.get_method() == 'POST':
                return _FakeResponse([{'id': '11111111-1111-1111-1111-111111111111', **body, 'status': 'requested'}])
            if req.get_method() == 'PATCH':
                return _FakeResponse([{'id': '11111111-1111-1111-1111-111111111111', 'status': 'cancelled'}])
            return _FakeResponse([])

        with patch.dict(os.environ, self._preview_env(), clear=True):
            with self.assertRaises(ValueError):
                p2_store.create_booking({'HTTP_AUTHORIZATION': 'Bearer jwt-1'}, {'topic': '', 'slot': 'Mon'}, opener=fake_open)

            created = p2_store.create_booking(
                {'HTTP_AUTHORIZATION': 'Bearer jwt-1'},
                {'topic': 'CPALL', 'slot': 'Mon 10:00', 'shareSummary': True},
                opener=fake_open,
            )
            self.assertEqual(created['status'], 'requested')
            cancelled = p2_store.cancel_booking(
                {'HTTP_AUTHORIZATION': 'Bearer jwt-1'},
                '11111111-1111-1111-1111-111111111111',
                opener=fake_open,
            )
            self.assertEqual(cancelled['status'], 'cancelled')

    def test_stock_votes_and_eopening(self):
        calls = []

        def fake_open(req, timeout=8):
            body = json.loads(req.data.decode()) if req.data else None
            calls.append((req.get_method(), req.full_url, body))
            if req.full_url.endswith('/auth/v1/user'):
                return _FakeResponse({'id': 'user-123', 'email': 'pilot@example.com'})
            if 'p2_stock_vote_counts' in req.full_url:
                return _FakeResponse([{'stock_id': 'cpaxt', 'count': 2, 'voted': True}])
            if 'p2_stock_votes' in req.full_url and req.get_method() == 'GET':
                return _FakeResponse([])
            if 'p2_stock_votes' in req.full_url and req.get_method() == 'POST':
                return _FakeResponse([body])
            if 'p2_eopening_intents' in req.full_url and req.get_method() == 'POST':
                return _FakeResponse([{'id': 'eo-1', **body}])
            return _FakeResponse([])

        with patch.dict(os.environ, self._preview_env(), clear=True):
            with self.assertRaises(ValueError):
                p2_store.toggle_stock_vote({'HTTP_AUTHORIZATION': 'Bearer jwt-1'}, {'stockId': 'BAD ID!'}, opener=fake_open)
            res = p2_store.toggle_stock_vote({'HTTP_AUTHORIZATION': 'Bearer jwt-1'}, {'stockId': 'cpaxt'}, opener=fake_open)
            self.assertEqual(res['votes'][0]['stock_id'], 'cpaxt')

            with self.assertRaises(ValueError):
                p2_store.create_eopening_intent({'HTTP_AUTHORIZATION': 'Bearer jwt-1'}, {'consentPdpa': False}, opener=fake_open)
            eo = p2_store.create_eopening_intent({'HTTP_AUTHORIZATION': 'Bearer jwt-1'}, {'consentPdpa': True}, opener=fake_open)
            self.assertTrue(eo['referral_code'].startswith('TRINITY-HKT-'))

    def test_staff_bookings_and_update(self):
        def fake_open(req, timeout=8):
            body = json.loads(req.data.decode()) if req.data else None
            if req.full_url.endswith('/auth/v1/user'):
                return _FakeResponse({'id': 'staff-1', 'email': 'reviewer@trinity.staging.test'})
            if 'i3_current_user' in req.full_url:
                return _FakeResponse({'user_id': 'staff-1', 'roles': ['reviewer']})
            if 'p2_staff_bookings' in req.full_url:
                return _FakeResponse([{'id': '11111111-1111-1111-1111-111111111111', 'status': 'requested'}])
            if 'p2_staff_update_booking' in req.full_url:
                return _FakeResponse({'id': body['p_id'], 'status': body['p_status']})
            return _FakeResponse([])

        with patch.dict(os.environ, self._preview_env(), clear=True):
            rows = p2_store.staff_bookings({'HTTP_AUTHORIZATION': 'Bearer staff-jwt'}, opener=fake_open)
            self.assertEqual(len(rows), 1)
            with self.assertRaises(ValueError):
                p2_store.staff_update_booking({'HTTP_AUTHORIZATION': 'Bearer staff-jwt'}, {'id': '11111111-1111-1111-1111-111111111111', 'status': 'bad'}, opener=fake_open)
            updated = p2_store.staff_update_booking(
                {'HTTP_AUTHORIZATION': 'Bearer staff-jwt'},
                {'id': '11111111-1111-1111-1111-111111111111', 'status': 'accepted'},
                opener=fake_open,
            )
            self.assertEqual(updated['status'], 'accepted')


if __name__ == '__main__':
    unittest.main()
