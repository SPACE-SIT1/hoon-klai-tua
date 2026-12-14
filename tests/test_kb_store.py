"""B7: knowledge base in Supabase with the JSON files as fallback (poc/kb_store.py).

FakeSupabase answers the few REST calls kb_store makes, in memory, the way PostgREST and
docs/supabase_kb.sql do. The real SQL was also run against Postgres 16 + pgvector + PostgREST 12
on 14 Dec 2569 (docs/KB_DATABASE.md, "ทดสอบกับฐานข้อมูลจริง").
"""
import json
import math
import os
import unittest
from unittest import mock
from urllib.parse import parse_qs, unquote, urlsplit

from poc import kb_store, qa, retrieve


def _cos(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


class FakeSupabase:
    KEYS = {"kb_documents": ("company_id", "doc_id"),
            "kb_document_versions": ("company_id", "doc_id", "version"),
            "kb_chunks": ("company_id", "chunk_id", "version"),
            "kb_pdf_files": ("company_id", "doc_id", "sha256")}

    def __init__(self):
        self.tables = {name: [] for name in self.KEYS}
        self.calls = []
        self.fail = False

    def _filters(self, query):
        found = {}
        for key, values in query.items():
            if key in ("select", "order", "limit", "offset", "on_conflict"):
                continue
            op, _, value = values[0].partition(".")
            value = unquote(value)
            found[key] = (op, value)
        return found

    @staticmethod
    def _match(row, filters):
        for key, (op, value) in filters.items():
            have = row.get(key)
            if op == "eq" and str(have) != value:
                return False
            if op == "is" and have is not (value == "true"):
                return False
            if op == "gt" and not have > int(value):
                return False
        return True

    def __call__(self, method, path, body=None, headers=None, timeout=None):
        self.calls.append((method, path))
        if self.fail:
            raise kb_store.StoreError("down")
        parts = urlsplit(path)
        name = parts.path.rsplit("/", 1)[-1]
        query = parse_qs(parts.query)
        limit, offset = int(query.get("limit", ["1000"])[0]), int(query.get("offset", ["0"])[0])
        if "/rpc/" in parts.path:
            found = self._rpc(name, body)
            return found if found is None else found[offset:offset + limit]
        table = self.tables[name]
        filters = self._filters(query)
        if method == "GET":
            rows = [row for row in table if self._match(row, filters)]
            if name == "kb_chunks":
                rows.sort(key=lambda row: (row["position"], row["chunk_id"]))
            select = query["select"][0].split(",")
            fields = [part.split(":")[::-1] if ":" in part else (part, part) for part in select]  # "has:embedding"
            return [{alias: row[field] for field, alias in fields if field in row} for row in rows][offset:offset + limit]
        if method == "POST":
            for item in body:
                key = tuple(item[k] for k in self.KEYS[name])
                old = next((row for row in table if tuple(row[k] for k in self.KEYS[name]) == key), None)
                if old and "merge-duplicates" in (headers or {}).get("Prefer", ""):
                    old.update(item)
                elif old:
                    raise kb_store.StoreError("409 duplicate")
                else:
                    defaults = {"kb_documents": {"active_version": 0},
                                "kb_document_versions": {"activated_at": None},
                                "kb_chunks": {"active": False},
                                "kb_pdf_files": {"uploaded_at": "2026-12-14T00:00:00"}}[name]
                    table.append({**defaults, **item})
            return None
        if method == "PATCH":
            for row in table:
                if self._match(row, filters):
                    row.update(body)
            return None
        if method == "DELETE":
            self.tables[name] = [row for row in table if not self._match(row, filters)]
            if name == "kb_document_versions":  # on delete cascade
                keep = {(v["company_id"], v["doc_id"], v["version"]) for v in self.tables[name]}
                self.tables["kb_chunks"] = [c for c in self.tables["kb_chunks"]
                                            if (c["company_id"], c["doc_id"], c["version"]) in keep]
            return None
        raise AssertionError(method)

    def _rpc(self, name, body):
        if name == "kb_activate":
            company, doc, version = body["p_company"], body["p_doc"], body["p_version"]
            for chunk in self.tables["kb_chunks"]:
                if chunk["company_id"] == company and chunk["doc_id"] == doc:
                    chunk["active"] = chunk["version"] == version
            for row in self.tables["kb_documents"]:
                if row["company_id"] == company and row["doc_id"] == doc:
                    row["active_version"] = version
            for row in self.tables["kb_document_versions"]:
                if (row["company_id"], row["doc_id"], row["version"]) == (company, doc, version):
                    row["activated_at"] = row["activated_at"] or "now"
            return None
        if name == "kb_similarity":
            query = json.loads(body["p_query"])
            return sorted(({"chunk_id": c["chunk_id"], "similarity": _cos(json.loads(c["embedding"]), query)}
                           for c in self.tables["kb_chunks"]
                           if c["company_id"] == body["p_company"] and c["active"] and c["embedding"]),
                          key=lambda row: row["chunk_id"])
        if name == "kb_status":
            out = {}
            for chunk in self.tables["kb_chunks"]:
                if chunk["active"]:
                    row = out.setdefault(chunk["company_id"], {"company_id": chunk["company_id"], "documents": 0,
                                                               "chunks": 0, "embedded": 0, "updated_at": "now"})
                    row["chunks"] += 1
                    row["embedded"] += bool(chunk["embedding"])
            return list(out.values())
        raise AssertionError(name)


def rows(doc="doc-a", n=3, company="co", suffix="", embedded=True):
    return [{"id": f"{doc}-p{i}-1", "docId": doc, "companyId": company, "kind": "research", "title": f"T {doc}",
             "page": i, "url": f"https://x/{doc}.pdf#page={i}", "text": f"ข้อความ {doc} หน้า {i}{suffix}",
             **({"embedding": [1.0, float(i), 0.5]} if embedded else {})}
            for i in range(1, n + 1)]


ENV = {"SUPABASE_URL": "https://example.supabase.co", "SUPABASE_SERVICE_KEY": "sb_secret_x", "HOON_KB_SOURCE": "db"}


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.db = FakeSupabase()
        patches = [mock.patch.dict(os.environ, ENV), mock.patch.object(kb_store, "_http", self.db),
                   mock.patch.object(kb_store, "PAGE", 2)]  # small pages so paging is exercised
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        kb_store._cache.clear()
        kb_store._down_until[0] = 0.0
        self.addCleanup(kb_store._cache.clear)

    def quiet(self, *args):
        pass

    def test_off_unless_switched_on_and_configured(self):
        with mock.patch.dict(os.environ, {"HOON_KB_SOURCE": ""}):
            self.assertFalse(kb_store.enabled())
            self.assertIsNone(kb_store.records("co"))
        with mock.patch.dict(os.environ, {"SUPABASE_URL": ""}):
            self.assertFalse(kb_store.enabled())
        self.assertTrue(kb_store.enabled())

    def test_sync_then_read_gives_back_the_json_records(self):
        data = rows("doc-a") + rows("doc-b", 2)
        self.assertEqual(kb_store.sync_company("co", data, out=self.quiet), {"doc-a": "new", "doc-b": "new"})
        plain = [{k: v for k, v in row.items() if k != "embedding"} for row in data]
        self.assertEqual(kb_store.records("co"), plain)
        self.assertEqual(kb_store.compare("co", data), [])
        self.assertEqual(kb_store.sync_company("co", data, out=self.quiet), {"doc-a": "same", "doc-b": "same"})

    def test_similarity_matches_python_cosine(self):
        data = rows("doc-a", 4)
        kb_store.sync_company("co", data, out=self.quiet)
        query = [0.2, 1.0, 0.1]
        scores = kb_store.similarities("co", query)
        for row in data:
            self.assertAlmostEqual(scores[row["id"]], retrieve._cosine(query, row["embedding"]), places=9)

    def test_changed_text_makes_a_new_version_and_rollback_restores_the_old(self):
        kb_store.sync_company("co", rows("doc-a"), out=self.quiet)
        changed = rows("doc-a", suffix=" แก้")
        self.assertEqual(kb_store.sync_company("co", changed, out=self.quiet), {"doc-a": "updated"})
        self.assertTrue(all(r["text"].endswith(" แก้") for r in kb_store.records("co")))
        self.assertEqual([v["version"] for v in kb_store.history("co", "doc-a")], [1, 2])
        kb_store.activate("co", "doc-a", 1)
        self.assertFalse(any(r["text"].endswith(" แก้") for r in kb_store.records("co")))
        # loading the old text again reuses version 1 instead of making a copy
        self.assertEqual(kb_store.sync_company("co", changed, out=self.quiet), {"doc-a": "restored"})
        self.assertEqual(len(kb_store.history("co", "doc-a")), 2)

    def test_document_missing_from_the_file_is_switched_off_not_deleted(self):
        kb_store.sync_company("co", rows("doc-a") + rows("doc-b"), out=self.quiet)
        self.assertEqual(kb_store.sync_company("co", rows("doc-a"), out=self.quiet)["doc-b"], "off")
        self.assertEqual({r["docId"] for r in kb_store.records("co")}, {"doc-a"})
        self.assertEqual(len(kb_store.history("co", "doc-b")), 1)

    def test_embeddings_added_later_fill_the_same_version(self):
        kb_store.sync_company("co", rows("doc-a", embedded=False), out=self.quiet)
        self.assertEqual(kb_store.similarities("co", [1, 1, 1]), {})
        self.assertEqual(kb_store.sync_company("co", rows("doc-a"), out=self.quiet), {"doc-a": "embedded"})
        self.assertEqual(len(kb_store.similarities("co", [1, 1, 1])), 3)
        self.assertEqual(len(kb_store.history("co", "doc-a")), 1)

    def test_a_load_that_failed_half_way_is_removed_and_retried(self):
        kb_store.sync_company("co", rows("doc-a"), out=self.quiet)
        original = kb_store.activate
        with mock.patch.object(kb_store, "activate", side_effect=kb_store.StoreError("timeout")):
            with self.assertRaises(kb_store.StoreError):
                kb_store.sync_company("co", rows("doc-a", suffix=" ใหม่"), out=self.quiet)
        self.assertFalse(any(r["text"].endswith(" ใหม่") for r in kb_store.records("co")))  # old one still live
        with mock.patch.object(kb_store, "activate", original):
            kb_store.sync_company("co", rows("doc-a", suffix=" ใหม่"), out=self.quiet)
        self.assertEqual([v["version"] for v in kb_store.history("co", "doc-a")], [1, 2])

    def test_only_doc_leaves_other_documents_alone(self):
        kb_store.sync_company("co", rows("doc-a") + rows("doc-b"), out=self.quiet)
        result = kb_store.sync_company("co", rows("doc-b", suffix=" x"), only_doc="doc-b", out=self.quiet)
        self.assertEqual(result, {"doc-b": "updated"})
        self.assertEqual({r["docId"] for r in kb_store.records("co")}, {"doc-a", "doc-b"})

    def test_records_are_cached_then_refreshed(self):
        kb_store.sync_company("co", rows("doc-a"), out=self.quiet)
        clock = [1000.0]
        kb_store.records("co", now=lambda: clock[0])
        before = len(self.db.calls)
        kb_store.records("co", now=lambda: clock[0])
        self.assertEqual(len(self.db.calls), before)
        clock[0] += kb_store.CACHE_SECONDS + 1
        kb_store.records("co", now=lambda: clock[0])
        self.assertGreater(len(self.db.calls), before)

    def test_database_down_means_none_and_a_pause_before_trying_again(self):
        self.db.fail = True
        clock = [50.0]
        self.assertIsNone(kb_store.records("co", now=lambda: clock[0]))
        calls = len(self.db.calls)
        self.assertIsNone(kb_store.records("co", now=lambda: clock[0] + 1))
        self.assertIsNone(kb_store.similarities("co", [1, 0, 0], now=lambda: clock[0] + 1))
        self.assertEqual(len(self.db.calls), calls)  # no new attempt within RETRY_AFTER
        self.assertEqual(kb_store.public_status()["database"], "unreachable")

    def test_url_copied_with_rest_v1_still_works(self):
        with mock.patch.dict(os.environ, {"SUPABASE_URL": "https://example.supabase.co/rest/v1/"}):
            self.assertEqual(kb_store._settings()[0], "https://example.supabase.co")

    def test_api_kb_route(self):
        from tests.test_poc import call
        kb_store.sync_company("co", rows("doc-a"), out=self.quiet)
        code, body = call("GET", "/api/kb")
        self.assertEqual((code, body["source"], body["database"]), (200, "database", "ok"))

    def test_public_status_has_counts_and_no_secrets(self):
        kb_store.sync_company("co", rows("doc-a"), out=self.quiet)
        status = kb_store.public_status()
        self.assertEqual(status["source"], "database")
        self.assertEqual(status["companies"][0]["chunks"], 3)
        self.assertNotIn("sb_secret_x", json.dumps(status))
        with mock.patch.dict(os.environ, {"HOON_KB_SOURCE": "json"}):
            self.assertEqual(kb_store.public_status(), {"source": "json", "database": "off", "companies": []})


class AskReadsTheDatabaseTest(unittest.TestCase):
    """qa.ask picks the same evidence from Supabase as from the JSON file, and falls back to the file."""

    def setUp(self):
        self.db = FakeSupabase()
        for patch in (mock.patch.dict(os.environ, ENV), mock.patch.object(kb_store, "_http", self.db)):
            patch.start()
            self.addCleanup(patch.stop)
        kb_store._cache.clear()
        kb_store._down_until[0] = 0.0
        self.addCleanup(kb_store._cache.clear)
        self.json_rows = qa.load_records("osp")
        kb_store.sync_company("osp", self.json_rows, out=lambda *a: None)

    def test_same_evidence_from_database_and_json(self):
        questions = ("กำไรสุทธิปี 2568 เท่าไร", "รายได้จากการขาย", "M-150 ส่วนแบ่งตลาด", "เงินปันผล",
                     "Opportunity Day 3Q26 guidance", "ความเสี่ยงของธุรกิจ")
        for i, question in enumerate(questions):
            vector = self.json_rows[(i * 97) % len(self.json_rows)]["embedding"]  # a real 768-number vector
            from_json = [r["id"] for r in qa.find_evidence(question, self.json_rows, "osp", query_vector=vector)]
            records, cosines, source = qa.evidence_source("osp", vector)
            self.assertEqual(source, "database")
            from_db = [r["id"] for r in qa.find_evidence(question, records, "osp", cosines=cosines)]
            self.assertEqual(from_db, from_json, question)

    def test_ask_reports_its_source_and_falls_back_when_the_database_fails(self):
        vector = self.json_rows[3]["embedding"]
        answer = lambda question, evidence: (_ for _ in ()).throw(OSError("no model in tests"))
        ask = lambda: qa.ask({"companyId": "osp", "question": "รายได้จากการขาย"}, provider=answer,
                             embedder=lambda texts, task: [vector])
        self.assertEqual(ask()["kbSource"], "database")
        kb_store._cache.clear()
        self.db.fail = True
        self.assertEqual(ask()["kbSource"], "json")

    def test_similarity_failure_alone_falls_back_to_json(self):
        with mock.patch.object(kb_store, "similarities", return_value=None):
            _, cosines, source = qa.evidence_source("osp", self.json_rows[0]["embedding"])
        self.assertEqual((cosines, source), (None, "json"))

    def test_without_a_question_vector_the_database_text_is_ranked_by_keywords(self):
        records, cosines, source = qa.evidence_source("osp", None)
        self.assertEqual((cosines, source), (None, "database"))
        self.assertEqual([r["id"] for r in qa.find_evidence("เงินปันผล", records, "osp")],
                         [r["id"] for r in qa.find_evidence("เงินปันผล", self.json_rows, "osp")])


class RetrieveCosinesTest(unittest.TestCase):
    def test_partial_scores_fall_back_to_keywords(self):
        pool = rows("doc-a", 4)
        partial = {pool[0]["id"]: 0.9}
        self.assertEqual(retrieve.search("ข้อความ หน้า 2", pool, "co", cosines=partial),
                         retrieve.search("ข้อความ หน้า 2", pool, "co"))


class AddDocWritesTheDatabaseTest(unittest.TestCase):
    def setUp(self):
        from tests.test_add_doc import Workspace
        self.ws = Workspace(self)  # temporary copy of the files add_doc writes

    def test_add_doc_sends_only_its_document_when_supabase_is_set(self):
        calls = []
        with mock.patch.object(kb_store, "configured", return_value=True), \
                mock.patch.object(kb_store, "sync_company",
                                  side_effect=lambda *a, **k: calls.append((a, k)) or {k["only_doc"]: "new"}):
            summary = self.ws.add()
        self.assertEqual(summary["database"], "new")
        self.assertEqual(calls[0][0][0], "osp")
        self.assertEqual(calls[0][1]["only_doc"], summary["docId"])
        self.assertIn("ไม่ต้อง deploy", self.ws.output)

    def test_add_doc_skips_the_database_without_settings_or_with_no_db(self):
        with mock.patch.object(kb_store, "sync_company") as sync:
            with mock.patch.object(kb_store, "configured", return_value=False):
                self.assertNotIn("database", self.ws.add())
            with mock.patch.object(kb_store, "configured", return_value=True):
                self.assertNotIn("database", self.ws.add(to_database=False))
        sync.assert_not_called()

    def test_database_error_keeps_the_json_and_says_how_to_retry(self):
        with mock.patch.object(kb_store, "configured", return_value=True), \
                mock.patch.object(kb_store, "sync_company", side_effect=kb_store.StoreError("down")):
            summary = self.ws.add()
        self.assertNotIn("database", summary)
        self.assertIn("poc.kb_store sync osp", self.ws.output)


if __name__ == "__main__":
    unittest.main()
