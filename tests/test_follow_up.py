"""Follow-up questions (13 Dec 2569): the browser sends the last questions; nothing is stored on the server."""
import unittest

from poc import qa


def capture():
    seen = {}

    def provider(question, evidence):
        seen["question"] = question
        seen["ids"] = [row["id"] for row in evidence]
        return {"status": "insufficient_evidence", "message": "", "citationIds": []}
    return seen, provider


NO_VECTOR = lambda texts, task=None: []


class FollowUpTest(unittest.TestCase):
    def test_is_follow_up(self):
        for text in ("แล้วปีก่อนล่ะ", "ส่วน Makro ล่ะ", "ทำไมถึงเป็นแบบนั้น", "เทียบกับปีที่แล้ว", "แล้ว 7-Eleven?"):
            self.assertTrue(qa.is_follow_up(text), text)
        for text in ("กำไรสุทธิปี 2568 ของ CPALL เท่าไร", "ความเสี่ยงจากการถูกยกเลิกเครื่องหมายการค้า 7-Eleven คืออะไร"):
            self.assertFalse(qa.is_follow_up(text), text)

    def test_follow_up_carries_previous_question_to_search_and_model(self):
        seen, provider = capture()
        qa.ask({"companyId": "cpall", "question": "แล้วปีก่อนล่ะ", "history": ["กำไรสุทธิปี 2568 ของ CPALL เท่าไร"]},
               provider=provider, embedder=NO_VECTOR)
        self.assertIn("กำไรสุทธิปี 2568", seen["question"])
        self.assertIn("แล้วปีก่อนล่ะ", seen["question"])
        self.assertTrue(any(i.startswith("cpall-onereport-2568-p14") or i.startswith("cpall-onereport-2568-p5-")
                            for i in seen["ids"]), seen["ids"])

    def test_new_topic_ignores_history(self):
        seen, provider = capture()
        qa.ask({"companyId": "cpall", "question": "7-Eleven มีกี่สาขา", "history": ["กำไรสุทธิปี 2568 ของ CPALL เท่าไร"]},
               provider=provider, embedder=NO_VECTOR)
        self.assertEqual(seen["question"], "7-Eleven มีกี่สาขา")

    def test_advice_follow_up_is_still_refused(self):
        body = qa.ask({"companyId": "cpall", "question": "แล้วควรซื้อไหม", "history": ["กำไรสุทธิปี 2568 เท่าไร"]},
                      provider=lambda q, e: self.fail("called the model"), embedder=NO_VECTOR)
        self.assertEqual(body["status"], "refused")
        body = qa.ask({"companyId": "cpall", "question": "แล้วผมควรซื้อตามไหม", "history": ["ราคาเป้าหมายของ CPALL เท่าไร"]},
                      provider=lambda q, e: self.fail("called the model"), embedder=NO_VECTOR)
        self.assertEqual(body["status"], "refused")

    def test_history_is_validated(self):
        for bad in ("text", [1], ["x" * 501], ["a", "b", "c", "d"]):
            with self.assertRaises(ValueError):
                qa.ask({"companyId": "cpall", "question": "แล้วล่ะ", "history": bad}, provider=lambda q, e: {})


if __name__ == "__main__":
    unittest.main()
