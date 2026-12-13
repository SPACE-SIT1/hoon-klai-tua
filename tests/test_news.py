import os
import unittest
from pathlib import Path
from unittest.mock import patch

from poc import mcp_server, news, qa

FIXTURE = (Path(__file__).parent / "fixtures" / "cpall_set_announcements.html").read_text(encoding="utf-8")


class NewsParseTest(unittest.TestCase):
    def test_parse_keeps_safe_cpall_pdfs_newest_first(self):
        items = news.parse(FIXTURE)
        self.assertEqual([i["title"] for i in items], [
            "การยุติการดำเนินธุรกิจ 7-Eleven ในราชอาณาจักรกัมพูชา",
            "แจ้งมติที่ประชุมคณะกรรมการบริษัทครั้งที่ 7/2569",
            "งบการเงินไตรมาส 3/2568",
        ])
        first = items[0]
        self.assertTrue(first["url"].endswith("/TH_Disclosure_IDR_24_2026_Cambodia.pdf"))
        self.assertTrue(first["urlEn"].endswith("/EN_Disclosure_IDR_24_2026_Cambodia.pdf"))
        self.assertEqual((first["posted"], first["yearBE"]), ("2026-11", 2569))
        # relative link made absolute, query string dropped
        self.assertEqual(items[1]["url"], "https://www.cpall.co.th/wp-content/uploads/2026/11/TH_Board_7_2569.pdf")
        self.assertEqual(items[2]["yearBE"], 2568)

    def test_parse_drops_other_hosts_and_advice_titles(self):
        titles = " ".join(i["title"] for i in news.parse(FIXTURE))
        self.assertNotIn("เว็บอื่น", titles)
        self.assertNotIn("ราคาเป้าหมาย", titles)
        self.assertNotIn("ไม่มีไฟล์", titles)

    def test_parse_limit_and_month_label(self):
        self.assertEqual(len(news.parse(FIXTURE, limit=1)), 1)
        self.assertEqual(news.month_label("2026-11"), "พ.ย. 2569")
        self.assertEqual(news.month_label(None), "ไม่ระบุเดือน")


class NewsCacheTest(unittest.TestCase):
    def setUp(self):
        news.reset()
        env = patch.dict(os.environ, {"HOON_NEWS_OFFLINE": "0"})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(news.reset)

    def test_latest_caches_for_ttl(self):
        calls = []
        fetch = lambda: calls.append(1) or FIXTURE
        body = news.latest(now=1000, fetch=fetch)
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["sourceUrl"], news.SOURCE_URL)
        news.latest(now=1000 + news.TTL - 1, fetch=fetch)
        self.assertEqual(len(calls), 1)
        news.latest(now=1000 + news.TTL + 1, fetch=fetch)
        self.assertEqual(len(calls), 2)

    def test_failure_keeps_last_good_list_marked_stale(self):
        news.latest(now=0, fetch=lambda: FIXTURE)
        def broken():
            raise OSError("down")
        body = news.latest(now=news.TTL + 1, fetch=broken)
        self.assertTrue(body["stale"])
        self.assertEqual(len(body["items"]), 3)

    def test_failure_without_cache_is_unavailable_and_backs_off(self):
        calls = []
        def broken():
            calls.append(1)
            raise OSError("down")
        self.assertEqual(news.latest(now=0, fetch=broken)["status"], "unavailable")
        news.latest(now=60, fetch=broken)
        self.assertEqual(len(calls), 1)  # no second slow fetch within RETRY_AFTER
        self.assertEqual(news.latest(now=news.RETRY_AFTER + 1, fetch=lambda: FIXTURE)["status"], "ok")

    def test_page_with_no_items_counts_as_failure(self):
        self.assertEqual(news.latest(now=0, fetch=lambda: "<html>maintenance</html>")["status"], "unavailable")

    def test_offline_switch_never_fetches(self):
        with patch.dict(os.environ, {"HOON_NEWS_OFFLINE": "1"}):
            body = news.latest(now=0, fetch=lambda: self.fail("fetched"))
        self.assertEqual(body["status"], "unavailable")


class NewsUseTest(unittest.TestCase):
    def setUp(self):
        news.reset()
        self.body = {"status": "ok", "source": news.SOURCE_NAME, "sourceUrl": news.SOURCE_URL,
                     "fetchedAt": "2026-12-13T05:00+00:00", "items": news.parse(FIXTURE)}

    def test_kb_records_are_headline_only_evidence(self):
        rows = news.kb_records(self.body)
        self.assertEqual(rows[0]["id"], "cpall-set-news-2026-11-1")
        self.assertEqual(rows[0]["companyId"], "cpall")
        self.assertIn("กัมพูชา", rows[0]["text"])
        self.assertIn("พ.ย. 2569", rows[0]["title"])
        self.assertTrue(rows[0]["url"].startswith("https://www.cpall.co.th/"))

    def test_ask_uses_live_records_for_cpall(self):
        seen = {}
        def provider(question, evidence):
            seen["ids"] = [row["id"] for row in evidence]
            return {"status": "insufficient", "answer": "", "citationIds": []}
        qa.ask({"companyId": "cpall", "question": "ข่าวยุติธุรกิจ 7-Eleven กัมพูชา"}, provider=provider,
               embedder=lambda texts: [], news_source=lambda: news.kb_records(self.body))
        self.assertIn("cpall-set-news-2026-11-1", seen.get("ids", []))

    def test_news_reaches_the_answer_even_with_real_embeddings(self):
        seen = {}
        def provider(question, evidence):
            seen.setdefault("ids", []).append([row["id"] for row in evidence])
            return {"status": "insufficient", "answer": "", "citationIds": []}
        fake_vector = lambda texts, task=None: [[0.1] * 768]  # live rows have no embedding at all
        source = lambda: news.kb_records(self.body)
        for question in ("CPALL มีข่าวอะไรล่าสุด", "CPALL ยุติธุรกิจ 7-Eleven ในกัมพูชาหรือไม่"):
            qa.ask({"companyId": "cpall", "question": question}, provider=provider, embedder=fake_vector, news_source=source)
        self.assertEqual(seen["ids"][0][0], "cpall-set-news-2026-11-1")  # newest first for "latest news"
        self.assertIn("cpall-set-news-2026-11-1", seen["ids"][1])

    def test_unrelated_questions_get_no_news(self):
        rows = news.kb_records(self.body)
        for question in ("SSSG ปี 2569 เป็นอย่างไร", "กำไรสุทธิ CP ALL ปี 2568 เท่าไร", "บริษัทมีความเสี่ยงอะไรบ้าง"):
            self.assertEqual(qa.news_evidence(question, rows), [], question)

    def test_mcp_announcements_tool(self):
        out = mcp_server.announcements(2, source=lambda: self.body)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(len(out["items"]), 2)
        self.assertEqual(out["items"][0]["month"], "พ.ย. 2569")
        with self.assertRaises(mcp_server.RpcError):
            mcp_server.announcements(0)


if __name__ == "__main__":
    unittest.main()


class NewsHttpTest(unittest.TestCase):
    def _call(self):
        import io
        from app import app
        environ = {"REQUEST_METHOD": "GET", "PATH_INFO": "/api/news", "QUERY_STRING": "",
                   "CONTENT_LENGTH": "0", "wsgi.input": io.BytesIO(b"")}
        seen = {}
        data = b"".join(app(environ, lambda s, h: seen.update(status=s, headers=dict(h))))
        return int(seen["status"].split()[0]), seen["headers"], data

    def test_api_news_ok_is_cacheable(self):
        body = {"status": "ok", "source": news.SOURCE_NAME, "sourceUrl": news.SOURCE_URL, "items": news.parse(FIXTURE)}
        with patch.object(news, "latest", return_value=body):
            code, headers, data = self._call()
        self.assertEqual(code, 200)
        self.assertIn("s-maxage=21600", headers["Cache-Control"])
        self.assertIn("กัมพูชา".encode(), data)

    def test_api_news_unavailable_is_503_not_cached(self):
        news.reset()
        code, headers, _ = self._call()
        self.assertEqual(code, 503)
        self.assertNotIn("Cache-Control", headers)
