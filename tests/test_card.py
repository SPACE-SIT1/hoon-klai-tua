import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from poc import card, qa

RECORDS = [
    {"id": "or-p10-1", "companyId": "cpall", "kind": "research", "source": "company", "docId": "or",
     "title": "One Report 2568", "date": "2026-03-01", "page": 10, "url": "https://e/or.pdf#page=10",
     "text": "รายได้รวมปี 2568 เท่ากับ 1,000 ล้านบาท ธุรกิจร้านสะดวกซื้อ 7-Eleven"},
    {"id": "tr-p2-1", "companyId": "cpall", "kind": "research", "source": "analyst", "docId": "tr",
     "title": "บทวิเคราะห์ Trinity", "date": "2026-11-15", "page": 2, "url": "https://e/tr.pdf#page=2",
     "text": "คาดกำไรปี 2569 เติบโต 8% จาก SSSG 3% ราคาเป้าหมาย 75 บาท"},
]


def provider_from(items_by_field):
    def provider(system, user):
        field = json.loads(user)["field"]
        return {"items": items_by_field.get(field, [])}
    return provider


class CardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        kb = Path(self.tmp.name) / "kb.json"
        kb.write_text(json.dumps(RECORDS, ensure_ascii=False), encoding="utf-8")
        for obj, name, value in ((card, "CARDS_DIR", Path(self.tmp.name)), (qa, "EVIDENCE_FILE", kb)):
            patcher = patch.object(obj, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_fields_and_metadata(self):
        self.assertEqual(card.FIELDS, ("business_model", "revenue_drivers", "actual_results",
                                       "forecast_results", "assumptions", "key_risks", "financial_terms"))
        draft = card.draft("cpall", provider_from({}))
        self.assertEqual((draft["ticker"], draft["approval_status"]), ("CPALL", "draft"))
        self.assertEqual(draft["research_date"], "2026-11-15")
        self.assertEqual(sorted(draft["needsWriting"]), sorted(card.FIELDS))

    def test_target_price_items_are_dropped_and_flagged(self):
        draft = card.draft("cpall", provider_from({"forecast_results": [
            {"text": "ราคาเป้าหมาย 75 บาท", "citationIds": ["tr-p2-1"]}]}))
        self.assertEqual(draft["forecast_results"]["items"], [])
        self.assertIn("forecast_results", draft["needsWriting"])

    def test_actual_results_must_cite_company_report(self):
        draft = card.draft("cpall", provider_from({"actual_results": [
            {"text": "กำไรโต 8%", "citationIds": ["tr-p2-1"]},
            {"text": "รายได้รวม 1,000 ล้านบาท", "citationIds": ["or-p10-1"]}]}))
        self.assertEqual([i["text"] for i in draft["actual_results"]["items"]], ["รายได้รวม 1,000 ล้านบาท"])
        self.assertEqual(draft["citations"]["or-p10-1"]["page"], 10)

    def test_unknown_citation_is_dropped(self):
        draft = card.draft("cpall", provider_from({"business_model": [
            {"text": "x", "citationIds": ["nope"]}]}))
        self.assertEqual(draft["business_model"]["items"], [])

    def test_only_approved_card_is_published(self):
        items = {name: [{"text": "ข้อความ", "citationIds": ["or-p10-1"]}] for name in card.FIELDS}
        items["forecast_results"] = items["assumptions"] = [{"text": "คาดกำไรโต 8%", "citationIds": ["tr-p2-1"]}]
        draft = card.draft("cpall", provider_from(items))
        card.card_path("cpall").write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
        self.assertIsNone(card.published("cpall"))
        with self.assertRaises(ValueError):
            card.approve(draft, " ")
        approved = card.approve(draft, "ทีมตรวจ")
        card.card_path("cpall").write_text(json.dumps(approved, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(card.published("cpall")["reviewed_by"], "ทีมตรวจ")

    def test_cannot_approve_with_empty_field(self):
        with self.assertRaises(ValueError):
            card.approve(card.draft("cpall", provider_from({})), "ทีมตรวจ")


if __name__ == "__main__":
    unittest.main()
