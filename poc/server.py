"""Run the website on this machine: python3 -m poc.server (port from HOON_PORT, default 8000)."""
import os
from wsgiref.simple_server import WSGIRequestHandler, make_server


class QuietHandler(WSGIRequestHandler):
    def log_message(self, format, *args):
        pass


def main():
    from app import app
    port = int(os.environ.get("HOON_PORT", "8000"))
    with make_server("127.0.0.1", port, app, handler_class=QuietHandler) as server:
        print(f"เปิดหุ้นใกล้ตัวที่ http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
