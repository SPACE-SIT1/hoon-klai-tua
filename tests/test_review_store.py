import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from poc import review_store

class ReviewStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / 'stage.sqlite'
        with sqlite3.connect(self.db) as conn:
            conn.execute('CREATE TABLE document_versions (id INTEGER PRIMARY KEY, source_id TEXT, company TEXT, sha256 TEXT, pages_json TEXT)')
            conn.execute('INSERT INTO document_versions (source_id, company, sha256, pages_json) VALUES (?, ?, ?, ?)', ('doc', 'cpall', 'a' * 64, json.dumps(['first', 'second'])))
        review_store.initialize(self.db)

    def test_review_and_audit_are_saved_together(self):
        item = review_store.create(self.db, 'item', 'cpall', 'doc', 'a' * 64, 1, 'Test', 'writer', 'drafter')
        submitted = review_store.act(self.db, 'item', item['revision'], 'submit', 'writer', 'drafter')
        approved = review_store.act(self.db, 'item', submitted['revision'], 'approve', 'reviewer', 'reviewer')
        self.assertEqual(approved['reviewed_by'], 'reviewer')
        events = review_store.history(self.db, 'item')
        self.assertEqual([event['action'] for event in events], ['create', 'submit', 'approve'])
        self.assertEqual(events[-1]['after']['reviewed_by'], 'reviewer')

    def test_stale_revision_does_not_write_event(self):
        item = review_store.create(self.db, 'item', 'cpall', 'doc', 'a' * 64, 1, 'Test', 'writer', 'drafter')
        review_store.act(self.db, 'item', item['revision'], 'submit', 'writer', 'drafter')
        with self.assertRaises(ValueError):
            review_store.act(self.db, 'item', item['revision'], 'approve', 'reviewer', 'reviewer')
        self.assertEqual(len(review_store.history(self.db, 'item')), 2)

    def test_new_document_version_prevents_approval_and_marks_needs_review(self):
        item = review_store.create(self.db, 'item', 'cpall', 'doc', 'a' * 64, 1, 'Test', 'writer', 'drafter')
        pending = review_store.act(self.db, 'item', item['revision'], 'submit', 'writer', 'drafter')
        with sqlite3.connect(self.db) as conn:
            conn.execute('INSERT INTO document_versions (source_id, company, sha256, pages_json) VALUES (?, ?, ?, ?)', ('doc', 'cpall', 'b' * 64, json.dumps(['new'])))
        with self.assertRaises(ValueError):
            review_store.act(self.db, 'item', pending['revision'], 'approve', 'reviewer', 'reviewer')
        changed = review_store.refresh(self.db, 'item')
        self.assertEqual(changed['status'], 'needs_review')
        self.assertEqual(review_store.history(self.db, 'item')[-1]['action'], 'source_changed')

    def test_rejects_missing_source_or_invalid_page(self):
        with self.assertRaises(ValueError):
            review_store.create(self.db, 'item', 'cpall', 'doc', 'a' * 64, 3, 'Test', 'writer', 'drafter')
        with self.assertRaises(ValueError):
            review_store.create(self.db, 'item', 'mint', 'doc', 'a' * 64, 1, 'Test', 'writer', 'drafter')

    def test_revise_after_source_change_records_new_evidence(self):
        item = review_store.create(self.db, 'item', 'cpall', 'doc', 'a' * 64, 1, 'Original', 'writer', 'drafter')
        with sqlite3.connect(self.db) as conn:
            conn.execute('INSERT INTO document_versions (source_id, company, sha256, pages_json) VALUES (?, ?, ?, ?)', ('doc', 'cpall', 'b' * 64, json.dumps(['new'])))
        stale = review_store.refresh(self.db, 'item')
        with self.assertRaises(ValueError):
            review_store.revise(self.db, 'item', stale['revision'], 'writer', 'drafter', 'Updated', 2)
        revised = review_store.revise(self.db, 'item', stale['revision'], 'writer', 'drafter', 'Updated', 1)
        self.assertEqual((revised['source_hash'], revised['status']), ('b' * 64, 'draft'))
        self.assertEqual(review_store.history(self.db, 'item')[-1]['action'], 'revise')

    def test_refresh_all_marks_affected_items_once(self):
        item = review_store.create(self.db, 'item', 'cpall', 'doc', 'a' * 64, 1, 'Test', 'writer', 'drafter')
        review_store.act(self.db, 'item', item['revision'], 'submit', 'writer', 'drafter')
        with sqlite3.connect(self.db) as conn:
            conn.execute('INSERT INTO document_versions (source_id, company, sha256, pages_json) VALUES (?, ?, ?, ?)', ('doc', 'cpall', 'b' * 64, json.dumps(['new'])))
        self.assertEqual(review_store.refresh_all(self.db), ['item'])
        self.assertEqual(review_store.refresh_all(self.db), [])
        self.assertEqual(len(review_store.history(self.db, 'item')), 3)
