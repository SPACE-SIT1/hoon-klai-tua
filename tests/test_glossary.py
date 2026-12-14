"""ⓘ beside terms on the company page (SiT feedback 14 Dec 2569: the banner promised ⓘ but none showed)."""
import json
import re
import unittest
from pathlib import Path

import app
from poc import general, learning, qa

ROOT = Path(__file__).resolve().parent.parent


class GlossaryTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(qa.GLOSSARY_FILE.read_text(encoding="utf-8"))

    def test_short_plain_definitions_without_numbers(self):
        self.assertEqual(self.data["status"], "draft")
        for t in self.data["terms"]:
            self.assertTrue(t["match"] and t["short"], t["term"])
            self.assertLessEqual(len(t["short"]), 140, t["term"])
            self.assertFalse(re.search(r"\d", t["short"]), t["term"])

    def test_links_open_pages_that_exist(self):
        lessons = {l["id"] for l in learning.lessons()}
        basics = {t["id"].removeprefix("gen-") for t in general.topics_public()["topics"]}
        for t in self.data["terms"]:
            kind, _, slug = t["href"].removeprefix("#/").partition("/")
            self.assertIn(slug, lessons if kind == "learn" else basics, t["term"])

    def test_every_card_has_terms_to_explain(self):
        for company in ("cpall", "advanc", "bjc", "osp", "mint"):
            status, body = app.get_card({"QUERY_STRING": f"company={company}"})
            self.assertEqual(status, 200)
            words = [m for t in body["glossary"]["terms"] for m in t["match"]]
            text = json.dumps({k: body.get(k) for k in ("plain", "key_figures")}, ensure_ascii=False)
            self.assertTrue(any(w in text for w in words), company)

    def test_banner_promise_is_backed_by_the_page_code(self):
        js = (ROOT / "poc" / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("แตะ ⓘ", js)
        self.assertIn("function withTerms", js)


if __name__ == "__main__":
    unittest.main()
