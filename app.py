"""WSGI entrypoint for the hosted demo."""
from http import HTTPStatus
import json
from urllib.parse import parse_qs

from poc import gemini, qa
from poc.server import ASSETS, WEB_ROOT, card_response


def app(environ, start_response):
    method = environ["REQUEST_METHOD"]
    path = environ["PATH_INFO"]

    def respond(code, body, content_type):
        start_response(f"{code} {HTTPStatus(code).phrase}", [
            ("Content-Type", f"{content_type}; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("X-Content-Type-Options", "nosniff"),
        ])
        return [body]

    if method == "GET" and path in ASSETS:
        name, content_type = ASSETS[path]
        return respond(200, (WEB_ROOT / name).read_bytes(), content_type)
    if method == "GET" and path == "/api/card":
        company = parse_qs(environ.get("QUERY_STRING", "")).get("companyId", [""])[0]
        code, payload = card_response(company)
        return respond(code, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json")
    if path != "/api/ask":
        return respond(404, b"Not found", "text/plain")
    if method != "POST":
        return respond(405, b"Method not allowed", "text/plain")

    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
        if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
            raise ValueError("กรุณาส่งคำขอเป็น JSON")
        if not 1 <= length <= 8192:
            raise ValueError("ขนาดคำขอไม่ถูกต้อง")
        payload = json.loads(environ["wsgi.input"].read(length).decode("utf-8"))
        result = qa.ask(payload, provider=gemini.answer)
        code = 503 if result["status"] == "unavailable" else 200
    except (ValueError, RecursionError):
        result = qa.result("invalid_request", "คำขอไม่ถูกต้อง หรือไม่ได้เลือกบริษัทสมมติบ้านใกล้")
        code = 400

    return respond(code, json.dumps(result, ensure_ascii=False).encode("utf-8"), "application/json")


application = app
