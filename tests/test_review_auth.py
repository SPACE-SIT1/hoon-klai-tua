import json
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from poc import review_auth


class Response:
    def __init__(self, payload): self.payload = payload
    def __enter__(self): return self
    def __exit__(self, *_): pass
    def read(self, *_): return json.dumps(self.payload).encode()


class ReviewAuthTest(unittest.TestCase):
    def setUp(self):
        self.config = patch.dict(os.environ, {'I3_SUPABASE_URL': 'https://example.supabase.co', 'I3_SUPABASE_ANON_KEY': 'public-test-key'}, clear=True)
        self.config.start(); self.addCleanup(self.config.stop)

    def test_identity_and_roles_come_from_trusted_provider(self):
        requests = []
        def open_request(request, timeout):
            requests.append(request)
            if request.full_url.endswith('/auth/v1/user'):
                return Response({'id': 'user-1', 'email': 'reviewer@example.com'})
            return Response({'user_id': 'user-1', 'roles': ['reviewer']})
        principal = review_auth.authenticate({'HTTP_AUTHORIZATION': 'Bearer trusted-token', 'HTTP_X_ROLE': 'publisher'}, opener=open_request)
        self.assertEqual(principal['id'], 'user-1')
        self.assertEqual(principal['roles'], ['reviewer'])
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[1].get_header('Authorization'), 'Bearer trusted-token')

    def test_missing_or_invalid_token_is_denied(self):
        with self.assertRaises(review_auth.AuthError):
            review_auth.authenticate({}, opener=lambda *_: self.fail('must not call provider'))
        def denied(request, timeout):
            raise HTTPError(request.full_url, 401, 'bad token', {}, None)
        with self.assertRaises(review_auth.AuthError):
            review_auth.authenticate({'HTTP_AUTHORIZATION': 'Bearer bad'}, opener=denied)

    def test_identity_mismatch_or_nonmember_is_denied(self):
        for membership in ({'user_id': 'other', 'roles': ['reviewer']}, {'user_id': 'user-1', 'roles': []}):
            def opener(request, timeout):
                return Response({'id': 'user-1'} if request.full_url.endswith('/auth/v1/user') else membership)
            with self.subTest(membership=membership), self.assertRaises(review_auth.AuthError):
                review_auth.authenticate({'HTTP_AUTHORIZATION': 'Bearer ok'}, opener=opener)

    def test_missing_configuration_is_closed(self):
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(review_auth.AuthError):
            review_auth.authenticate({'HTTP_AUTHORIZATION': 'Bearer x'})
