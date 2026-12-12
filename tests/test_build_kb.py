import unittest

from poc import build_kb, qa

TEXT = ("ปก\n#MARKER:TOC\nสารบัญ\n#MARKER:PAGE_PART_1\nส่วนที่ 1 การประกอบธุรกิจ\n"
        "#MARKER:PART_1\nส่วนที่ 1 การประกอบธุรกิจและผลการดำเนินงาน\xa0\xa0\xa0\xa01\n"
        + "บริษัทดำเนินธุรกิจร้านสะดวกซื้อ 7-Eleven ในประเทศไทย มีสาขาทั้งสิ้น 15,945 สาขา ณ สิ้นปี 2568 " * 2
        + "\n#MARKER:PART_2\nส่วนที่ 2 การกำกับดูแลกิจการ\xa0\xa0\xa0\xa0168\nกรรมการ\n")
NOTES = {"documents": [{"docId": "tr", "title": "บทวิเคราะห์", "date": "2026-05-14",
                        "url": "https://e/tr.pdf", "pages": {"2": ["ประมาณการกำไร 30,137 ล้านบาท"]}}]}


class BuildKbTest(unittest.TestCase):
    def test_one_report_pages_map_to_pdf_page_and_skip_other_parts(self):
        records = build_kb.one_report_records(TEXT)
        self.assertTrue(records)
        first = records[0]
        self.assertEqual((first["page"], first["printedPage"]), (4, 1))
        self.assertTrue(first["url"].endswith("#page=4"))
        self.assertEqual(first["source"], "company")
        self.assertNotIn("กรรมการ", " ".join(r["text"] for r in records))
        self.assertNotIn("ส่วนที่ 1", first["text"])

    def test_analyst_and_knowledge_records_and_embedding_reuse(self):
        first = build_kb.build(TEXT, NOTES)
        analyst = [r for r in first if r["source"] == "analyst"] if all("source" in r for r in first) else \
            [r for r in first if r.get("source") == "analyst"]
        self.assertEqual(analyst[0]["url"], "https://e/tr.pdf#page=2")
        self.assertEqual({r["kind"] for r in first}, {"research", "learning", "service"})
        first[0]["embedding"] = [0.1]
        again = build_kb.build(TEXT, NOTES, previous=first)
        self.assertEqual(again[0]["embedding"], [0.1])
        self.assertNotIn("embedding", again[1])

    def test_analyst_notes_have_no_target_price(self):
        import json
        notes = json.loads(build_kb.ANALYST_NOTES.read_text(encoding="utf-8"))
        for record in build_kb.analyst_records(notes):
            self.assertIsNone(qa.TARGET_PRICE.search(record["text"]), record["id"])


if __name__ == "__main__":
    unittest.main()


class HighlightTest(unittest.TestCase):
    def test_highlight_quotes_must_exist_on_that_page(self):
        from poc import build_kb
        pages = build_kb.one_report_records(TEXT)
        ok = {"highlights": [{"page": pages[0]["page"], "heading": "สรุป", "quotes": ["มีสาขาทั้งสิ้น 15,945 สาขา"]}]}
        [row] = build_kb.highlight_records(ok, pages)
        self.assertEqual(row["source"], "company")
        self.assertEqual(row["page"], pages[0]["page"])
        self.assertTrue(row["text"].startswith("สรุป"))
        self.assertIn("#page=", row["url"])
        bad = {"highlights": [{"page": pages[0]["page"], "heading": "สรุป", "quotes": ["มีสาขาทั้งสิ้น 99 สาขา"]}]}
        with self.assertRaises(ValueError):
            build_kb.highlight_records(bad, pages)

    def test_real_highlights_match_the_one_report(self):
        import json
        from poc import build_kb
        pages = build_kb.one_report_records(build_kb.ONE_REPORT.read_text(encoding="utf-8"))
        rows = build_kb.highlight_records(json.loads(build_kb.HIGHLIGHTS.read_text(encoding="utf-8")), pages)
        self.assertTrue(any("1,022,143" in r["text"] for r in rows))
