"""Run approved discovery sources and stage a bounded number of their PDFs."""
import argparse
import hashlib
import json
import threading
from datetime import datetime, timezone
from urllib.parse import urlparse
from . import document_discovery, document_monitor


def run_source(db, source, discover=document_discovery.scan, stage=document_monitor.check_document, limit=None):
    if source.get('permission') != 'approved':
        return {'source': source['id'], 'status': 'skipped_permission', 'documents': []}
    report = {'source': source['id'], 'status': 'ok', 'documents': []}
    try:
        result = discover(db, source)
    except (OSError, ValueError) as error:
        report.update(status='error', error=type(error).__name__)
        return report
    candidates = result['candidates'] if limit is None else result['candidates'][:limit]
    report['remaining'] = len(result['candidates']) - len(candidates)
    for candidate in candidates:
        url = candidate['url']
        if not urlparse(url).path.lower().endswith('.pdf'):
            report['documents'].append({'url': url, 'status': 'needs_review', 'reason': 'viewer_link'})
            continue
        document_id = source['id'] + '-' + hashlib.sha256(url.encode('utf-8')).hexdigest()[:24]
        doc = {'id': document_id, 'company': source['company'], 'url': url}
        try:
            response = stage(db, doc)
            report['documents'].append({'url': url, **response})
        except Exception as error:
            report['status'] = 'error'
            report['documents'].append({'url': url, 'status': 'error', 'error': type(error).__name__})
    return report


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
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error('--limit must be positive')
    if args.interval_seconds is not None and args.interval_seconds < 60:
        parser.error('--interval-seconds must be at least 60')
    def run():
        with open(args.registry, encoding='utf-8') as file:
            sources = json.load(file)
        reports = [run_source(args.db, source, limit=args.limit) for source in sources]
        print(json.dumps({'checkedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                          'sources': reports}, ensure_ascii=False), flush=True)
        return not any(report['status'] == 'error' for report in reports)
    if args.interval_seconds:
        run_schedule(run, threading.Event().wait, args.interval_seconds)
    elif not run():
        raise SystemExit(1)


if __name__ == '__main__':
    main()
