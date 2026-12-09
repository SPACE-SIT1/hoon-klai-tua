"""Serve the card demo on the team machine."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from . import qa

WEB_ROOT = Path(__file__).resolve().parent / "web"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.css": ("app.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/cpall.json": ("cpall.json", "application/json"),
}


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
            response = qa.ask(payload)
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
        asset = ASSETS.get(urlsplit(self.path).path)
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
