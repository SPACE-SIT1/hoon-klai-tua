import json
import unittest
from io import BytesIO
from unittest.mock import patch

from poc import events

SID = "3f2b8c1e-7a4d-4b9e-9c1a-2d3e4f5a6b7c"
ENV = {"SUPABASE_URL": "https://x.supabase.co", "SUPABASE_SERVICE_KEY": "sb_secret_test", "VERCEL_ENV": "production"}


class _Ctx(BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class EventsTest(unittest.TestCase):
    def test_sixteen_events(self):
        self.assertEqual(len(events.EVENTS), 16)
        self.assertIn("eopening_click", events.EVENTS)

    def test_new_events_allowed(self):
        names = ("exercise_seen", "exercise_start", "exercise_compare", "exercise_revise",
                 "exercise_complete", "answer_report")
        for name in names:
            with self.subTest(name=name), patch.dict("os.environ", ENV), \
                    patch("poc.events.urlopen", return_value=_Ctx(b"")) as urlopen:
                events.record(name, SID, {"id": "cpall-1q26-profit", "conclusion": "x"})
                row = json.loads(urlopen.call_args.args[0].data)
                self.assertEqual(row["name"], name)
                self.assertNotIn("conclusion", row["props"])

    def test_stats_returns_sessions_per_event(self):
        rows = [{"name": "exercise_start", "events": 5, "sessions": 4}, {"name": "exercise_seen", "events": 9, "sessions": 8}]
        with patch.dict("os.environ", ENV), patch("poc.events.urlopen", return_value=_Ctx(json.dumps(rows).encode())):
            result = events.stats(None)
        self.assertEqual(result["sessionsBy"]["exercise_start"], 4)
        self.assertEqual(result["sessionsBy"]["exercise_complete"], 0)

    def test_record_posts_clean_row(self):
        with patch.dict("os.environ", ENV), patch("poc.events.urlopen", return_value=_Ctx(b"")) as urlopen:
            events.record("ai_question", SID, {"status": "answered", "question": "secret text"})
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://x.supabase.co/rest/v1/events")
        self.assertEqual(request.get_header("Apikey"), "sb_secret_test")
        self.assertLessEqual(urlopen.call_args.kwargs["timeout"], 2)
        row = json.loads(request.data)
        self.assertEqual(row, {"name": "ai_question", "session_id": SID,
                               "props": {"status": "answered"}, "env": "production"})

    def test_rejects_unknown_name_bad_session_and_missing_config(self):
        cases = [("hack", SID, ENV), ("card_open", "not-a-uuid", ENV),
                 ("card_open", SID, {"SUPABASE_URL": "", "SUPABASE_SERVICE_KEY": ""})]
        for name, sid, env in cases:
            with self.subTest(name=name, sid=sid), patch.dict("os.environ", env), \
                    patch("poc.events.urlopen") as urlopen:
                self.assertIsNone(events.record(name, sid, {}))
                urlopen.assert_not_called()

    def test_network_failure_never_raises(self):
        with patch.dict("os.environ", ENV), patch("poc.events.urlopen", side_effect=OSError("down")):
            self.assertIsNone(events.record("card_open", SID, {}))

    def test_env_defaults_to_development(self):
        env = {**ENV, "VERCEL_ENV": ""}
        with patch.dict("os.environ", env), patch("poc.events.urlopen", return_value=_Ctx(b"")) as urlopen:
            events.record("card_open", SID, {})
        self.assertEqual(json.loads(urlopen.call_args.args[0].data)["env"], "development")

    def test_props_are_limited(self):
        with patch.dict("os.environ", ENV), patch("poc.events.urlopen", return_value=_Ctx(b"")) as urlopen:
            events.record("stock_search", SID, {"query": "x" * 500, "found": True, "nested": {"a": 1}})
        props = json.loads(urlopen.call_args.args[0].data)["props"]
        self.assertEqual(props, {"query": "x" * 100, "found": True})

    def test_stats_shapes_rpc_result(self):
        rows = [{"name": "card_open", "events": 5, "sessions": 3}, {"name": "trial_start", "events": 4, "sessions": 4}]
        with patch.dict("os.environ", ENV), patch("poc.events.urlopen", return_value=_Ctx(json.dumps(rows).encode())) as urlopen:
            result = events.stats("2026-12-16")
        self.assertEqual(result["counts"]["card_open"], 5)
        self.assertEqual(result["counts"]["eopening_click"], 0)
        self.assertEqual(result["sessions"], 4)
        body = json.loads(urlopen.call_args.args[0].data)
        self.assertEqual(body, {"since": "2026-12-16", "target_env": "production"})

    def test_stats_unavailable_returns_none(self):
        with patch.dict("os.environ", ENV), patch("poc.events.urlopen", side_effect=OSError):
            self.assertIsNone(events.stats(None))


if __name__ == "__main__":
    unittest.main()


class SqlMatchesEventsTest(unittest.TestCase):
    def test_every_name_check_in_supabase_sql_lists_exactly_the_known_events(self):
        import re
        from pathlib import Path
        sql = (Path(__file__).resolve().parent.parent / "docs" / "supabase.sql").read_text(encoding="utf-8")
        checks = re.findall(r"check \(name in \(([^)]*)\)\)", sql)
        self.assertGreaterEqual(len(checks), 2)
        for body in checks:
            self.assertEqual(set(re.findall(r"'([a-z_]+)'", body)), set(events.EVENTS))
