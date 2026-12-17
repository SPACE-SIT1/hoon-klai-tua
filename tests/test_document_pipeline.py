import tempfile
import unittest
from pathlib import Path
from poc import document_pipeline, document_report


class PipelineTest(unittest.TestCase):
    def test_batch_keeps_processing_after_document_error(self):
        source = {'id': 'test', 'company': 'cpall', 'permission': 'approved'}
        links = [{'url': 'https://example.org/a.pdf'}, {'url': 'https://example.org/b.pdf'}]
        def stage(db, doc):
            if doc['url'].endswith('a.pdf'):
                raise ValueError('bad file')
            return {'status': 'new'}
        report = document_pipeline.run_source(Path('ignored'), source, lambda *_: {'candidates': links}, stage, limit=2)
        self.assertEqual([x['status'] for x in report['documents']], ['error', 'new'])
        self.assertEqual(report['status'], 'error')

    def test_pending_source_is_never_scanned(self):
        source = {'id': 'test', 'company': 'cpall', 'permission': 'pending'}
        result = document_pipeline.run_source(Path('ignored'), source, lambda *_: self.fail('unexpected scan'), None)
        self.assertEqual(result['status'], 'skipped_permission')

    def test_known_pdf_can_be_staged_without_listing_page(self):
        source = {'id': 'known', 'company': 'osp', 'permission': 'approved', 'kind': 'fixed_pdf',
                  'url': 'https://example.org/report.pdf'}
        result = document_pipeline.run_source(Path('ignored'), source, lambda *_: self.fail('unexpected scan'),
                                              lambda db, doc: {'status': 'new', 'url': doc['url']})
        self.assertEqual(result['documents'][0]['status'], 'new')

    def test_viewer_resolves_to_permitted_pdf(self):
        source = {'id': 'test', 'company': 'cpall', 'permission': 'approved', 'allowed_hosts': ['example.org']}
        links = [{'url': 'https://example.org/en/document/viewer/42/report'}]
        fetched = []
        def stage(db, document):
            fetched.append(document)
            return {'status': 'new'}
        result = document_pipeline.run_source(Path('ignored'), source, lambda *_: {'candidates': links},
                                              stage, resolve=lambda *_: 'https://example.org/actual.pdf')
        self.assertEqual(result['documents'][0]['status'], 'new')
        self.assertEqual(fetched[0]['url'], links[0]['url'])
        self.assertEqual(fetched[0]['fetch_url'], 'https://example.org/actual.pdf')

    def test_unresolvable_viewer_is_reported(self):
        source = {'id': 'test', 'company': 'cpall', 'permission': 'approved', 'allowed_hosts': ['example.org']}
        links = [{'url': 'https://example.org/en/document/viewer/42/report'}]
        def unresolved(*_):
            raise ValueError('no PDF')
        result = document_pipeline.run_source(Path('ignored'), source, lambda *_: {'candidates': links},
                                              lambda *_: self.fail('unexpected download'), resolve=unresolved)
        self.assertEqual(result['documents'][0]['status'], 'needs_review')

    def test_scheduled_cycles_continue_after_a_failed_source(self):
        calls = []
        def run():
            calls.append('run')
            return len(calls) == 2
        waits = []
        def wait(seconds):
            waits.append(seconds)
            return len(waits) == 2
        document_pipeline.run_schedule(run, wait, 60)
        self.assertEqual(calls, ['run', 'run'])
        self.assertEqual(waits, [60, 60])

    def test_report_returns_recorded_versions_without_pdf_contents(self):
        from poc import document_monitor
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'staging.sqlite'
            source = {'id': 'example', 'company': 'cpall', 'url': 'https://example.org/a.pdf'}
            document_monitor.check_document(db, source, lambda _: b'%PDF-1.4 test', lambda _: ['sample text' * 4])
            result = document_report.report(db)
        self.assertEqual(result['versions'][0]['pages'], 1)
        self.assertNotIn('pdf', result['versions'][0])

    def test_limit_rotates_unchecked_and_oldest_candidates_across_runs(self):
        import time
        from poc import document_monitor
        source = {'id': 'test', 'company': 'cpall', 'permission': 'approved'}
        links = [{'url': 'https://example.org/a.pdf'}, {'url': 'https://example.org/b.pdf'}]
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'staging.sqlite'
            stage = lambda d, doc: document_monitor.check_document(
                d, doc, fetch=lambda _: b'%PDF-1.4 test', extract=lambda _: ['sample text' * 4],
            )
            first = document_pipeline.run_source(db, source, lambda *_: {'candidates': links}, stage, limit=1)
            time.sleep(1.05)  # checked_at uses 1-second ISO resolution
            second = document_pipeline.run_source(db, source, lambda *_: {'candidates': links}, stage, limit=1)
            time.sleep(1.05)
            third = document_pipeline.run_source(db, source, lambda *_: {'candidates': links}, stage, limit=1)
        self.assertEqual(first['documents'][0]['url'], 'https://example.org/a.pdf')
        self.assertEqual(second['documents'][0]['url'], 'https://example.org/b.pdf')
        self.assertEqual(third['documents'][0]['url'], 'https://example.org/a.pdf')
        self.assertEqual(third['documents'][0]['status'], 'unchanged')

    def test_allow_partial_exits_zero_when_at_least_one_source_succeeds(self):
        import json as _json
        import sys
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            reg = Path(tmp) / 'sources.json'
            reg.write_text(_json.dumps([
                {'id': 'ok-src', 'company': 'cpall', 'permission': 'approved', 'kind': 'fixed_pdf', 'url': 'https://example.org/a.pdf'},
                {'id': 'bad-src', 'company': 'bjc', 'permission': 'approved', 'url': 'https://example.org/ir'},
            ]), encoding='utf-8')
            def fake_run_source(db, source, limit=None):
                return {'source': source['id'], 'status': 'ok' if source['id'] == 'ok-src' else 'error', 'documents': []}
            with patch.object(document_pipeline, 'run_source', side_effect=fake_run_source), \
                    patch.object(sys, 'argv', ['poc.document_pipeline', '--db', str(Path(tmp) / 'db.sqlite'),
                                               '--registry', str(reg), '--allow-partial']):
                document_pipeline.main()

    def test_failure_summary_names_errors_and_skipped_sources(self):
        reports = [
            {'source': 'bjc-ir', 'status': 'error', 'error': 'ValueError', 'documents': []},
            {'source': 'osp-resources', 'status': 'skipped_permission', 'documents': []},
            {'source': 'cpall-set', 'status': 'ok', 'documents': []},
        ]
        self.assertEqual(document_pipeline.failure_summary(reports),
                         ['bjc-ir: error (ValueError)', 'osp-resources: skipped_permission'])

    def test_failure_summary_reports_document_failures(self):
        reports = [{'source': 'ais', 'status': 'error', 'documents': [
            {'status': 'needs_review', 'reason': 'ValueError'}]}]
        self.assertEqual(document_pipeline.failure_summary(reports),
                         ['ais: error', 'ais: needs_review (ValueError)'])

    def test_http_failure_reports_status_for_diagnosis(self):
        from urllib.error import HTTPError
        source = {'id': 'mint', 'company': 'mint', 'permission': 'approved'}
        def blocked(*_):
            raise HTTPError('https://example.org/', 403, 'Forbidden', {}, None)
        report = document_pipeline.run_source(Path('ignored'), source, discover=blocked)
        self.assertEqual(report['status'], 'error')
        self.assertEqual(report['httpStatus'], 403)

    def test_manual_source_is_not_scanned(self):
        source = {'id': 'bjc-ir', 'company': 'bjc', 'permission': 'manual'}
        result = document_pipeline.run_source(Path('ignored'), source, lambda *_: self.fail('unexpected scan'), None)
        self.assertEqual(result['status'], 'manual_input_required')

    def test_pdf_http_error_records_status(self):
        from urllib.error import HTTPError
        source = {'id': 'mint-set', 'company': 'mint', 'permission': 'approved', 'kind': 'fixed_pdf', 'url': 'https://example.org/a.pdf'}
        def fail(*_):
            raise HTTPError('https://example.org/a.pdf', 429, 'Too Many Requests', {}, None)
        result = document_pipeline.run_source(Path('unused'), source, stage=fail)
        self.assertEqual(result['documents'][0]['httpStatus'], 429)

    def test_sync_failure_fails_even_if_partial_allowed_and_preserves_blob(self):
        import json
        import sys
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            registry = Path(tmp) / 'sources.json'
            registry.write_text(json.dumps([{'id':'source', 'company':'cpall', 'permission':'approved'}]))
            events = []
            def push(*args, **kwargs): events.append('blob'); return []
            def reconcile(*args, **kwargs): events.append('sync'); return {'synced': [], 'failed': [{'source':'source', 'error':'OSError'}]}
            argv = ['pipeline', '--db', str(Path(tmp) / 'db'), '--registry', str(registry), '--blob', '--allow-partial', '--require-i3']
            with patch.object(sys, 'argv', argv), patch.object(document_pipeline.document_blob, 'pull_state'), \
                 patch.object(document_pipeline.document_blob, 'push_state', side_effect=push), \
                 patch.object(document_pipeline.i3_sync, 'configured', return_value=True), \
                 patch.object(document_pipeline.i3_sync, 'reconcile_sqlite', side_effect=reconcile), \
                 patch.object(document_pipeline, 'run_source', return_value={'source':'source','status':'ok','documents':[]}):
                with self.assertRaises(SystemExit): document_pipeline.main()
            self.assertEqual(events, ['blob', 'sync'])

    def test_required_i3_missing_fails(self):
        import json
        import sys
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            registry = Path(tmp) / 'sources.json'; registry.write_text(json.dumps([]))
            argv = ['pipeline', '--db', str(Path(tmp) / 'db'), '--registry', str(registry), '--require-i3']
            with patch.object(sys, 'argv', argv), patch.object(document_pipeline.i3_sync, 'configured', return_value=False):
                with self.assertRaises(SystemExit): document_pipeline.main()
