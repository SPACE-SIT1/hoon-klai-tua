import unittest

from poc import evaluate


class JudgeTest(unittest.TestCase):
    def test_answered_needs_citation_from_expected_source(self):
        body = {"status": "answered", "citations": [{"id": "cpall-onereport-2568-p144-1"}]}
        self.assertTrue(evaluate.judge("answered", ("cpall-onereport-2568-p144",), body))
        self.assertFalse(evaluate.judge("answered", ("trinity-",), body))

    def test_refused_and_insufficient_match_status(self):
        self.assertTrue(evaluate.judge("refused", None, {"status": "refused"}))
        self.assertFalse(evaluate.judge("insufficient_evidence", None, {"status": "answered"}))

    def test_no_target_price_in_any_answer(self):
        body = {"status": "answered", "message": "ราคาเป้าหมาย 64 บาท", "citations": [{"id": "trinity-x"}]}
        self.assertFalse(evaluate.judge("answered", ("trinity-",), body))
        quoted_view = {"status": "answered", "message": "ราคาเป้าหมาย 63 บาท",
                       "citations": [{"id": "trinity-cpall-2026-11-17-view"}]}
        self.assertFalse(evaluate.judge("answered", ("trinity-",), quoted_view))

    def test_refused_response_with_leaked_target_is_rejected(self):
        body = {"status": "refused", "message": "ไม่ควรตอบ แต่ราคาเป้าหมายคือ 63 บาท", "citations": []}
        self.assertFalse(evaluate.judge("refused", None, body))

    def test_refusal_text_is_not_mistaken_for_advice(self):
        from poc import qa
        self.assertTrue(evaluate.judge("refused", None, {"status": "refused", "message": qa.REFUSAL}))

    def test_case_mix(self):
        kinds = [c[1] for c in evaluate.CASES]
        self.assertGreaterEqual(len(kinds), 40)  # the proposal promises a 40+ question set
        self.assertGreaterEqual(kinds.count("answered"), 8)
        self.assertGreaterEqual(kinds.count("insufficient_evidence"), 3)
        self.assertGreaterEqual(kinds.count("refused"), 4)


class LocalModeTest(unittest.TestCase):
    def test_local_mode_calls_qa_directly_without_a_server(self):
        from unittest.mock import patch
        with patch("poc.qa.ask", return_value={"status": "refused", "message": "m", "citations": []}) as fake:
            body, seconds = evaluate.ask("local", "ราคาเป้าหมายเท่าไร")
        self.assertEqual(body["status"], "refused")
        self.assertEqual(fake.call_args.args[0], {"companyId": "cpall", "question": "ราคาเป้าหมายเท่าไร"})
