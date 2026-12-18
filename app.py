"""WSGI entrypoint: every API of the six-step journey plus the static web files."""
from functools import partial
from http import HTTPStatus
import json
import os
from pathlib import Path
from urllib.parse import parse_qs

from poc import member_config, card, companies, eval_history, events, exercise, gemini, general, kb_store, learning, line, mcp_server, model, news, p2_store, p3_store, practice_check, qa, ratelimit, review_auth

WEB_ROOT = Path(__file__).resolve().parent / "poc" / "web"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.css": ("app.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/demo.js": ("demo.js", "text/javascript"),
    "/profile.js": ("profile.js", "text/javascript"),
    "/review.js": ("review.js", "text/javascript"),
    "/p2.js": ("p2.js", "text/javascript"),
    "/p3.js": ("p3.js", "text/javascript"),
    "/member.js": ("member.js", "text/javascript"),
}
MAX_BODY = 8192


class BadRequest(ValueError):
    pass


def _provider():
    if os.environ.get("GEMINI_API_KEY"):
        return gemini.answer
    return lambda question, evidence: model.answer(question, evidence)


def _json_body(environ):
    if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
        raise BadRequest("กรุณาส่งคำขอเป็น JSON")
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        raise BadRequest("ขนาดคำขอไม่ถูกต้อง")
    if not 1 <= length <= MAX_BODY:
        raise BadRequest("ขนาดคำขอไม่ถูกต้อง")
    try:
        payload = json.loads(environ["wsgi.input"].read(length).decode("utf-8"))
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise BadRequest("อ่านข้อมูล JSON ไม่ได้")
    if not isinstance(payload, dict):
        raise BadRequest("กรุณาส่งข้อมูลเป็น JSON object")
    return payload


def _query(environ, name):
    return parse_qs(environ.get("QUERY_STRING", "")).get(name, [""])[0]


def search(environ):
    query = _query(environ, "q")
    found = companies.find(query)
    if ratelimit.allow("event", environ):
        events.record("stock_search", _query(environ, "sessionId"), {"ticker": found["ticker"] if found else None, "found": bool(found)})
    return 200, {"company": found}


def brands(environ):
    """Brands, company names and one headline figure per company, for the search box and brand cards."""
    out = []
    for company in companies.directory():
        out.append({**company, "figure": qa.headline_profit(company["companyId"])})
    return 200, out


def get_card(environ):
    try:
        published = card.published(_query(environ, "company"))
    except ValueError:
        published = None
    if published is None:
        return 404, {"status": "pending_review", "message": "การ์ดนี้ยังรอทีมตรวจและอนุมัติ"}
    company = published.get("companyId")
    view = qa.analyst_view(company)
    extra = {}
    figures = qa.key_figures(company)
    if figures:
        extra["key_figures"] = figures
    if view:
        extra["analyst_view"] = view
    split = qa.profit_split(company)
    if split:
        extra["profit_split"] = split
    mix = qa.revenue_mix(company)
    if mix:
        extra["revenue_mix"] = mix
    if company:
        extra["glossary"] = qa.glossary()
    plain = qa.card_plain(company)
    if plain:
        extra["plain"] = plain
    return 200, {**published, **extra}


SLOW_DOWN = "มีการถามจากเครือข่ายนี้ถี่เกินไป กรุณารอสักครู่แล้วลองใหม่"


def ask(environ):
    payload = _json_body(environ)
    session_id = payload.get("sessionId") if isinstance(payload, dict) else None
    who = (f"{ratelimit.client_ip(environ)}:{session_id.strip()[:64]}"
           if isinstance(session_id, str) and session_id.strip() else None)
    if not ratelimit.allow("ask", environ, who=who) or (who and not ratelimit.allow("ask_ip", environ)):
        return 429, qa.result("rate_limited", SLOW_DOWN)
    credential = None
    if os.environ.get("VERCEL_ENV") in ("production", "preview"):
        # Vercel provides fresh OIDC credentials in the function's request header.
        credential = environ.get("HTTP_X_VERCEL_OIDC_TOKEN") or os.environ.get("AI_GATEWAY_API_KEY")
    try:
        result = qa.ask(
            payload,
            provider=partial(gemini.gateway_answer, credential=credential) if credential else _provider(),
            embedder=partial(gemini.gateway_embed, credential=credential) if credential else None,
            news_source=_news_records,
            json_provider=partial(gemini.chat_json, credential=credential) if credential else None,
        )
    except (ValueError, RecursionError) as error:
        raise BadRequest(str(error))
    events.record("ai_question", payload.get("sessionId"), {"status": result["status"]})
    return (503 if result["status"] == "unavailable" else 200), result


def assessment(environ):
    payload = _json_body(environ)
    result = learning.grade(payload.get("answers"))
    if ratelimit.allow("event", environ):
        events.record("assessment_submit", payload.get("sessionId"),
                      {"score": result["score"], "total": result["total"]})
    return 200, result


def event(environ):
    try:
        payload = _json_body(environ)
    except BadRequest:
        return 204, None
    if not ratelimit.allow("event", environ):
        return 204, None  # drop quietly: tracking never shows errors to the visitor
    events.record(payload.get("name"), payload.get("sessionId"), payload.get("props"))
    return 204, None


def line_webhook(environ):
    secret, token = os.environ.get("LINE_CHANNEL_SECRET"), os.environ.get("LINE_CHANNEL_ACCESS_TOKEN")
    if not secret or not token:
        return 503, {"status": "unavailable", "message": "ยังไม่ได้ตั้งค่า LINE"}
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        length = 0
    if not 1 <= length <= 65536:
        return 400, {"status": "invalid_request", "message": "ขนาดคำขอไม่ถูกต้อง"}
    raw = environ["wsgi.input"].read(length)
    if not line.verify(raw, environ.get("HTTP_X_LINE_SIGNATURE", ""), secret):
        return 401, {"status": "unauthorized", "message": "ลายเซ็นไม่ถูกต้อง"}
    try:
        body = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return 400, {"status": "invalid_request", "message": "อ่านข้อมูล JSON ไม่ได้"}
    for item in (body.get("events") or [])[:5] if isinstance(body, dict) else ():
        if not isinstance(item, dict) or not item.get("replyToken"):
            continue
        user = str((item.get("source") or {}).get("userId") or "line")
        message = item.get("message") or {}
        if item.get("type") != "message" or message.get("type") != "text":
            line.send_reply(item["replyToken"], line.HELP, token)
            continue
        if str(message.get("text", "")).strip().lower() in line.HELP_WORDS:
            line.send_reply(item["replyToken"], line.HELP, token)  # menu button "วิธีใช้": no AI call, no quota
            continue
        if not ratelimit.allow("line", environ, who=f"line:{user}"):
            line.send_reply(item["replyToken"], SLOW_DOWN, token)
            continue
        try:
            text = str(message.get("text", ""))[:500]
            company = qa.detect_company(text)
            result = qa.ask({"companyId": company, "question": text}, provider=_provider(), news_source=_news_records)
        except (ValueError, RecursionError) as error:
            result = qa.result("invalid_request", str(error))
        events.record("ai_question", None, {"status": result["status"], "channel": "line"})
        line.send_reply(item["replyToken"], line.reply_text(result, company), token)
    return 200, {}


def mcp_endpoint(environ):
    """MCP for other AI apps (see poc/mcp_server.py). JSON-RPC errors travel as 200 with an error body."""
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        length = 0
    if not 1 <= length <= MAX_BODY:
        return 200, mcp_server._error(None, -32600, "Invalid Request: body must be 1-8192 bytes")
    try:
        message = json.loads(environ["wsgi.input"].read(length).decode("utf-8"))
    except (ValueError, UnicodeDecodeError, RecursionError):
        return 200, mcp_server._error(None, -32700, "Parse error")
    if isinstance(message, dict) and message.get("method") == "tools/call" and "id" in message:
        if not ratelimit.allow("mcp", environ):
            return 200, mcp_server._error(message.get("id"), -32000, SLOW_DOWN)

    def ask_with_limit(question, company="cpall"):
        if not ratelimit.allow("ask", environ):
            return qa.result("rate_limited", SLOW_DOWN)
        try:
            result = qa.ask({"companyId": company, "question": question}, provider=_provider(), news_source=_news_records)
        except (ValueError, RecursionError) as error:
            result = qa.result("invalid_request", str(error))
        events.record("ai_question", None, {"status": result["status"], "channel": "mcp"})
        return result

    response = mcp_server.handle(message, ask_with_limit)
    return (202, None) if response is None else (200, response)


def _news_records():
    return news.kb_records(news.latest())


def get_news(environ):
    result = news.latest()
    return (200 if result["status"] == "ok" else 503), result


# Responses a CDN may keep: the news list changes a few times a month.
CACHE_HEADERS = {"/api/news": "public, s-maxage=21600, stale-while-revalidate=86400, stale-if-error=604800"}


def check_answer(environ):
    """'ช่วยเช็กคำตอบ' in practice: shares the ask quota, because it is one model call."""
    payload = _json_body(environ)
    session_id = payload.get("sessionId")
    who = (f"{ratelimit.client_ip(environ)}:{session_id.strip()[:64]}"
           if isinstance(session_id, str) and session_id.strip() else None)
    if not ratelimit.allow("ask", environ, who=who) or (who and not ratelimit.allow("ask_ip", environ)):
        return 429, {"status": "rate_limited", "message": SLOW_DOWN}
    credential = None
    if os.environ.get("VERCEL_ENV") in ("production", "preview"):
        credential = environ.get("HTTP_X_VERCEL_OIDC_TOKEN") or os.environ.get("AI_GATEWAY_API_KEY")
    try:
        result = practice_check.check(payload, json_provider=partial(gemini.chat_json, credential=credential) if credential else None)
    except (ValueError, RecursionError) as error:
        raise BadRequest(str(error))
    return (503 if result["status"] == "unavailable" else 200), result


def get_exercise(environ):
    found = exercise.get(_query(environ, "id"))
    if found is None:
        return 404, {"status": "not_found", "message": "ไม่พบโจทย์นี้"}
    return 200, found


def stats(environ):
    result = events.stats(_query(environ, "since") or None)
    if result is None:
        return 503, {"status": "unavailable", "message": "ยังดึงสถิติไม่ได้ กรุณาลองใหม่"}
    return 200, result


def i3_config(environ):
    config = review_auth.public_config()
    if not config:
        return 503, {'status': 'unavailable'}
    return 200, config


def i3_published(environ):
    query = parse_qs(environ.get('QUERY_STRING', ''))
    company = (query.get('company') or [''])[0].strip().lower() or None
    items = review_auth.published_items(company)
    if items is None:
        return 503, {'status': 'unavailable'}
    return 200, {'items': items}


def i5_eval(environ):
    if os.environ.get('VERCEL_ENV') == 'production':
        return 503, {'status': 'unavailable'}
    history = eval_history.pull_history() if os.environ.get('BLOB_READ_WRITE_TOKEN') else []
    if not history:
        history = [eval_history.run_snapshot()]
    return 200, {'history': history}


def _p2_call(fn, *args):
    try:
        return 200, fn(*args)
    except p2_store.AuthError as error:
        return error.status, {'status': 'error', 'message': str(error)}
    except ValueError as error:
        raise BadRequest(str(error))


def p2_config(environ):
    config = p2_store.public_config()
    if not config:
        return 503, {'status': 'unavailable'}
    return 200, config


def p2_state(environ):
    return _p2_call(p2_store.get_state, environ)


def p2_delete_state(environ):
    return _p2_call(p2_store.delete_my_data, environ)


def p2_workspace(environ):
    return _p2_call(p2_store.save_workspace, environ, _json_body(environ))


def p2_prefs(environ):
    return _p2_call(p2_store.save_prefs, environ, _json_body(environ))


def p2_booking_create(environ):
    return _p2_call(p2_store.create_booking, environ, _json_body(environ))


def p2_booking_cancel(environ):
    return _p2_call(p2_store.cancel_booking, environ, _query(environ, "id"))


def p2_votes_get(environ):
    return _p2_call(p2_store.get_stock_votes, environ)


def p2_votes_toggle(environ):
    return _p2_call(p2_store.toggle_stock_vote, environ, _json_body(environ))


def p2_eopening(environ):
    return _p2_call(p2_store.create_eopening_intent, environ, _json_body(environ))


def p2_staff_bookings_get(environ):
    return _p2_call(lambda env: {'bookings': p2_store.staff_bookings(env)}, environ)


def p2_staff_bookings_update(environ):
    return _p2_call(p2_store.staff_update_booking, environ, _json_body(environ))


def p3_state(environ):
    return _p2_call(p3_store.get_state, environ)


def p3_portfolio(environ):
    return _p2_call(p3_store.save_portfolio, environ, _json_body(environ))


def p3_program(environ):
    return _p2_call(p3_store.save_program, environ, _json_body(environ))


def p3_dashboard(environ):
    return _p2_call(lambda env: p3_store.get_dashboard(_query(env, "days")), environ)


ROUTES = {
    ('GET', '/api/member/config'): lambda environ: (200, member_config.public_config()) if member_config.public_config() else (503, {'status': 'unavailable'}),
    ('GET', '/api/i3/config'): i3_config,
    ('GET', '/api/i3/published'): i3_published,
    ('GET', '/api/i5/eval'): i5_eval,
    ('GET', '/api/p2/config'): p2_config,
    ('GET', '/api/p2/state'): p2_state,
    ('DELETE', '/api/p2/state'): p2_delete_state,
    ('POST', '/api/p2/workspace'): p2_workspace,
    ('POST', '/api/p2/prefs'): p2_prefs,
    ('POST', '/api/p2/booking'): p2_booking_create,
    ('DELETE', '/api/p2/booking'): p2_booking_cancel,
    ('GET', '/api/p2/votes'): p2_votes_get,
    ('POST', '/api/p2/votes'): p2_votes_toggle,
    ('POST', '/api/p2/eopening'): p2_eopening,
    ('GET', '/api/p2/staff/bookings'): p2_staff_bookings_get,
    ('POST', '/api/p2/staff/bookings'): p2_staff_bookings_update,
    ('GET', '/api/p3/state'): p3_state,
    ('POST', '/api/p3/portfolio'): p3_portfolio,
    ('POST', '/api/p3/program'): p3_program,
    ('GET', '/api/p3/dashboard'): p3_dashboard,
    ("GET", "/api/search"): search,
    ("GET", "/api/brands"): brands,
    ("GET", "/api/card"): get_card,
    ("POST", "/api/ask"): ask,
    ("GET", "/api/lessons"): lambda environ: (200, learning.lessons()),
    ("GET", "/api/updates"): lambda environ: (200, learning.updates()),
    ("GET", "/api/fees"): lambda environ: (200, learning.fees()),
    ("GET", "/api/flashcards"): lambda environ: (200, learning.flashcards()),
    ("GET", "/api/quiz"): lambda environ: (200, learning.quiz_public()),
    ("GET", "/api/placement"): lambda environ: (200, learning.placement()),
    ("POST", "/api/assessment"): assessment,
    ("GET", "/api/services"): lambda environ: (200, learning.services()),
    ("GET", "/api/exercises"): lambda environ: (200, exercise.list_public()),
    ("GET", "/api/exercise"): get_exercise,
    ("POST", "/api/practice/check"): check_answer,
    ("GET", "/api/basics"): lambda environ: (200, general.topics_public()),
    ("GET", "/api/evolution"): lambda environ: (200, exercise.evolution()),
    ("POST", "/api/event"): event,
    ("POST", "/api/line"): line_webhook,
    ("GET", "/api/line"): lambda environ: (200, line.public_info()),
    ("GET", "/api/stats"): stats,
    ("POST", "/api/mcp"): mcp_endpoint,
    ("GET", "/api/news"): get_news,
    ("GET", "/api/kb"): lambda environ: (200, kb_store.public_status()),
}


STATIC_DIRS = ("vendor", "ui", "fonts", "img")
STATIC_TYPES = {".js": "text/javascript", ".css": "text/css", ".woff2": "font/woff2", ".svg": "image/svg+xml",
                ".png": "image/png", ".txt": "text/plain"}
STATIC_CACHE = {"vendor": "public, max-age=86400", "fonts": "public, max-age=86400", "img": "public, max-age=3600"}


def static_file(path):
    """(bytes, content type, cache header) for files under poc/web/{vendor,ui,fonts,img}, else None."""
    parts = path.lstrip("/").split("/")
    if len(parts) < 2 or parts[0] not in STATIC_DIRS or any(p in ("", ".", "..") or "\\" in p for p in parts):
        return None
    content_type = STATIC_TYPES.get(Path(parts[-1]).suffix)
    target = (WEB_ROOT.joinpath(*parts)).resolve()
    if content_type is None or not target.is_relative_to(WEB_ROOT / parts[0]) or not target.is_file():
        return None
    return target.read_bytes(), content_type, STATIC_CACHE.get(parts[0])


def app(environ, start_response):
    method, path = environ["REQUEST_METHOD"], environ.get("PATH_INFO", "/")

    def respond(code, body=b"", content_type="application/json", cache=None):
        headers = [("Content-Length", str(len(body))), ("X-Content-Type-Options", "nosniff")]
        cache = cache or CACHE_HEADERS.get(path)
        if code == 200 and cache:
            headers.append(("Cache-Control", cache))
        if body:
            text = content_type.startswith(("text/", "application/json")) or content_type == "image/svg+xml"
            headers.append(("Content-Type", f"{content_type}; charset=utf-8" if text else content_type))
        start_response(f"{code} {HTTPStatus(code).phrase}", headers)
        return [body]

    if method == "GET" and path in ASSETS:
        name, content_type = ASSETS[path]
        return respond(200, (WEB_ROOT / name).read_bytes(), content_type)
    if method == "GET" and path.startswith(tuple(f"/{d}/" for d in STATIC_DIRS)):
        found = static_file(path)
        if found is None:
            return respond(404, b"Not found", "text/plain")
        body, content_type, cache = found
        return respond(200, body, content_type, cache)
    handler = ROUTES.get((method, path))
    if handler is None:
        if any(route_path == path for _, route_path in ROUTES):
            return respond(405, b"Method not allowed", "text/plain")
        return respond(404, b"Not found", "text/plain")
    try:
        code, payload = handler(environ)
    except BadRequest as error:
        code, payload = 400, qa.result("invalid_request", str(error) or "คำขอไม่ถูกต้อง")
    if payload is None:
        return respond(code)
    return respond(code, json.dumps(payload, ensure_ascii=False).encode("utf-8"))


application = app
