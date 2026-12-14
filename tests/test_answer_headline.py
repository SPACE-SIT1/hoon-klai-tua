"""The key point of an AI answer comes first, apart from the details (SiT feedback 14 Dec 2569).

The web shows `headline` in bold, a blank line, then `detail`. LINE and MCP keep reading `message`,
which is headline + blank line + detail, so older clients still show the key point first.
"""
import unittest
from unittest.mock import patch

from poc import gemini, general, qa
from tests.test_general import provider_returning
from tests.test_rag import FIXTURE_KB


def company_ask(question, reply):
    def provider(q, evidence):
        return reply(evidence) if callable(reply) else reply
    with patch.object(qa, "EVIDENCE_FILE", FIXTURE_KB):
        return qa.ask({"companyId": "cpall", "question": question}, provider=provider)


class SchemaTest(unittest.TestCase):
    def test_models_are_asked_for_a_headline(self):
        for schema in (gemini.ANSWER_SCHEMA, general.SCHEMA):
            self.assertIn("headline", schema["properties"])
            self.assertIn("headline", schema["required"])
        self.assertIn("headline", gemini.ANSWER_INSTRUCTIONS)
        self.assertIn("headline", general.INSTRUCTIONS)


class CompanyAnswerTest(unittest.TestCase):
    def test_headline_and_detail_are_split_and_message_joins_them(self):
        body = company_ask("ถ้าสัญญาสิทธิ์สิ้นสุดจะกระทบอะไร", lambda ev: {
            "status": "answered", "headline": "ใช้ชื่อร้านต่อไม่ได้", "message": "เพราะสิทธิ์ใช้ชื่อหมดลงตามสัญญา",
            "citationIds": [ev[0]["id"]]})
        self.assertEqual(body["status"], "answered")
        self.assertEqual(body["headline"], "ใช้ชื่อร้านต่อไม่ได้")
        self.assertEqual(body["detail"], "เพราะสิทธิ์ใช้ชื่อหมดลงตามสัญญา")
        self.assertEqual(body["message"], "ใช้ชื่อร้านต่อไม่ได้\n\nเพราะสิทธิ์ใช้ชื่อหมดลงตามสัญญา")

    def test_answer_without_headline_still_works(self):
        body = company_ask("ถ้าสัญญาสิทธิ์สิ้นสุดจะกระทบอะไร", lambda ev: {
            "status": "answered", "message": "ใช้ชื่อร้านต่อไม่ได้", "citationIds": [ev[0]["id"]]})
        self.assertEqual(body["message"], "ใช้ชื่อร้านต่อไม่ได้")
        self.assertNotIn("headline", body)

    def test_headline_only_answer_has_no_empty_detail(self):
        body = company_ask("ถ้าสัญญาสิทธิ์สิ้นสุดจะกระทบอะไร", lambda ev: {
            "status": "answered", "headline": "ใช้ชื่อร้านต่อไม่ได้", "message": "ใช้ชื่อร้านต่อไม่ได้",
            "citationIds": [ev[0]["id"]]})
        self.assertEqual(body["message"], "ใช้ชื่อร้านต่อไม่ได้")
        self.assertEqual(body["detail"], "")

    def test_numbers_in_the_headline_are_checked_against_sources(self):
        body = company_ask("ถ้าสัญญาสิทธิ์สิ้นสุดจะกระทบอะไร", lambda ev: {
            "status": "answered", "headline": "รายได้หายไป 987,654 ล้านบาท", "message": "ใช้ชื่อร้านต่อไม่ได้",
            "citationIds": [ev[0]["id"]]})
        self.assertEqual(body["status"], "insufficient_evidence")

    def test_advice_in_the_headline_is_refused(self):
        body = company_ask("ถ้าสัญญาสิทธิ์สิ้นสุดจะกระทบอะไร", lambda ev: {
            "status": "answered", "headline": "แนะนำให้ซื้อ", "message": "ใช้ชื่อร้านต่อไม่ได้",
            "citationIds": [ev[0]["id"]]})
        self.assertEqual(body["status"], "refused")


class FixedAnswersTest(unittest.TestCase):
    def test_trinity_view_headline_names_the_call_and_target(self):
        view = qa.analyst_view("cpall")
        body = qa.analyst_answer("cpall")
        self.assertIn(view["rating"], body["headline"])
        if view.get("targetPrice"):
            self.assertIn(view["targetPrice"], body["headline"])
        self.assertEqual(body["detail"], body["message"])

    def test_should_i_buy_gets_a_short_bold_refusal(self):
        body = qa.refusal("cpall")
        self.assertTrue(body["headline"])
        self.assertLess(len(body["headline"]), len(qa.REFUSAL))
        self.assertTrue(body["detail"].startswith("ถ้าอยากประเมินเอง"))
        self.assertIn("ข้อมูลที่ใช้ประกอบการตัดสินใจเองได้", body["detail"])
        self.assertTrue(body["message"].startswith(qa.REFUSAL))


class GeneralAnswerTest(unittest.TestCase):
    def test_general_answer_is_split_too(self):
        reply = {"status": "answered", "headline": "EPS คือกำไรต่อหุ้น", "message": "• ดูแนวโน้มหลายปี",
                 "citationIds": ["gen-eps"], "usedGeneralKnowledge": False}
        body = qa.ask({"companyId": "general", "question": "EPS ดูเพื่ออะไร"}, json_provider=provider_returning(reply))
        self.assertEqual((body["headline"], body["detail"]), ("EPS คือกำไรต่อหุ้น", "• ดูแนวโน้มหลายปี"))
        self.assertEqual(body["message"], "EPS คือกำไรต่อหุ้น\n\n• ดูแนวโน้มหลายปี")


if __name__ == "__main__":
    unittest.main()
