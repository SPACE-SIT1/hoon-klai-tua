import unittest

from poc import retrieve

RECORDS = [
    {"id": "a", "companyId": "co", "kind": "research", "text": "รายได้จากร้านสะดวกซื้อเติบโต", "embedding": [1.0, 0.0]},
    {"id": "b", "companyId": "co", "kind": "research", "text": "ต้นทุนพลังงานสูงขึ้นกดดันกำไร", "embedding": [0.0, 1.0]},
    {"id": "c", "companyId": "co", "kind": "learning", "text": "EPS คือกำไรต่อหุ้น", "embedding": [0.7, 0.7]},
    {"id": "x", "companyId": "other", "kind": "research", "text": "ค่าไฟแพงขึ้น", "embedding": [0.0, 1.0]},
]


class HybridSearchTest(unittest.TestCase):
    def test_hybrid_prefers_semantic_match(self):
        found = retrieve.search("ค่าไฟแพง", RECORDS, "co", query_vector=[0.0, 1.0])
        self.assertEqual(found[0]["id"], "b")
        self.assertNotIn("x", [row["id"] for row in found])

    def test_without_vectors_falls_back_to_bm25(self):
        self.assertEqual(
            retrieve.search("รายได้ร้านสะดวกซื้อ", RECORDS, "co"),
            retrieve.search("รายได้ร้านสะดวกซื้อ", RECORDS, "co", query_vector=None),
        )
        self.assertEqual(retrieve.search("ค่าไฟแพง", RECORDS, "co"), [])

    def test_kinds_filter(self):
        found = retrieve.search("กำไร", RECORDS, "co", query_vector=[0.7, 0.7], kinds=("learning",))
        self.assertEqual([row["id"] for row in found], ["c"])


class EmbedFillTest(unittest.TestCase):
    def test_fill_only_missing_and_round(self):
        from poc import embed
        rows = [{"text": "a", "embedding": [1.0]}, {"text": "b"}]
        sent = []

        def fake(texts, task):
            sent.append((texts, task))
            return [[0.123456789]]
        self.assertEqual(embed.fill(rows, embedder=fake), 1)
        self.assertEqual(sent, [(["b"], "RETRIEVAL_DOCUMENT")])
        self.assertEqual(rows[1]["embedding"], [0.12346])


if __name__ == "__main__":
    unittest.main()


class TickerNoiseTest(unittest.TestCase):
    def test_ticker_in_question_does_not_pull_link_text(self):
        rows = [
            {"id": "url", "companyId": "cpall", "kind": "research", "text": "ดูรายละเอียดที่ www.cpall.co.th"},
            {"id": "rev", "companyId": "cpall", "kind": "research", "text": "บริษัทฯ มีรายได้รวม 1,022,143 ล้านบาท"},
        ]
        self.assertEqual(retrieve.search("รายได้รวมของ CPALL", rows, "cpall")[0]["id"], "rev")


class RevenueWordTest(unittest.TestCase):
    def test_company_name_with_space_is_noise(self):
        self.assertEqual(retrieve._clean("แล้ว CP ALL เป็นบริษัทของใคร"), retrieve._clean("แล้ว เป็นบริษัทของใคร"))

    def test_revenue_word_is_kept_whole(self):
        # "ได้" inside "รายได้" (revenue) must not be stripped as a question word.
        rows = [
            {"id": "award", "companyId": "c", "kind": "research", "text": "ปี 2568 บริษัทได้รับรางวัลรวม 5 รางวัลจากหลายองค์กร"},
            {"id": "rev", "companyId": "c", "kind": "research",
             "text": "ผลการดำเนินงานปี 2568 บริษัทฯ มีรายได้รวม 1,022,143 ล้านบาท เพิ่มขึ้นจากปีก่อน ตามการขยายสาขา"},
        ]
        self.assertEqual(retrieve.search("รายได้รวมปี 2568 เท่าไร", rows, "c")[0]["id"], "rev")


class CompressedCosineTest(unittest.TestCase):
    def test_best_semantic_match_survives_when_cosines_are_close(self):
        # Real embeddings give every Thai passage a similar cosine (about 0.6 to 0.8), so the
        # semantic signal must be spread out before it is blended with keyword scores.
        import math

        def vec(cos):
            return [cos, math.sqrt(1 - cos * cos)]
        rows = [
            {"id": "word", "companyId": "c", "kind": "research", "text": "รายได้อื่นรวมจากค่าเช่า", "embedding": vec(0.70)},
            {"id": "meaning", "companyId": "c", "kind": "research", "text": "มูลค่า 1,022,143 ล้านบาท", "embedding": vec(0.80)},
            {"id": "far", "companyId": "c", "kind": "research", "text": "นโยบายสิ่งแวดล้อม", "embedding": vec(0.60)},
        ]
        found = [r["id"] for r in retrieve.search("รายได้รวม", rows, "c", query_vector=[1.0, 0.0])]
        self.assertIn("meaning", found)
        self.assertNotIn("far", found)


class RerankAndMultiTurnTest(unittest.TestCase):
    def test_rerank_promotes_exact_period_match(self):
        candidates = [
            (1.0, {"id": "undated", "text": "รายได้รวมของบริษัทเติบโตต่อเนื่อง"}),
            (0.9, {"id": "y2568", "text": "รายได้รวมปี 2568 ของบริษัทเติบโตต่อเนื่อง"}),
        ]
        ranked = retrieve.rerank("รายได้รวมปี 2568 เท่าไร", candidates)
        self.assertEqual(ranked[0][1]["id"], "y2568")

    def test_multi_turn_follow_up_keeps_company_from_earlier_history(self):
        from poc import qa
        seen = {}
        def provider(question, evidence):
            seen["question"] = question
            seen["companies"] = {e["id"].split("-")[0] for e in evidence}
            return {"status": "insufficient_evidence", "message": "x", "citationIds": []}
        qa.ask({
            "companyId": "general",
            "question": "เทียบกับปีก่อนล่ะ",
            "history": ["Big C มีกี่สาขา", "แล้วกำไรสุทธิล่ะ"],
        }, provider=provider, embedder=lambda _: None)
        self.assertIn("Big C มีกี่สาขา", seen["question"])
        self.assertIn("bjc", seen["companies"])
