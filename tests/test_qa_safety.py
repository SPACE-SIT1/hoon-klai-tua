import unittest
from pathlib import Path
from unittest.mock import patch

from poc import gemini, qa

FIXTURE_KB = Path(__file__).resolve().parent / "fixtures" / "kb_sample.json"


def ask(question, provider, embedder=lambda texts, task: []):
    return qa.ask({"companyId": "cpall", "question": question}, provider=provider, embedder=embedder)


class QaSafetyTest(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(qa, "EVIDENCE_FILE", FIXTURE_KB)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_target_price_and_rating_questions_refused_without_model(self):
        for question in ("Trinity ให้ราคาเป้าหมาย CPALL เท่าไร", "นักวิเคราะห์แนะนำซื้อหรือขาย",
                         "what is the target price", "บทวิเคราะห์ให้ Buy หรือ Hold"):
            with self.subTest(question=question):
                calls = []
                result = ask(question, lambda q, e: calls.append(q))
                self.assertEqual(result["status"], "refused")
                self.assertEqual(calls, [])

    def test_answer_leaking_target_price_becomes_refused(self):
        for message in ("บทวิเคราะห์ให้ราคาเป้าหมาย 75 บาท", "นักวิเคราะห์แนะนำ ซื้อ", "Rating: Outperform"):
            with self.subTest(message=message):
                result = ask("สัญญาสิ้นสุดจะกระทบอะไร", lambda q, e: {
                    "status": "answered", "message": message, "citationIds": [e[0]["id"]]})
                self.assertEqual((result["status"], result["citations"]), ("refused", []))

    def test_quota_error_gives_polite_retry_message(self):
        def boom(q, e):
            raise gemini.QuotaError("quota")
        result = ask("สัญญาสิ้นสุดจะกระทบอะไร", boom)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["message"], qa.BUSY)

    def test_embedder_failure_falls_back_to_keyword_search(self):
        def broken(texts, task):
            raise OSError("down")
        seen = []
        result = ask("สัญญาสิ้นสุดจะกระทบอะไร", lambda q, e: seen.append(e) or {
            "status": "insufficient_evidence", "message": "", "citationIds": []}, embedder=broken)
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertTrue(seen and seen[0])

    def test_only_cpall_is_accepted(self):
        with self.assertRaises(ValueError):
            qa.ask({"companyId": "ban-klai", "question": "q"}, provider=lambda q, e: None)


if __name__ == "__main__":
    unittest.main()
