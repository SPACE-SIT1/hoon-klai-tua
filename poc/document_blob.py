"""Persist I2 staging state (SQLite, reports, and staged PDFs) in private Vercel Blob."""
import json
import os
import sqlite3
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from . import document_report

BLOB_API = 'https://blob.vercel-storage.com'
API_VERSION = '7'
DEFAULT_PREFIX = 'i2-staging'


def _token():
    token = os.environ.get('BLOB_READ_WRITE_TOKEN', '').strip()
    if not token:
        raise ValueError('BLOB_READ_WRITE_TOKEN is required')
    return token


def _headers(token, extra=None):
    headers = {'Authorization': f'Bearer {token}', 'x-api-version': API_VERSION}
    if extra:
        headers.update(extra)
    return headers


def list_blobs(prefix=DEFAULT_PREFIX, *, token=None, opener=urlopen):
    token = token or _token()
    request = Request(f'{BLOB_API}?prefix={quote(prefix, safe="/")}', headers=_headers(token))
    with opener(request, timeout=30) as response:
        return json.loads(response.read()).get('blobs', [])


def put_blob(pathname, data, content_type='application/octet-stream', *, token=None, opener=urlopen):
    token = token or _token()
    request = Request(
        f'{BLOB_API}/{quote(pathname.lstrip("/"), safe="/")}',
        data=data,
        headers=_headers(token, {
            'Content-Type': content_type,
            'x-vercel-blob-access': 'private',
            'x-add-random-suffix': '0',
            'x-allow-overwrite': '1',
        }),
        method='PUT',
    )
    with opener(request, timeout=60) as response:
        return json.loads(response.read())


def get_blob(url, *, token=None, opener=urlopen):
    token = token or _token()
    request = Request(url, headers={'Authorization': f'Bearer {token}'})
    with opener(request, timeout=60) as response:
        return response.read()


def pull_state(db_path, *, prefix=DEFAULT_PREFIX, token=None, opener=urlopen):
    """Download staging.sqlite from private Vercel Blob if present; return True if restored."""
    token = token or _token()
    target = f'{prefix.rstrip("/")}/staging.sqlite'
    blobs = list_blobs(target, token=token, opener=opener)
    match = next((b for b in blobs if b.get('pathname') == target), None)
    if not match:
        return False
    data = get_blob(match['url'], token=token, opener=opener)
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    Path(db_path).write_bytes(data)
    return True


def push_state(db_path, report=None, *, prefix=DEFAULT_PREFIX, token=None, opener=urlopen):
    """Upload staging.sqlite, summary report.json, and any new/changed PDFs to private Vercel Blob."""
    token = token or _token()
    base = prefix.rstrip('/')
    uploaded = []
    db_file = Path(db_path)
    if db_file.exists():
        put_blob(f'{base}/staging.sqlite', db_file.read_bytes(), 'application/x-sqlite3', token=token, opener=opener)
        uploaded.append(f'{base}/staging.sqlite')
        summary = document_report.report(db_file)
        if report is not None:
            summary['lastRun'] = report
        put_blob(f'{base}/report.json', json.dumps(summary, ensure_ascii=False, indent=2).encode('utf-8'),
                 'application/json', token=token, opener=opener)
        uploaded.append(f'{base}/report.json')
        existing = {b.get('pathname') for b in list_blobs(f'{base}/pdfs/', token=token, opener=opener)}
        with sqlite3.connect(str(db_file)) as conn:
            has_versions = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='document_versions'"
            ).fetchone()
            rows = conn.execute('SELECT source_id, sha256, pdf FROM document_versions').fetchall() if has_versions else []
        for source_id, digest, pdf_bytes in rows:
            pdf_path = f'{base}/pdfs/{source_id}/{digest}.pdf'
            if pdf_path not in existing:
                put_blob(pdf_path, pdf_bytes, 'application/pdf', token=token, opener=opener)
                uploaded.append(pdf_path)
    return uploaded
