"""Stage versions of explicitly selected PDFs for human review.

This module does not publish to the knowledge base. The SQLite file is a
local test/staging store and must live outside the repository.
"""
import argparse
import hashlib
import json
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from . import add_doc, ingest

MAX_BYTES = 50 * 1024 * 1024


def fetch_pdf(url):
    request = Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; HoonKlaiTua/1.0; educational prototype)'})
    with urlopen(request, timeout=60) as response:
        if urlparse(response.geturl()).scheme != 'https':
            raise ValueError('redirect must use HTTPS')
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('PDF exceeds 50 MB')
    return data


def extract_pdf(data):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'document.pdf'
        path.write_bytes(data)
        return ingest.read_pdf(path)


def check_document(db_path, source, fetch=fetch_pdf, extract=extract_pdf):
    url = source['url']
    if urlparse(url).scheme != 'https' or not urlparse(url).hostname:
        raise ValueError('source must be an HTTPS URL')
    fetch_url = source.get('fetch_url', url)
    if urlparse(fetch_url).scheme != 'https' or not urlparse(fetch_url).hostname:
        raise ValueError('download must be an HTTPS URL')
    data = fetch(fetch_url)
    if not data.startswith(b'%PDF-') and source.get('viewer_hosts') and len(data) <= 3_000_000:
        from .document_discovery import viewer_pdfs
        links = viewer_pdfs(data.decode('utf-8', errors='replace'), fetch_url, source['viewer_hosts'])
        if len(links) == 1:
            data = fetch(links[0])
    if not data.startswith(b'%PDF-') or len(data) > MAX_BYTES:
        raise ValueError('invalid PDF or file exceeds 50 MB')
    digest = hashlib.sha256(data).hexdigest()
    pages = [ingest.normalize(page) for page in extract(data)]
    if not pages:
        raise ValueError('document has no pages')
    empty = [i for i, page in enumerate(pages, 1) if len(page.strip()) < ingest.MIN_PAGE_TEXT]
    records = [{'id': f"{source['id']}-p{i}", 'page': i, 'text': page}
               for i, page in enumerate(pages, 1) if page.strip()]
    quality = add_doc.quality_report(records, len(pages), empty)
    checked = datetime.now(timezone.utc).isoformat(timespec='seconds')
    with sqlite3.connect(str(db_path), timeout=30) as db:
        db.execute('''CREATE TABLE IF NOT EXISTS document_versions (
            id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, company TEXT NOT NULL,
            url TEXT NOT NULL, sha256 TEXT NOT NULL, checked_at TEXT NOT NULL,
            pdf BLOB NOT NULL, pages_json TEXT NOT NULL, quality_json TEXT NOT NULL)''')
        db.execute('BEGIN IMMEDIATE')
        latest = db.execute('SELECT id, sha256, company, url FROM document_versions WHERE source_id = ? ORDER BY id DESC LIMIT 1',
                            (source['id'],)).fetchone()
        if latest and (latest[2] != source['company'] or latest[3] != url):
            raise ValueError('source ID already belongs to a different company or URL')
        if latest and latest[1] == digest:
            db.execute('UPDATE document_versions SET checked_at = ? WHERE id = ?', (checked, latest[0]))
            return {'status': 'unchanged', 'source': source['id'], 'sha256': digest, 'checkedAt': checked, 'quality': quality}
        db.execute('''INSERT INTO document_versions
            (source_id, company, url, sha256, checked_at, pdf, pages_json, quality_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
            (source['id'], source['company'], url, digest, checked, data,
             json.dumps(pages, ensure_ascii=False), json.dumps(quality, ensure_ascii=False)))
    return {'status': 'changed' if latest else 'new', 'source': source['id'],
            'sha256': digest, 'checkedAt': checked, 'quality': quality}


def export_version(db_path, source_id, digest, destination):
    with sqlite3.connect(str(db_path)) as db:
        row = db.execute('SELECT pdf FROM document_versions WHERE source_id = ? AND sha256 = ? ORDER BY id DESC LIMIT 1',
                         (source_id, digest)).fetchone()
    if not row or hashlib.sha256(row[0]).hexdigest() != digest:
        raise ValueError('version missing or checksum does not match')
    with Path(destination).open('xb') as file:
        file.write(row[0])


def main():
    parser = argparse.ArgumentParser(description='Stage a PDF for review without publishing it')
    parser.add_argument('--db', required=True, help='Path to staging SQLite database')
    parser.add_argument('--source-id', required=True)
    parser.add_argument('--company', choices=add_doc.company_ids(), required=True)
    parser.add_argument('--url', required=True, help='Permitted HTTPS PDF URL')
    args = parser.parse_args()
    source = {'id': args.source_id, 'company': args.company, 'url': args.url}
    result = check_document(args.db, source)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
