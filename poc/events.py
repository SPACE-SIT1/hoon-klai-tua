"""Anonymous usage events, written to Supabase from the server only.

Never raises: tracking must not break the page. No personal data and no
question text are stored (props keep only short scalar values).
"""
import json
import logging
import os
import re
from urllib.request import Request, urlopen

LOGGER = logging.getLogger(__name__)
EVENTS = (
    "trial_start", "stock_search", "card_open", "citation_open", "ai_question",
    "lesson_complete", "assessment_submit", "offer_view", "service_request", "eopening_click",
    "exercise_seen", "exercise_start", "exercise_compare", "exercise_revise", "exercise_complete",
    "answer_report",
)
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
BLOCKED_PROPS = {"question", "message", "email", "phone", "name", "answer", "conclusion", "evidence", "risk", "text"}
MAX_PROPS = 8
MAX_TEXT = 100
TIMEOUT = 2  # never let logging eat the 30 s request budget


def _config():
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SERVICE_KEY")
    return (url.rstrip("/"), key) if url and key else (None, None)


def _request(path, payload, key, url):
    headers = {"Content-Type": "application/json", "apikey": key, "Prefer": "return=minimal"}
    if key.startswith("eyJ"):  # legacy JWT service_role key
        headers["Authorization"] = f"Bearer {key}"
    return Request(f"{url}{path}", data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                   headers=headers, method="POST")


def _clean_props(props):
    clean = {}
    for key, value in (props or {}).items() if isinstance(props, dict) else ():
        if len(clean) >= MAX_PROPS or not isinstance(key, str) or key in BLOCKED_PROPS:
            continue
        if isinstance(value, str):
            clean[key[:40]] = value[:MAX_TEXT]
        elif isinstance(value, (bool, int, float)) or value is None:
            clean[key[:40]] = value
    return clean


def record(name, session_id, props=None):
    url, key = _config()
    if not url or name not in EVENTS or not isinstance(session_id, str) or not UUID.match(session_id):
        return None
    row = {"name": name, "session_id": session_id, "props": _clean_props(props),
           "env": os.environ.get("VERCEL_ENV") or "development"}
    try:
        with urlopen(_request("/rest/v1/events", row, key, url), timeout=TIMEOUT) as response:
            response.read(1024)
    except (OSError, ValueError) as error:
        LOGGER.warning("event not recorded: %s", type(error).__name__)
    return None


def stats(since=None, env="production"):
    url, key = _config()
    if not url:
        return None
    payload = {"since": since or "-infinity", "target_env": env}
    try:
        request = _request("/rest/v1/rpc/event_stats", payload, key, url)
        request.remove_header("Prefer")
        with urlopen(request, timeout=TIMEOUT) as response:
            rows = json.loads(response.read(200_000))
    except (OSError, ValueError) as error:
        LOGGER.warning("stats unavailable: %s", type(error).__name__)
        return None
    counts = {name: 0 for name in EVENTS}
    sessions_by = {name: 0 for name in EVENTS}
    sessions = 0
    for row in rows if isinstance(rows, list) else []:
        if row.get("name") in counts:
            counts[row["name"]] = int(row.get("events") or 0)
            sessions_by[row["name"]] = int(row.get("sessions") or 0)
            if row["name"] == "trial_start":
                sessions = int(row.get("sessions") or 0)
    return {"counts": counts, "sessions": sessions, "sessionsBy": sessions_by}
