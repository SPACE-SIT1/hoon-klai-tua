"""Serve the card demo on the team machine."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import card, gemini, model, qa

WEB_ROOT = Path(__file__).resolve().parent / "web"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.css": ("app.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/cpall.json": ("cpall.json", "application/json"),
    "/ban-klai-annual-report-2568.pdf": ("ban-klai-annual-report-2568.pdf", "application/pdf"),
}


def card_response(company_id):
    """Serve only cards a person has approved."""
    try:
        published = card.published(company_id)
    except ValueError:
        published = None
    if published is None:
        return 404, {"status": "pending_review", "message": "การ์ดนี้ยังรอทีมตรวจและอนุมัติ"}
    return 200, published


class CardHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        if urlsplit(self.path).path != "/api/ask":
            self.send_error(404)
            return

        if self.headers.get_content_type() != "application/json":
            self.send_json(400, qa.result("invalid_request", "กรุณาส่งคำขอเป็น JSON"))
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 8192:
                raise ValueError
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, RecursionError):
            self.send_json(400, qa.result("invalid_request", "อ่านข้อมูล JSON ไม่ได้"))
            return

        try:
            # Local runs use Gemini when a key is set, otherwise the on-device model.
            use_gemini = bool(os.environ.get("GEMINI_API_KEY"))
            response = qa.ask(payload, provider=(
                gemini.answer if use_gemini else lambda q, e: model.answer(q, e)))
        except ValueError as exc:
            self.send_json(400, qa.result("invalid_request", str(exc)))
            return

        self.send_json(503 if response["status"] == "unavailable" else 200, response)

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/api/card":
            company = parse_qs(url.query).get("companyId", [""])[0]
            status, payload = card_response(company)
            self.send_json(status, payload)
            return
        asset = ASSETS.get(url.path)
        if asset is None:
            self.send_error(404)
            return

        name, content_type = asset
        try:
            body = (WEB_ROOT / name).read_bytes()
        except FileNotFoundError:
            self.send_error(404)
            return

        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    port = int(os.environ.get("HOON_PORT", "8000"))
    with ThreadingHTTPServer(("127.0.0.1", port), CardHandler) as server:
        print(f"เปิดหุ้นใกล้ตัวที่ http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
