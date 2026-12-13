"""B5: one command adds a PDF to a company's knowledge base (no network: the PDF and the embedder are faked)."""
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from poc import add_doc, build_kb, qa

URL = "https://example.com/reports/OSP_Sustainability-2568.pdf"
PAGES = [
    "ปก รายงานความยั่งยืน",
    "โอสถสภาตั้งเป้าลดการใช้พลังงานในโรงงานผลิตเครื่องดื่มลงร้อยละ 25 ภายในปี 2573 "
    "โดยติดตั้งแผงโซลาร์เซลล์บนหลังคาโรงงานทั้ง 4 แห่ง\n\n"
    "บริษัทนำขวดแก้วกลับมาใช้ใหม่ได้ร้อยละ 62 ของขวดที่จำหน่ายในประเทศ ผ่านโครงการรับคืนขวดกับร้านค้าทั่วประเทศ",
    "1 234 567 890 123 456 789 012 345 678 901 234 567 890 123 456 789 012 345",
]
NO_VECTOR = lambda text: None


class Workspace:
    """A temporary copy of the files add_doc touches, so tests never change the real knowledge base."""

    def __init__(self, test):
        self.dir = Path(tempfile.mkdtemp())
        test.addCleanup(shutil.rmtree, self.dir)
        (self.dir / "sources.json").write_text(json.dumps({"documents": []}), encoding="utf-8")
        for name, value in {"SOURCES_FILE": self.dir / "sources.json", "SOURCE_DIR": self.dir / "sources",
                            "KB_DIR": self.dir / "kb", "TRINITY_NOTES": self.dir / "none.json",
                            "MULTI_HIGHLIGHTS": self.dir / "none.json"}.items():
            patcher = patch.object(build_kb, name, value)
            patcher.start()
            test.addCleanup(patcher.stop)
        patcher = patch.object(qa, "KB_DIR", self.dir / "kb")
        patcher.start()
        test.addCleanup(patcher.stop)
        env = patch.dict("os.environ", {"AI_GATEWAY_API_KEY": "", "GEMINI_API_KEY": ""})
        env.start()
        test.addCleanup(env.stop)
        self.fetched = 0

    def fetch(self, doc):
        self.fetched += 1
        return Path("/nonexistent.pdf")

    def add(self, **kwargs):
        kwargs.setdefault("title", "รายงานความยั่งยืน 2568 ของ OSP")
        kwargs.setdefault("date", "2026-03-01")
        with redirect_stdout(io.StringIO()) as out:
            summary = add_doc.add("osp", URL, reader=lambda path: list(PAGES), fetch=self.fetch, **kwargs)
        self.output = out.getvalue()
        return summary


class AddDocTest(unittest.TestCase):
    def setUp(self):
        self.ws = Workspace(self)

    def test_one_command_lists_extracts_and_builds(self):
        summary = self.ws.add()
        self.assertEqual(summary["docId"], "osp-osp-sustainability-2568")
        [doc] = json.loads(build_kb.SOURCES_FILE.read_text(encoding="utf-8"))["documents"]
        self.assertEqual((doc["companyId"], doc["title"], doc["date"], doc["url"]),
                         ("osp", "รายงานความยั่งยืน 2568 ของ OSP", "2026-03-01", URL))
        self.assertTrue((build_kb.SOURCE_DIR / f"{doc['docId']}.json").exists())
        rows = qa.load_records("osp")
        mine = [r for r in rows if r["docId"] == doc["docId"]]
        self.assertEqual(len(mine), summary["chunks"])
        self.assertTrue(all(r["url"] == f"{URL}#page={r['page']}" for r in mine))
        self.assertIn("ข้าม embedding", self.ws.output)

    def test_ai_answers_a_question_from_the_new_document(self):
        self.ws.add()
        seen = {}

        def provider(question, evidence):
            seen["evidence"] = evidence
            hit = next(e for e in evidence if "ขวดแก้ว" in e["text"])
            return {"status": "answered", "message": "นำขวดแก้วกลับมาใช้ใหม่ร้อยละ 62", "citationIds": [hit["id"]]}
        answer = qa.ask({"companyId": "osp", "question": "โอสถสภานำขวดแก้วกลับมาใช้ใหม่กี่เปอร์เซ็นต์"},
                        provider=provider, embedder=NO_VECTOR)
        self.assertEqual(answer["status"], "answered", answer)
        self.assertEqual(answer["citations"][0]["page"], 2)
        self.assertIn("OSP_Sustainability-2568.pdf#page=2", answer["citations"][0]["url"])

    def test_embeds_new_chunks_when_a_key_is_given_and_rerun_is_safe(self):
        calls = []

        def embedder(texts, task):
            calls.append(len(texts))
            return [[0.1, 0.2] for _ in texts]
        first = self.ws.add(embedder=embedder)
        self.assertEqual(first["missingEmbeddings"], 0)
        self.assertEqual(first["embedded"], sum(calls))
        again = self.ws.add(embedder=embedder)
        self.assertFalse(again["new"])
        self.assertEqual(again["embedded"], 0)
        self.assertEqual(self.ws.fetched, 1)  # text already extracted: no second download
        self.assertEqual(len(json.loads(build_kb.SOURCES_FILE.read_text(encoding="utf-8"))["documents"]), 1)

    def test_dry_run_writes_nothing(self):
        summary = self.ws.add(dry_run=True)
        self.assertGreater(summary["chunks"], 0)
        self.assertEqual(json.loads(build_kb.SOURCES_FILE.read_text(encoding="utf-8"))["documents"], [])
        self.assertFalse(build_kb.SOURCE_DIR.exists())
        self.assertFalse(build_kb.KB_DIR.exists())
        self.assertIn("โหมดทดลอง", self.ws.output)

    def test_report_flags_number_only_chunks_and_empty_pages(self):
        report = self.ws.add(dry_run=True)["report"]
        self.assertEqual(report["emptyPages"], [])
        self.assertEqual([item["page"] for item in report["flagged"]], [3])
        self.assertIn("ตัวเลขล้วน", report["flagged"][0]["problems"][0])

    def test_unknown_company_and_bad_url_are_refused(self):
        with self.assertRaises(SystemExit):
            add_doc.add("nope", URL, fetch=self.ws.fetch)
        with self.assertRaises(SystemExit):
            add_doc.add("osp", "file:///etc/passwd", fetch=self.ws.fetch)
        self.assertEqual(self.ws.fetched, 0)

    def test_scanned_pdf_without_text_stops(self):
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()):
            add_doc.add("osp", URL, reader=lambda path: ["", " "], fetch=self.ws.fetch)


class ProblemsTest(unittest.TestCase):
    def test_detects_common_pdf_damage(self):
        cases = {
            "(cid:12)(cid:45) รายได้": "cid",
            "บร�ษ�ท": "ตัวอักษรเสีย",
            "ลลัักกษษณณะะธุรกิจ": "ตัวอักษรซ้ำ",
            "โคบรงรสิษรัท้าง ทการริปจเัดปกิลาทรี": "คอลัมน์ปนกัน",
            "ธุรกิจต้นน ้า กลางน ้า และปลายน ้า": "ฟอนต์เพี้ยน",
            "บริการโทรศัพท\x8fเคลื่อนที่ จำหน\x8bายมือถือ": "ตัวอักษรเสีย",
        }
        for text, reason in cases.items():
            with self.subTest(text=text):
                self.assertTrue(any(reason in p for p in add_doc.problems(text)), add_doc.problems(text))

    def test_clean_thai_passes(self):
        for text in ("บริษัทมีรายได้จากการขายรวม 28,500 ล้านบาท เพิ่มขึ้นร้อยละ 5 จากปีก่อน",
                     "ลงทุนในระบบบำบัดน้ำเสีย และกรรมการผู้จัดการใหญ่ แม่ ๆ ไม่ใช่ ใน แบบ ไทย"):
            with self.subTest(text=text):
                self.assertEqual(add_doc.problems(text), [])

    def test_the_checked_cpall_knowledge_base_has_no_damaged_text_alarms(self):
        # CP ALL's text was cleaned and checked by hand; only its number tables are flagged for a look
        rows = qa.load_records("cpall")
        damaged = [r["id"] for r in rows if any("ตัวเลขล้วน" not in p for p in add_doc.problems(r["text"]))]
        self.assertEqual(damaged, [])

    def test_doc_ids_are_unique_and_readable(self):
        self.assertEqual(add_doc.make_doc_id("bjc", "https://x.com/a/BJC One Report 2025.pdf", set()),
                         "bjc-bjc-one-report-2025")
        self.assertEqual(add_doc.make_doc_id("bjc", "https://x.com/r.pdf", {"bjc-r"}), "bjc-r-2")


class BuildKbStillWorksTest(unittest.TestCase):
    def test_cpall_includes_documents_added_to_sources(self):
        ws = Workspace(self)
        body = {"meta": {"docId": "cpall-extra", "companyId": "cpall", "source": "company", "kind": "other",
                         "title": "t", "date": "2026-01-01", "url": "https://e.com/x.pdf"},
                "pages": ["ข้อความทดสอบของซีพี ออลล์ที่ยาวพอจะเป็นหนึ่งชิ้นในคลังความรู้ได้แน่นอน"]}
        build_kb.SOURCE_DIR.mkdir()
        (build_kb.SOURCE_DIR / "cpall-extra.json").write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
        listing = {"documents": [dict(body["meta"])]}
        rows = build_kb.document_records("cpall", listing)
        self.assertEqual([r["docId"] for r in rows], ["cpall-extra"])


if __name__ == "__main__":
    unittest.main()


class ViewerPageTest(unittest.TestCase):
    VIEWER = "https://www.osotspa.com/th/document/viewer/208116/3q-2026-opportunity-day"
    HTML = ('<a href="/th/document/download/111/annual-report-2025.pdf">AR</a>'
            '<iframe src="/pdfjs/web/viewer.html?file=%2Fuploads%2Fdocument%2F208116%2F3Q26_OppDay.pdf"></iframe>')

    def test_follows_the_pdf_embedded_in_a_viewer_page(self):
        pages = {self.VIEWER: self.HTML.encode(),
                 "https://www.osotspa.com/uploads/document/208116/3Q26_OppDay.pdf": b"%PDF-1.7 opp day" + b"x" * 20_000}
        asked = []

        def get(url):
            asked.append(url)
            return pages.get(url, b"<html>not here</html>")
        doc = {"docId": "osp-3q-2026-opportunity-day", "url": self.VIEWER}
        with tempfile.TemporaryDirectory() as cache, redirect_stdout(io.StringIO()):
            pdf = add_doc.download(doc, get=get, cache=cache)
            self.assertTrue(pdf.read_bytes().startswith(b"%PDF-1.7 opp day"))
        self.assertEqual(asked[1], "https://www.osotspa.com/uploads/document/208116/3Q26_OppDay.pdf")
        self.assertEqual(doc["url"], "https://www.osotspa.com/uploads/document/208116/3Q26_OppDay.pdf")
        self.assertEqual(doc["pageUrl"], self.VIEWER)

    def test_page_without_a_pdf_explains_the_download_button(self):
        with tempfile.TemporaryDirectory() as cache, self.assertRaises(SystemExit) as stop:
            add_doc.download({"docId": "x", "url": self.VIEWER}, get=lambda url: b"<html></html>", cache=cache)
        self.assertIn("--file", str(stop.exception))

    def test_doc_id_from_viewer_url_and_rerun_matches_the_page_url(self):
        self.assertEqual(add_doc.make_doc_id("osp", self.VIEWER, set()), "osp-3q-2026-opportunity-day")
        listing = {"documents": [{"docId": "osp-3q-2026-opportunity-day", "companyId": "osp",
                                  "url": "https://x/3Q26.pdf", "pageUrl": self.VIEWER}]}
        doc, new = add_doc.find_or_make_entry(listing, "osp", self.VIEWER)
        self.assertFalse(new)

    def test_local_file_option(self):
        ws = Workspace(self)
        pdf = ws.dir / "opp.pdf"
        pdf.write_bytes(b"%PDF-1.7")
        with redirect_stdout(io.StringIO()):
            summary = add_doc.add("osp", self.VIEWER, file=str(pdf), reader=lambda path: list(PAGES),
                                  title="Opportunity Day 3Q26", date="2026-11-16")
        self.assertEqual(summary["docId"], "osp-3q-2026-opportunity-day")
        self.assertGreater(summary["chunks"], 0)


class SlideYearsTest(unittest.TestCase):
    def test_answer_instructions_read_short_years_as_christian_era(self):
        # 14 Dec: the model turned 3Q/26 (Opportunity Day slides) into ไตรมาส 3/2566 and took the 3Q/25 column
        from poc import gemini
        self.assertIn("3Q/26 = ไตรมาส 3 ปี 2569", gemini.ANSWER_INSTRUCTIONS)
        self.assertIn("column headers", gemini.ANSWER_INSTRUCTIONS)


class ShortYearGlossTest(unittest.TestCase):
    def test_slide_periods_get_thai_years(self):
        self.assertEqual(qa.gloss_periods("Cash cycle 3Q/26 and 9M/25"),
                         "Cash cycle 3Q/26 (ไตรมาส 3 ปี 2569) and 9M/25 (9 เดือนแรกปี 2568)")
        self.assertEqual(qa.gloss_periods("Core NPAT Q3'26, FY26, 1H26"),
                         "Core NPAT Q3'26 (ไตรมาส 3 ปี 2569), FY26 (ทั้งปี 2569), 1H26 (ครึ่งปีแรกของปี 2569)")
        for plain in ("ปี 2569", "M-150", "3Q26E", "ราคา 26 บาท", "2Q/2026"):
            with self.subTest(plain=plain):
                self.assertEqual(qa.gloss_periods(plain), plain)

    def test_model_sees_the_gloss_and_the_checker_accepts_the_thai_year(self):
        row = {"id": "osp-x-p17-1", "docId": "osp-x", "companyId": "osp", "kind": "research", "source": "company",
               "title": "OSP Opportunity Day 3Q26", "date": "2026-11-16", "page": 17, "url": "https://e.com/x.pdf#page=17",
               "text": "KEY FINANCIAL RATIOS 3Q/25 2Q/26 3Q/26 9M/25 9M/26 Cash cycle (days) 76 51 44 76 44"}
        seen = {}

        def provider(question, evidence):
            seen["text"] = evidence[0]["text"]
            return {"status": "answered", "message": "วงจรเงินสดไตรมาส 3 ปี 2569 คือ 44 วัน", "citationIds": [row["id"]]}
        answer = qa.generate_answer("OSP cash cycle กี่วัน", [row], provider=provider)
        self.assertIn("3Q/26 (ไตรมาส 3 ปี 2569)", seen["text"])
        self.assertEqual(answer["status"], "answered", answer)

    def test_checker_still_rejects_the_wrong_year(self):
        self.assertIn("2566", qa.ungrounded_numbers("ไตรมาส 3 ปี 2566 คือ 44 วัน", ["3Q/26 Cash cycle 44"], "cash cycle"))
