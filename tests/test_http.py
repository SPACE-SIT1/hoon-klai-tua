import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from poc import card
from tests.test_poc import call

SID = "3f2b8c1e-7a4d-4b9e-9c1a-2d3e4f5a6b7c"


class RouterTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict("os.environ", {"GEMINI_API_KEY": "", "SUPABASE_URL": "", "HOON_MODEL_PATH": ""})
        env.start()
        self.addCleanup(env.stop)

    def test_search(self):
        code, body = call("GET", "/api/search", query="q=%E0%B9%80%E0%B8%8B%E0%B9%80%E0%B8%A7%E0%B9%88%E0%B8%99")
        self.assertEqual((code, body["company"]["companyId"], body["company"]["matchedBrand"]), (200, "cpall", "7-Eleven"))
        self.assertEqual(call("GET", "/api/search", query="q=PTT"), (200, {"company": None}))

    def test_card_only_when_approved(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(card, "CARDS_DIR", Path(tmp)):
            self.assertEqual(call("GET", "/api/card", query="company=cpall")[0], 404)
            self.assertEqual(call("GET", "/api/card", query="company=../etc")[0], 404)
            Path(tmp, "cpall.json").write_text(json.dumps({"approval_status": "approved", "ticker": "CPALL"}))
            self.assertEqual(call("GET", "/api/card", query="company=cpall"), (200, {"approval_status": "approved", "ticker": "CPALL"}))

    def test_exercise_api(self):
        code, body = call("GET", "/api/exercise", query="id=cpall-1q26-profit")
        self.assertEqual(code, 200)
        self.assertTrue(body["analyst"])
        code, listing = call("GET", "/api/exercises")
        self.assertEqual((code, listing[0]["id"]), (200, "cpall-1q26-profit"))

    def test_unknown_id_is_404(self):
        code, body = call("GET", "/api/exercise", query="id=nope")
        self.assertEqual((code, body["status"]), (404, "not_found"))

    def test_app_js_has_practice_route(self):
        code, js = call("GET", "/app.js")
        text = js.decode("utf-8")
        self.assertEqual(code, 200)
        self.assertIn("practice:", text)
        self.assertIn("ทีมสรุปจากบทวิเคราะห์ Trinity · ยังไม่ผ่านการตรวจของนักวิเคราะห์", text)
        self.assertIn("คุณเช็กเอง ระบบไม่ได้ให้คะแนน และไม่ได้วัดว่าคุณเห็นด้วยกับนักวิเคราะห์หรือไม่", text)

    def test_index_has_privacy_note(self):
        code, html = call("GET", "/")
        text = html.decode("utf-8")
        self.assertIn("ไม่เก็บข้อความคำถาม", text)
        self.assertIn('href="#/status"', text)

    def test_app_js_has_vision_mockups(self):
        text = call("GET", "/app.js")[1].decode("utf-8")
        self.assertIn("vision:", text)
        self.assertIn("ใช้ได้จริงแล้ว", text)
        self.assertIn('href="#/vision"', call("GET", "/")[1].decode("utf-8"))

    def test_demo_pages_are_served_and_labelled(self):
        code, js = call("GET", "/demo.js")
        text = js.decode("utf-8")
        self.assertEqual(code, 200)
        self.assertIn("ตัวอย่าง · ข้อมูลสมมติ", text)
        for route in ("account", "alerts", "expert", "analyst", "portfolio", "dashboard", "program", "stocks"):
            self.assertIn(f"#/demo/{route}", text)
        self.assertNotIn("ราคาเป้าหมาย:", text)
        html = call("GET", "/")[1].decode("utf-8")
        self.assertLess(html.index("/demo.js"), html.index("/app.js"))

    def test_profile_onboarding_stays_in_browser(self):
        code, js = call("GET", "/profile.js")
        text = js.decode("utf-8")
        self.assertEqual(code, 200)
        self.assertIn("hkt-profile", text)
        for key in ("experience", "account", "level", "goals"):
            self.assertIn(f'"{key}"', text)
        self.assertIn("ข้าม", text)
        self.assertNotIn("fetch(", text)
        self.assertNotIn("track(", text)
        self.assertNotIn("postJSON(", text)
        html = call("GET", "/")[1].decode("utf-8")
        self.assertLess(html.index("/profile.js"), html.index("/app.js"))

    def test_customer_levels_demo_and_analyst_placeholder(self):
        demo = call("GET", "/demo.js")[1].decode("utf-8")
        self.assertIn("#/demo/levels", demo)
        for name in ("Free User", "Trinity Customer", "Trinity Starter", "Trinity Investor"):
            self.assertIn(name, demo)
        app = call("GET", "/app.js")[1].decode("utf-8")
        self.assertIn("มุมมองนักวิเคราะห์ Trinity", app)
        self.assertIn("ไม่ใช่คำแนะนำของหุ้นใกล้ตัว", app)
        self.assertIn("analystViewBox(c.analyst_view, c.ticker)", app)
        self.assertIn("hkt-profile", app)
        # switching level must not reload the card (would re-count card_open and lose scroll)
        self.assertNotIn("levelSwitch(() =>", app)

    def test_analyst_view_is_card_only_in_user_facing_copy(self):
        app = call("GET", "/app.js")[1].decode("utf-8")
        self.assertIn('CPALL มีข่าวอะไรล่าสุด', app)
        self.assertIn('${ticker} มีธุรกิจอะไรบ้าง', app)
        self.assertNotIn('ราคาเป้าหมายของ ${ticker} เท่าไร', app)
        self.assertIn('AI, LINE และ MCP ปฏิเสธคำถามราคาเป้าหมาย', app)
        self.assertIn('คำถามราคาเป้าหมายหรือคำแนะนำซื้อขายจะถูกปฏิเสธ', app)

    def test_ask_without_ai_is_503_but_other_steps_work(self):
        from poc import qa
        fixture = Path(__file__).resolve().parent / "fixtures" / "kb_sample.json"
        with patch.object(qa, "EVIDENCE_FILE", fixture):
            code, body = call("POST", "/api/ask", {"companyId": "cpall", "question": "ธุรกิจหลักคืออะไร", "sessionId": SID})
        self.assertEqual((code, body["status"]), (503, "unavailable"))
        self.assertNotIn("Traceback", json.dumps(body))
        self.assertEqual(call("GET", "/api/quiz")[0], 200)
        self.assertEqual(call("GET", "/api/lessons")[0], 200)
        self.assertEqual(call("GET", "/api/services")[0], 200)

    def test_assessment_records_score(self):
        with patch("poc.events.record") as record:
            code, body = call("POST", "/api/assessment", {"answers": {"q1": 1}, "sessionId": SID})
        self.assertEqual((code, body["score"], body["total"]), (200, 1, 6))
        record.assert_called_once_with("assessment_submit", SID, {"score": 1, "total": 6})

    def test_search_event_keeps_ticker_not_typed_text(self):
        with patch("poc.events.record") as record:
            call("GET", "/api/search", query="q=0812345678&sessionId=" + SID)
            call("GET", "/api/search", query="q=7-11&sessionId=" + SID)
        self.assertEqual(record.call_args_list[0].args[2], {"ticker": None, "found": False})
        self.assertEqual(record.call_args_list[1].args[2], {"ticker": "CPALL", "found": True})

    def test_event_always_204(self):
        self.assertEqual(call("POST", "/api/event", {"name": "card_open", "sessionId": SID})[0], 204)
        self.assertEqual(call("POST", "/api/event", b"not json")[0], 204)
        with patch("poc.events.record", side_effect=None) as record:
            call("POST", "/api/event", {"name": "citation_open", "sessionId": SID, "props": {"id": "x"}})
        record.assert_called_once_with("citation_open", SID, {"id": "x"})

    def test_stats_unavailable_without_supabase(self):
        self.assertEqual(call("GET", "/api/stats")[0], 503)

    def test_errors(self):
        self.assertEqual(call("POST", "/api/ask", b"x" * 9000)[0], 400)
        self.assertEqual(call("GET", "/api/nope")[0], 404)
        self.assertEqual(call("GET", "/api/ask")[0], 405)


if __name__ == "__main__":
    unittest.main()
