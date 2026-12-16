"""Report staged versions and discovery status without printing document contents."""
import argparse
import json
import sqlite3


def report(db_path):
    with sqlite3.connect(str(db_path)) as db:
        db.row_factory = sqlite3.Row
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        versions = []
        runs = []
        if 'document_versions' in tables:
            for row in db.execute('SELECT source_id, company, url, sha256, checked_at, quality_json FROM document_versions ORDER BY id DESC'):
                quality = json.loads(row['quality_json'])
                versions.append({'sourceId': row['source_id'], 'company': row['company'], 'url': row['url'],
                                 'sha256': row['sha256'], 'checkedAt': row['checked_at'],
                                 'pages': quality['pages'], 'emptyPages': quality['emptyPages'],
                                 'flaggedCount': len(quality['flagged']), 'counts': quality['counts']})
        if 'scan_runs' in tables:
            runs = [dict(row) for row in db.execute('SELECT source_id, checked_at, status, count, error FROM scan_runs ORDER BY id DESC')]
    return {'versions': versions, 'scans': runs}


def main():
    parser = argparse.ArgumentParser(description='List staged versions and scan status')
    parser.add_argument('--db', required=True)
    args = parser.parse_args()
    print(json.dumps(report(args.db), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
