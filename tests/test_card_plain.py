import json
import re
import unittest
from pathlib import Path

import app
from poc import qa

DATA = Path(__file__).resolve().parents[1] / "poc" / "data"
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers(text):
    return {n.replace(",", "") for n in NUM.findall(text)}


class PlainLanguageTest(unittest.TestCase):
    """Plain-language lines are drafts: they may only reword approved card text, never add a number."""

    def setUp(self):
        self.plain = json.loads((DATA / "card_plain.json").read_text(encoding="utf-8"))

    def test_draft_status_is_explicit(self):
        self.assertEqual(self.plain["status"], "draft")
        self.assertIsNone(self.plain["reviewed_by"])

    def test_every_line_maps_to_one_card_item_and_adds_no_number(self):
        for company, body in self.plain["companies"].items():
            card = json.loads((DATA / "cards" / f"{company}.json").read_text(encoding="utf-8"))
            for field in ("business_model", "revenue_drivers", "key_risks"):
                source = card[field]["items"]
                self.assertEqual(len(body[field]), len(source), f"{company}.{field}")
                for line, item in zip(body[field], source):
                    self.assertFalse(numbers(line) - numbers(item["text"]), f"{company}.{field}: {line}")

    def test_summaries_only_use_numbers_from_the_card_or_key_figures(self):
        for company, body in self.plain["companies"].items():
            card = json.loads((DATA / "cards" / f"{company}.json").read_text(encoding="utf-8"))
            known = numbers(json.dumps(card, ensure_ascii=False))
            for f in qa.key_figures(company):
                known |= numbers(f"{f['label']} {f['value']} {f['change']}")
            for split in [qa.profit_split(company)] if qa.profit_split(company) else []:
                known |= numbers(json.dumps(split, ensure_ascii=False))
            for key, text in body["summary"].items():
                self.assertFalse(numbers(text) - known, f"{company} summary {key}: {text}")

    def test_card_api_carries_plain_lines_with_their_status(self):
        status, body = app.get_card({"QUERY_STRING": "company=cpall"})
        self.assertEqual(status, 200)
        self.assertEqual(body["plain"]["status"], "draft")
        self.assertIn("summary", body["plain"])
        self.assertEqual(len(body["plain"]["key_risks"]), len(body["key_risks"]["items"]))


class BrandFigureTest(unittest.TestCase):
    def test_brand_cards_show_the_same_kind_of_number_for_every_company(self):
        status, body = app.brands({"QUERY_STRING": ""})
        for company in body:
            fig = company["figure"]
            self.assertTrue(fig["label"].startswith("กำไรสุทธิ"), company["companyId"])
            self.assertEqual(fig["period"], "ปี 2568", company["companyId"])
            self.assertNotRegex(fig["label"], r"Q\d|ไตรมาส")


if __name__ == "__main__":
    unittest.main()
