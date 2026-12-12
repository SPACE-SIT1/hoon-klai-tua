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
