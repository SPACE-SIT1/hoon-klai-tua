"""RAG quality guards added 13 Dec 2569: numbers must be grounded, chunks keep their neighbours,
synonyms reach the right pages, and keyword retrieval on the eval set never silently regresses."""
import json
import unittest

from poc import evaluate, qa, retrieve

KB = json.loads(qa.EVIDENCE_FILE.read_text(encoding="utf-8"))


def row(rid, text, page=1):
    return {"id": rid, "companyId": "cpall", "kind": "research", "source": "company", "title": "t",
            "page": page, "url": f"u{rid}", "text": text}


class NumberGroundingTest(unittest.TestCase):
    EVIDENCE = [row("a", "กำไรสุทธิปี 2568 เท่ากับ 28,206 ล้านบาท เพิ่มขึ้นร้อยละ 9.2"),
                row("b", "จำนวนสาขา 15,245 สาขา")]

    def ask(self, message, ids=("a",), question="กำไรสุทธิปี 2568 เท่าไร"):
        answer = lambda q, ev: {"status": "answered", "message": message, "citationIds": list(ids)}
        return qa.generate_answer(question, self.EVIDENCE, provider=answer)

    def test_numbers_copied_from_cited_text_pass(self):
        self.assertEqual(self.ask("กำไรสุทธิปี 2568 เท่ากับ 28206 ล้านบาท (+9.2%)")["status"], "answered")

    def test_number_not_in_cited_text_is_blocked(self):
        self.assertEqual(self.ask("กำไรสุทธิปี 2568 เท่ากับ 28,600 ล้านบาท")["status"], "insufficient_evidence")
        self.assertEqual(self.ask("เพิ่มขึ้นร้อยละ 9.5")["status"], "insufficient_evidence")

    def test_number_only_in_uncited_evidence_is_blocked(self):
        self.assertEqual(self.ask("มี 15,245 สาขา", ids=("a",))["status"], "insufficient_evidence")

    def test_small_counts_years_and_question_numbers_are_allowed(self):
        self.assertEqual(self.ask("ปี 2025 (พ.ศ. 2568) กำไร 28,206 ล้านบาท มี 3 ปัจจัย")["status"], "answered")
        self.assertEqual(self.ask("ไตรมาส 4 ปี 2570 ไม่มีตัวเลข แต่ปี 2568 กำไร 28,206 ล้านบาท",
                                  question="ไตรมาส 4 ปี 2570")["status"], "answered")

    def test_ungrounded_numbers_helper(self):
        self.assertEqual(qa.ungrounded_numbers("28,206 และ 1.5", ["28206"], ""), ["1.5"])


class NeighbourTest(unittest.TestCase):
    def test_hit_gets_text_of_chunks_before_and_after_on_same_page(self):
        pool = [row("doc-p9-1", "ก่อนหน้า " * 5, 9), row("doc-p9-2", "เงินปันผล อัตรา ร้อยละ 50", 9),
                row("doc-p9-3", "ของกำไรสุทธิตามงบการเงินเฉพาะกิจการ", 9), row("doc-p10-1", "หน้าอื่น", 10)]
        hits = qa.with_neighbours([pool[1]], pool)
        self.assertEqual(hits[0]["id"], "doc-p9-2")  # citation stays the hit itself
        self.assertIn("งบการเงินเฉพาะกิจการ", hits[0]["text"])
        self.assertIn("ก่อนหน้า", hits[0]["text"])
        self.assertNotIn("หน้าอื่น", hits[0]["text"])
        self.assertEqual(pool[1]["text"], "เงินปันผล อัตรา ร้อยละ 50")  # source rows untouched


class SynonymTest(unittest.TestCase):
    def test_expand_adds_other_names(self):
        self.assertIn("ยอดขายสาขาเดิม", retrieve.expand("SSSG ปีนี้"))
        self.assertIn("ค่าใช้จ่ายในการขายและบริหาร", retrieve.expand("SG&A ลดลงเพราะอะไร"))
        self.assertEqual(retrieve.expand("ความเสี่ยง"), "ความเสี่ยง")

    def test_last_year_means_the_latest_one_report_year(self):
        self.assertIn("2568", retrieve.expand("กำไรสุทธิ M-150 ปีที่แล้ว"))
        self.assertNotIn("2568", retrieve.expand("กำไรปี 2567 เทียบกับปีก่อน"))  # a named year wins


class NameStripTest(unittest.TestCase):
    def test_company_names_and_flagship_brands_leave_the_keyword_query(self):
        self.assertNotIn("150", retrieve.strip_names("M-150 กำไรสุทธิเท่าไร"))
        self.assertNotIn("osp", retrieve.strip_names("OSP มีรายได้จากการขายเท่าไร"))
        self.assertNotIn("ais", retrieve.strip_names("AIS มีรายได้รวมเท่าไร"))

    def test_short_names_stay_inside_words_and_business_lines_stay(self):
        self.assertIn("raise", retrieve.strip_names("raise"))
        self.assertIn("makro", retrieve.strip_names("Makro มีกี่สาขา"))  # picks a CPALL business line

    def test_question_that_is_only_a_name_keeps_it(self):
        self.assertEqual(retrieve.strip_names("M-150"), "M-150")


class HighlightBoostTest(unittest.TestCase):
    def test_quoted_highlight_beats_a_table_that_repeats_the_words(self):
        rows = [
            {"id": "x-p126-1", "companyId": "c", "kind": "research",
             "text": "อัตรากำไรสุทธิ 9.22 6.05 14.34 กำไรสุทธิต่อหุ้น 1.08 0.85 1.22 กำไรสุทธิ 2,780 1,638 3,667"},
            {"id": "x-p107-highlight1", "companyId": "c", "kind": "research",
             "text": "กำไรสุทธิ ปี 2568: รายงานกำไรสุทธิส่วนที่เป็นของบริษัทอยู่ที่ 3,667 ล้านบาท เพิ่มขึ้นร้อยละ 123.8 จากปีก่อน"},
        ]
        self.assertEqual(retrieve.search("กำไรสุทธิเท่าไร", rows, "c")[0]["id"], "x-p107-highlight1")


class RetrievalEvalTest(unittest.TestCase):
    """Keyword-only retrieval (no API key) on every answerable eval question."""

    def test_eval_questions_find_their_source(self):
        misses = []
        cases = [(q, prefixes) for q, status, prefixes in evaluate.CASES if status == "answered" and prefixes]
        for question, prefixes in cases:
            ids = [r["id"] for r in qa.find_evidence(question, KB, "cpall")]
            if not any(i.startswith(p) for i in ids for p in prefixes):
                misses.append(question)
        # 13 Dec 2569: 19/21 before synonyms, 21/21 with periods (1Q26 / ปี 2568). Keep it at zero misses.
        self.assertEqual(misses, [])

    def test_other_companies_find_their_source_near_the_top(self):
        # B2 (14 Dec 2569): these answered "ข้อมูลไม่พอ" because English names and brands pulled in
        # unrelated pages. The right page must be in the top 3, so blending with embeddings keeps it.
        misses = []
        for company, question, prefixes in evaluate.MULTI_CASES:
            ids = [r["id"] for r in qa.find_evidence(question, qa.load_records(company), company)][:3]
            if not any(i.startswith(p) for i in ids for p in prefixes):
                misses.append((question, ids))
        self.assertEqual(misses, [])

    def test_periods(self):
        self.assertEqual(retrieve.periods("ไตรมาส 1 ปี 2569 และ 3Q26"), ({2026}, {"1q26", "3q26"}))
        self.assertEqual(retrieve.periods("ปี 2025"), ({2025}, set()))


if __name__ == "__main__":
    unittest.main()
