"""I1b: original PDFs in Supabase Storage (poc/pdf_store.py), with the REST tables and Storage faked in memory."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from poc import add_doc, kb_store, pdf_store
from tests.test_kb_store import ENV, FakeSupabase, rows

PDF = b"%PDF-1.4 hello original"


class FakeStorage:
    def __init__(self):
        self.objects = {}
        self.calls = []

    def __call__(self, method, path, data=None, headers=None):
        self.calls.append((method, path))
        key = path.split(f"/{pdf_store.BUCKET}/", 1)[1]
        if method == "POST":
            self.objects[key] = data
            return b"{}"
        return self.objects[key]


class PdfStoreTest(unittest.TestCase):
    def setUp(self):
        self.db, self.storage = FakeSupabase(), FakeStorage()
        for patch in (mock.patch.dict("os.environ", ENV), mock.patch.object(kb_store, "_http", self.db),
                      mock.patch.object(pdf_store, "_raw", self.storage)):
            patch.start()
            self.addCleanup(patch.stop)
        kb_store.sync_company("co", rows("doc-a"), out=lambda *_: None)

    def test_upload_stores_the_file_and_ties_it_to_the_active_version(self):
        self.assertEqual(pdf_store.upload("co", "doc-a", PDF, source_url="https://x/a.pdf"), "uploaded")
        digest = pdf_store.sha256(PDF)
        self.assertEqual(self.storage.objects[f"co/doc-a/{digest}.pdf"], PDF)
        self.assertEqual(self.db.tables["kb_pdf_files"][0]["source_url"], "https://x/a.pdf")
        self.assertEqual(self.db.tables["kb_document_versions"][0]["pdf_sha256"], digest)

    def test_same_file_is_not_uploaded_twice(self):
        pdf_store.upload("co", "doc-a", PDF)
        posts = len([c for c in self.storage.calls if c[0] == "POST"])
        self.assertEqual(pdf_store.upload("co", "doc-a", PDF), "same")
        self.assertEqual(len([c for c in self.storage.calls if c[0] == "POST"]), posts)
        self.assertEqual(len(self.db.tables["kb_pdf_files"]), 1)

    def test_a_changed_file_is_kept_next_to_the_old_one(self):
        pdf_store.upload("co", "doc-a", PDF)
        pdf_store.upload("co", "doc-a", PDF + b" v2")
        self.assertEqual(len(self.storage.objects), 2)
        self.assertEqual(self.db.tables["kb_document_versions"][0]["pdf_sha256"], pdf_store.sha256(PDF + b" v2"))

    def test_download_returns_the_same_bytes_and_checks_the_hash(self):
        pdf_store.upload("co", "doc-a", PDF)
        self.assertEqual(pdf_store.download("co", "doc-a"), PDF)
        key = next(iter(self.storage.objects))
        self.storage.objects[key] = b"%PDF tampered"
        with self.assertRaises(pdf_store.PdfError):
            pdf_store.download("co", "doc-a")

    def test_refuses_non_pdf_and_oversize_and_missing(self):
        with self.assertRaises(pdf_store.PdfError):
            pdf_store.upload("co", "doc-a", b"<html>")
        with mock.patch.object(pdf_store, "MAX_BYTES", 5):
            with self.assertRaises(pdf_store.PdfError):
                pdf_store.upload("co", "doc-a", PDF)
        with self.assertRaises(pdf_store.PdfError):
            pdf_store.download("co", "no-such-doc")

    def test_document_not_in_the_database_yet_is_stored_without_a_version_link(self):
        said = []
        pdf_store.upload("co", "doc-new", PDF, out=said.append)
        self.assertEqual(len(self.db.tables["kb_pdf_files"]), 1)
        self.assertTrue(any("kb_store sync" in line for line in said))

    def test_upload_command_skips_lessons_and_fetches_missing_pdfs(self):
        recs = [{"docId": "d1", "url": "https://x/d1.pdf#page=2"}, {"docId": "lessons", "url": "#/learn/x"},
                {"docId": "d2", "url": "https://x/viewer/9"}]
        with tempfile.TemporaryDirectory() as folder, mock.patch("poc.qa.load_records", return_value=recs), \
                mock.patch("poc.qa.qa_companies", return_value={"co": {}}), \
                mock.patch.object(pdf_store, "_download", return_value=PDF) as fetched:
            self.assertEqual(pdf_store.main(["upload", "co", "--dir", folder, "--fetch"]), 0)
        fetched.assert_called_once_with("https://x/d1.pdf")  # the viewer page is not a PDF link; lessons skipped
        self.assertEqual([row["doc_id"] for row in pdf_store.listing("co")], ["d1"])

    def test_listing_by_company(self):
        pdf_store.upload("co", "doc-a", PDF)
        self.assertEqual([row["doc_id"] for row in pdf_store.listing("co")], ["doc-a"])
        self.assertEqual(pdf_store.listing("other"), [])

    def test_add_doc_helper_keeps_the_pdf_and_survives_a_storage_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.pdf"
            path.write_bytes(PDF)
            doc, said = {"docId": "doc-a", "url": "https://x/a.pdf"}, []
            self.assertEqual(add_doc._store_pdf("co", doc, path, None, said.append), "uploaded")
            self.assertEqual(add_doc._store_pdf("co", doc, path, None, said.append), "same")
            self.storage.objects.clear()
            with mock.patch.object(pdf_store, "_raw", side_effect=pdf_store.PdfError("down")):
                path.write_bytes(PDF + b"2")
                self.assertIsNone(add_doc._store_pdf("co", doc, path, None, said.append))
            self.assertIsNone(add_doc._store_pdf("co", doc, Path(folder) / "none.pdf", None, said.append))


if __name__ == "__main__":
    unittest.main()
