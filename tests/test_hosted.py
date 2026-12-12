import io
import json
import unittest
from unittest.mock import patch

from app import app


def request(path, payload=None):
    body = json.dumps(payload).encode() if payload is not None else b""
    environ = {
        "PATH_INFO": path,
        "REQUEST_METHOD": "POST" if payload is not None else "GET",
        "CONTENT_TYPE": "application/json",
        "CONTENT_LENGTH": str(len(body)),
        "wsgi.input": io.BytesIO(body),
    }
    headers = []
    response = b"".join(app(environ, lambda status, values: headers.extend([status, values])))
    return headers[0], response


class HostedDemoTest(unittest.TestCase):
    def setUp(self):
        # These tests pin the original four synthetic clauses; the ingested
        # PDF evidence is covered in test_rag.py.
        from pathlib import Path
        from poc import qa
        fixture = Path(__file__).resolve().parent / "fixtures" / "synthetic_evidence.json"
        patcher = patch.object(qa, "EVIDENCE_FILE", fixture)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_public_card_assets_without_gateway(self):
        self.assertEqual(request("/")[0], "200 OK")
        self.assertEqual(json.loads(request("/cpall.json")[1])["riskSource"]["page"], 52)
        self.assertEqual(request("/poc/data/evidence.json")[0], "404 Not Found")

    def test_hosted_api_keeps_company_boundary_and_falls_back_without_gateway(self):
        with patch.dict("os.environ", {"AI_GATEWAY_API_KEY": "", "HOON_AI_MODEL": ""}):
            status, body = request("/api/ask", {"companyId": "ban-klai", "question": "บริษัททำอะไร"})
        self.assertEqual((status, json.loads(body)["status"]), ("503 Service Unavailable", "unavailable"))
        with patch("poc.hosted.answer") as answer:
            status, _ = request("/api/ask", {"companyId": "CPALL", "question": "บริษัททำอะไร"})
            self.assertEqual(status, "400 Bad Request")
            answer.assert_not_called()

    def test_gateway_receives_only_approved_synthetic_evidence(self):
        output = {"choices": [{"message": {"content": json.dumps({
            "status": "answered", "message": "กระทบช่องทางขายหลัก", "citationIds": ["A-2"],
        })}}]}
        with patch.dict("os.environ", {"AI_GATEWAY_API_KEY": "test", "HOON_AI_MODEL": "test/model"}):
            with patch("poc.hosted.urlopen") as urlopen:
                urlopen.return_value.__enter__.return_value.read.return_value = json.dumps(output).encode()
                status, body = request("/api/ask", {"companyId": "ban-klai", "question": "ผลต่อธุรกิจคืออะไร"})
        self.assertEqual(status, "200 OK")
        self.assertEqual(json.loads(body)["citations"][0]["id"], "A-2")
        sent = json.loads(urlopen.call_args.args[0].data)
        evidence = json.loads(sent["messages"][1]["content"])["evidence"]
        self.assertEqual([item["id"] for item in evidence], ["A-1", "A-2", "B-3"])
