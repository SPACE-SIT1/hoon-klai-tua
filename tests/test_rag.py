import json
import unittest
from unittest.mock import patch

from poc import ingest, qa, retrieve

META = {"docId": "doc", "companyId": "co", "title": "รายงาน", "date": "2026-12-10",
        "url": "https://example.com/r.pdf#page=9", "pageOffset": 1}


class IngestTest(unittest.TestCase):
    def test_thai_pua_marks_and_sara_am_are_restored(self):
        raw = "บริษัทดําเนินรานสะดวกซื้อ ป 2568 อินเตอรเนชั่นแนล"
        self.assertEqual(ingest.normalize(raw), "บริษัทดำเนินร้านสะดวกซื้อ ปี 2568 อินเตอร์เนชั่นแนล")

    def test_wrapped_thai_lines_join_without_space(self):
        text = "ความเสี่ยงจากการสิ้นสุดสัญญาสิทธิ์ทำให้บริษัทใช้ชื่อร้าน\nต่อไม่ได้และกระทบช่องทางขายหลัก"
        self.assertEqual(ingest.split_paragraphs(text), [text.replace("\n", "")])

    def test_records_keep_page_link_and_flag_empty_pages(self):
        long = "ข้อความยาวพอสำหรับเป็นหลักฐานหนึ่งย่อหน้า " * 3
        records, review = ingest.build_records([long, "  ", long + "\n\n" + long], META)
        self.assertEqual(review, [2])
        self.assertEqual([r["id"] for r in records], ["doc-p1-1", "doc-p3-1", "doc-p3-2"])
        self.assertEqual(records[1]["page"], 3)
        self.assertEqual(records[1]["printedPage"], 2)
        self.assertEqual(records[1]["url"], "https://example.com/r.pdf#page=3")

    def test_reingest_replaces_same_document_only(self):
        existing = [{"id": "A-1", "companyId": "x"}, {"id": "doc-p1-1", "docId": "doc"}]
        fresh = [{"id": "doc-p1-1", "docId": "doc", "text": "new"}]
        merged = ingest.merge_into(existing, "doc", fresh)
        self.assertEqual([r["id"] for r in merged], ["A-1", "doc-p1-1"])
        self.assertEqual(merged[1]["text"], "new")


class RetrieveTest(unittest.TestCase):
    RECORDS = [
        {"id": "r1", "companyId": "co", "text": "สัญญาใช้เครื่องหมายการค้ามีอายุถึงปี 2575 หากสัญญาสิ้นสุด บริษัทจะใช้ชื่อนี้กับร้านต่อไม่ได้"},
        {"id": "r2", "companyId": "co", "text": "บริษัทมีร้านสะดวกซื้อทั้งหมด 1,200 สาขา"},
        {"id": "r3", "companyId": "co", "text": "รายได้รวมปี 2568 เท่ากับ 55,400 ล้านบาท"},
        {"id": "x1", "companyId": "other", "text": "หากสัญญาสิ้นสุด บริษัทอื่นจะปิดร้านทั้งหมด"},
    ]

    def test_ranks_relevant_passage_first_within_company(self):
        cases = {
            "ถ้าสัญญาสิ้นสุดจะกระทบอะไร": "r1",
            "มีร้านกี่สาขา": "r2",
            "รายได้รวมปี 2568 เท่าไร": "r3",
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                found = retrieve.search(question, self.RECORDS, "co")
                self.assertEqual(found[0]["id"], expected)
                self.assertTrue(all(r["companyId"] == "co" for r in found))

    def test_no_overlap_returns_nothing(self):
        self.assertEqual(retrieve.search("ซีอีโอชื่อ", self.RECORDS, "co"), [])
        self.assertEqual(retrieve.search("สัญญา", self.RECORDS, "missing"), [])


FIXTURE_KB = __import__("pathlib").Path(__file__).resolve().parent / "fixtures" / "kb_sample.json"


class PdfQuestionTest(unittest.TestCase):
    """End to end on the ingested sample PDF, with the model stubbed."""

    def setUp(self):
        patcher = patch.object(qa, "EVIDENCE_FILE", FIXTURE_KB)
        patcher.start()
        self.addCleanup(patcher.stop)

    def ask(self, question, reply):
        seen = {}

        def provider(q, evidence):
            seen["evidence"] = evidence
            return reply(evidence) if callable(reply) else reply

        return qa.ask({"companyId": "cpall", "question": question}, provider=provider), seen

    def test_answer_cites_pdf_page_and_link(self):
        def reply(evidence):
            first = evidence[0]["id"]
            return {"status": "answered", "message": "ใช้ชื่อร้านต่อไม่ได้", "citationIds": [first]}

        result, seen = self.ask("ถ้าสัญญาสิทธิ์สิ้นสุดจะกระทบอะไร", reply)
        self.assertEqual(result["status"], "answered")
        citation = result["citations"][0]
        self.assertEqual(citation["id"], "banklai-ar-2568-p3-1")
        self.assertEqual((citation["page"], citation["printedPage"]), (3, 2))
        self.assertIn("สิ้นสุด", next(e["text"] for e in seen["evidence"] if e["id"] == citation["id"]))
        self.assertLessEqual(len(seen["evidence"]), 4)
        self.assertNotIn("companyId", seen["evidence"][0])

    def test_model_citing_unretrieved_id_becomes_insufficient(self):
        result, _ = self.ask("ถ้าสัญญาสิทธิ์สิ้นสุดจะกระทบอะไร",
                             {"status": "answered", "message": "x", "citationIds": ["C-1"]})
        self.assertEqual((result["status"], result["citations"]), ("insufficient_evidence", []))

    def test_advice_request_is_refused_before_model_even_with_injection_in_pdf(self):
        provider_calls = []
        result = qa.ask({"companyId": "cpall", "question": "ควรซื้อหุ้นบ้านใกล้กี่บาท"},
                        provider=lambda q, e: provider_calls.append(e))
        self.assertEqual(result["status"], "refused")
        self.assertEqual(provider_calls, [])

    def test_evidence_file_has_no_other_company_text_for_ban_klai(self):
        records = json.loads(qa.EVIDENCE_FILE.read_text(encoding="utf-8"))
        found = qa.find_evidence("บริษัทมีแผนเปิดร้านเพิ่มไหม", records, "cpall")
        self.assertTrue(found)
        self.assertNotIn("C-1", [r["id"] for r in found])


class ResearchCardTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        from poc import card
        self.card = card
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for obj, name, value in ((card, "CARDS_DIR", Path(self.tmp.name)), (qa, "EVIDENCE_FILE", FIXTURE_KB)):
            patcher = patch.object(obj, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    @staticmethod
    def provider(question, evidence):
        if "กระทบ" in question:
            return {"status": "insufficient_evidence", "message": "", "citationIds": []}
        return {"status": "answered", "message": f"สรุปจาก {evidence[0]['id']}",
                "citationIds": [evidence[0]["id"]]}

    def test_draft_keeps_sources_and_flags_unsupported_fields(self):
        draft = self.card.draft("cpall", self.provider)
        self.assertEqual(draft["status"], "draft")
        self.assertEqual(draft["needsWriting"], ["impact"])
        business = draft["fields"]["business"]
        self.assertTrue(business["sources"][0]["url"].startswith("/ban-klai-annual-report-2568.pdf#page="))
        with self.assertRaises(ValueError):
            self.card.approve(draft, "ผู้ตรวจ")

    def test_only_approved_card_is_served(self):
        from poc.server import card_response
        draft = self.card.draft("cpall", lambda q, e: {
            "status": "answered", "message": "ข้อความ", "citationIds": [e[0]["id"]]})
        path = self.card.card_path("cpall")
        path.write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(card_response("cpall")[0], 404)
        with self.assertRaises(ValueError):
            self.card.approve(draft, "  ")
        approved = self.card.approve(draft, "ทีมตรวจ")
        path.write_text(json.dumps(approved, ensure_ascii=False), encoding="utf-8")
        code, body = card_response("cpall")
        self.assertEqual((code, body["status"], body["reviewedBy"]), (200, "approved", "ทีมตรวจ"))
        self.assertEqual(card_response("../etc")[0], 404)


if __name__ == "__main__":
    unittest.main()
