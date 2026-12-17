"""Authenticate I3 reviewers via an isolated Supabase Auth project.

No client-provided identity or role is trusted. The membership RPC must enforce
its own authorization using auth.uid(); callers must still authorize actions.
"""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


class AuthError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def authenticate(environ, opener=None):
    base = os.environ.get('I3_SUPABASE_URL', '').rstrip('/')
    anon_key = os.environ.get('I3_SUPABASE_ANON_KEY', '')
    parsed = urlparse(base)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.path or not anon_key:
        raise AuthError(503, 'review authentication is not configured')
    authorization = environ.get('HTTP_AUTHORIZATION', '')
    if not isinstance(authorization, str) or not authorization.startswith('Bearer ') or not authorization[7:].strip() or len(authorization) > 8192:
        raise AuthError(401, 'authentication required')
    opener = opener or urlopen
    headers = {'apikey': anon_key, 'Authorization': authorization, 'Accept': 'application/json'}
    try:
        user_request = Request(base + '/auth/v1/user', headers=headers)
        with opener(user_request, timeout=8) as response:
            user = json.loads(response.read(20000))
        membership_request = Request(base + '/rest/v1/rpc/i3_current_user', data=b'{}',
                                     headers={**headers, 'Content-Type': 'application/json'}, method='POST')
        with opener(membership_request, timeout=8) as response:
            membership = json.loads(response.read(20000))
    except HTTPError as error:
        if error.code in (401, 403):
            raise AuthError(401, 'authentication failed') from error
        raise AuthError(503, 'review authentication unavailable') from error
    except (URLError, OSError, ValueError, UnicodeDecodeError) as error:
        raise AuthError(503, 'review authentication unavailable') from error
    roles = membership.get('roles') if isinstance(membership, dict) else None
    user_id = user.get('id') if isinstance(user, dict) else None
    if not user_id or not isinstance(roles, list) or not roles or membership.get('user_id') != user_id:
        raise AuthError(403, 'review access not granted')
    allowed_roles = {'drafter', 'reviewer', 'publisher'}
    if any(not isinstance(role, str) or role not in allowed_roles for role in roles):
        raise AuthError(403, 'invalid review membership')
    return {'id': user_id, 'roles': roles}


def public_config():
    """Return only public staging configuration; never expose service keys."""
    import base64
    if os.environ.get('VERCEL_ENV') != 'preview' or os.environ.get('I3_ENABLED') != '1':
        return None
    base = os.environ.get('I3_SUPABASE_URL', '').rstrip('/')
    key = os.environ.get('I3_SUPABASE_ANON_KEY', '')
    parsed = urlparse(base)
    if (parsed.scheme != 'https' or not parsed.hostname or not parsed.hostname.endswith('.supabase.co')
            or parsed.username or parsed.password or parsed.port not in (None, 443)
            or parsed.path or parsed.query or parsed.fragment):
        return None
    if key.startswith('sb_publishable_'):
        pass
    elif key.startswith('eyJ'):
        try:
            payload = key.split('.')[1]
            claims = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
            if claims.get('role') != 'anon':
                return None
        except (ValueError, IndexError, UnicodeDecodeError):
            return None
    else:
        return None
    return {'url': base, 'anonKey': key}


def published_items(company_id=None, *, opener=None):
    """Fetch I3 published items from isolated staging when Preview + I3_ENABLED=1."""
    config = public_config()
    if not config:
        return None
    opener = opener or urlopen
    request = Request(
        config['url'] + '/rest/v1/rpc/i3_published',
        data=json.dumps({'p_company_id': company_id or ''}).encode('utf-8'),
        headers={
            'apikey': config['anonKey'],
            'Authorization': 'Bearer ' + config['anonKey'],
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        },
        method='POST',
    )
    try:
        with opener(request, timeout=8) as response:
            data = json.loads(response.read(200_000))
    except (HTTPError, URLError, OSError, ValueError, UnicodeDecodeError):
        return []
    return data if isinstance(data, list) else []
