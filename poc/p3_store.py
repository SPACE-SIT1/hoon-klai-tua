"""Isolated Supabase staging persistence for P3 expansion workflows."""
from datetime import datetime, timedelta, timezone
import secrets
from urllib.parse import quote

from . import events, p2_store

AuthError = p2_store.AuthError

ALLOWED_SYMBOLS = {'CPALL', 'ADVANC', 'BJC', 'OSP', 'MINT'}
ALLOWED_CUSTOMER_LEVELS = {'free', 'customer', 'starter', 'investor'}


def get_state(environ, opener=None):
    """Load the signed-in user's P3 portfolio positions and program/level state."""
    user = p2_store.authenticate_user(environ, opener=opener)
    base, headers = user['config']['url'], user['headers']
    uid = quote(user['id'], safe='')
    portfolio = p2_store._request_json(
        f'{base}/rest/v1/p3_portfolios?user_id=eq.{uid}&order=symbol.asc&select=symbol,shares,note,updated_at',
        headers,
        opener=opener,
    ) or []
    programs = p2_store._request_json(
        f'{base}/rest/v1/p3_programs?user_id=eq.{uid}&select=joined,budget_seen,referral_code,friends_count,customer_level,updated_at',
        headers,
        opener=opener,
    ) or []
    default_program = {
        'joined': False,
        'budget_seen': False,
        'referral_code': None,
        'friends_count': 0,
        'customer_level': 'free',
    }
    return {
        'user': {'id': user['id'], 'email': user['email']},
        'portfolio': portfolio,
        'program': programs[0] if programs else default_program,
    }


def save_portfolio(environ, payload, opener=None):
    """Upsert or delete a simulated portfolio holding for one of the 5 covered stocks."""
    if not isinstance(payload, dict):
        raise ValueError('payload must be an object')
    symbol = (payload.get('symbol') or '').strip().upper() if isinstance(payload.get('symbol'), str) else ''
    if symbol not in ALLOWED_SYMBOLS:
        raise ValueError('invalid symbol')
    try:
        shares = int(payload.get('shares', 0))
    except (TypeError, ValueError) as error:
        raise ValueError('invalid shares') from error
    if shares < 0 or shares > 10_000_000:
        raise ValueError('invalid shares')
    note = (payload.get('note') or '').strip() if isinstance(payload.get('note'), str) else ''
    if len(note) > 500:
        raise ValueError('note too long')

    user = p2_store.authenticate_user(environ, opener=opener)
    base, headers = user['config']['url'], user['headers']
    uid = quote(user['id'], safe='')
    if shares == 0:
        p2_store._request_json(
            f'{base}/rest/v1/p3_portfolios?user_id=eq.{uid}&symbol=eq.{quote(symbol, safe="")}',
            headers,
            method='DELETE',
            opener=opener,
        )
        return {'symbol': symbol, 'deleted': True}

    row = {'user_id': user['id'], 'symbol': symbol, 'shares': shares, 'note': note}
    rows = p2_store._request_json(
        f'{base}/rest/v1/p3_portfolios',
        {**headers, 'Prefer': 'resolution=merge-duplicates,return=representation'},
        method='POST',
        body=row,
        opener=opener,
    ) or []
    return rows[0] if rows else row


def save_program(environ, payload, opener=None):
    """Update Start Small progress, referral code, friend count, or customer level."""
    if not isinstance(payload, dict):
        raise ValueError('payload must be an object')
    if 'customerLevel' in payload and payload['customerLevel'] not in ALLOWED_CUSTOMER_LEVELS:
        raise ValueError('invalid customerLevel')

    user = p2_store.authenticate_user(environ, opener=opener)
    base, headers = user['config']['url'], user['headers']
    uid = quote(user['id'], safe='')
    existing = p2_store._request_json(
        f'{base}/rest/v1/p3_programs?user_id=eq.{uid}&select=joined,budget_seen,referral_code,friends_count,customer_level',
        headers,
        opener=opener,
    ) or []
    prev = existing[0] if existing else {
        'joined': False,
        'budget_seen': False,
        'referral_code': None,
        'friends_count': 0,
        'customer_level': 'free',
    }

    code = prev.get('referral_code')
    if payload.get('generateCode') and not code:
        code = 'HKT-' + secrets.token_hex(3).upper()
    friends = int(prev.get('friends_count') or 0)
    if payload.get('addFriend') and friends < 10_000:
        friends += 1

    row = {
        'user_id': user['id'],
        'joined': bool(payload['joined']) if 'joined' in payload else bool(prev.get('joined', False)),
        'budget_seen': bool(payload['budgetSeen']) if 'budgetSeen' in payload else bool(prev.get('budget_seen', False)),
        'referral_code': code,
        'friends_count': friends,
        'customer_level': payload.get('customerLevel') or prev.get('customer_level') or 'free',
    }
    rows = p2_store._request_json(
        f'{base}/rest/v1/p3_programs',
        {**headers, 'Prefer': 'resolution=merge-duplicates,return=representation'},
        method='POST',
        body=row,
        opener=opener,
    ) or []
    return rows[0] if rows else row


def get_dashboard(days=None, *, opener=None, stats_fn=None):
    """Return non-PII aggregate staging counts alongside anonymous web event stats."""
    raw_days = (days or '').strip().lower() if isinstance(days, str) else ''
    if raw_days in ('', 'all'):
        period, since = 'all', None
    elif raw_days in ('7', '30'):
        period = f'{raw_days}d'
        since = (datetime.now(timezone.utc) - timedelta(days=int(raw_days))).isoformat()
    else:
        raise ValueError('invalid days')

    config = p2_store.public_config()
    if not config:
        raise AuthError(503, 'p3 staging is not configured')
    headers = {'apikey': config['anonKey'], 'Authorization': 'Bearer ' + config['anonKey']}
    summary = p2_store._request_json(
        config['url'] + '/rest/v1/rpc/p3_dashboard_summary',
        headers,
        method='POST',
        body={},
        opener=opener,
    )
    stats_fn = stats_fn or (lambda s=None: events.stats(s))
    return {
        'period': period,
        'since': since,
        'fetchedAt': datetime.now(timezone.utc).isoformat(),
        'staging': summary if isinstance(summary, dict) else {},
        'stats': stats_fn(since) or {},
    }
