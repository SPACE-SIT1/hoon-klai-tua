"""Levels that really differ (SiT feedback 14 Dec 2569): personas, a 5-question level check, practice and quiz per level."""
import re
import unittest
from pathlib import Path

from poc import exercise, learning
from tests.test_http import call

ROOT = Path(__file__).resolve().parent.parent
STAGES = {"new", "some", "follow"}


class PlacementTest(unittest.TestCase):
    def setUp(self):
        self.data = learning.placement()

    def test_three_personas_and_bands_cover_every_score(self):
        self.assertEqual(set(self.data["personas"]), STAGES)
        for p in self.data["personas"].values():
            self.assertTrue(p["label"] and p["who"] and p["gets"])
        n = len(self.data["questions"])
        stage_for = lambda score: next(b["stage"] for b in self.data["bands"] if score <= b["max"])
        self.assertEqual([stage_for(s) for s in range(n + 1)], ["new", "new", "some", "some", "follow", "follow"])

    def test_questions_have_one_right_answer_and_an_unsure_option(self):
        for q in self.data["questions"]:
            self.assertIn(q["answer"], range(len(q["options"])), q["id"])
            self.assertIn("ไม่แน่ใจ", q["options"], q["id"])
            self.assertNotEqual(q["options"][q["answer"]], "ไม่แน่ใจ", q["id"])
            self.assertTrue(q["explanation"], q["id"])

    def test_right_answer_is_not_always_in_the_same_place(self):
        # QA 14 Dec: every answer was the first option, so tapping the top button always scored 5/5
        self.assertGreater(len({q["answer"] for q in self.data["questions"]}), 1)

    def test_numbers_only_in_questions_marked_as_examples(self):
        for q in self.data["questions"]:
            if re.search(r"\d", q["question"] + " ".join(q["options"])):
                self.assertIn("ตัวอย่างสมมติ", q["question"], q["id"])

    def test_served_over_http(self):
        code, body = call("GET", "/api/placement")
        self.assertEqual((code, len(body["questions"])), (200, 5))


class LevelTaggedContentTest(unittest.TestCase):
    def test_every_exercise_and_quiz_question_has_a_level(self):
        levels = [ex["level"] for ex in exercise.list_public()]
        self.assertEqual(set(levels), STAGES)
        self.assertTrue(all(q["level"] in STAGES for q in learning.quiz_public()))

    def test_pages_use_the_levels(self):
        js = (ROOT / "poc" / "web" / "app.js").read_text(encoding="utf-8")
        profile = (ROOT / "poc" / "web" / "profile.js").read_text(encoding="utf-8")
        self.assertIn("byLevel(", js)
        self.assertIn("/api/placement", profile)


if __name__ == "__main__":
    unittest.main()
