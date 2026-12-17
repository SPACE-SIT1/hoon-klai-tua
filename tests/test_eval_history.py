import io
import json
import os
import unittest
from unittest.mock import patch

from poc import document_blob, eval_history
from tests.test_poc import call


class _Resp:
    def __init__(self, data):
        self._buf = io.BytesIO(data)

    def read(self, n=-1):
        return self._buf.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class EvalHistoryTest(unittest.TestCase):
    def test_snapshot_and_markdown_include_metrics_and_limitation(self):
        snap = eval_history.run_snapshot(sha='abc1234')
        self.assertEqual(snap['sha'], 'abc1234')
        self.assertEqual(snap['method'], 'keyword-only')
        self.assertGreaterEqual(snap['cases'], 30)
        self.assertGreaterEqual(snap['mrr'], 0.75)
        self.assertIn('byCompany', snap)
        md = eval_history.format_markdown(eval_history.append_history([], snap))
        self.assertIn('`abc1234`', md)
        self.assertIn('Limitation:', md)

    def test_blob_push_and_pull_history_roundtrip(self):
        store = {}

        def fake_open(req, timeout=30):
            method = req.get_method()
            if method == 'GET' and req.full_url.startswith(document_blob.BLOB_API):
                blobs = [{'pathname': k, 'url': f'https://private.blob/{k}'} for k in store]
                return _Resp(json.dumps({'blobs': blobs}).encode())
            if method == 'PUT':
                pathname = req.full_url.split(document_blob.BLOB_API + '/', 1)[1]
                store[pathname] = req.data
                return _Resp(json.dumps({'pathname': pathname, 'url': f'https://private.blob/{pathname}'}).encode())
            if method == 'GET':
                pathname = req.full_url.split('https://private.blob/', 1)[1]
                return _Resp(store[pathname])
            raise AssertionError(req.full_url)

        history = eval_history.append_history([], {'recordedAt': '2026-12-17T00:00:00+00:00', 'sha': 'abc1234',
                                                   'method': 'keyword-only', 'cases': 30, 'hit@6': 1.0, 'hit@10': 1.0, 'mrr': 0.812})
        eval_history.push_history(history, token='tok', opener=fake_open)
        pulled = eval_history.pull_history(token='tok', opener=fake_open)
        self.assertEqual(pulled, history)

    def test_api_i5_eval_closed_on_production_and_open_on_preview(self):
        with patch.dict(os.environ, {'VERCEL_ENV': 'production'}, clear=True):
            self.assertEqual(call('GET', '/api/i5/eval')[0], 503)
        with patch.dict(os.environ, {'VERCEL_ENV': 'preview'}, clear=True), \
                patch('poc.eval_history.run_snapshot', return_value={'sha': 'test', 'mrr': 0.812}):
            code, body = call('GET', '/api/i5/eval')
        self.assertEqual(code, 200)
        self.assertEqual(body['history'][0]['mrr'], 0.812)
