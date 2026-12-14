import unittest
from unittest.mock import patch

from poc import evaluate, qa


def unavailable(question, evidence):
    return {"status": "insufficient_evidence"}


class SourceAnswerTest(unittest.TestCase):
    def ask(self, company, question):
        with patch("poc.kb_store.records", return_value=None):
            return qa.ask({"companyId": company, "question": question},
                          provider=unavailable, embedder=lambda texts, task: [])

    def test_mint_generic_revenue_explains_both_bases(self):
        answer = self.ask("mint", "ไมเนอร์มีรายได้รวมเท่าไร")
        self.assertEqual(answer["status"], "answered")
        self.assertIn("ตามที่รายงาน 167,241 ล้านบาท", answer["message"])
        self.assertIn("165,804.71 ล้านบาท", answer["message"])
        self.assertEqual({c["page"] for c in answer["citations"]}, {68, 143})

    def test_mint_reported_revenue_uses_reported_table(self):
        answer = self.ask("mint", "รายได้รวมตามที่รายงานของ MINT ปี 2568 เท่าไร")
        self.assertEqual(answer["status"], "answered")
        self.assertIn("167,241 ล้านบาท", answer["message"])
        self.assertNotIn("165,804.71", answer["message"])
        self.assertEqual([c["page"] for c in answer["citations"]], [143])

    def test_big_c_keeps_supercenter_inside_large_format(self):
        for brand in ("Big C", "บิ๊กซี"):
            with self.subTest(brand=brand):
                answer = self.ask("bjc", f"{brand} มีกี่สาขา")
                self.assertEqual(answer["status"], "answered")
                self.assertIn("ร้านค้าขนาดใหญ่ 206 สาขา", answer["message"])
                self.assertIn("ในจำนวนนี้ บิ๊กซี ซูเปอร์เซ็นเตอร์มี 140 สาขา", answer["message"])
                self.assertEqual({c["page"] for c in answer["citations"]}, {16, 17})

    def test_big_c_keeps_its_own_sources_when_asked_from_the_cpall_card(self):
        answer = self.ask("cpall", "Big C มีกี่สาขา")
        self.assertEqual(answer["status"], "answered")
        self.assertEqual([c["id"] for c in answer["citations"]],
                         ["bjc-onereport-2568-p16-highlight1", "bjc-onereport-2568-p17-highlight3"])

    def test_mint_profit_names_the_two_measures(self):
        answer = self.ask("mint", "MINT กำไรปี 2568 เท่าไร")
        self.assertEqual(answer["status"], "answered")
        self.assertIn("กำไรสุทธิตามที่รายงาน 9,009 ล้านบาท", answer["message"])
        self.assertIn("กำไรสุทธิจากการดำเนินงาน 9,700 ล้านบาท", answer["message"])
        self.assertIn(143, {c["page"] for c in answer["citations"]})

    def test_cpall_explains_the_decline_in_the_ratio(self):
        answer = self.ask("cpall", "ค่าใช้จ่ายขายและบริหารของ CPALL ไตรมาส 1 ปี 2569 ลดลงเพราะอะไร")
        self.assertEqual(answer["status"], "answered")
        self.assertIn("ต่อยอดขาย", answer["headline"])
        self.assertIn("19.8%", answer["message"])
        self.assertIn("ยืดอายุการตัดค่าเสื่อม", answer["message"])
        self.assertEqual([c["id"] for c in answer["citations"]], ["trinity-cpall-2026-05-14-p1-5"])

    def test_different_periods_regions_and_scopes_still_use_retrieval(self):
        for company, question in (
            ("mint", "MINT รายได้รวมตามที่รายงานปี 2567 เท่าไร"),
            ("mint", "MINT กำไรสุทธิจากการดำเนินงานปี 2568 เท่าไร"),
            ("bjc", "Big C มีกี่สาขาในกัมพูชา"),
            ("cpall", "ค่าใช้จ่ายขายและบริหารของ CPALL ไตรมาส 2 ปี 2569 ลดลงเพราะอะไร"),
        ):
            with self.subTest(question=question):
                self.assertEqual(self.ask(company, question)["status"], "insufficient_evidence")

    def test_revised_knowledge_base_cannot_keep_serving_an_old_amount(self):
        rows = qa.load_records("mint")
        for row in rows:
            if row["id"] == "mint-onereport-2568-p143-highlight3":
                row["text"] = row["text"].replace("167,241", "168,000")
        with patch("poc.kb_store.records", return_value=rows):
            body = qa.ask({"companyId": "mint", "question": "ไมเนอร์มีรายได้รวมเท่าไร"},
                          provider=unavailable, embedder=lambda texts, task: [])
        self.assertEqual(body["status"], "insufficient_evidence")
        self.assertNotIn("167,241", body["message"])


class SourceAnswerJudgeTest(unittest.TestCase):
    def check(self, question, message, ids):
        case = next(row for row in evaluate.cases(True) if row[1] == question)
        return evaluate.judge(case[2], case[3], {
            "status": "answered", "message": message, "citations": [{"id": cid} for cid in ids],
        })

    def test_big_c_wrong_format_fails_even_with_the_correct_citations(self):
        ids = ["bjc-onereport-2568-p16-highlight1", "bjc-onereport-2568-p17-highlight3"]
        self.assertFalse(self.check("บิ๊กซีมีกี่สาขา",
                                    "ร้านค้าขนาดใหญ่ 206 สาขาในไทย\nร้านค้าขนาดใหญ่ 140 สาขา", ids))
        self.assertTrue(self.check("บิ๊กซีมีกี่สาขา",
                                   "ร้านค้าขนาดใหญ่ 206 สาขาในไทย\nบิ๊กซี ซูเปอร์เซ็นเตอร์มี 140 สาขา", ids))

    def test_mint_reported_revenue_rejects_the_structure_table_amount(self):
        ids = ["mint-onereport-2568-p143-highlight3", "mint-onereport-2568-p68-3"]
        self.assertFalse(self.check(
            "ไมเนอร์มีรายได้รวมเท่าไร",
            "รายได้ตามที่รายงาน 165,804.71 ล้านบาท\nตารางโครงสร้างรายได้แสดง 167,241 ล้านบาท", ids,
        ))
        self.assertTrue(self.check(
            "ไมเนอร์มีรายได้รวมเท่าไร",
            "รายได้ตามที่รายงาน 167,241 ล้านบาท\nตารางโครงสร้างรายได้แสดง 165,804.71 ล้านบาท", ids,
        ))
