import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from poc import document_monitor


class DocumentMonitorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'staging.sqlite'
        self.source = {'id': 'example', 'company': 'cpall', 'url': 'https://example.org/report.pdf'}

    def run_document(self, pdf=b'%PDF-1.4 first', pages=None):
        return document_monitor.check_document(self.path, self.source, lambda _: pdf,
                                               lambda _: pages or ['ข้อความตัวอย่างสำหรับตรวจเอกสารฉบับนี้'])

    def test_new_same_changed_and_previous_version_retained(self):
        self.assertEqual(self.run_document()['status'], 'new')
        self.assertEqual(self.run_document()['status'], 'unchanged')
        self.assertEqual(self.run_document(b'%PDF-1.4 second')['status'], 'changed')
        with sqlite3.connect(self.path) as db:
            rows = db.execute('SELECT pdf FROM document_versions ORDER BY id').fetchall()
        self.assertEqual(rows, [(b'%PDF-1.4 first',), (b'%PDF-1.4 second',)])

    def test_bad_file_and_extraction_failure_do_not_create_version(self):
        self.run_document()
        with self.assertRaises(ValueError):
            self.run_document(b'not a PDF')
        def failed(_):
            raise RuntimeError('extract failed')
        with self.assertRaises(RuntimeError):
            document_monitor.check_document(self.path, self.source, lambda _: b'%PDF-1.4 changed', failed)
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM document_versions').fetchone()[0], 1)

    def test_quality_report_records_empty_and_suspect_pages(self):
        result = self.run_document(pages=['', '(cid:123) (cid:234)'])
        self.assertEqual(result['quality']['emptyPages'], [1, 2])
        self.assertTrue(result['quality']['flagged'])

    def test_http_source_rejected(self):
        self.source['url'] = 'http://example.org/report.pdf'
        with self.assertRaises(ValueError):
            self.run_document()

    def test_pdf_viewer_response_resolves_permitted_pdf(self):
        self.source['viewer_hosts'] = ['example.org']
        self.source['fetch_url'] = 'https://example.org/view.pdf'
        def fetch(url):
            if url.endswith('/view.pdf'):
                return b'<pdf-viewer src="https://example.org/real.pdf"></pdf-viewer>'
            return b'%PDF-1.4 real'
        result = document_monitor.check_document(self.path, self.source, fetch, lambda _: ['valid text ' * 4])
        self.assertEqual(result['status'], 'new')

    def test_source_id_cannot_be_reassigned_to_another_company_or_url(self):
        self.run_document()
        self.source['company'] = 'bjc'
        with self.assertRaises(ValueError):
            self.run_document(b'%PDF-1.4 new')

    def test_concurrent_same_document_creates_only_one_version(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.run_document(), range(4)))
        self.assertEqual(sorted(r['status'] for r in results), ['new', 'unchanged', 'unchanged', 'unchanged'])

    def test_export_version_verifies_hash_and_refuses_overwrite(self):
        result = self.run_document()
        dest = Path(self.tmp.name) / 'review.pdf'
        document_monitor.export_version(self.path, 'example', result['sha256'], dest)
        self.assertEqual(dest.read_bytes(), b'%PDF-1.4 first')
        with self.assertRaises(FileExistsError):
            document_monitor.export_version(self.path, 'example', result['sha256'], dest)
        with self.assertRaises(ValueError):
            document_monitor.export_version(self.path, 'example', 'missing', Path(self.tmp.name) / 'missing.pdf')
