import json
import re
import unittest
from pathlib import Path

from poc import exercise, qa

DATA = Path(__file__).resolve().parent.parent / "poc" / "data"
EXERCISES = DATA / "exercises.json"
NOTES = DATA / "analyst_notes.json"
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


class ExerciseTest(unittest.TestCase):
    def test_list_public_has_first_exercise(self):
        public = exercise.list_public()
        self.assertIn("cpall-1q26-profit", [e["id"] for e in public])
        self.assertEqual(set(public[0]), {"id", "companyId", "title", "question"})

    def test_unknown_id_is_none(self):
        self.assertIsNone(exercise.get("nope"))
        self.assertIsNone(exercise.get("../etc/passwd"))
        self.assertIsNone(exercise.get(None))

    def test_every_citation_points_to_a_real_analyst_page(self):
        notes = {d["docId"]: d["pages"] for d in json.loads(NOTES.read_text(encoding="utf-8"))["documents"]}
        for ex in json.loads(EXERCISES.read_text(encoding="utf-8")):
            for item in ex["facts"] + ex["analyst"]:
                self.assertIn(str(item["page"]), notes[item["docId"]], item)

    def test_fact_numbers_appear_on_cited_page(self):
        notes = {d["docId"]: d["pages"] for d in json.loads(NOTES.read_text(encoding="utf-8"))["documents"]}
        for ex in json.loads(EXERCISES.read_text(encoding="utf-8")):
            for item in ex["facts"] + ex["analyst"]:
                page_text = " ".join(notes[item["docId"]][str(item["page"])])
                for number in NUMBER.findall(item.get("value", "") + " " + item.get("point", "")):
                    self.assertIn(number, page_text, (number, item))

    def test_no_target_price_or_rating(self):
        text = EXERCISES.read_text(encoding="utf-8")
        self.assertIsNone(qa.TARGET_PRICE.search(text))
        self.assertIsNone(qa.RATING_WORD.search(text))
        self.assertFalse(qa.leaks(text))

    def test_rubric_has_four_items(self):
        self.assertEqual([r["id"] for r in exercise.get("cpall-1q26-profit")["rubric"]],
                         ["understanding", "evidence", "reasoning", "risk"])

    def test_citations_carry_page_urls(self):
        ex = exercise.get("cpall-1q26-profit")
        for item in ex["facts"] + ex["analyst"]:
            self.assertRegex(item["url"], r"^https://www\.trinitythai\.com/.+\.pdf#page=\d+$")


class ExerciseRobustnessTest(unittest.TestCase):
    def test_unknown_doc_id_does_not_crash(self):
        from unittest.mock import patch
        broken = [{"id": "x1", "companyId": "cpall", "title": "t", "question": "q",
                   "facts": [{"label": "a", "value": "1", "docId": "missing-doc", "page": 1}],
                   "analyst": [], "rubric": [], "next": [], "review": {"status": "team_summary"}}]
        real = exercise._load
        with patch.object(exercise, "_load", side_effect=lambda n: broken if n == "exercises.json" else real(n)):
            found = exercise.get("x1")
        self.assertNotIn("url", found["facts"][0])
