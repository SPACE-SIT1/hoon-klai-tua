import tempfile
import unittest
from pathlib import Path
from poc import document_manual

class ManualStagingTest(unittest.TestCase):
    def test_stages_a_permitted_link_and_rechecks_same_document(self):
        from poc import document_monitor
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'test.sqlite'
            url = 'https://weblink.set.or.th/dat/news/test.pdf'
            stage = lambda db, source: document_monitor.check_document(db, source, fetch=lambda _: b'%PDF-1.4 synthetic', extract=lambda _: ['test page text ' * 10])
            first = document_manual.submit(db, 'bjc', url, stage=stage)
            second = document_manual.submit(db, 'bjc', url, stage=stage)
        self.assertEqual(first['status'], 'new')
        self.assertEqual(second['status'], 'unchanged')
        self.assertEqual(first['source'], second['source'])

    def test_rejects_unapproved_links_and_companies(self):
        bad = [('bjc', 'http://weblink.set.or.th/x.pdf'), ('bjc', 'https://example.com/a.pdf'),
               ('mint', 'https://weblink.set.or.th/a.pdf?token=secret'),
               ('cpall', 'https://weblink.set.or.th/a.pdf'), ('mint', 'https://weblink.set.or.th/a.html'),
               ('bjc', 'https://user@weblink.set.or.th/a.pdf')]
        for company, url in bad:
            with self.subTest(company=company, url=url), self.assertRaises(ValueError):
                document_manual.submit('unused', company, url, stage=lambda *_: self.fail('must not fetch'))

    def test_same_link_new_content_creates_new_version(self):
        import sqlite3
        from poc import document_monitor
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'test.sqlite'
            url = 'https://weblink.set.or.th/dat/news/test.pdf'
            def stage(data):
                return lambda path, source: document_monitor.check_document(path, source, fetch=lambda _: data, extract=lambda _: ['test page text ' * 10])
            first = document_manual.submit(db, 'mint', url, stage=stage(b'%PDF-1.4 one'))
            second = document_manual.submit(db, 'mint', url, stage=stage(b'%PDF-1.4 two'))
            with sqlite3.connect(db) as conn:
                count = conn.execute('SELECT count(*) FROM document_versions').fetchone()[0]
        self.assertEqual((first['status'], second['status'], count), ('new', 'changed', 2))

    def test_redirect_to_another_host_is_rejected(self):
        from urllib.request import Request
        from poc.document_discovery import AllowedRedirects
        handler = AllowedRedirects({'weblink.set.or.th'})
        with self.assertRaises(ValueError):
            handler.redirect_request(Request('https://weblink.set.or.th/a.pdf'), None, 302, 'Found', {}, 'https://example.org/b.pdf')

    def test_manual_sync_failure_is_not_reported_as_success(self):
        import sys
        from unittest.mock import patch
        events = []
        argv = ['manual', '--db', '/tmp/test-i3-unused.sqlite', '--company', 'bjc', '--url', 'https://weblink.set.or.th/a.pdf', '--blob', '--require-i3']
        def push(*args, **kwargs): events.append('blob'); return []
        def reconcile(*args, **kwargs): events.append('sync'); return {'synced': [], 'failed': [{'source': 'doc', 'error': 'OSError'}]}
        with patch.object(sys, 'argv', argv), patch.object(document_manual.document_blob, 'pull_state'), \
             patch.object(document_manual.document_blob, 'push_state', side_effect=push), \
             patch.object(document_manual, 'submit', return_value={'status': 'new'}), \
             patch.object(document_manual.i3_sync, 'configured', return_value=True), \
             patch.object(document_manual.i3_sync, 'reconcile_sqlite', side_effect=reconcile):
            with self.assertRaises(SystemExit): document_manual.main()
        self.assertEqual(events, ['blob', 'sync'])
