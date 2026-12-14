"""General investing questions (user feedback 14 Dec 2569) and 'ช่วยเช็กคำตอบ' in practice."""
import json
import unittest

from poc import general, practice_check, qa


def provider_returning(reply, seen=None):
    def call(system, user, schema=None):
        if seen is not None:
            seen.append({"system": system, "user": json.loads(user), "schema": schema})
        return reply
    return call


class GeneralQuestionTest(unittest.TestCase):
    def test_classifier(self):
        for q in ("EPS ดูเพื่ออะไร จะตีความได้ยังไงบ้าง", "P/E สูงดีหรือต่ำดี", "ก่อนตัดสินใจลงทุนควรดูอะไรบ้าง",
                  "มือใหม่ควรเริ่มยังไง", "ปันผลคืออะไร"):
            self.assertTrue(general.is_general(q, None), q)
        for q in ("ผลต่อธุรกิจคืออะไร", "ความเสี่ยงคืออะไร", "EPS ของบริษัทเท่าไร", "กำไรสุทธิปี 2568 เท่าไร",
                  "บริษัททำอะไร", "SSSG ไตรมาสล่าสุดเป็นอย่างไร"):
            self.assertFalse(general.is_general(q, None), q)
        self.assertFalse(general.is_general("EPS คืออะไร", "cpall"))

    def test_eps_question_on_company_page_gets_cited_general_answer(self):
        seen = []
        reply = {"status": "answered", "message": "EPS คือกำไรต่อหุ้น\n• ดูแนวโน้มหลายปี", "citationIds": ["gen-eps"],
                 "usedGeneralKnowledge": False}
        body = qa.ask({"companyId": "cpall", "question": "EPS ดูเพื่ออะไร จะตีความได้ยังไงบ้าง"},
                      provider=lambda q, e: self.fail("company path used"), embedder=lambda t, k: self.fail("embedded"),
                      json_provider=provider_returning(reply, seen))
        self.assertEqual(body["status"], "answered")
        self.assertEqual(body["basis"], "lessons")
        self.assertEqual(body["citations"][0]["url"], "#/basics/eps")
        self.assertEqual(seen[0]["user"]["evidence"][0]["id"], "gen-eps")

    def test_no_company_chosen_answers_generally_and_labels_general_knowledge(self):
        reply = {"status": "answered", "message": "ดอกเบี้ยขึ้นทำให้ต้นทุนการกู้ของบริษัทสูงขึ้น", "citationIds": [],
                 "usedGeneralKnowledge": True}
        body = qa.ask({"companyId": "general", "question": "ทำไมดอกเบี้ยขึ้นแล้วหุ้นมักลง"},
                      json_provider=provider_returning(reply))
        self.assertEqual((body["status"], body["basis"]), ("answered", "general"))
        self.assertIn("ความรู้ทั่วไป", body["note"])

    def test_no_company_but_named_brand_uses_company_documents(self):
        seen = {}

        def provider(question, evidence):
            seen["ids"] = [e["id"] for e in evidence]
            return {"status": "insufficient_evidence"}
        qa.ask({"companyId": "general", "question": "7-Eleven มีกี่สาขา"}, provider=provider,
               embedder=lambda t, k: [], json_provider=lambda *a, **k: self.fail("general path used"))
        self.assertTrue(seen["ids"])

    def test_general_answers_never_give_company_numbers_or_calls(self):
        for reply in (
            {"status": "answered", "message": "EPS ของ CPALL คือ 3.14 บาท", "citationIds": [], "usedGeneralKnowledge": True},
            {"status": "answered", "message": "P/E ต่ำแบบนี้ควรซื้อ", "citationIds": [], "usedGeneralKnowledge": True},
            {"status": "answered", "message": "P/E ที่ดีคือ 15 เท่า", "citationIds": [], "usedGeneralKnowledge": True},
        ):
            body = qa.ask({"companyId": "general", "question": "P/E สูงดีหรือต่ำดี"}, json_provider=provider_returning(reply))
            self.assertNotEqual(body["status"], "answered", reply["message"])
        ok = {"status": "answered", "message": "ตัวอย่างสมมติ: กำไร 10 บาทต่อหุ้น ราคา 150 บาท P/E 15 เท่า",
              "citationIds": ["gen-pe"], "usedGeneralKnowledge": False}
        body = qa.ask({"companyId": "general", "question": "P/E สูงดีหรือต่ำดี"}, json_provider=provider_returning(ok))
        self.assertEqual(body["status"], "answered")

    def test_personal_advice_without_company_is_refused_without_a_model(self):
        body = qa.ask({"companyId": "general", "question": "ตอนนี้ควรซื้อหุ้นอะไรดี"},
                      json_provider=lambda *a, **k: self.fail("model called"))
        self.assertEqual(body["status"], "refused")

    def test_model_unavailable(self):
        body = qa.ask({"companyId": "general", "question": "EPS คืออะไร"}, json_provider=provider_returning(None))
        self.assertEqual(body["status"], "unavailable")

    def test_basics_have_no_company_numbers(self):
        data = general.topics_public()
        self.assertEqual(data["status"], "draft")
        for topic in data["topics"]:
            self.assertIsNone(qa.detect_company(topic["text"], default=None), topic["id"])


class AnswerCheckTest(unittest.TestCase):
    ANSWER = {"conclusion": "ขายของที่กำไรต่อชิ้นดีขึ้น และประหยัดค่าใช้จ่าย", "evidence": "", "risk": "คนซื้อน้อยลงถ้าเศรษฐกิจแย่"}

    def test_points_keep_pages_and_drop_ungrounded_numbers(self):
        reply = {"summary": "คำตอบสอดคล้องกับบทวิเคราะห์เกือบทั้งหมด", "points": [
            {"index": 0, "match": "yes", "note": "คำว่า กำไรต่อชิ้นดีขึ้น ตรงกับเรื่องอัตรากำไรขั้นต้น 22.7%"},
            {"index": 1, "match": "partial", "note": "ค่าใช้จ่ายลด 45% จากปีก่อน"},
            {"index": 2, "match": "yes", "note": "ตรงกับเรื่องกำลังซื้อ"},
        ]}
        seen = []
        out = practice_check.check({"id": "cpall-1q26-profit", "answer": self.ANSWER},
                                   json_provider=provider_returning(reply, seen))
        self.assertEqual(out["status"], "checked")
        self.assertEqual([p["match"] for p in out["points"]], ["yes", "partial", "yes"])
        self.assertTrue(all(p["page"] for p in out["points"]))
        self.assertIn("22.7", out["points"][0]["note"])  # in the exercise facts
        self.assertEqual(out["points"][1]["note"], "")  # 45% is nowhere in the exercise
        self.assertEqual(seen[0]["user"]["learnerAnswer"]["conclusion"], self.ANSWER["conclusion"])

    def test_missing_points_and_bad_reply(self):
        out = practice_check.check({"id": "cpall-1q26-profit", "answer": self.ANSWER},
                                   json_provider=provider_returning({"summary": "ดี", "points": [{"index": 9, "match": "yes", "note": ""}]}))
        self.assertEqual(out["status"], "unavailable")
        out = practice_check.check({"id": "cpall-1q26-profit", "answer": self.ANSWER},
                                   json_provider=provider_returning({"summary": "ควรซื้อเลย", "points": [{"index": 0, "match": "yes", "note": "ดี"}]}))
        self.assertEqual(out["points"][1]["match"], "no")
        self.assertNotIn("ซื้อ", out["summary"])

    def test_validation(self):
        for payload in ({"id": "nope", "answer": self.ANSWER}, {"id": "cpall-1q26-profit", "answer": {}},
                        {"id": "cpall-1q26-profit", "answer": {"conclusion": "ก" * 601}}):
            with self.assertRaises(ValueError):
                practice_check.check(payload, json_provider=provider_returning(None))


if __name__ == "__main__":
    unittest.main()
