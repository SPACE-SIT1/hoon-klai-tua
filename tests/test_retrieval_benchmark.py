import unittest

from poc import qa, retrieval_benchmark


class RetrievalBenchmarkTest(unittest.TestCase):
    def test_candidate_cases_have_resolved_company_source_ids(self):
        result = retrieval_benchmark.build_dataset()

        self.assertEqual(len(result["cases"]), 30)
        self.assertEqual(len(result["excluded"]), 6)
        for case in result["cases"]:
            self.assertTrue(case["relevant_ids"])
            records = qa.load_records(case["company"])
            known_ids = {row["id"] for row in records}
            self.assertTrue(set(case["relevant_ids"]) <= known_ids)

    def test_non_retrieval_and_broad_source_labels_are_excluded_with_reasons(self):
        result = retrieval_benchmark.build_dataset()
        excluded = {
            (case["company"], case["question"]): case["reason"]
            for case in result["excluded"]
        }

        self.assertIn(
            ("cpall", "ราคาเป้าหมายของ CPALL เท่าไร"),
            excluded,
        )
        self.assertIn(
            ("cpall", "CPALL มีธุรกิจอะไรบ้าง"),
            excluded,
        )
        self.assertTrue(all(reason for reason in excluded.values()))

    def test_unmatched_source_prefix_fails_instead_of_silently_disappearing(self):
        records = {"cpall": [{"id": "cpall-page-1", "companyId": "cpall"}]}
        cases = [("cpall", "question", "answered", ("missing-source-",))]

        with self.assertRaisesRegex(ValueError, "no knowledge-base records"):
            retrieval_benchmark.build_dataset(cases=cases, records_by_company=records)

    def test_rank_metrics_treat_accepted_source_pages_as_alternatives(self):
        ranked = [
            {"id": "doc-p1-1", "docId": "doc", "page": 1},
            {"id": "doc-p2-1", "docId": "doc", "page": 2},
            {"id": "doc-p2-2", "docId": "doc", "page": 2},
            {"id": "doc-p3-1", "docId": "doc", "page": 3},
        ]
        result = retrieval_benchmark.rank_metrics(
            ranked,
            accepted_sources={"doc:2", "doc:3"},
            ks=(2, 4),
        )

        self.assertEqual(result["hit@2"], 1.0)
        self.assertEqual(result["hit@4"], 1.0)
        self.assertEqual(result["mrr"], 0.5)
        self.assertNotIn("ndcg@2", result)

    def test_rank_metrics_count_distinct_pages_not_chunks(self):
        ranked = [
            {"id": "doc-p1-1", "docId": "doc", "page": 1},
            {"id": "doc-p1-2", "docId": "doc", "page": 1},
            {"id": "doc-p2-1", "docId": "doc", "page": 2},
        ]

        result = retrieval_benchmark.rank_metrics(
            ranked,
            accepted_sources={"doc:2"},
            ks=(2,),
        )

        self.assertEqual(result["hit@2"], 1.0)
        self.assertEqual(result["mrr"], 0.5)

    def test_reciprocal_rank_fusion_combines_independent_rankings(self):
        lexical = [{"id": "a"}, {"id": "b"}]
        semantic = [{"id": "b"}, {"id": "c"}]

        fused = retrieval_benchmark.reciprocal_rank_fusion(
            [lexical, semantic],
            limit=3,
        )

        self.assertEqual([row["id"] for row in fused], ["b", "a", "c"])

    def test_comparison_embeds_eval_queries_and_returns_both_rankings(self):
        records = [
            {"id": "report-p1-1", "companyId": "cpall", "kind": "research",
             "docId": "report", "page": 1, "title": "", "text": "รายได้รวมเพิ่มขึ้น",
             "embedding": [1.0, 0.0]},
            {"id": "report-p2-1", "companyId": "cpall", "kind": "research",
             "docId": "report", "page": 2, "title": "", "text": "ต้นทุนและค่าใช้จ่าย",
             "embedding": [0.0, 1.0]},
            {"id": "report-p3-1", "companyId": "cpall", "kind": "research",
             "docId": "report", "page": 3, "title": "", "text": "รายได้รวมปี 2568",
             "embedding": [0.8, 0.2]},
        ]
        cases = [("cpall", "รายได้รวมปี 2568", "answered", ("report-p3-",))]
        embedded = []

        def embedder(texts, task):
            embedded.append((texts, task))
            return [[0.0, 1.0] for _ in texts]

        report = retrieval_benchmark.run_comparison(
            cases=cases,
            records_by_company={"cpall": records},
            embedder=embedder,
            ks=(2,),
        )

        self.assertEqual(embedded, [(["รายได้รวมปี 2568"], "RETRIEVAL_QUERY")])
        self.assertEqual(len(report["cases"]), 1)
        self.assertEqual(set(report["cases"][0]["rankings"]), {"hybrid", "rrf"})
        self.assertEqual(report["cases"][0]["rankings"]["hybrid"]["metrics"]["hit@2"], 1.0)
        self.assertEqual(report["cases"][0]["rankings"]["rrf"]["metrics"]["hit@2"], 1.0)

    def test_comparison_stops_when_gateway_returns_no_query_vectors(self):
        records = [
            {"id": "doc-p1-1", "companyId": "cpall", "kind": "research",
             "docId": "doc", "page": 1, "title": "", "text": "รายได้รวม", "embedding": [1.0]},
            {"id": "doc-p2-1", "companyId": "cpall", "kind": "research",
             "docId": "doc", "page": 2, "title": "", "text": "ต้นทุน", "embedding": [0.0]},
        ]
        cases = [("cpall", "รายได้รวม", "answered", ("doc-p1-",))]

        with self.assertRaisesRegex(RuntimeError, "no query embeddings"):
            retrieval_benchmark.run_comparison(
                cases=cases,
                records_by_company={"cpall": records},
                embedder=lambda texts, task: [],
                ks=(1,),
            )

    def test_comparison_rejects_query_vectors_with_incompatible_dimensions(self):
        records = [
            {"id": "doc-p1-1", "companyId": "cpall", "kind": "research",
             "docId": "doc", "page": 1, "title": "", "text": "รายได้รวม", "embedding": [1.0]},
            {"id": "doc-p2-1", "companyId": "cpall", "kind": "research",
             "docId": "doc", "page": 2, "title": "", "text": "ต้นทุน", "embedding": [0.0]},
        ]
        cases = [("cpall", "รายได้รวม", "answered", ("doc-p1-",))]

        with self.assertRaisesRegex(RuntimeError, "dimensions do not match"):
            retrieval_benchmark.run_comparison(
                cases=cases,
                records_by_company={"cpall": records},
                embedder=lambda texts, task: [[1.0, 0.0] for _ in texts],
                ks=(1,),
            )


if __name__ == "__main__":
    unittest.main()
