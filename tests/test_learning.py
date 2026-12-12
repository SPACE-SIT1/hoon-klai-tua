import unittest

from poc import learning


class LearningTest(unittest.TestCase):
    def test_lessons_have_fields(self):
        lessons = learning.lessons()
        self.assertEqual(len(lessons), 6)
        for lesson in lessons:
            self.assertTrue({"id", "title", "body", "terms", "cardField"} <= lesson.keys())

    def test_flashcards_point_to_existing_lessons(self):
        cards = learning.flashcards()
        self.assertGreaterEqual(len(cards), 10)
        lesson_ids = {l["id"] for l in learning.lessons()}
        self.assertEqual(len({c["id"] for c in cards}), len(cards))
        for card in cards:
            self.assertTrue({"id", "term", "meaning", "lesson"} <= card.keys())
            self.assertIn(card["lesson"], lesson_ids)

    def test_fees_have_official_source_and_sane_rates(self):
        fees = learning.fees()
        self.assertTrue(fees["source"].startswith("https://www.trinitythai.com/"))
        self.assertEqual(fees["minFeePerDay"], 50)
        self.assertEqual(fees["boardLot"], 100)
        self.assertEqual({c["ratePct"] for c in fees["channels"]}, {0.207, 0.157, 0.257})

    def test_updates_are_newest_first_and_link_inside_the_site(self):
        ups = learning.updates()
        self.assertEqual([u["date"] for u in ups], sorted((u["date"] for u in ups), reverse=True))
        for u in ups:
            self.assertRegex(u["date"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertTrue(u["url"].startswith("#/"))

    def test_public_quiz_hides_answers(self):
        quiz = learning.quiz_public()
        self.assertEqual(len(quiz), 6)
        for item in quiz:
            self.assertNotIn("answer", item)
            self.assertNotIn("explanation", item)

    def test_grade_counts_missing_and_bad_answers_wrong(self):
        result = learning.grade({"q1": 1, "q2": 99, "q3": "x", "nope": 1})
        self.assertEqual((result["score"], result["total"]), (1, 6))
        q1 = next(r for r in result["results"] if r["id"] == "q1")
        self.assertTrue(q1["correct"])
        self.assertIn("explanation", q1)
        self.assertEqual(learning.grade("bad")["score"], 0)

    def test_services_link_to_trinity_only(self):
        services = learning.services()
        self.assertTrue(services)
        for item in services:
            self.assertTrue(item["url"].startswith("https://www.trinitythai.com/"), item["url"])
        self.assertEqual(sum(1 for s in services if s.get("eopening")), 1)

    def test_knowledge_records_for_retrieval(self):
        records = learning.knowledge_records("cpall")
        kinds = {r["kind"] for r in records}
        self.assertEqual(kinds, {"learning", "service"})
        lesson = next(r for r in records if r["kind"] == "learning")
        self.assertTrue(lesson["url"].startswith("#/learn/"))
        self.assertEqual(lesson["companyId"], "cpall")


if __name__ == "__main__":
    unittest.main()
