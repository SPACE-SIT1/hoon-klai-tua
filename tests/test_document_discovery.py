import sqlite3
import tempfile
import unittest
from pathlib import Path

from poc import document_discovery, news


class DocumentDiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / 'test.sqlite'
        self.source = {'id': 'site', 'company': 'cpall', 'url': 'https://example.org/reports/',
                       'allowed_hosts': ['example.org'], 'permission': 'approved'}

    def test_discovers_only_allowed_pdf_links_and_deduplicates(self):
        html = '<a href="a.pdf">Annual</a><a href="a.pdf#page=2">Again</a><a href="https://other.test/b.pdf">Other</a>'
        links = document_discovery.pdf_links(html, self.source)
        self.assertEqual(links, [{'url': 'https://example.org/reports/a.pdf', 'title': 'Annual'}])

    def test_changed_page_preserves_existing_candidates(self):
        document_discovery.scan(self.db, self.source, lambda _: '<a href="a.pdf">A</a>')
        document_discovery.scan(self.db, self.source, lambda _: '<a href="b.pdf">B</a>')
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM candidates').fetchone()[0], 2)

    def test_viewer_links_are_discovered_for_review(self):
        html = '<a href="/en/document/viewer/42/annual-report">Annual Report</a>'
        self.assertEqual(document_discovery.pdf_links(html, self.source),
                         [{'url': 'https://example.org/en/document/viewer/42/annual-report', 'title': 'Annual Report'}])

    def test_viewer_extracts_only_allowed_pdf_link(self):
        html = '<script>let url = `https://example.org/report.pdf#page=${page}`;</script>'
        self.assertEqual(document_discovery.viewer_pdfs(html, self.source['url'], ['example.org']),
                         ['https://example.org/report.pdf'])
        self.assertEqual(document_discovery.viewer_pdfs(html, self.source['url'], ['other.test']), [])

    def test_tracker_redirect_is_validated_before_discovery(self):
        html = ('<a href="https://tracker.test/t?redirect=https%3A%2F%2Fexample.org%2Freport.pdf">Report</a>'
                '<a href="https://tracker.test/t?redirect=https%3A%2F%2Fevil.test%2Ffile.pdf">Bad</a>')
        self.assertEqual(document_discovery.pdf_links(html, self.source),
                         [{'url': 'https://example.org/report.pdf', 'title': 'Report'}])

    def test_fetch_failure_records_failure_and_keeps_candidates(self):
        document_discovery.scan(self.db, self.source, lambda _: '<a href="a.pdf">A</a>')
        def fail(_):
            raise OSError('offline')
        with self.assertRaises(OSError):
            document_discovery.scan(self.db, self.source, fail)
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM candidates').fetchone()[0], 1)
            self.assertEqual(db.execute('SELECT status FROM scan_runs ORDER BY id DESC LIMIT 1').fetchone()[0], 'error')

    def test_pending_source_is_not_fetched(self):
        self.source['permission'] = 'pending'
        with self.assertRaises(ValueError):
            document_discovery.scan(self.db, self.source, lambda _: self.fail('unexpected fetch'))

    def test_cpall_news_reuses_existing_parser(self):
        self.source.update(id='cpall-set', url='https://www.cpall.co.th/investor/news-publications/set-annoucements/',
                           allowed_hosts=['www.cpall.co.th'], parser='cpall_news')
        fixture = Path(__file__).parent / 'fixtures' / 'cpall_set_announcements.html'
        html = fixture.read_text()
        links = document_discovery.pdf_links(html, self.source)
        self.assertEqual(links, [{'url': item['url'], 'title': item['title']} for item in news.parse(html)])
