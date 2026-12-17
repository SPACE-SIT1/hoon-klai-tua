import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ReviewDemoTest(unittest.TestCase):
    def test_cli_roundtrip_on_synthetic_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'stage.sqlite'
            with sqlite3.connect(db) as conn:
                conn.execute('CREATE TABLE document_versions (id INTEGER PRIMARY KEY, source_id TEXT, company TEXT, sha256 TEXT, pages_json TEXT)')
                conn.execute('INSERT INTO document_versions (source_id, company, sha256, pages_json) VALUES (?, ?, ?, ?)', ('doc', 'cpall', 'a' * 64, json.dumps(['page'])))
            def run(*args):
                return json.loads(subprocess.check_output([sys.executable, '-m', 'poc.review_demo', '--db', str(db), *args], text=True))
            run('init')
            created = run('create', '--id', 'item', '--company', 'cpall', '--source-id', 'doc', '--sha256', 'a' * 64, '--page', '1', '--text', 'Sample', '--actor', 'writer')
            pending = run('act', '--id', 'item', '--revision', str(created['revision']), '--action', 'submit', '--actor', 'writer', '--role', 'drafter')
            approved = run('act', '--id', 'item', '--revision', str(pending['revision']), '--action', 'approve', '--actor', 'reviewer', '--role', 'reviewer')
            self.assertEqual(approved['status'], 'approved')
            self.assertEqual(len(run('history', '--id', 'item')), 3)
