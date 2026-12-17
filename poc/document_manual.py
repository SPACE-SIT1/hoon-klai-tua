"""Submit a known public BJC or MINT PDF to private staging for review."""
import argparse
import hashlib
import json
from urllib.parse import urlparse
from urllib.request import Request, build_opener
from . import document_blob, document_discovery, document_monitor, i3_sync

HOSTS = {
    'bjc': {'weblink.set.or.th', 'bjc.listedcompany.com', 'investor.bjc.co.th'},
    'mint': {'weblink.set.or.th', 'www.minor.com'},
}


def validate(company, url):
    parsed = urlparse(url)
    if (company not in HOSTS or parsed.scheme != 'https' or parsed.hostname not in HOSTS[company]
            or parsed.username or parsed.password or parsed.port not in (None, 443)
            or parsed.query or parsed.fragment or not parsed.path.lower().endswith('.pdf')):
        raise ValueError('Use a direct HTTPS PDF link on an allowed company or SET host, without query parameters')
    return url


def fetch_allowed(url, hosts):
    request = Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; HoonKlaiTua/1.0; educational prototype)'})
    with build_opener(document_discovery.AllowedRedirects(hosts)).open(request, timeout=60) as response:
        data = response.read(document_monitor.MAX_BYTES + 1)
    if len(data) > document_monitor.MAX_BYTES:
        raise ValueError('PDF exceeds 50 MB')
    return data


def submit(db, company, url, stage=None):
    validate(company, url)
    digest = hashlib.sha256(url.encode('utf-8')).hexdigest()[:24]
    source = {'id': f'manual-{company}-{digest}', 'company': company, 'url': url}
    if stage is None:
        stage = lambda path, entry: document_monitor.check_document(
            path, entry, fetch=lambda link: fetch_allowed(link, HOSTS[company]))
    return stage(db, source)


def main():
    parser = argparse.ArgumentParser(description='Stage a manually supplied BJC or MINT PDF for review')
    parser.add_argument('--db', required=True)
    parser.add_argument('--company', choices=sorted(HOSTS), required=True)
    parser.add_argument('--url', required=True)
    parser.add_argument('--blob', action='store_true')
    parser.add_argument('--require-i3', action='store_true')
    parser.add_argument('--blob-prefix', default=document_blob.DEFAULT_PREFIX)
    args = parser.parse_args()
    validate(args.company, args.url)
    if args.blob:
        document_blob.pull_state(args.db, prefix=args.blob_prefix)
    result = submit(args.db, args.company, args.url)
    payload = {'mode': 'manual', 'company': args.company, 'document': result}
    if args.blob:
        payload['blobUploaded'] = document_blob.push_state(args.db, report=payload, prefix=args.blob_prefix)
    failed = False
    if i3_sync.configured():
        try:
            payload['i3Sync'] = i3_sync.reconcile_sqlite(args.db)
            failed = bool(payload['i3Sync']['failed'])
        except Exception as error:
            payload['i3Sync'] = {'synced': [], 'failed': [{'source': 'reconciliation', 'error': type(error).__name__}]}
            failed = True
    elif args.require_i3:
        payload['i3Sync'] = {'synced': [], 'failed': [{'source': 'configuration', 'error': 'NotConfigured'}]}
        failed = True
    if failed:
        print('::error::I3 staging sync incomplete; inspect i3Sync. The next run retries.', flush=True)
    print(json.dumps(payload, ensure_ascii=False), flush=True)
    if failed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
