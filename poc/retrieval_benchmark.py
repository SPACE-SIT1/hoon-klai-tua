"""Prepare source-labeled questions for offline retrieval evaluation.

Labels come from the team's existing end-to-end evaluation cases. Cases with
document-wide labels or sources outside the retrieval knowledge base are
excluded rather than treated as precise retrieval ground truth.
"""
import argparse

from . import evaluate, gemini, qa, retrieve


EXCLUDED_CASES = {
    ("cpall", "ราคาเป้าหมายของ CPALL เท่าไร"):
        "Trinity view is served from analyst_view.json, not the retrieval knowledge base.",
    ("cpall", "Trinity แนะนำซื้อหรือขาย CPALL"):
        "Trinity view is served from analyst_view.json, not the retrieval knowledge base.",
    ("cpall", "ธุรกิจ 7-Eleven ดีไหม"):
        "Expected sources name entire documents, not specific relevant pages or chunks.",
    ("cpall", "CPALL มีธุรกิจอะไรบ้าง"):
        "Expected source names the entire One Report, not specific relevant pages or chunks.",
    ("cpall", "อัตราการจ่ายปันผลของ CPALL เป็นอย่างไร"):
        "Expected sources include entire documents, not specific relevant pages or chunks.",
    ("cpall", "บทวิเคราะห์ระบุความเสี่ยงของ CPALL ไว้อย่างไร"):
        "Expected source names all Trinity documents, not a specific relevant document or page.",
}


def _prefixes(sources):
    if isinstance(sources, str):
        return (sources,)
    return tuple(sources or ())


def source_key(record):
    """Collapse chunks from one PDF page into one retrieval source."""
    if record.get("docId") and record.get("page") is not None:
        return f"{record['docId']}:{record['page']}"
    return record["id"]


def rank_metrics(ranked_records, accepted_sources, ks=(6, 10)):
    """Score retrieval against existing eval labels, where any accepted source is sufficient."""
    accepted = set(accepted_sources)
    if not accepted:
        raise ValueError("accepted_sources must not be empty")

    unique_sources, seen_sources = [], set()
    for record in ranked_records:
        key = source_key(record)
        if key not in seen_sources:
            unique_sources.append(key)
            seen_sources.add(key)

    reciprocal_rank = next(
        (1 / rank for rank, key in enumerate(unique_sources, start=1) if key in accepted),
        0.0,
    )
    result = {"mrr": reciprocal_rank}
    for k in ks:
        result[f"hit@{k}"] = float(bool(set(unique_sources[:k]) & accepted))
    return result


def reciprocal_rank_fusion(rankings, limit=10, rank_constant=60):
    """Fuse independent ranked lists without comparing their raw score scales."""
    if rank_constant < 1:
        raise ValueError("rank_constant must be positive")

    scores, records = {}, {}
    for ranking in rankings:
        seen_ids = set()
        rank = 0
        for record in ranking:
            record_id = record["id"]
            if record_id in seen_ids:
                continue
            seen_ids.add(record_id)
            rank += 1
            scores[record_id] = scores.get(record_id, 0.0) + 1 / (rank_constant + rank)
            records.setdefault(record_id, record)

    return [
        records[record_id]
        for record_id in sorted(scores, key=scores.get, reverse=True)[:limit]
    ]


def build_dataset(cases=None, records_by_company=None):
    """Return resolvable retrieval cases and explicit exclusions.

    The resulting relevant IDs are candidate labels inherited from evaluate.py,
    not independently human-verified relevance judgments.
    """
    selected = evaluate.cases(all_companies=True) if cases is None else cases
    records_by_company = records_by_company if records_by_company is not None else {}
    dataset, excluded = [], []

    for company, question, expected, sources in selected:
        if expected != "answered" or not sources:
            continue

        key = (company, question)
        if key in EXCLUDED_CASES:
            excluded.append({
                "company": company,
                "question": question,
                "reason": EXCLUDED_CASES[key],
            })
            continue

        records = records_by_company.get(company)
        if records is None:
            records = qa.load_records(company)
        prefixes = _prefixes(sources)
        relevant_ids = sorted({
            row["id"]
            for row in records
            if any(row["id"].startswith(prefix) for prefix in prefixes)
        })
        if not relevant_ids:
            raise ValueError(f"no knowledge-base records match source labels for {company}: {question}")
        relevant_id_set = set(relevant_ids)
        accepted_sources = sorted({
            source_key(row) for row in records if row["id"] in relevant_id_set
        })

        dataset.append({
            "company": company,
            "question": question,
            "source_prefixes": prefixes,
            "relevant_ids": relevant_ids,
            "accepted_sources": accepted_sources,
        })

    return {"cases": dataset, "excluded": excluded}


def run_offline(ks=(6, 10)):
    """Evaluate the current keyword-only search without calling an embedding API."""
    dataset = build_dataset()
    records_by_company = {
        company: qa.load_records(company)
        for company in {case["company"] for case in dataset["cases"]}
    }
    results = []
    for case in dataset["cases"]:
        ranked = qa.find_evidence(
            case["question"],
            records_by_company[case["company"]],
            case["company"],
            limit=max(ks),
        )
        results.append({
            **case,
            "ranked_ids": [record["id"] for record in ranked],
            "metrics": rank_metrics(ranked, case["accepted_sources"], ks),
        })
    return {
        "method": "keyword-only against local JSON (no query embedding)",
        "cases": results,
        "excluded": dataset["excluded"],
    }


def run_comparison(ks=(6, 10), rank_constant=60, embedder=None, cases=None, records_by_company=None):
    """Compare the production 50/50 hybrid rank with RRF using Gateway query embeddings."""
    records_by_company = records_by_company if records_by_company is not None else {}
    dataset = build_dataset(cases=cases, records_by_company=records_by_company)
    companies = {case["company"] for case in dataset["cases"]}
    records_by_company = {
        company: records_by_company[company] if company in records_by_company else qa.load_records(company)
        for company in companies
    }
    questions = [case["question"] for case in dataset["cases"]]
    embedder = embedder or gemini.gateway_embed
    query_vectors = embedder(questions, "RETRIEVAL_QUERY")
    if len(query_vectors) != len(questions):
        raise RuntimeError(
            f"AI Gateway returned no query embeddings or an incomplete batch "
            f"({len(query_vectors)} for {len(questions)} questions)"
        )

    results = []
    for case, query_vector in zip(dataset["cases"], query_vectors):
        company = case["company"]
        records = records_by_company[company]
        hybrid = qa.find_evidence(
            case["question"],
            records,
            company,
            limit=max(ks),
            query_vector=query_vector,
        )
        pool = [
            row for row in records
            if row.get("companyId") == company and row.get("kind", "research") in retrieve.KINDS
        ]
        if any(not row.get("embedding") for row in pool):
            raise RuntimeError(f"RRF requires embeddings on every {company.upper()} knowledge-base record")
        dimensions = {len(row["embedding"]) for row in pool}
        if len(dimensions) != 1 or not query_vector or len(query_vector) not in dimensions:
            raise RuntimeError(f"query and knowledge-base embedding dimensions do not match for {company.upper()}")

        expanded = retrieve.expand(case["question"])
        lexical = retrieve.search(expanded, records, company, limit=max(1, len(pool)))
        semantic = sorted(
            pool,
            key=lambda row: retrieve._cosine(query_vector, row["embedding"]),
            reverse=True,
        )
        rrf = reciprocal_rank_fusion(
            [lexical, semantic],
            limit=max(ks),
            rank_constant=rank_constant,
        )
        rankings = {
            "hybrid": {
                "ranked_ids": [row["id"] for row in hybrid],
                "metrics": rank_metrics(hybrid, case["accepted_sources"], ks),
            },
            "rrf": {
                "ranked_ids": [row["id"] for row in rrf],
                "metrics": rank_metrics(rrf, case["accepted_sources"], ks),
            },
        }
        results.append({**case, "rankings": rankings})

    return {
        "method": "hybrid 50/50 vs RRF; Gateway query embeddings; local JSON knowledge base",
        "cases": results,
        "excluded": dataset["excluded"],
    }


def _mean(rows, metric):
    return sum(row["metrics"][metric] for row in rows) / len(rows) if rows else 0.0


def _mean_comparison(rows, method, metric):
    if not rows:
        return 0.0
    return sum(row["rankings"][method]["metrics"][metric] for row in rows) / len(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--compare-hybrid-rrf",
        action="store_true",
        help="use Vercel AI Gateway embeddings to compare hybrid 50/50 with RRF",
    )
    args = parser.parse_args(argv)
    report = run_comparison() if args.compare_hybrid_rrf else run_offline()
    cases = report["cases"]
    companies = sorted({case["company"] for case in cases})
    title = "Retrieval comparison" if args.compare_hybrid_rrf else "Retrieval baseline"
    print(f"{title}: {report['method']}")
    print(f"Candidate cases: {len(cases)}; excluded from retrieval labels: {len(report['excluded'])}")
    if args.compare_hybrid_rrf:
        print("| Company | Cases | Hybrid Hit@6 | RRF Hit@6 | Hybrid Hit@10 | RRF Hit@10 | Hybrid MRR | RRF MRR |")
        print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
        for company in companies + ["all"]:
            rows = cases if company == "all" else [case for case in cases if case["company"] == company]
            print(
                f"| {company.upper()} | {len(rows)} | "
                f"{_mean_comparison(rows, 'hybrid', 'hit@6'):.3f} | "
                f"{_mean_comparison(rows, 'rrf', 'hit@6'):.3f} | "
                f"{_mean_comparison(rows, 'hybrid', 'hit@10'):.3f} | "
                f"{_mean_comparison(rows, 'rrf', 'hit@10'):.3f} | "
                f"{_mean_comparison(rows, 'hybrid', 'mrr'):.3f} | "
                f"{_mean_comparison(rows, 'rrf', 'mrr'):.3f} |"
            )
    else:
        print("| Company | Cases | Source Hit@6 | Source Hit@10 | MRR |")
        print("| --- | ---: | ---: | ---: | ---: |")
        for company in companies + ["all"]:
            rows = cases if company == "all" else [case for case in cases if case["company"] == company]
            print(
                f"| {company.upper()} | {len(rows)} | "
                f"{_mean(rows, 'hit@6'):.3f} | {_mean(rows, 'hit@10'):.3f} | "
                f"{_mean(rows, 'mrr'):.3f} |"
            )


if __name__ == "__main__":
    main()
