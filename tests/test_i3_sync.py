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

    def test_reconcile_retries_failed_sources_and_continues(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'staging.sqlite'
            for source_id in ('s1', 's2'):
                document_monitor.check_document(db, {'id': source_id, 'company': 'bjc', 'url': f'https://example.org/{source_id}.pdf'}, lambda _: b'%PDF-1.4 demo', lambda _: ['sample text ' * 10])
            calls = []
            def first(source_id, *_):
                calls.append(source_id)
                if source_id == 's1': raise OSError('offline')
                return True
            result = i3_sync.reconcile_sqlite(db, ingest=first)
            self.assertEqual(result['synced'], ['s2'])
            self.assertEqual(result['failed'], [{'source': 's1', 'error': 'OSError'}])
            second = i3_sync.reconcile_sqlite(db, ingest=lambda source_id, *_: calls.append(source_id) or True)
            self.assertEqual(second['synced'], ['s1', 's2'])
            self.assertEqual(second['failed'], [])
            self.assertEqual(calls, ['s1', 's2', 's1', 's2'])

    def test_reconcile_reports_invalid_source_without_stopping_other_sources(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'staging.sqlite'
            document_monitor.check_document(db, {'id': 's1', 'company': 'bjc', 'url': 'https://example.org/a.pdf'}, lambda _: b'%PDF-1.4 demo', lambda _: ['sample text ' * 10])
            with sqlite3.connect(db) as conn:
                conn.execute("UPDATE document_versions SET pages_json='bad json'")
            result = i3_sync.reconcile_sqlite(db, ingest=lambda *_: self.fail('invalid source must not be sent'))
            self.assertEqual(result['failed'][0]['source'], 's1')
