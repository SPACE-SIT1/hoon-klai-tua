import json
import unittest
from unittest.mock import patch

from poc import mcp_server, ratelimit
from tests.test_poc import call

MODERN = {"_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}}


def rpc(method, params=None, rid=1):
    body = {"jsonrpc": "2.0", "id": rid, "method": method}
    if params is not None:
        body["params"] = params
    return call("POST", "/api/mcp", body)


def tool(name, arguments, rid=1):
    code, body = rpc("tools/call", {"name": name, "arguments": arguments, **MODERN}, rid)
    return code, body


class McpTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict("os.environ", {"GEMINI_API_KEY": "", "SUPABASE_URL": "", "HOON_MODEL_PATH": ""})
        env.start()
        self.addCleanup(env.stop)
        ratelimit._memory.clear()

    def test_discover_and_legacy_initialize(self):
        code, body = rpc("server/discover", MODERN)
        self.assertEqual(code, 200)
        self.assertIn("2026-07-28", body["result"]["supportedVersions"])
        self.assertEqual(body["result"]["resultType"], "complete")
        code, body = rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}})
        self.assertEqual(body["result"]["protocolVersion"], "2025-06-18")
        self.assertIn("tools", body["result"]["capabilities"])
        self.assertNotIn("resultType", body["result"])  # legacy clients get legacy shapes
        code, body = rpc("initialize", {"protocolVersion": "1999-01-01"})
        self.assertEqual(body["result"]["protocolVersion"], "2025-11-25")

    def test_unknown_modern_version_is_rejected_with_supported_list(self):
        code, body = rpc("tools/list", {"_meta": {"io.modelcontextprotocol/protocolVersion": "2099-01-01"}})
        self.assertEqual(body["error"]["code"], -32022)
        self.assertIn("2026-07-28", body["error"]["data"]["supported"])

    def test_notification_gets_202_and_get_is_405(self):
        code, _ = call("POST", "/api/mcp", {"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.assertEqual(code, 202)
        self.assertEqual(call("GET", "/api/mcp")[0], 405)

    def test_bad_json_and_unknown_method(self):
        code, body = call("POST", "/api/mcp", b"{nope")
        self.assertEqual((code, body["error"]["code"]), (200, -32700))
        self.assertEqual(rpc("nope/method", MODERN)[1]["error"]["code"], -32601)
        self.assertEqual(call("POST", "/api/mcp", [1, 2])[1]["error"]["code"], -32600)

    def test_tools_list(self):
        body = rpc("tools/list", MODERN)[1]["result"]
        self.assertEqual([t["name"] for t in body["tools"]], ["search_cpall_documents", "get_research_card", "get_cpall_announcements", "ask_cpall"])
        self.assertIn("ttlMs", body)

    def test_search_returns_cited_passages(self):
        code, body = tool("search_cpall_documents", {"query": "ยอดขายเฉลี่ยต่อร้านต่อวัน", "limit": 2})
        data = body["result"]["structuredContent"]
        self.assertEqual(data["status"], "found")
        self.assertLessEqual(len(data["results"]), 2)
        self.assertTrue(data["results"][0]["citation"]["url"].startswith("https://"))

    def test_search_refuses_advice_and_validates(self):
        data = tool("search_cpall_documents", {"query": "ควรซื้อหุ้น CPALL ตอนนี้เลยไหม"})[1]["result"]["structuredContent"]
        self.assertEqual((data["status"], data["results"]), ("refused", []))
        target = tool("search_cpall_documents", {"query": "ราคาเป้าหมายของ CPALL เท่าไร"})[1]["result"]["structuredContent"]
        self.assertEqual((target["status"], target["results"]), ("refused", []))
        self.assertEqual(tool("search_cpall_documents", {"query": ""})[1]["error"]["code"], -32602)
        self.assertEqual(tool("search_cpall_documents", {"query": "x", "limit": 50})[1]["error"]["code"], -32602)
        self.assertEqual(tool("search_cpall_documents", {"query": "x", "evil": 1})[1]["error"]["code"], -32602)
        self.assertEqual(tool("nope", {})[1]["error"]["code"], -32602)

    def test_search_never_returns_a_target_price(self):
        fake = [{"companyId": "cpall", "kind": "research", "id": "a", "title": "t", "page": 1, "url": "https://x",
                 "text": "ราคาเป้าหมาย 80 บาท ยอดขายสาขาเดิม"},
                {"companyId": "cpall", "kind": "research", "id": "b", "title": "t", "page": 2, "url": "https://y",
                 "text": "ยอดขายสาขาเดิม เติบโต"}]
        with patch.object(mcp_server.json, "loads", return_value=fake):
            data = mcp_server.search_documents("ยอดขายสาขาเดิม")
        self.assertEqual([r["citation"]["id"] for r in data["results"]], ["b"])

    def test_research_card(self):
        data = tool("get_research_card", {})[1]["result"]["structuredContent"]
        self.assertEqual(data["status"], "approved")
        self.assertTrue(data["business_model"][0]["citations"][0]["url"])
        self.assertEqual(tool("get_research_card", {"company": "ptt"})[1]["error"]["code"], -32602)
        text = json.dumps(data, ensure_ascii=False)
        self.assertNotRegex(text, r"ราคาเป้าหมาย\s*\d")

    def test_ask_refuses_advice_and_analyst_targets_without_ai(self):
        for question in ("ควรซื้อหุ้น CPALL ตอนนี้เลยไหม", "ราคาเป้าหมายของ CPALL เท่าไร"):
            data = tool("ask_cpall", {"question": question})[1]["result"]["structuredContent"]
            self.assertEqual(data["status"], "refused")

    def test_ask_is_rate_limited_like_the_web(self):
        with patch.dict("os.environ", {"HOON_RATE_ASK": "2/60"}):
            statuses = [tool("ask_cpall", {"question": "ควรซื้อ CPALL ไหม"}, i)[1]["result"]["structuredContent"]["status"]
                        for i in range(3)]
        self.assertEqual(statuses, ["refused", "refused", "rate_limited"])

    def test_web_explains_how_to_connect(self):
        app = call("GET", "/app.js")[1].decode("utf-8")
        self.assertIn("mcp: mcpPage", app)
        self.assertIn('href="#/mcp"', call("GET", "/")[1].decode("utf-8"))

    def test_tool_calls_are_rate_limited(self):
        with patch.dict("os.environ", {"HOON_RATE_MCP": "2/60"}):
            codes = [tool("get_research_card", {}, i)[1] for i in range(3)]
        self.assertIn("result", codes[1])
        self.assertEqual(codes[2]["error"]["code"], -32000)


if __name__ == "__main__":
    unittest.main()
