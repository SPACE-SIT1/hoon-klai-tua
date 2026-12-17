"""Record and inspect retrieval/eval quality snapshots over time (I5)."""
import argparse
import json
import os
import subprocess
from datetime import datetime, timezone

from . import document_blob, retrieval_benchmark

BLOB_PREFIX = 'i5-eval'
HISTORY_PATH = f'{BLOB_PREFIX}/history.json'
LIMITATION = 'Keyword-only local JSON benchmark (no query embedding or live LLM call).'


def _git_sha():
    try:
        return subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return 'unknown'


def run_snapshot(sha=None):
    """Run offline retrieval benchmark and return a structured quality snapshot."""
    result = retrieval_benchmark.run_offline(ks=(6, 10))
    rows = result['cases']
    companies = sorted({row['company'] for row in rows})
    by_company = {}
    for co in companies:
        subset = [row for row in rows if row['company'] == co]
        by_company[co] = {
            'cases': len(subset),
            'hit@6': round(retrieval_benchmark._mean(subset, 'hit@6'), 4),
            'hit@10': round(retrieval_benchmark._mean(subset, 'hit@10'), 4),
            'mrr': round(retrieval_benchmark._mean(subset, 'mrr'), 4),
        }
    imperfect = [
        {
            'company': row['company'],
            'question': row['question'],
            'mrr': round(row['metrics']['mrr'], 3),
            'hit@10': row['metrics']['hit@10'],
        }
        for row in rows
        if row['metrics']['mrr'] < 1.0
    ]
    return {
        'recordedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'sha': sha or _git_sha(),
        'method': 'keyword-only',
        'cases': len(rows),
        'excluded': len(result['excluded']),
        'hit@6': round(retrieval_benchmark._mean(rows, 'hit@6'), 4),
        'hit@10': round(retrieval_benchmark._mean(rows, 'hit@10'), 4),
        'mrr': round(retrieval_benchmark._mean(rows, 'mrr'), 4),
        'byCompany': by_company,
        'imperfect': imperfect,
        'limitation': LIMITATION,
    }


def append_history(history, snapshot, max_entries=100):
    items = list(history or [])
    items.append(snapshot)
    return items[-max_entries:]


def pull_history(*, token=None, opener=None):
    token = token or os.environ.get('BLOB_READ_WRITE_TOKEN', '').strip()
    if not token:
        return []
    kwargs = {'token': token}
    if opener is not None:
        kwargs['opener'] = opener
    blobs = document_blob.list_blobs(HISTORY_PATH, **kwargs)
    match = next((b for b in blobs if b.get('pathname') == HISTORY_PATH), None)
    if not match:
        return []
    raw = document_blob.get_blob(match['url'], **kwargs)
    data = json.loads(raw.decode('utf-8'))
    return data if isinstance(data, list) else []


def push_history(history, *, token=None, opener=None):
    token = token or os.environ.get('BLOB_READ_WRITE_TOKEN', '').strip()
    if not token:
        raise ValueError('BLOB_READ_WRITE_TOKEN is required')
    kwargs = {'token': token}
    if opener is not None:
        kwargs['opener'] = opener
    return document_blob.put_blob(
        HISTORY_PATH,
        json.dumps(history, ensure_ascii=False, indent=2).encode('utf-8'),
        'application/json',
        **kwargs,
    )


def format_markdown(history):
    lines = [
        '| Recorded At (UTC) | SHA | Method | Cases | Hit@6 | Hit@10 | MRR | Imperfect |',
        '| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |',
    ]
    for row in history:
        lines.append(
            f"| {row['recordedAt']} | `{row['sha']}` | {row['method']} | {row['cases']} | "
            f"{row['hit@6']:.3f} | {row['hit@10']:.3f} | {row['mrr']:.3f} | {len(row.get('imperfect', []))} |"
        )
    if history:
        lines.append('')
        lines.append(f"Limitation: {history[-1].get('limitation', LIMITATION)}")
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Record and view I5 evaluation trends')
    parser.add_argument('--sha', help='Commit SHA label for this snapshot')
    parser.add_argument('--blob', action='store_true', help='Pull and push history to private Vercel Blob')
    parser.add_argument('--markdown', action='store_true', help='Print Markdown trend table')
    args = parser.parse_args(argv)

    snapshot = run_snapshot(sha=args.sha)
    if args.blob:
        history = append_history(pull_history(), snapshot)
        push_history(history)
    else:
        history = [snapshot]

    if args.markdown:
        print(format_markdown(history))
    else:
        print(json.dumps({'latest': snapshot, 'historyCount': len(history)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
