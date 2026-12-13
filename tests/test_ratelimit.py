import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from app import app
from poc import ratelimit

SUPABASE = {"SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_KEY": "sb_secret_test"}
NO_SUPABASE = {"SUPABASE_URL": "", "SUPABASE_SERVICE_KEY": ""}


class _Ctx(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def call(path, payload, ip="203.0.113.7"):
    body = json.dumps(payload).encode()
    environ = {"PATH_INFO": path, "REQUEST_METHOD": "POST", "CONTENT_TYPE": "application/json",
               "CONTENT_LENGTH": str(len(body)), "wsgi.input": io.BytesIO(body), "HTTP_X_REAL_IP": ip}
    headers = []
    out = b"".join(app(environ, lambda status, values: headers.extend([status, values])))
    return headers[0], out


class RateLimitTest(unittest.TestCase):
    def setUp(self):
        ratelimit._memory.clear()
        ratelimit._remote_down_until = 0.0

    def test_memory_fallback_blocks_after_limit_and_resets_next_window(self):
        env = {"HTTP_X_REAL_IP": "198.51.100.1"}
        with patch.dict("os.environ", {**NO_SUPABASE, "HOON_RATE_ASK": "2/60"}):
            self.assertEqual([ratelimit.allow("ask", env, now=0) for _ in range(3)], [True, True, False])
            self.assertTrue(ratelimit.allow("ask", {"HTTP_X_REAL_IP": "198.51.100.2"}, now=0))
            self.assertTrue(ratelimit.allow("ask", env, now=61))

    def test_daily_window_also_counts(self):
        env = {"HTTP_X_REAL_IP": "198.51.100.3"}
        with patch.dict("os.environ", {**NO_SUPABASE, "HOON_RATE_ASK": "5/60,3/86400"}):
            results = [ratelimit.allow("ask", env, now=i * 61) for i in range(4)]
        self.assertEqual(results, [True, True, True, False])

    def test_bad_env_limits_fall_back_to_defaults(self):
        with patch.dict("os.environ", {"HOON_RATE_ASK": "lots"}):
            self.assertEqual(ratelimit.limits("ask"), ratelimit.DEFAULT_LIMITS["ask"])
        with patch.dict("os.environ", {"HOON_RATE_ASK": "8/60, 100/86400"}):
            self.assertEqual(ratelimit.limits("ask"), ((60, 8), (86400, 100)))

    def test_supabase_answer_is_used_and_raw_ip_not_sent(self):
        with patch.dict("os.environ", SUPABASE), \
                patch("poc.events.urlopen", return_value=_Ctx(b"false")) as urlopen:
            self.assertFalse(ratelimit.allow("ask", {"HTTP_X_REAL_IP": "203.0.113.9"}))
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://x.supabase.co/rest/v1/rpc/rate_hit")
        self.assertLessEqual(urlopen.call_args.kwargs["timeout"], 1.5)
        sent = json.loads(request.data)
        self.assertEqual(sent["p_bucket"], "ask")
        self.assertEqual(len(sent["p_windows"]), len(sent["p_limits"]))
        self.assertNotIn("203.0.113.9", request.data.decode())

    def test_supabase_failure_falls_back_to_memory_and_pauses_remote(self):
        error = HTTPError("u", 404, "not found", {}, None)
        with patch.dict("os.environ", SUPABASE), patch("poc.events.urlopen", side_effect=error) as urlopen:
            self.assertTrue(ratelimit.allow("ask", {"HTTP_X_REAL_IP": "203.0.113.10"}))
            self.assertTrue(ratelimit.allow("ask", {"HTTP_X_REAL_IP": "203.0.113.10"}))
        self.assertEqual(urlopen.call_count, 1)  # no second wasted call while Supabase is down

    def test_forwarded_ip_first_entry(self):
        self.assertEqual(ratelimit.client_ip({"HTTP_X_FORWARDED_FOR": "1.2.3.4, 10.0.0.1"}), "1.2.3.4")
        self.assertEqual(ratelimit.client_ip({"REMOTE_ADDR": "127.0.0.1"}), "127.0.0.1")

    def test_ask_returns_429_with_message_and_skips_gemini(self):
        with patch.dict("os.environ", {**NO_SUPABASE, "HOON_RATE_ASK": "1/60", "GEMINI_API_KEY": ""}), \
                patch("poc.qa.ask", return_value={"status": "answered", "message": "x", "citations": []}) as ask:
            first, _ = call("/api/ask", {"companyId": "cpall", "question": "บริษัททำอะไร"})
            second, body = call("/api/ask", {"companyId": "cpall", "question": "บริษัททำอะไร"})
        self.assertEqual(first, "200 OK")
        self.assertEqual(second, "429 Too Many Requests")
        self.assertEqual(json.loads(body)["status"], "rate_limited")
        self.assertEqual(ask.call_count, 1)

    def test_ask_separates_rate_limit_by_session_id_on_shared_ip(self):
        with patch.dict("os.environ", {**NO_SUPABASE, "HOON_RATE_ASK": "1/60", "HOON_RATE_ASK_IP": "5/60",
                                       "GEMINI_API_KEY": ""}), \
                patch("poc.qa.ask", return_value={"status": "answered", "message": "x", "citations": []}):
            s1_first, _ = call("/api/ask", {"companyId": "cpall", "question": "ก", "sessionId": "judge-1"})
            s1_second, _ = call("/api/ask", {"companyId": "cpall", "question": "ข", "sessionId": "judge-1"})
            s2_first, _ = call("/api/ask", {"companyId": "cpall", "question": "ค", "sessionId": "judge-2"})
        self.assertEqual((s1_first, s1_second, s2_first), ("200 OK", "429 Too Many Requests", "200 OK"))

    def test_event_over_limit_is_dropped_quietly(self):
        with patch.dict("os.environ", {**NO_SUPABASE, "HOON_RATE_EVENT": "1/60"}), \
                patch("poc.events.record") as record:
            statuses = [call("/api/event", {"name": "card_open"})[0] for _ in range(3)]
        self.assertEqual(statuses, ["204 No Content"] * 3)
        self.assertEqual(record.call_count, 1)


if __name__ == "__main__":
    unittest.main()
