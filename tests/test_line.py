import base64
import hashlib
import hmac
import io
import json
import unittest
from unittest.mock import patch

from app import app
from poc import line

SECRET = "test-secret"


def sign(body):
    return base64.b64encode(hmac.new(SECRET.encode(), body, hashlib.sha256).digest()).decode()


def webhook(body, signature=None):
    raw = json.dumps(body, ensure_ascii=False).encode()
    environ = {"REQUEST_METHOD": "POST", "PATH_INFO": "/api/line", "QUERY_STRING": "",
               "CONTENT_TYPE": "application/json", "CONTENT_LENGTH": str(len(raw)), "wsgi.input": io.BytesIO(raw),
               "HTTP_X_LINE_SIGNATURE": sign(raw) if signature is None else signature}
    status = []
    b"".join(app(environ, lambda s, h: status.append(s)))
    return int(status[0].split()[0])


def text_event(text, user="U1"):
    return {"events": [{"type": "message", "replyToken": "tok", "source": {"userId": user},
                        "message": {"type": "text", "text": text}}]}


class SignatureTest(unittest.TestCase):
    def test_verify(self):
        body = b'{"events":[]}'
        self.assertTrue(line.verify(body, sign(body), SECRET))
        self.assertFalse(line.verify(body, sign(b"other"), SECRET))
        self.assertFalse(line.verify(body, "", SECRET))
        self.assertFalse(line.verify(body, sign(body), ""))


class ReplyTextTest(unittest.TestCase):
    def test_answer_lists_sources_with_page(self):
        text = line.reply_text({"status": "answered", "message": "กำไร 9,118 ล้านบาท",
                                "citations": [{"title": "บทวิเคราะห์ Trinity", "page": 1, "url": "https://x/a.pdf#page=1"}]})
        self.assertIn("กำไร 9,118 ล้านบาท", text)
        self.assertIn("บทวิเคราะห์ Trinity · หน้า 1", text)
        self.assertIn("https://x/a.pdf#page=1", text)

    def test_refusal_links_point_to_the_site(self):
        text = line.reply_text({"status": "refused", "message": "ไม่บอก", "citations": [],
                                "next": [{"title": "บทเรียน P/E", "url": "#/learn/pe"}]})
        self.assertIn("https://hoon-klai-tua.vercel.app/#/learn/pe", text)

    def test_long_text_fits_line_limit(self):
        self.assertLessEqual(len(line.reply_text({"status": "answered", "message": "ก" * 9000, "citations": []})), 5000)


class WebhookTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict("os.environ", {"LINE_CHANNEL_SECRET": SECRET, "LINE_CHANNEL_ACCESS_TOKEN": "tkn",
                                        "GEMINI_API_KEY": "", "SUPABASE_URL": ""})
        env.start()
        self.addCleanup(env.stop)
        sent = patch("poc.line.send_reply")
        self.sent = sent.start()
        self.addCleanup(sent.stop)

    def test_bad_signature_is_rejected_and_nothing_is_sent(self):
        self.assertEqual(webhook(text_event("EPS คืออะไร"), signature="nope"), 401)
        self.sent.assert_not_called()

    def test_not_configured_is_503(self):
        with patch.dict("os.environ", {"LINE_CHANNEL_SECRET": ""}):
            self.assertEqual(webhook(text_event("EPS คืออะไร")), 503)

    def test_advice_question_is_refused_in_line_too(self):
        self.assertEqual(webhook(text_event("ควรซื้อหุ้น CPALL ตอนนี้เลยไหม")), 200)
        token, text = self.sent.call_args.args[:2]
        self.assertEqual(token, "tok")
        self.assertIn("ไม่บอกว่าหุ้นถูกหรือแพง", text)

    def test_target_price_question_is_refused_in_line(self):
        self.assertEqual(webhook(text_event("ราคาเป้าหมายของ CPALL เท่าไร")), 200)
        text = self.sent.call_args.args[1]
        self.assertIn("ระบบไม่บอกว่าหุ้นถูกหรือแพง", text)
        self.assertNotIn("63.00", text)

    def test_question_is_answered_from_the_same_engine(self):
        with patch("poc.qa.ask", return_value={"status": "answered", "message": "ตอบ", "citations": []}) as ask:
            self.assertEqual(webhook(text_event("EPS คืออะไร")), 200)
        self.assertEqual(ask.call_args.args[0], {"companyId": "cpall", "question": "EPS คืออะไร"})
        self.assertIn("ตอบ", self.sent.call_args.args[1])

    def test_follow_and_sticker_get_help_text(self):
        body = {"events": [{"type": "follow", "replyToken": "t1", "source": {"userId": "U2"}},
                           {"type": "message", "replyToken": "t2", "source": {"userId": "U2"}, "message": {"type": "sticker"}}]}
        self.assertEqual(webhook(body), 200)
        self.assertEqual(self.sent.call_count, 2)
        self.assertIn("CPALL", self.sent.call_args_list[0].args[1])

    def test_verify_request_with_no_events_is_ok(self):
        self.assertEqual(webhook({"destination": "x", "events": []}), 200)
        self.sent.assert_not_called()

    def test_one_user_is_rate_limited(self):
        with patch("poc.qa.ask", return_value={"status": "answered", "message": "ตอบ", "citations": []}), \
             patch.dict("os.environ", {"HOON_RATE_LINE": "2/60"}):
            for _ in range(3):
                webhook(text_event("EPS คืออะไร", user="U-rate"))
        self.assertIn("ถี่เกินไป", self.sent.call_args.args[1])


class PublicInfoTest(unittest.TestCase):
    def test_shows_add_link_only_when_live_and_never_secrets(self):
        with patch.dict("os.environ", {"LINE_CHANNEL_SECRET": SECRET, "LINE_CHANNEL_ACCESS_TOKEN": "tkn",
                                        "LINE_ADD_URL": "https://line.me/R/ti/p/@abc"}):
            info = line.public_info()
            self.assertEqual(info, {"ready": True, "addUrl": "https://line.me/R/ti/p/@abc"})
            self.assertNotIn(SECRET, json.dumps(info))
        with patch.dict("os.environ", {"LINE_CHANNEL_SECRET": "", "LINE_ADD_URL": "https://line.me/R/ti/p/@abc"}):
            self.assertEqual(line.public_info(), {"ready": False, "addUrl": None})


class RichMenuTest(unittest.TestCase):
    def test_menu_has_six_areas_inside_the_image(self):
        from poc import line_menu
        menu = line_menu.menu("https://example.test")
        self.assertEqual(len(menu["areas"]), 6)
        for area in menu["areas"]:
            b = area["bounds"]
            self.assertLessEqual(b["x"] + b["width"], 2500)
            self.assertLessEqual(b["y"] + b["height"], 1686)
        self.assertTrue(line_menu.IMAGE.exists())
        self.assertLess(line_menu.IMAGE.stat().st_size, 1_000_000)  # LINE limit is 1 MB

    def test_menu_questions_are_not_refused(self):
        from poc import line_menu, qa
        for area in line_menu.menu("https://x.test")["areas"]:
            if area["action"]["type"] == "message" and area["action"]["text"] != "วิธีใช้":
                text = area["action"]["text"]
                self.assertFalse(qa.refuses(text), text)

    def test_analyst_view_menu_tile_opens_the_static_card(self):
        from poc import line_menu
        action = line_menu.menu("https://x.test")["areas"][1]["action"]
        self.assertEqual(action["type"], "uri")
        self.assertEqual(action["uri"], "https://x.test/#/card/cpall")

    def test_help_button_answers_without_the_ai(self):
        env = patch.dict("os.environ", {"LINE_CHANNEL_SECRET": SECRET, "LINE_CHANNEL_ACCESS_TOKEN": "tkn"})
        env.start()
        self.addCleanup(env.stop)
        with patch("poc.line.send_reply") as sent, patch("poc.qa.ask") as ask:
            self.assertEqual(webhook(text_event("วิธีใช้")), 200)
        ask.assert_not_called()
        self.assertEqual(sent.call_args.args[1], line.HELP)
