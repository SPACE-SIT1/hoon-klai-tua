"""Five companies (13 Dec 2569): CPALL plus ADVANC, BJC, OSP, MINT, each with its own knowledge base."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent

from poc import build_kb, line, qa
from tests.test_line import text_event, webhook, SECRET
from tests.test_mcp import tool

NO_VECTOR = lambda text: None


class DetectCompanyTest(unittest.TestCase):
    def test_tickers_names_and_brands(self):
        cases = {"Big C มีกี่สาขา": "bjc", "M-150 ส่วนแบ่งตลาด": "osp", "m 150": "osp", "AIS มีลูกค้ากี่ราย": "advanc",
                 "3BB เน็ตบ้าน": "advanc", "ร้าน Swensen's": "mint", "โอสถสภา": "osp", "เซเว่นมีกี่สาขา": "cpall",
                 "บิ๊กซี": "bjc", "ไมเนอร์ โรงแรม": "mint"}
        for question, company in cases.items():
            with self.subTest(question=question):
                self.assertEqual(qa.detect_company(question, default=None), company)

    def test_short_aliases_do_not_match_inside_words(self):
        for question in ("พาสต้า minty", "bigcat", "chosp", "EPS คืออะไร"):
            with self.subTest(question=question):
                self.assertIsNone(qa.detect_company(question, default=None))

    def test_default_is_cpall(self):
        self.assertEqual(qa.detect_company("P/E คืออะไร"), "cpall")


class KnowledgeBaseFileTest(unittest.TestCase):
    def test_each_company_has_its_own_file(self):
        self.assertEqual(qa.kb_file("cpall"), qa.EVIDENCE_FILE)
        self.assertEqual(qa.kb_file("bjc").name, "bjc.json")
        for bad in ("../x", "bjc.json", "a/b"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                qa.kb_file(bad)

    def test_all_five_companies_answer(self):
        self.assertEqual(qa.qa_companies(), {"cpall", "advanc", "bjc", "osp", "mint"})

    def test_company_records_belong_to_that_company_and_cite_pdf_pages(self):
        for company in ("advanc", "bjc", "osp", "mint"):
            with self.subTest(company=company):
                records = qa.load_records(company)
                self.assertGreater(len(records), 300)
                self.assertTrue(all(r["companyId"] == company for r in records))
                research = [r for r in records if r["kind"] == "research"]
                self.assertTrue(all(r["url"].startswith("https://") and f"#page={r['page']}" in r["url"] for r in research))
                self.assertTrue(any(r["source"] == "analyst" for r in research))

    def test_no_target_price_in_transcribed_trinity_text(self):
        # the rating and target live only in analyst_view.json; One Report text may say "ราคาเหมาะสม" about products
        for company in ("advanc", "bjc", "osp", "mint"):
            leaked = [r["id"] for r in qa.load_records(company)
                      if r.get("source") == "analyst" and qa.TARGET_PRICE.search(r["text"])]
            self.assertEqual(leaked, [], company)


class CleanTextTest(unittest.TestCase):
    def test_fake_bold_is_collapsed_but_real_double_letters_stay(self):
        self.assertEqual(build_kb.fix_glyphs("โโคครรงงสสร้้างง"), "โครงสร้าง")
        self.assertEqual(build_kb.fix_glyphs("ล้านบาทโโททรรศศัพพทท์"), "ล้านบาทโทรศัพท์")
        for word in ("กรรมการ", "คณะกรรมการบริษัท", "สนนราคา", "Café Amazon"):
            self.assertEqual(build_kb.fix_glyphs(word), word)

    def test_broken_font_glyphs(self):
        self.assertEqual(build_kb.fix_glyphs("บร�ษัท"), "บริษัท")
        self.assertEqual(build_kb.fix_glyphs("ฟู้�ด ยั่Ȳงยืน"), "ฟู้ด ยั่งยืน")

    def test_running_headers_are_dropped(self):
        pages = [f"รายงานประจำปี 2568\nเนื้อหาหน้า {n}" for n in range(10)]
        cleaned = build_kb.clean_pages(pages)
        self.assertNotIn("รายงานประจำปี 2568", cleaned[0])
        self.assertIn("เนื้อหาหน้า 0", cleaned[0])


def ask(company, question):
    return qa.ask({"companyId": company, "question": question},
                  provider=lambda q, e: {"status": "insufficient_evidence", "message": "x", "citationIds": []},
                  embedder=NO_VECTOR)


class AnalystViewPerCompanyTest(unittest.TestCase):
    def test_bjc_target_price_from_its_report(self):
        body = ask("bjc", "ราคาเป้าหมายของ BJC เท่าไร")
        self.assertEqual(body["status"], "answered")
        self.assertIn("22.00 บาท", body["message"])
        self.assertEqual(body["citations"][0]["id"], "trinity-bjc-2026-11-16-view")

    def test_advanc_has_no_rating_so_no_target_is_invented(self):
        body = ask("advanc", "ราคาเป้าหมายของ ADVANC เท่าไร")
        self.assertEqual(body["status"], "answered")
        self.assertIn("NA", body["message"])
        self.assertNotIn("ราคาเป้าหมาย 405", body["message"])

    def test_refusal_links_to_that_companys_card(self):
        body = ask("osp", "ควรซื้อหุ้น OSP ไหม")
        self.assertEqual(body["status"], "refused")
        self.assertIn("#/card/osp", [n["url"] for n in body["next"]])

    def test_refusal_quotes_trinity_view_with_its_page(self):
        body = ask("cpall", "ควรซื้อหุ้น CPALL ไหม")
        self.assertEqual(body["status"], "refused")
        self.assertTrue(body["message"].startswith(qa.REFUSAL))
        self.assertIn("ตามบทวิเคราะห์ Trinity", body["message"])
        self.assertTrue(body["citations"][0]["id"].endswith("-view"))


class PartlyEmbeddedTest(unittest.TestCase):
    def test_rows_without_embedding_are_not_sunk(self):
        from poc import retrieve
        rows = [{"id": "a", "companyId": "x", "kind": "research", "text": "กำไรสุทธิ 3Q26 เพิ่มขึ้น", "embedding": [1.0, 0.0]},
                {"id": "b", "companyId": "x", "kind": "research", "text": "สาขา Big C ทั้งหมด 200 สาขา"}]
        found = retrieve.search("Big C มีกี่สาขา", rows, "x", query_vector=[1.0, 0.0])
        self.assertEqual(found[0]["id"], "b")


class GatewayEmbedTest(unittest.TestCase):
    def test_same_model_and_size_through_the_gateway(self):
        import io
        from poc import gemini
        sent = {}
        class Reply(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *a): return False
        def fake_urlopen(request, timeout):
            sent["body"] = json.loads(request.data)
            sent["auth"] = request.get_header("Authorization")
            return Reply(json.dumps({"data": [{"index": 1, "embedding": [2.0]}, {"index": 0, "embedding": [1.0]}]}).encode())
        with patch.dict("os.environ", {"AI_GATEWAY_API_KEY": "k"}), patch("poc.gemini.urlopen", fake_urlopen):
            vectors = gemini.gateway_embed(["a", "b"], "RETRIEVAL_DOCUMENT")
        self.assertEqual(vectors, [[1.0], [2.0]])
        self.assertEqual(sent["body"]["model"], "google/gemini-embedding-001")
        self.assertEqual(sent["body"]["dimensions"], 768)
        self.assertEqual(sent["auth"], "Bearer k")


class GatewayCardDraftTest(unittest.TestCase):
    def test_card_drafting_can_run_through_the_gateway(self):
        from poc import card, gemini
        reply = {"choices": [{"message": {"content": json.dumps({"items": [{"text": "ธุรกิจ", "citationIds": ["a"]}]})}}]}
        with patch.dict("os.environ", {"AI_GATEWAY_API_KEY": "k", "HOON_GATEWAY_CARD_MODEL": ""}), patch("poc.gemini._gateway_post", return_value=reply) as post:
            provider = card._card_provider()
            self.assertEqual(provider("sys", "user")["items"][0]["citationIds"], ["a"])
        self.assertEqual(post.call_args.args[1]["model"], "google/gemini-2.5-flash")
        self.assertEqual(post.call_args.args[1]["max_completion_tokens"], 4096)


class AskSwitchesCompanyTest(unittest.TestCase):
    def test_question_naming_another_company_uses_its_documents(self):
        seen = {}
        def provider(question, evidence):
            seen["ids"] = [e["id"] for e in evidence]
            return {"status": "insufficient_evidence", "message": "x", "citationIds": []}
        qa.ask({"companyId": "cpall", "question": "Big C มีธุรกิจอะไรบ้าง"}, provider=provider, embedder=NO_VECTOR)
        self.assertTrue(seen["ids"]) ; self.assertTrue(all(i.startswith(("bjc-", "trinity-bjc", "learn-", "service-")) for i in seen["ids"]), seen["ids"])


class ChannelsTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict("os.environ", {"LINE_CHANNEL_SECRET": SECRET, "LINE_CHANNEL_ACCESS_TOKEN": "tkn",
                                        "GEMINI_API_KEY": "", "SUPABASE_URL": "", "HOON_MODEL_PATH": ""})
        env.start()
        self.addCleanup(env.stop)

    def test_line_detects_the_company_and_links_its_card(self):
        with patch("poc.line.send_reply") as sent, \
             patch("poc.qa.ask", return_value={"status": "answered", "message": "ตอบ", "citations": []}) as asked:
            self.assertEqual(webhook(text_event("Big C มีกี่สาขา")), 200)
        self.assertEqual(asked.call_args.args[0]["companyId"], "bjc")

    def test_line_reply_links_company_card(self):
        text = line.reply_text({"status": "refused", "message": "ไม่ได้",
                                "next": [{"title": "การ์ด", "url": "#/card/mint"}]}, "mint")
        self.assertIn("#/card/mint", text)

    def test_mcp_search_takes_a_company(self):
        code, body = tool("search_cpall_documents", {"company": "mint", "query": "Bonchon"})
        self.assertEqual(code, 200)
        text = json.dumps(body, ensure_ascii=False)
        self.assertIn("mint-", text)
        self.assertNotIn("cpall-onereport", text)

    def test_mcp_search_detects_company_from_query(self):
        code, body = tool("search_cpall_documents", {"query": "M-150 ส่วนแบ่งตลาด"})
        self.assertIn("osp-", json.dumps(body, ensure_ascii=False))

    def test_mcp_rejects_unknown_company(self):
        code, body = tool("search_cpall_documents", {"company": "ptt", "query": "กำไร"})
        self.assertTrue(body.get("error") or body.get("result", {}).get("isError"))


class PrintedPageMappingTest(unittest.TestCase):
    def test_all_card_citations_include_printed_page_and_matching_pdf_anchor(self):
        for card_path in sorted((ROOT / "poc" / "data" / "cards").glob("*.json")):
            card = json.loads(card_path.read_text(encoding="utf-8"))
            for cid, cite in card.get("citations", {}).items():
                if cite.get("page"):
                    self.assertIsInstance(cite.get("printedPage"), int, f"{card_path.name}:{cid}")
                    if "#page=" in cite.get("url", ""):
                        self.assertTrue(cite["url"].endswith(f"#page={cite['page']}"), f"{card_path.name}:{cid}")

    def test_multi_company_kb_has_printed_pages(self):
        for company in ("advanc", "bjc", "mint", "osp"):
            rows = json.loads((ROOT / "poc" / "data" / "kb" / f"{company}.json").read_text(encoding="utf-8"))
            onereport = [r for r in rows if r.get("docId") == f"{company}-onereport-2568" and r.get("page", 0) >= 20]
            self.assertTrue(onereport)
            self.assertTrue(all(isinstance(r.get("printedPage"), int) for r in onereport), company)


if __name__ == "__main__":
    unittest.main()


class MultiHighlightTest(unittest.TestCase):
    def test_each_company_has_verbatim_highlights_in_kb(self):
        for company in ("advanc", "bjc", "osp", "mint"):
            ids = [r["id"] for r in qa.load_records(company) if "-highlight" in r["id"]]
            self.assertTrue(ids, company)


class KeyFiguresTest(unittest.TestCase):
    def test_every_figure_quote_is_on_the_cited_page(self):
        data = json.loads(qa.KEY_FIGURES_FILE.read_text(encoding="utf-8"))["companies"]
        self.assertEqual(set(data), {"cpall", "advanc", "bjc", "osp", "mint"})
        for company, rows in data.items():
            texts = {r["id"]: " ".join(r["text"].split()) for r in qa.load_records(company)}
            for row in rows:
                self.assertIn(" ".join(row["quote"].split()), texts[row["citationId"]], (company, row["label"]))
                self.assertIn(row["value"], row["quote"], (company, row["label"]))

    def test_profit_split_is_quoted_from_its_page_and_adds_up(self):
        data = json.loads(qa.PROFIT_SPLIT_FILE.read_text(encoding="utf-8"))["companies"]
        for company, row in data.items():
            texts = {r["id"]: " ".join(r["text"].split()) for r in qa.load_records(company)}
            self.assertIn(" ".join(row["quote"].split()), texts[row["citationId"]], company)
            self.assertEqual(sum(p["pct"] for p in row["parts"]), 100, company)
            for part in row["parts"]:
                self.assertIn(f"ร้อยละ {part['pct']}", row["quote"], (company, part["label"]))
        self.assertEqual(qa.profit_split("cpall")["page"], 145)
        self.assertIsNone(qa.profit_split("osp"))

    def test_api_returns_figures_with_page_links(self):
        figures = qa.key_figures("osp")
        self.assertTrue(figures)
        self.assertTrue(all(f["page"] and f["url"].startswith("http") for f in figures))


class BjcNetProfitTest(unittest.TestCase):
    """14 Dec 2569: One Report p123's 2,809 is the Big C retail group's profit; the whole company's is on p138."""

    def test_headline_profit_is_the_whole_company(self):
        figure = qa.headline_profit("bjc")
        self.assertEqual((figure["value"], figure["page"]), ("4,011", 138))

    def test_group_profits_are_labelled_as_groups(self):
        rows = {r["id"]: r["text"] for r in qa.load_records("bjc") if "-highlight" in r["id"]}
        group = [t for t in rows.values() if "2,809" in t or " 932 " in t]
        self.assertEqual(len(group), 2)
        self.assertTrue(all("ไม่ใช่กำไรทั้งบริษัท" in t for t in group))
        self.assertTrue(any("ทั้งบริษัท" in t and "4,011,047" in t for t in rows.values()))

    def test_whole_company_profit_is_found_first(self):
        from poc import retrieve
        records = qa.load_records("bjc")
        for question in ("BJC กำไรสุทธิปีที่แล้วเท่าไร", "กำไรสุทธิของ BJC ปี 2568 เท่าไร"):
            top = retrieve.search(retrieve.expand(question), records, "bjc", limit=3)
            self.assertIn("bjc-onereport-2568-p138-highlight", " ".join(r["id"] for r in top), question)

    def test_last_year_is_named_for_the_model(self):
        seen = []

        def provider(question, evidence):
            seen.append(question)
            return {"status": "insufficient_evidence", "message": "x", "citationIds": []}

        qa.ask({"companyId": "bjc", "question": "BJC กำไรสุทธิปีที่แล้วเท่าไร"}, provider=provider,
               embedder=lambda texts, kind: [])
        self.assertIn("ปีที่แล้ว = ปี 2568", seen[0])
