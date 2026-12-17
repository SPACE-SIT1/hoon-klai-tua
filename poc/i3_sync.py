"""Sync staged I2 document versions into I3 staging (i3_sources / needs_review)."""
import argparse
import json
import logging
import os
import sqlite3
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

LOGGER = logging.getLogger(__name__)


def _config():
    url = os.environ.get('I3_SUPABASE_URL', '').strip().rstrip('/')
    key = os.environ.get('I3_SUPABASE_SERVICE_ROLE_KEY', '').strip()
    parsed = urlparse(url)
    if (not url or not key or parsed.scheme != 'https' or not parsed.hostname
            or not parsed.hostname.endswith('.supabase.co') or parsed.path):
        return None, None
    return url, key


def configured():
    return _config()[0] is not None


def ingest_source(source_id, company_id, sha256, url, pages, *, opener=urlopen):
    base, key = _config()
    if not base:
        return False
    request = Request(
        f'{base}/rest/v1/rpc/i3_ingest_source',
        data=json.dumps({
            'p_source_id': source_id,
            'p_company_id': company_id,
            'p_hash': sha256,
            'p_url': url,
            'p_pages': int(pages),
        }).encode('utf-8'),
        headers={'apikey': key, 'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'},
        method='POST',
    )
    with opener(request, timeout=15) as response:
        response.read(1024)
    return True


def sync_reports(reports, *, ingest=None):
    """Push new/changed staged documents from pipeline reports into I3 staging."""
    if ingest is None:
        if not configured():
            return []
        ingest = ingest_source
    synced = []
    for report in reports:
        company = report.get('company')
        for doc in report.get('documents', []):
            if doc.get('status') not in ('new', 'changed'):
                continue
            pages = (doc.get('quality') or {}).get('pages', 0)
            source_id = doc.get('source')
            sha256 = doc.get('sha256')
            url = doc.get('url')
            if not (source_id and company and sha256 and url and pages >= 1):
                continue
            try:
                if ingest(source_id, company, sha256, url, pages):
                    synced.append(source_id)
            except Exception as error:
                LOGGER.warning('I3 source sync failed for %s: %s', source_id, type(error).__name__)
    return synced


def sync_sqlite(db_path, *, ingest=None):
    """Backfill latest version of every staged document in SQLite into I3 staging."""
    if ingest is None:
        if not configured():
            return []
        ingest = ingest_source
    if not Path(db_path).exists():
        return []
    with sqlite3.connect(str(db_path)) as db:
        has_table = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='document_versions'"
        ).fetchone()
        if not has_table:
            return []
        rows = db.execute('''
            SELECT v.source_id, v.company, v.sha256, v.url, v.pages_json
            FROM document_versions v
            INNER JOIN (
                SELECT source_id, MAX(id) AS max_id FROM document_versions GROUP BY source_id
            ) latest ON latest.max_id = v.id
            ORDER BY v.id
        ''').fetchall()
    synced = []
    for source_id, company, sha256, url, pages_json in rows:
        pages = len(json.loads(pages_json))
        if pages >= 1 and ingest(source_id, company, sha256, url, pages):
            synced.append(source_id)
    return synced


def main():
    parser = argparse.ArgumentParser(description='Sync staged I2 SQLite document versions into I3 staging')
    parser.add_argument('--db', required=True, help='Path to I2 staging SQLite database')
    args = parser.parse_args()
    if not configured():
        raise SystemExit('I3_SUPABASE_URL and I3_SUPABASE_SERVICE_ROLE_KEY are required')
    synced = sync_sqlite(args.db)
    print(json.dumps({'synced': synced, 'count': len(synced)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
