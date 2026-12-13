"""Limit how often one visitor may call the costly APIs (Ask AI, usage events).

Counts live in Supabase (table rate_hits, function rate_hit in docs/supabase.sql),
so every Vercel instance shares them. When Supabase is not set up or does not
answer, each instance counts in its own memory instead: weaker, but never open.

The visitor key is an HMAC of the IP address; the raw IP is never stored.
"""
import hashlib
import hmac
import json
import logging
import os
import re
import threading
import time
from urllib.error import HTTPError

from . import events

LOGGER = logging.getLogger(__name__)
# bucket -> ((window seconds, max hits), ...). Judges may share one office IP,
# so the per-minute limits leave room for several people at once.
DEFAULT_LIMITS = {
    "ask": ((60, 8), (86400, 120)),
    "ask_ip": ((60, 40), (86400, 600)),  # shared-IP cap when visitors are keyed per browser session
    "event": ((60, 120), (86400, 3000)),
    "line": ((60, 8), (86400, 120)),
    "mcp": ((60, 30), (86400, 1500)),  # every MCP tool call; ask_cpall also counts against "ask"
}
TIMEOUT = 1.5  # inside the 30 s budget of /api/ask
REMOTE_RETRY = 300  # after Supabase fails, use memory counts for this many seconds
LIMIT_TEXT = re.compile(r"^\s*(\d+)\s*/\s*(\d+)\s*$")

_lock = threading.Lock()
_memory = {}
_remote_down_until = 0.0


def limits(bucket):
    """DEFAULT_LIMITS, or HOON_RATE_<BUCKET> such as "8/60,120/86400" (max/seconds)."""
    text = os.environ.get(f"HOON_RATE_{bucket.upper()}")
    if text:
        parsed = []
        for part in text.split(","):
            match = LIMIT_TEXT.match(part)
            if not match or int(match.group(2)) <= 0:
                parsed = None
                break
            parsed.append((int(match.group(2)), int(match.group(1))))
        if parsed:
            return tuple(parsed)
        LOGGER.warning("ignored bad HOON_RATE_%s", bucket.upper())
    return DEFAULT_LIMITS[bucket]


def client_ip(environ):
    # Vercel sets x-real-ip / x-forwarded-for itself, so a visitor cannot choose them.
    forwarded = environ.get("HTTP_X_REAL_IP") or environ.get("HTTP_X_FORWARDED_FOR", "").split(",")[0]
    return forwarded.strip() or environ.get("REMOTE_ADDR") or "unknown"


def visitor_key(ip):
    secret = os.environ.get("HOON_RATE_SECRET") or os.environ.get("SUPABASE_SERVICE_KEY") or "local"
    return hmac.new(secret.encode(), ip.encode(), hashlib.sha256).hexdigest()[:32]


def _memory_hit(bucket, key, rules, now):
    allowed = True
    with _lock:
        if len(_memory) > 20000:
            _memory.clear()  # a flood of keys: start over rather than grow without end
        for window, most in rules:
            slot = (bucket, key, window, int(now // window))
            _memory[slot] = _memory.get(slot, 0) + 1
            allowed = allowed and _memory[slot] <= most
    return allowed


def _remote_hit(bucket, key, rules):
    """True/False from Supabase, or None when it cannot answer."""
    global _remote_down_until
    url, secret = events._config()
    if not url or time.monotonic() < _remote_down_until:
        return None
    payload = {"p_bucket": bucket, "p_key": key,
               "p_windows": [w for w, _ in rules], "p_limits": [m for _, m in rules]}
    try:
        request = events._request("/rest/v1/rpc/rate_hit", payload, secret, url)
        request.remove_header("Prefer")
        with events.urlopen(request, timeout=TIMEOUT) as response:
            answer = json.loads(response.read(100))
        if isinstance(answer, bool):
            return answer
        raise ValueError("unexpected answer")
    except (OSError, ValueError) as error:
        code = error.code if isinstance(error, HTTPError) else type(error).__name__
        LOGGER.warning("rate limit check fell back to memory: %s", code)
        _remote_down_until = time.monotonic() + REMOTE_RETRY
        return None


def allow(bucket, environ, now=None, who=None):
    """who: an id other than the IP, e.g. a LINE user (every LINE call comes from LINE's servers)."""
    rules = limits(bucket)
    key = visitor_key(who if who else client_ip(environ))
    remote = _remote_hit(bucket, key, rules)
    if remote is not None:
        return remote
    return _memory_hit(bucket, key, rules, time.time() if now is None else now)
