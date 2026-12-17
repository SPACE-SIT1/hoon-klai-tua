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


class AllCompaniesTest(unittest.TestCase):
    """python3 -m poc.evaluate --all runs the 41 CPALL questions plus the 13 MULTI_CASES (54 in total)."""

    def test_default_run_is_the_41_cpall_questions(self):
        cases = evaluate.cases(all_companies=False)
        self.assertEqual(len(cases), len(evaluate.CASES))
        self.assertEqual({c[0] for c in cases}, {"cpall"})

    def test_all_adds_the_other_companies_asked_on_their_own_page(self):
        cases = evaluate.cases(all_companies=True)
        self.assertEqual(len(cases), len(evaluate.CASES) + len(evaluate.MULTI_CASES))
        self.assertIn(("bjc", "BJC กำไรสุทธิปีที่แล้วเท่าไร", "answered", ("bjc-onereport-2568-p138-",)), cases)

    def test_mint_profit_case_accepts_page_that_distinguishes_the_two_figures(self):
        case = next(row for row in evaluate.cases(all_companies=True)
                    if row[0:2] == ("mint", "MINT กำไรปี 2568 เท่าไร"))
        body = {
            "status": "answered",
            "message": "กำไรสุทธิจากการดำเนินงาน 9,700 ล้านบาท ส่วนกำไรสุทธิตามที่รายงาน 9,009 ล้านบาท",
            "citations": [{"id": "mint-onereport-2568-p143-2"}],
        }
        self.assertTrue(evaluate.judge(case[2], case[3], body))

    def test_mint_profit_case_preserves_the_basis_of_both_numbers(self):
        case = next(row for row in evaluate.cases(all_companies=True)
                    if row[0:2] == ("mint", "MINT กำไรปี 2568 เท่าไร"))
        wrong_label = {
            "status": "answered",
            "message": "กำไรสุทธิรวม 9,700 ล้านบาท และกำไรสุทธิตามที่รายงาน 9,009 ล้านบาท",
            "citations": [{"id": "mint-onereport-2568-p143-2"}],
        }
        correct_labels_without_detail_page = {
            "status": "answered",
            "message": "กำไรสุทธิจากการดำเนินงาน 9,700 ล้านบาท ส่วนกำไรสุทธิตามที่รายงาน 9,009 ล้านบาท",
            "citations": [{"id": "mint-onereport-2568-p24-highlight1"}],
        }
        correct_answer = {
            "status": "answered",
            "message": "ปี 2568 กำไรสุทธิจากการดำเนินงาน (ไม่รวมรายการครั้งเดียว) 9,700 ล้านบาท ส่วนกำไรสุทธิตามที่รายงาน 9,009 ล้านบาท",
            "citations": [{"id": "mint-onereport-2568-p143-2"}],
        }
        self.assertFalse(evaluate.judge(case[2], case[3], wrong_label))
        self.assertFalse(evaluate.judge(case[2], case[3], correct_labels_without_detail_page))
        self.assertTrue(evaluate.judge(case[2], case[3], correct_answer))

    def test_question_is_sent_with_its_company(self):
        from unittest.mock import patch
        with patch("poc.qa.ask", return_value={"status": "answered", "message": "m", "citations": []}) as fake:
            evaluate.ask("local", "Big C มีกี่สาขา", company="bjc")
        self.assertEqual(fake.call_args.args[0], {"companyId": "bjc", "question": "Big C มีกี่สาขา"})

    def test_main_runs_every_selected_case_and_reports_the_score(self):
        import io
        from contextlib import redirect_stdout, redirect_stderr
        from unittest.mock import patch
        sent = []

        def fake_ask(base, question, company="cpall"):
            sent.append(company)
            return {"status": "refused", "message": "", "citations": []}, 0.1

        out = io.StringIO()
        with patch.object(evaluate, "ask", fake_ask), patch.object(evaluate, "PAUSE", 0), \
                patch.dict("os.environ", {"GEMINI_API_KEY": "test"}), redirect_stdout(out), redirect_stderr(io.StringIO()):
            evaluate.main(["--all"])
        self.assertEqual(len(sent), len(evaluate.CASES) + len(evaluate.MULTI_CASES))
        self.assertIn("osp", sent)
        self.assertIn(f"/{len(sent)}", out.getvalue())

    def test_extended_eval_set_has_at_least_100_cases_across_five_companies(self):
        extended = evaluate.cases(all_companies=True, extended=True)
        self.assertGreaterEqual(len(extended), 100)
        self.assertEqual({row[0] for row in extended}, {"cpall", "advanc", "bjc", "osp", "mint"})
