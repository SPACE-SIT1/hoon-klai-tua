"""Isolated Supabase staging persistence for P2 Controlled Pilot workflows."""
import json
import re
import secrets
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from . import review_auth

AuthError = review_auth.AuthError

ALLOWED_LEVELS = {'beginner', 'intermediate', 'advanced'}
ALLOWED_FREQS = {'weekly', 'daily'}
ALERT_CHANNELS = ('web', 'line', 'email')
ALERT_TOPICS = ('research', 'earnings', 'lesson', 'evolution')
STOCK_ID_RE = re.compile(r'^[a-z0-9_-]{1,24}$')
STAFF_BOOKING_STATUSES = {'accepted', 'completed', 'cancelled'}
UUID_RE = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', re.IGNORECASE)


def public_config():
    """Return staging Supabase config only on Vercel Preview when staging is enabled."""
    return review_auth.public_config()


def _request_json(url, headers, *, method='GET', body=None, opener=None):
    opener = opener or urlopen
    req_headers = {**headers, 'Accept': 'application/json'}
    data = None
    if body is not None:
        data = json.dumps(body).encode('utf-8')
        req_headers['Content-Type'] = 'application/json'
    req = Request(url, data=data, headers=req_headers, method=method)
    try:
        with opener(req, timeout=8) as resp:
            raw = resp.read(200_000)
            return json.loads(raw) if raw else None
    except HTTPError as error:
        if error.code in (401, 403):
            raise AuthError(401, 'authentication failed') from error
        raise AuthError(503, 'p2 staging request failed') from error
    except (URLError, OSError, ValueError, UnicodeDecodeError) as error:
        raise AuthError(503, 'p2 staging unavailable') from error


def authenticate_user(environ, opener=None):
    """Verify Supabase user JWT against isolated staging auth without trusting client claims."""
    config = public_config()
    if not config:
        raise AuthError(503, 'p2 staging is not configured')
    authorization = environ.get('HTTP_AUTHORIZATION', '')
    if not isinstance(authorization, str) or not authorization.startswith('Bearer ') or not authorization[7:].strip() or len(authorization) > 8192:
        raise AuthError(401, 'authentication required')
    headers = {'apikey': config['anonKey'], 'Authorization': authorization}
    user = _request_json(config['url'] + '/auth/v1/user', headers, opener=opener)
    user_id = user.get('id') if isinstance(user, dict) else None
    if not user_id:
        raise AuthError(401, 'authentication failed')
    return {'id': user_id, 'email': user.get('email') or '', 'config': config, 'headers': headers}


def get_state(environ, opener=None):
    """Load the signed-in user's workspace, alert prefs, consent logs, and bookings."""
    user = authenticate_user(environ, opener=opener)
    base, headers = user['config']['url'], user['headers']
    uid = quote(user['id'], safe='')
    ws = _request_json(f'{base}/rest/v1/p2_workspaces?user_id=eq.{uid}&select=watch,journal,level,updated_at', headers, opener=opener) or []
    prefs = _request_json(f'{base}/rest/v1/p2_alert_prefs?user_id=eq.{uid}&select=web,line,email,research,earnings,lesson,evolution,freq,updated_at', headers, opener=opener) or []
    logs = _request_json(f'{base}/rest/v1/p2_consent_logs?user_id=eq.{uid}&order=created_at.desc&limit=20&select=id,channel,granted,created_at', headers, opener=opener) or []
    bookings = _request_json(f'{base}/rest/v1/p2_expert_bookings?user_id=eq.{uid}&order=created_at.desc&limit=10&select=id,topic,slot,share_summary,status,created_at', headers, opener=opener) or []
    eopening = _request_json(f'{base}/rest/v1/p2_eopening_intents?user_id=eq.{uid}&order=created_at.desc&limit=5&select=id,referral_code,status,created_at', headers, opener=opener) or []
    return {
        'user': {'id': user['id'], 'email': user['email']},
        'workspace': ws[0] if ws else {'watch': [], 'journal': {}, 'level': 'beginner'},
        'prefs': prefs[0] if prefs else {'web': False, 'line': False, 'email': False, 'research': True, 'earnings': False, 'lesson': False, 'evolution': False, 'freq': 'weekly'},
        'consentLogs': logs,
        'bookings': bookings,
        'eopening': eopening,
    }


def save_workspace(environ, payload, opener=None):
    """Validate and upsert the signed-in user's watchlist, journal, and level."""
    if not isinstance(payload, dict):
        raise ValueError('payload must be an object')
    level = payload.get('level', 'beginner')
    if level not in ALLOWED_LEVELS:
        raise ValueError('invalid level')
    watch = payload.get('watch', [])
    if not isinstance(watch, list) or len(watch) > 50 or any(not isinstance(x, str) or not x.strip() or len(x) > 32 for x in watch):
        raise ValueError('invalid watch list')
    journal = payload.get('journal', {})
    if not isinstance(journal, dict) or len(journal) > 200:
        raise ValueError('invalid journal')

    user = authenticate_user(environ, opener=opener)
    base = user['config']['url']
    headers = {**user['headers'], 'Prefer': 'resolution=merge-duplicates,return=representation'}
    row = {'user_id': user['id'], 'watch': [x.strip() for x in watch], 'journal': journal, 'level': level}
    rows = _request_json(f'{base}/rest/v1/p2_workspaces', headers, method='POST', body=row, opener=opener) or []
    return rows[0] if rows else row


def save_prefs(environ, payload, opener=None):
    """Validate and upsert alert preferences, logging any channel consent changes."""
    if not isinstance(payload, dict):
        raise ValueError('payload must be an object')
    freq = payload.get('freq', 'weekly')
    if freq not in ALLOWED_FREQS:
        raise ValueError('invalid freq')

    user = authenticate_user(environ, opener=opener)
    base, headers = user['config']['url'], user['headers']
    uid = quote(user['id'], safe='')
    existing_rows = _request_json(f'{base}/rest/v1/p2_alert_prefs?user_id=eq.{uid}&select=web,line,email,research,earnings,lesson,evolution,freq', headers, opener=opener) or []
    prev = existing_rows[0] if existing_rows else {'web': False, 'line': False, 'email': False, 'research': True, 'earnings': False, 'lesson': False, 'evolution': False, 'freq': 'weekly'}

    row = {'user_id': user['id'], 'freq': freq}
    for key in ALERT_CHANNELS + ALERT_TOPICS:
        row[key] = bool(payload[key]) if key in payload else bool(prev.get(key, False))

    saved_rows = _request_json(
        f'{base}/rest/v1/p2_alert_prefs',
        {**headers, 'Prefer': 'resolution=merge-duplicates,return=representation'},
        method='POST',
        body=row,
        opener=opener,
    ) or [row]

    changes = [{'user_id': user['id'], 'channel': ch, 'granted': row[ch]} for ch in ALERT_CHANNELS if row[ch] != bool(prev.get(ch, False))]
    if changes:
        _request_json(f'{base}/rest/v1/p2_consent_logs', {**headers, 'Prefer': 'return=representation'}, method='POST', body=changes, opener=opener)

    return {'prefs': saved_rows[0], 'logged': len(changes)}


def create_booking(environ, payload, opener=None):
    """Create an Expert Connect booking request for the signed-in user."""
    if not isinstance(payload, dict):
        raise ValueError('payload must be an object')
    topic = (payload.get('topic') or '').strip() if isinstance(payload.get('topic'), str) else ''
    slot = (payload.get('slot') or '').strip() if isinstance(payload.get('slot'), str) else ''
    if not (1 <= len(topic) <= 200) or not (1 <= len(slot) <= 120):
        raise ValueError('topic and slot are required')
    share_summary = bool(payload.get('shareSummary', False))

    user = authenticate_user(environ, opener=opener)
    base, headers = user['config']['url'], {**user['headers'], 'Prefer': 'return=representation'}
    row = {'user_id': user['id'], 'topic': topic, 'slot': slot, 'share_summary': share_summary, 'status': 'requested'}
    rows = _request_json(f'{base}/rest/v1/p2_expert_bookings', headers, method='POST', body=row, opener=opener) or []
    return rows[0] if rows else row


def cancel_booking(environ, booking_id, opener=None):
    """Cancel an Expert Connect booking owned by the signed-in user."""
    if not isinstance(booking_id, str) or not UUID_RE.match(booking_id.strip()):
        raise ValueError('invalid booking id')
    user = authenticate_user(environ, opener=opener)
    base = user['config']['url']
    headers = {**user['headers'], 'Prefer': 'return=representation'}
    uid = quote(user['id'], safe='')
    bid = quote(booking_id.strip(), safe='')
    rows = _request_json(
        f'{base}/rest/v1/p2_expert_bookings?id=eq.{bid}&user_id=eq.{uid}',
        headers,
        method='PATCH',
        body={'status': 'cancelled'},
        opener=opener,
    ) or []
    return rows[0] if rows else {'id': booking_id.strip(), 'status': 'cancelled'}


def delete_my_data(environ, opener=None):
    """Delete all P2 staging rows for the signed-in user."""
    user = authenticate_user(environ, opener=opener)
    base, headers = user['config']['url'], user['headers']
    return _request_json(f'{base}/rest/v1/rpc/p2_delete_my_data', headers, method='POST', body={}, opener=opener)


def get_stock_votes(environ=None, opener=None):
    """Return aggregated next-stock vote counts (with per-user voted flag when signed in)."""
    config = public_config()
    if not config:
        raise AuthError(503, 'p2 staging is not configured')
    auth = (environ or {}).get('HTTP_AUTHORIZATION', '')
    token = auth if isinstance(auth, str) and auth.startswith('Bearer ') and auth[7:].strip() else 'Bearer ' + config['anonKey']
    headers = {'apikey': config['anonKey'], 'Authorization': token}
    rows = _request_json(config['url'] + '/rest/v1/rpc/p2_stock_vote_counts', headers, method='POST', body={}, opener=opener)
    return {'votes': rows if isinstance(rows, list) else []}


def toggle_stock_vote(environ, payload, opener=None):
    """Toggle the signed-in user's vote for a next-stock candidate."""
    if not isinstance(payload, dict) or not isinstance(payload.get('stockId'), str):
        raise ValueError('invalid stockId')
    stock_id = payload['stockId'].strip().lower()
    if not STOCK_ID_RE.match(stock_id):
        raise ValueError('invalid stockId')
    user = authenticate_user(environ, opener=opener)
    base, headers = user['config']['url'], user['headers']
    uid, sid = quote(user['id'], safe=''), quote(stock_id, safe='')
    existing = _request_json(f'{base}/rest/v1/p2_stock_votes?user_id=eq.{uid}&stock_id=eq.{sid}&select=stock_id', headers, opener=opener) or []
    if existing:
        _request_json(f'{base}/rest/v1/p2_stock_votes?user_id=eq.{uid}&stock_id=eq.{sid}', headers, method='DELETE', opener=opener)
    else:
        _request_json(f'{base}/rest/v1/p2_stock_votes', {**headers, 'Prefer': 'return=representation'}, method='POST',
                      body={'user_id': user['id'], 'stock_id': stock_id}, opener=opener)
    return get_stock_votes(environ, opener=opener)


def create_eopening_intent(environ, payload, opener=None):
    """Record a PDPA-consented E-Opening handoff intent with a generated referral code."""
    if not isinstance(payload, dict) or payload.get('consentPdpa') is not True:
        raise ValueError('PDPA consent is required')
    user = authenticate_user(environ, opener=opener)
    base = user['config']['url']
    headers = {**user['headers'], 'Prefer': 'return=representation'}
    code = 'TRINITY-HKT-' + secrets.token_hex(3).upper()
    row = {'user_id': user['id'], 'referral_code': code, 'consent_pdpa': True, 'status': 'handoff_ready'}
    rows = _request_json(f'{base}/rest/v1/p2_eopening_intents', headers, method='POST', body=row, opener=opener) or []
    return rows[0] if rows else row


def staff_bookings(environ, opener=None):
    """List all Expert Connect bookings for an authenticated I3/Trinity staff member."""
    staff = review_auth.authenticate(environ, opener=opener)
    config = public_config()
    headers = {'apikey': config['anonKey'], 'Authorization': environ['HTTP_AUTHORIZATION']}
    rows = _request_json(config['url'] + '/rest/v1/rpc/p2_staff_bookings', headers, method='POST', body={}, opener=opener)
    return rows if isinstance(rows, list) else []


def staff_update_booking(environ, payload, opener=None):
    """Update an Expert Connect booking status as an authenticated staff member."""
    if not isinstance(payload, dict):
        raise ValueError('payload must be an object')
    bid = (payload.get('id') or '').strip() if isinstance(payload.get('id'), str) else ''
    status = (payload.get('status') or '').strip() if isinstance(payload.get('status'), str) else ''
    if not UUID_RE.match(bid) or status not in STAFF_BOOKING_STATUSES:
        raise ValueError('invalid booking id or status')
    review_auth.authenticate(environ, opener=opener)
    config = public_config()
    headers = {'apikey': config['anonKey'], 'Authorization': environ['HTTP_AUTHORIZATION']}
    return _request_json(
        config['url'] + '/rest/v1/rpc/p2_staff_update_booking',
        headers,
        method='POST',
        body={'p_id': bid, 'p_status': status},
        opener=opener,
    )
