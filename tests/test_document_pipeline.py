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

    def test_viewer_is_reported_for_review_without_download(self):
        source = {'id': 'test', 'company': 'cpall', 'permission': 'approved'}
        links = [{'url': 'https://example.org/en/document/viewer/42/report'}]
        result = document_pipeline.run_source(Path('ignored'), source, lambda *_: {'candidates': links},
                                              lambda *_: self.fail('unexpected download'))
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
