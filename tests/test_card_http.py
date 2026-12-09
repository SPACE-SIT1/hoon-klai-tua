import importlib.util
import io
import json
import unittest


class CardHTTPTest(unittest.TestCase):
    def test_card_and_public_assets_are_served_without_model(self):
        self.assertIsNotNone(importlib.util.find_spec("poc"), "PoC server is missing")
        from poc.server import CardHandler

        class Connection:
            def __init__(self, path):
                self.request = io.BytesIO(f"GET {path} HTTP/1.0\r\n\r\n".encode())
                self.response = io.BytesIO()

            def makefile(self, mode, *args):
                return self.request

            def sendall(self, data):
                self.response.write(data)

        def get(path):
            connection = Connection(path)
            CardHandler(connection, ("127.0.0.1", 0), None)
            return connection.response.getvalue().split(b"\r\n\r\n", 1)

        for path in ("/", "/app.js", "/app.css"):
            with self.subTest(path=path):
                self.assertIn(b" 200 ", get(path)[0])
        headers, body = get("/cpall.json")
        self.assertIn(b" 200 ", headers)
        card = json.loads(body)
        self.assertIn("CPALL", card["company"])
        self.assertIn("ช่องทางขายหลัก", card["impact"])
        self.assertEqual(card["riskSource"]["page"], 52)
        self.assertTrue(card["riskSource"]["url"].startswith("https://"))
        self.assertIn(b" 404 ", get("/../AGENTS.md")[0])
