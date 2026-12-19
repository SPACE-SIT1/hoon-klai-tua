import json
import re
import unittest
from pathlib import Path

from poc import exercise, qa

DATA = Path(__file__).resolve().parent.parent / "poc" / "data"
EXERCISES = DATA / "exercises.json"
NOTES = DATA / "analyst_notes.json"
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _doc_pages():
    pages = {d["docId"]: {str(k): " ".join(v) for k, v in d["pages"].items()}
             for d in json.loads(NOTES.read_text(encoding="utf-8"))["documents"]}
    kb_dir = DATA / "kb"
    if kb_dir.is_dir():
        for path in sorted(kb_dir.glob("*.json")):
            for chunk in json.loads(path.read_text(encoding="utf-8")):
                doc_id, page = chunk.get("docId"), chunk.get("page")
                if doc_id and page is not None:
                    pages.setdefault(doc_id, {})
                    pages[doc_id][str(page)] = pages[doc_id].get(str(page), "") + " " + (chunk.get("text") or "")
    return pages


class ExerciseTest(unittest.TestCase):
    def test_list_public_has_first_exercise(self):
        public = exercise.list_public()
        self.assertIn("cpall-1q26-profit", [e["id"] for e in public])
        self.assertEqual(set(public[0]), {"id", "companyId", "title", "question", "level"})

    def test_unknown_id_is_none(self):
        self.assertIsNone(exercise.get("nope"))
        self.assertIsNone(exercise.get("../etc/passwd"))
        self.assertIsNone(exercise.get(None))

    def test_every_citation_points_to_a_real_analyst_page(self):
        pages = _doc_pages()
        for ex in json.loads(EXERCISES.read_text(encoding="utf-8")):
            for item in ex["facts"] + ex["analyst"]:
                self.assertIn(str(item["page"]), pages[item["docId"]], item)

    def test_fact_numbers_appear_on_cited_page(self):
        pages = _doc_pages()
        for ex in json.loads(EXERCISES.read_text(encoding="utf-8")):
            for item in ex["facts"] + ex["analyst"]:
                page_text = pages[item["docId"]][str(item["page"])]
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
        for ex_meta in exercise.list_public():
            ex = exercise.get(ex_meta["id"])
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


class ExerciseSetTest(unittest.TestCase):
    def test_seven_exercises_cover_all_five_companies(self):
        listed = exercise.list_public()
        self.assertEqual([e["id"] for e in listed], [
            "cpall-1q26-profit", "cpall-2026-forecast", "cpall-sssg-trend",
            "advanc-3q26-profit", "bjc-3q26-core-profit", "osp-3q26-margin-flood", "mint-3q26-asset-light",
        ])
        self.assertEqual({e["companyId"] for e in listed}, {"cpall", "advanc", "bjc", "osp", "mint"})

    def test_each_exercise_has_two_check_questions(self):
        for ex in json.loads(EXERCISES.read_text(encoding="utf-8")):
            self.assertEqual(len(ex["check"]), 2, ex["id"])
            for q in ex["check"]:
                self.assertTrue({"question", "options", "answer", "explanation"} <= q.keys())
                self.assertIn(q["answer"], range(len(q["options"])))

    def test_each_exercise_has_a_missed_point_and_four_rubric_items(self):
        for ex in json.loads(EXERCISES.read_text(encoding="utf-8")):
            self.assertTrue(any(a["missed"] for a in ex["analyst"]), ex["id"])
            self.assertEqual(len(ex["rubric"]), 4)

    def test_missed_point_links_to_an_existing_short_lesson(self):
        from poc import learning
        lesson_ids = {l["id"] for l in learning.lessons()}
        for ex in json.loads(EXERCISES.read_text(encoding="utf-8")):
            missed = [a for a in ex["analyst"] if a.get("missed")]
            for a in missed:
                self.assertIn(a.get("lesson"), lesson_ids, ex["id"])
            learn = [n["url"] for n in ex["next"] if n["url"].startswith("#/learn/")]
            self.assertEqual(learn, [f"#/learn/{missed[0]['lesson']}"], ex["id"])


class EvolutionTest(unittest.TestCase):
    def test_both_sides_are_known_documents_and_pages(self):
        notes = {d["docId"]: d for d in json.loads((EXERCISES.parent / "analyst_notes.json").read_text(encoding="utf-8"))["documents"]}
        data = exercise.evolution()
        self.assertLess(notes[data["before"]["docId"]]["date"], notes[data["after"]["docId"]]["date"])
        for row in data["rows"]:
            for side in ("before", "after"):
                if row[side] is None:
                    continue
                self.assertIn(str(row[side]["page"]), notes[data[side]["docId"]]["pages"])
                self.assertTrue(row[side]["url"].endswith(f"#page={row[side]['page']}"))
            self.assertTrue(row["change"])

    def test_no_target_price_or_rating(self):
        from poc.qa import TARGET_PRICE
        self.assertIsNone(TARGET_PRICE.search(json.dumps(exercise.evolution(), ensure_ascii=False)))
