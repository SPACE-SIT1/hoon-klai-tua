"""Public configuration for the independent member application."""
import base64
import json
import os
from urllib.parse import urlparse


def public_config():
    if os.environ.get('MEMBER_ENABLED') != '1':
        return None
    base = os.environ.get('MEMBER_SUPABASE_URL', '').rstrip('/')
    key = os.environ.get('MEMBER_SUPABASE_ANON_KEY', '')
    try:
        parsed = urlparse(base)
        if (parsed.scheme != 'https' or not parsed.hostname
                or not parsed.hostname.endswith('.supabase.co') or parsed.username
                or parsed.password or parsed.port not in (None, 443) or parsed.path
                or parsed.query or parsed.fragment):
            return None
    except ValueError:
        return None
    # Preview may deliberately use staging, but production must never expose
    # or write to the isolated I3 staging project.
    if os.environ.get('VERCEL_ENV') == 'production':
        staging = os.environ.get('I3_SUPABASE_URL', '').rstrip('/')
        if parsed.hostname == 'tlruncmxzosragtmrdld.supabase.co' or (staging and base == staging):
            return None
    if key.startswith('sb_publishable_'):
        pass
    elif key.startswith('eyJ'):
        try:
            part = key.split('.')[1]
            claims = json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4)))
            if claims.get('role') != 'anon':
                return None
        except (ValueError, IndexError, UnicodeDecodeError):
            return None
    else:
        return None
    return {'url': base, 'anonKey': key}
