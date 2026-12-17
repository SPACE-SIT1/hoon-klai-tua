"""Local I3 review prototype for an I2 SQLite staging copy.

This module does not authenticate users. Never expose it to a network or use it
as a production approval system until a trusted identity layer is integrated.
"""
import json
import sqlite3
from datetime import datetime, timezone
from . import review_workflow


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def initialize(path):
    with sqlite3.connect(str(path), timeout=30) as conn:
        conn.executescript('''
            CREATE TABLE IF NOT EXISTS review_items (id TEXT PRIMARY KEY, data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS review_events (id INTEGER PRIMARY KEY, item_id TEXT NOT NULL,
                data TEXT NOT NULL, FOREIGN KEY (item_id) REFERENCES review_items(id));
        ''')


def _source(conn, company, source_id):
    row = conn.execute('SELECT sha256, pages_json FROM document_versions WHERE source_id = ? AND company = ? ORDER BY id DESC LIMIT 1', (source_id, company)).fetchone()
    if not row:
        raise ValueError('staged source not found')
    return row[0], json.loads(row[1])


def _load(conn, item_id):
    row = conn.execute('SELECT data FROM review_items WHERE id = ?', (item_id,)).fetchone()
    if not row:
        raise ValueError('review item not found')
    return json.loads(row[0])


def _save(conn, before, after, event):
    if before is None:
        conn.execute('INSERT INTO review_items VALUES (?, ?)', (after['id'], json.dumps(after, ensure_ascii=False)))
    else:
        conn.execute('UPDATE review_items SET data = ? WHERE id = ?', (json.dumps(after, ensure_ascii=False), after['id']))
    event = {**event, 'before': before, 'after': after}
    conn.execute('INSERT INTO review_events (item_id, data) VALUES (?, ?)', (after['id'], json.dumps(event, ensure_ascii=False)))


def create(path, item_id, company, source_id, source_hash, page, text, actor, role):
    if role != 'drafter' or not isinstance(actor, str) or not actor.strip():
        raise PermissionError('only a drafter may create')
    if not isinstance(item_id, str) or not item_id.strip() or len(item_id) > 120:
        raise ValueError('item ID required')
    if not isinstance(text, str) or not text.strip() or len(text) > 10000:
        raise ValueError('text required')
    with sqlite3.connect(str(path), timeout=30) as conn:
        conn.execute('BEGIN IMMEDIATE')
        current, pages = _source(conn, company, source_id)
        if current != source_hash or not review_workflow._valid_hash(source_hash):
            raise ValueError('source version changed')
        if isinstance(page, bool) or not isinstance(page, int) or page < 1 or page > len(pages):
            raise ValueError('page is outside staged document')
        item = {'id': item_id, 'company': company, 'text': text.strip(), 'page': page,
                'source_id': source_id, 'source_hash': source_hash, 'status': 'draft',
                'revision': 1, 'reviewed_by': None, 'reviewed_at': None}
        event = {'item_id': item_id, 'actor': actor.strip(), 'role': role, 'action': 'create', 'at': _now()}
        _save(conn, None, item, event)
        return item


def act(path, item_id, revision, action, actor, role, reason=''):
    with sqlite3.connect(str(path), timeout=30) as conn:
        conn.execute('BEGIN IMMEDIATE')
        before = _load(conn, item_id)
        if revision != before['revision']:
            raise ValueError('item was changed by another user')
        source_hash, _ = _source(conn, before['company'], before['source_id'])
        after, event = review_workflow.transition(before, action, actor, role, source_hash, _now(), reason)
        _save(conn, before, after, event)
        return after


def refresh(path, item_id):
    with sqlite3.connect(str(path), timeout=30) as conn:
        conn.execute('BEGIN IMMEDIATE')
        before = _load(conn, item_id)
        source_hash, _ = _source(conn, before['company'], before['source_id'])
        after, event = review_workflow.source_changed(before, source_hash, _now())
        if event:
            _save(conn, before, after, event)
        return after


def history(path, item_id):
    with sqlite3.connect(str(path), timeout=30) as conn:
        return [json.loads(row[0]) for row in conn.execute('SELECT data FROM review_events WHERE item_id = ? ORDER BY id', (item_id,))]


def revise(path, item_id, revision, actor, role, text, page):
    with sqlite3.connect(str(path), timeout=30) as conn:
        conn.execute('BEGIN IMMEDIATE')
        before = _load(conn, item_id)
        if revision != before['revision']:
            raise ValueError('item was changed by another user')
        source_hash, pages = _source(conn, before['company'], before['source_id'])
        if isinstance(page, bool) or not isinstance(page, int) or page < 1 or page > len(pages):
            raise ValueError('page is outside staged document')
        after, event = review_workflow.revise(before, actor, role, text, page, source_hash, _now())
        _save(conn, before, after, event)
        return after


def list_items(path):
    with sqlite3.connect(str(path), timeout=30) as conn:
        return [json.loads(row[0]) for row in conn.execute('SELECT data FROM review_items ORDER BY id')]


def refresh_all(path):
    changed = []
    with sqlite3.connect(str(path), timeout=30) as conn:
        conn.execute('BEGIN IMMEDIATE')
        items = [json.loads(row[0]) for row in conn.execute('SELECT data FROM review_items ORDER BY id')]
        for before in items:
            source_hash, _ = _source(conn, before['company'], before['source_id'])
            after, event = review_workflow.source_changed(before, source_hash, _now())
            if event:
                _save(conn, before, after, event)
                changed.append(before['id'])
    return changed
