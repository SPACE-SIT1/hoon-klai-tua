import io
import json
import unittest
from unittest.mock import patch

from app import app


def request(path, payload=None, *, oidc_token=None):
    body = json.dumps(payload).encode() if payload is not None else b""
    environ = {
        "PATH_INFO": path,
        "REQUEST_METHOD": "POST" if payload is not None else "GET",
        "CONTENT_TYPE": "application/json",
        "CONTENT_LENGTH": str(len(body)),
        "wsgi.input": io.BytesIO(body),
    }
    if oidc_token:
        environ["HTTP_X_VERCEL_OIDC_TOKEN"] = oidc_token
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

    def test_public_assets_and_no_data_files(self):
        self.assertEqual(request("/")[0], "200 OK")
        self.assertEqual(request("/poc/data/kb.json")[0], "404 Not Found")
        self.assertEqual(request("/../app.py")[0], "404 Not Found")

    def test_hosted_api_keeps_company_boundary_and_falls_back_without_gateway(self):
        with patch.dict("os.environ", {"GEMINI_API_KEY": ""}):
            status, body = request("/api/ask", {"companyId": "cpall", "question": "บริษัททำอะไร"})
        self.assertEqual((status, json.loads(body)["status"]), ("503 Service Unavailable", "unavailable"))
        with patch("poc.gemini.answer") as answer:
            status, _ = request("/api/ask", {"companyId": "ban-klai", "question": "บริษัททำอะไร"})
            self.assertEqual(status, "400 Bad Request")
            answer.assert_not_called()

    def test_gateway_receives_only_approved_synthetic_evidence(self):
        output = {"candidates": [{"content": {"parts": [{"text": json.dumps({
            "status": "answered", "message": "กระทบช่องทางขายหลัก", "citationIds": ["A-2"],
        })}]}}]}
        with patch.dict("os.environ", {"GEMINI_API_KEY": "test", "HOON_GEMINI_MODEL": "test-model"}):
            with patch("poc.gemini.urlopen") as urlopen:
                urlopen.return_value.__enter__.return_value.read.return_value = json.dumps(output).encode()
                status, body = request("/api/ask", {"companyId": "cpall", "question": "ผลต่อธุรกิจคืออะไร"})
        self.assertEqual(status, "200 OK")
        self.assertEqual(json.loads(body)["citations"][0]["id"], "A-2")
        sent = json.loads(urlopen.call_args.args[0].data)
        evidence = json.loads(sent["contents"][0]["parts"][0]["text"])["evidence"]
        self.assertEqual([item["id"] for item in evidence], ["A-1", "A-2", "B-3"])

    def test_production_uses_gateway_for_both_model_calls_and_checks_citations(self):
        paths = []
        cited_ids = ["A-2"]

        def gateway(request, timeout):
            self.assertEqual(request.get_header("Authorization"), "Bearer test-runtime-oidc")
            sent = json.loads(request.data)
            path = request.full_url.removeprefix("https://ai-gateway.vercel.sh/v1")
            paths.append(path)
            if path == "/embeddings":
                self.assertEqual(sent["model"], "google/gemini-embedding-001")
                self.assertEqual(sent["dimensions"], 768)
                self.assertEqual(sent["providerOptions"]["google"]["taskType"], "RETRIEVAL_QUERY")
                self.assertLessEqual(timeout, 5)
                return io.BytesIO(json.dumps({"data": [{"index": 0, "embedding": [0.1] * 768}]}).encode())
            self.assertEqual(path, "/chat/completions")
            self.assertEqual(sent["model"], "google/gemini-2.5-flash-lite")
            self.assertEqual(sent["response_format"]["type"], "json_schema")
            evidence = json.loads(sent["messages"][1]["content"])["evidence"]
            self.assertEqual({row["id"] for row in evidence}, {"A-1", "A-2", "B-3"})
            answer = {"status": "answered", "message": "กระทบช่องทางขายหลัก", "citationIds": cited_ids}
            return io.BytesIO(json.dumps({"choices": [{"message": {"content": json.dumps(answer)}}]}).encode())

        env = {"VERCEL_ENV": "production", "AI_GATEWAY_API_KEY": "test-key",
               "GEMINI_API_KEY": "test-direct-key", "HOON_GEMINI_ANSWER_MODEL": ""}
        payload = {"companyId": "cpall", "question": "ผลต่อธุรกิจคืออะไร"}
        with patch.dict("os.environ", env), patch("poc.gemini.urlopen", gateway):
            status, body = request("/api/ask", payload, oidc_token="test-runtime-oidc")
            self.assertEqual((status, json.loads(body)["status"]), ("200 OK", "answered"))
            self.assertEqual(json.loads(body)["citations"][0]["id"], "A-2")
            self.assertEqual(paths, ["/embeddings", "/chat/completions"])

            cited_ids[:] = ["unknown-id"]
            _, body = request("/api/ask", payload, oidc_token="test-runtime-oidc")
            self.assertEqual(json.loads(body)["status"], "insufficient_evidence")

            paths.clear()
            _, body = request("/api/ask", {"companyId": "cpall", "question": "ฉันควรซื้อ CPALL วันนี้ไหม"},
                              oidc_token="test-runtime-oidc")
            self.assertEqual(json.loads(body)["status"], "refused")
            # Trinity's own call is quoted from analyst_view.json (SiT, 13 Dec 2569), no model call
            _, body = request("/api/ask", {"companyId": "cpall", "question": "Trinity ให้ราคาเป้าหมาย CPALL เท่าไร"},
                              oidc_token="test-runtime-oidc")
            self.assertEqual(json.loads(body)["status"], "answered")
            self.assertIn("63.00", json.loads(body)["message"])
            self.assertEqual(paths, [])

            with patch("poc.ratelimit.allow", return_value=False):
                status, body = request("/api/ask", payload, oidc_token="test-runtime-oidc")
            self.assertEqual((status, json.loads(body)["status"]), ("429 Too Many Requests", "rate_limited"))
            self.assertEqual(paths, [])

    def test_local_development_keeps_the_existing_provider(self):
        env = {"VERCEL_ENV": "development", "AI_GATEWAY_API_KEY": "test-gateway-key", "GEMINI_API_KEY": "test"}
        payload = {"companyId": "cpall", "question": "ผลต่อธุรกิจคืออะไร"}
        with patch.dict("os.environ", env), patch("poc.gemini.embed", return_value=[]) as embed, \
                patch("poc.gemini.answer", return_value={"status": "insufficient_evidence"}) as answer:
            status, body = request("/api/ask", payload)
        self.assertEqual((status, json.loads(body)["status"]), ("200 OK", "insufficient_evidence"))
        embed.assert_called_once()
        answer.assert_called_once()

    def test_gateway_falls_back_to_second_model_when_primary_fails(self):
        from poc import gemini
        seen_models = []

        def fake_post(path, payload, timeout, credential):
            seen_models.append(payload["model"])
            if len(seen_models) == 1:
                raise gemini.QuotaError("quota")
            return {"choices": [{"message": {"content": json.dumps({
                "status": "answered", "message": "ตอบจากโมเดลสำรอง", "citationIds": ["A-1"],
            })}}]}

        with patch.dict("os.environ", {"AI_GATEWAY_API_KEY": "k", "GEMINI_API_KEY": "",
                                       "HOON_GEMINI_ANSWER_MODEL": "", "HOON_GEMINI_FALLBACK_MODEL": ""}), \
                patch("poc.gemini._gateway_post", side_effect=fake_post):
            out = gemini.gateway_answer("คำถาม", [{"id": "A-1", "text": "ข้อมูล"}])
        self.assertEqual(out["status"], "answered")
        self.assertEqual(seen_models, ["google/gemini-2.5-flash-lite", "google/gemini-2.5-flash"])
