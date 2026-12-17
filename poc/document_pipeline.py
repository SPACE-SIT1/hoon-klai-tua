"""Run approved discovery sources and stage a bounded number of their PDFs."""
import argparse
import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.error import HTTPError
from . import document_blob, document_discovery, document_monitor, i3_sync


def _candidate_id(source_id, url):
    return source_id + '-' + hashlib.sha256(url.encode('utf-8')).hexdigest()[:24]


def _order_candidates(db_path, source_id, candidates):
    """Order unchecked candidates first, then least-recently-checked, so --limit rotates across runs."""
    if not db_path or not Path(str(db_path)).exists() or len(candidates) <= 1:
        return candidates
    try:
        with sqlite3.connect(str(db_path), timeout=30) as db:
            rows = db.execute(
                'SELECT source_id, MAX(checked_at) FROM document_versions WHERE source_id LIKE ? GROUP BY source_id',
                (f'{source_id}-%',),
            ).fetchall()
    except sqlite3.Error:
        return candidates
    last_checked = dict(rows)
    return sorted(
        candidates,
        key=lambda item: (0, '') if _candidate_id(source_id, item['url']) not in last_checked
        else (1, last_checked[_candidate_id(source_id, item['url'])]),
    )


def run_source(db, source, discover=document_discovery.scan, stage=document_monitor.check_document,
               limit=None, resolve=document_discovery.resolve_viewer):
    if source.get('permission') == 'manual':
        return {'source': source['id'], 'status': 'manual_input_required', 'documents': []}
    if source.get('permission') != 'approved':
        return {'source': source['id'], 'status': 'skipped_permission', 'documents': []}
    report = {'source': source['id'], 'company': source['company'], 'status': 'ok', 'documents': []}
    try:
        result = ({'candidates': [{'url': source['url']}]} if source.get('kind') == 'fixed_pdf'
                  else discover(db, source))
    except (OSError, ValueError) as error:
        report.update(status='error', error=type(error).__name__)
        if isinstance(error, HTTPError):
            report['httpStatus'] = error.code
        return report
    ordered = _order_candidates(db, source['id'], result['candidates'])
    candidates = ordered if limit is None else ordered[:limit]
    report['remaining'] = len(ordered) - len(candidates)
    for candidate in candidates:
        url = candidate['url']
        fetch_url = url
        if not urlparse(url).path.lower().endswith('.pdf'):
            try:
                fetch_url = resolve(url, source)
                parsed = urlparse(fetch_url)
                if parsed.scheme != 'https' or parsed.hostname not in source.get('viewer_hosts', source['allowed_hosts']):
                    raise ValueError('resolved PDF is not on an allowed host')
            except (OSError, ValueError) as error:
                report['status'] = 'error'
                report['documents'].append({'url': url, 'status': 'needs_review', 'reason': type(error).__name__})
                continue
        document_id = _candidate_id(source['id'], url)
        doc = {'id': document_id, 'company': source['company'], 'url': url, 'fetch_url': fetch_url,
               'viewer_hosts': source.get('viewer_hosts', source.get('allowed_hosts', []))}
        try:
            response = stage(db, doc)
            report['documents'].append({'url': url, **response})
        except Exception as error:
            report['status'] = 'error'
            failure = {'url': url, 'status': 'error', 'error': type(error).__name__}
            if isinstance(error, HTTPError):
                failure['httpStatus'] = error.code
            report['documents'].append(failure)
    return report


def failure_summary(reports):
    """Summarize incomplete sources without including document contents or URLs."""
    items = []
    for report in reports:
        source = report['source']
        status = report['status']
        if status in ('error', 'skipped_permission'):
            error = report.get('error')
            if report.get('httpStatus') is not None:
                error = f"HTTP {report['httpStatus']}"
            items.append(f"{source}: {status}" + (f" ({error})" if error else ''))
        for doc in report.get('documents', []):
            if doc.get('status') in ('error', 'needs_review'):
                error = doc.get('error') or doc.get('reason')
                if doc.get('httpStatus') is not None:
                    error = f"HTTP {doc['httpStatus']}"
                items.append(f"{source}: {doc['status']}" + (f" ({error})" if error else ''))
    return items


def run_schedule(run, wait, interval):
    while True:
        try:
            run()
        except Exception as error:
            print(json.dumps({'status': 'error', 'error': type(error).__name__}), flush=True)
        if wait(interval):
            return


def main():
    parser = argparse.ArgumentParser(description='Discover and stage approved documents')
    parser.add_argument('--db', required=True)
    parser.add_argument('--registry', required=True)
    parser.add_argument('--limit', type=int, help='Maximum PDFs per source for a trial run')
    parser.add_argument('--interval-seconds', type=int, help='Repeat on a persistent worker at this interval')
    parser.add_argument('--blob', action='store_true', help='Sync staging state to/from private Vercel Blob (BLOB_READ_WRITE_TOKEN)')
    parser.add_argument('--blob-prefix', default=document_blob.DEFAULT_PREFIX, help='Blob key prefix (default: i2-staging)')
    parser.add_argument('--require-i3', action='store_true', help='Fail if I3 staging is not configured or any source fails to sync')
    parser.add_argument('--allow-partial', action='store_true',
                        help='Exit 0 if at least one approved source succeeded (still records per-source errors)')
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error('--limit must be positive')
    if args.interval_seconds is not None and args.interval_seconds < 60:
        parser.error('--interval-seconds must be at least 60')
    def run():
        if args.blob:
            document_blob.pull_state(args.db, prefix=args.blob_prefix)
        with open(args.registry, encoding='utf-8') as file:
            sources = json.load(file)
        reports = [run_source(args.db, source, limit=args.limit) for source in sources]
        payload = {'checkedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'sources': reports}
        # Persist the I2 versions before attempting I3; a later run can retry every latest version.
        if args.blob:
            payload['blobUploaded'] = document_blob.push_state(args.db, report=payload, prefix=args.blob_prefix)
        i3_failed = False
        if i3_sync.configured():
            try:
                payload['i3Sync'] = i3_sync.reconcile_sqlite(args.db)
                i3_failed = bool(payload['i3Sync']['failed'])
            except Exception as error:
                payload['i3Sync'] = {'synced': [], 'failed': [{'source': 'reconciliation', 'error': type(error).__name__}]}
                i3_failed = True
        elif args.require_i3:
            payload['i3Sync'] = {'synced': [], 'failed': [{'source': 'configuration', 'error': 'NotConfigured'}]}
            i3_failed = True
        if i3_failed:
            print('::error::I3 staging sync incomplete; inspect i3Sync in the run output. The next run retries.', flush=True)
        print(json.dumps(payload, ensure_ascii=False), flush=True)
        for problem in failure_summary(reports):
            print(f'::warning::I2 {problem}', flush=True)
        has_error = any(report['status'] == 'error' for report in reports)
        has_ok = any(report['status'] == 'ok' for report in reports)
        return not i3_failed and ((not has_error) or (args.allow_partial and has_ok))
    if args.interval_seconds:
        run_schedule(run, threading.Event().wait, args.interval_seconds)
    elif not run():
        raise SystemExit(1)


if __name__ == '__main__':
    main()
