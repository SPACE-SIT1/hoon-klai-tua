import io
import json
import tempfile
import unittest
from pathlib import Path

from poc import document_blob, document_monitor


class _Resp:
    def __init__(self, data):
        self._buf = io.BytesIO(data)

    def read(self, n=-1):
        return self._buf.read(n)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class DocumentBlobTest(unittest.TestCase):
    def test_push_and_pull_roundtrip_with_mock_blob(self):
        store = {}

        def fake_open(request, timeout=30):
            method = request.get_method()
            url = request.full_url
            if method == 'GET' and url.startswith(document_blob.BLOB_API):
                prefix = url.split('prefix=', 1)[1]
                blobs = [{'pathname': k, 'url': f'https://private.blob/{k}'}
                         for k in sorted(store) if k.startswith(prefix)]
                return _Resp(json.dumps({'blobs': blobs}).encode())
            if method == 'PUT':
                pathname = url.split(document_blob.BLOB_API + '/', 1)[1]
                self.assertEqual(request.get_header('X-vercel-blob-access'), 'private')
                self.assertEqual(request.get_header('X-add-random-suffix'), '0')
                self.assertEqual(request.get_header('X-allow-overwrite'), '1')
                store[pathname] = request.data
                return _Resp(json.dumps({'pathname': pathname, 'url': f'https://private.blob/{pathname}'}).encode())
            if method == 'GET' and url.startswith('https://private.blob/'):
                pathname = url.split('https://private.blob/', 1)[1]
                return _Resp(store[pathname])
            raise AssertionError(f'Unexpected request: {method} {url}')

        with tempfile.TemporaryDirectory() as tmp:
            db1 = Path(tmp) / 'staging1.sqlite'
            source = {'id': 'cpall-1', 'company': 'cpall', 'url': 'https://example.org/a.pdf'}
            res = document_monitor.check_document(db1, source, lambda _: b'%PDF-1.4 sample', lambda _: ['sample text' * 4])
            uploaded = document_blob.push_state(db1, report={'sources': [res]}, token='tok', opener=fake_open)
            self.assertEqual(
                uploaded,
                ['i2-staging/staging.sqlite', 'i2-staging/report.json', f"i2-staging/pdfs/cpall-1/{res['sha256']}.pdf"],
            )
            # Second push without changes should not re-upload the PDF
            uploaded2 = document_blob.push_state(db1, token='tok', opener=fake_open)
            self.assertEqual(uploaded2, ['i2-staging/staging.sqlite', 'i2-staging/report.json'])

            db2 = Path(tmp) / 'staging2.sqlite'
            self.assertTrue(document_blob.pull_state(db2, token='tok', opener=fake_open))
            self.assertEqual(db2.read_bytes(), db1.read_bytes())
