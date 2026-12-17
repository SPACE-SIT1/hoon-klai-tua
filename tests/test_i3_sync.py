import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from poc import document_monitor, i3_sync


class _Resp:
    def __init__(self, body=b''):
        self._buf = io.BytesIO(body)

    def read(self, n=-1):
        return self._buf.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class I3SyncTest(unittest.TestCase):
    def test_sync_reports_only_pushes_new_and_changed_documents(self):
        calls = []

        def fake_ingest(source_id, company_id, sha256, url, pages):
            calls.append((source_id, company_id, sha256, url, pages))
            return True

        reports = [{
            'source': 'cpall-set',
            'company': 'cpall',
            'status': 'ok',
            'documents': [
                {'source': 'doc-new', 'status': 'new', 'sha256': 'a' * 64, 'url': 'https://example.org/new.pdf', 'quality': {'pages': 5}},
                {'source': 'doc-same', 'status': 'unchanged', 'sha256': 'b' * 64, 'url': 'https://example.org/same.pdf', 'quality': {'pages': 3}},
                {'source': 'doc-chg', 'status': 'changed', 'sha256': 'c' * 64, 'url': 'https://example.org/chg.pdf', 'quality': {'pages': 8}},
                {'status': 'error', 'url': 'https://example.org/bad.pdf', 'error': 'HTTPError'},
            ],
        }]
        synced = i3_sync.sync_reports(reports, ingest=fake_ingest)
        self.assertEqual(synced, ['doc-new', 'doc-chg'])
        self.assertEqual(calls, [
            ('doc-new', 'cpall', 'a' * 64, 'https://example.org/new.pdf', 5),
            ('doc-chg', 'cpall', 'c' * 64, 'https://example.org/chg.pdf', 8),
        ])

    def test_sync_sqlite_backfills_latest_version_per_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'staging.sqlite'
            src = {'id': 's1', 'company': 'osp', 'url': 'https://example.org/osp.pdf'}
            document_monitor.check_document(db, src, lambda _: b'%PDF-1.4 v1', lambda _: ['p1 ' * 10])
            res2 = document_monitor.check_document(db, src, lambda _: b'%PDF-1.4 v2', lambda _: ['p1 ' * 10, 'p2 ' * 10])
            seen = []
            synced = i3_sync.sync_sqlite(db, ingest=lambda *a: seen.append(a) or True)
        self.assertEqual(synced, ['s1'])
        self.assertEqual(seen, [('s1', 'osp', res2['sha256'], 'https://example.org/osp.pdf', 2)])

    def test_ingest_source_posts_expected_rpc_payload(self):
        sent = {}

        def fake_open(req, timeout=15):
            sent['url'] = req.full_url
            sent['body'] = json.loads(req.data)
            sent['auth'] = req.get_header('Authorization')
            return _Resp(b'')

        with patch.dict(os.environ, {
            'I3_SUPABASE_URL': 'https://staging.supabase.co',
            'I3_SUPABASE_SERVICE_ROLE_KEY': 'srv-key',
        }, clear=True):
            self.assertTrue(i3_sync.ingest_source('s1', 'cpall', 'd' * 64, 'https://example.org/a.pdf', 12, opener=fake_open))
        self.assertEqual(sent['url'], 'https://staging.supabase.co/rest/v1/rpc/i3_ingest_source')
        self.assertEqual(sent['auth'], 'Bearer srv-key')
        self.assertEqual(sent['body'], {
            'p_source_id': 's1', 'p_company_id': 'cpall', 'p_hash': 'd' * 64,
            'p_url': 'https://example.org/a.pdf', 'p_pages': 12,
        })
