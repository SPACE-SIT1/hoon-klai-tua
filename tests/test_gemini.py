import json
import unittest
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError

from poc import gemini

ENV = {"GEMINI_API_KEY": "test-key", "HOON_GEMINI_MODEL": "gemini-test", "HOON_GEMINI_ANSWER_MODEL": "gemini-answer-test"}


class _Ctx(BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_urlopen(payload):
    calls = []

    def fake(request, timeout):
        calls.append((request, timeout))
        return _Ctx(json.dumps(payload).encode())
    fake.calls = calls
    return fake


class GeminiTest(unittest.TestCase):
    def test_no_key_returns_none(self):
        with patch.dict("os.environ", {"GEMINI_API_KEY": ""}):
            self.assertIsNone(gemini.answer("q", []))
            self.assertIsNone(gemini.generate_json("s", "u"))

    def test_quota_raises_quota_error(self):
        def boom(request, timeout):
            raise HTTPError(request.full_url, 429, "Too Many", {}, None)
        with patch.dict("os.environ", ENV), patch("poc.gemini.urlopen", boom):
            with self.assertRaises(gemini.QuotaError):
                gemini.answer("q", [])

    def test_answer_parses_json_and_sends_expected_request(self):
        out = {"status": "answered", "message": "m", "citationIds": ["x"]}
        fake = fake_urlopen({"candidates": [{"content": {"parts": [{"text": json.dumps(out)}]}}]})
        with patch.dict("os.environ", ENV), patch("poc.gemini.urlopen", fake):
            self.assertEqual(gemini.answer("q", [{"id": "x", "text": "t"}]), out)
        request, timeout = fake.calls[0]
        self.assertLessEqual(timeout, 10)
        self.assertIn("/models/gemini-answer-test:generateContent", request.full_url)
        self.assertEqual(request.get_header("X-goog-api-key"), "test-key")
        body = json.loads(request.data)
        self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")
        self.assertIn("systemInstruction", body)
        # Website answers must finish inside Vercel's 30 s limit: think little, and leave
        # room for the answer because thinking tokens count against maxOutputTokens.
        self.assertEqual(body["generationConfig"]["thinkingConfig"], {"thinkingLevel": "minimal"})
        self.assertGreaterEqual(body["generationConfig"]["maxOutputTokens"], 2048)

    def test_embed_returns_vectors_in_order(self):
        fake = fake_urlopen({"embeddings": [{"values": [1.0, 0.0]}, {"values": [0.0, 1.0]}]})
        with patch.dict("os.environ", ENV), patch("poc.gemini.urlopen", fake):
            vectors = gemini.embed(["a", "b"], "RETRIEVAL_DOCUMENT")
        self.assertEqual(vectors, [[1.0, 0.0], [0.0, 1.0]])
        body = json.loads(fake.calls[0][0].data)
        self.assertEqual(body["requests"][0]["taskType"], "RETRIEVAL_DOCUMENT")
        self.assertEqual(body["requests"][0]["outputDimensionality"], 768)

    def test_embed_without_key_returns_empty(self):
        with patch.dict("os.environ", {"GEMINI_API_KEY": ""}):
            self.assertEqual(gemini.embed(["a"], "RETRIEVAL_QUERY"), [])


if __name__ == "__main__":
    unittest.main()


class AnswerModelDefaultTest(unittest.TestCase):
    def test_answers_default_to_fast_lite_model(self):
        fake = fake_urlopen({"candidates": [{"content": {"parts": [{"text": "{}"}]}}]})
        with patch.dict("os.environ", {"GEMINI_API_KEY": "k", "HOON_GEMINI_ANSWER_MODEL": ""}), \
                patch("poc.gemini.urlopen", fake):
            gemini.answer("q", [])
        self.assertIn("/models/gemini-3.5-flash-lite:generateContent", fake.calls[0][0].full_url)


class AnswerPromptTest(unittest.TestCase):
    def test_prompt_lets_model_answer_reported_numbers(self):
        fake = fake_urlopen({"candidates": [{"content": {"parts": [{"text": "{}"}]}}]})
        with patch.dict("os.environ", ENV), patch("poc.gemini.urlopen", fake):
            gemini.answer("q", [])
        system = json.loads(fake.calls[0][0].data)["systemInstruction"]["parts"][0]["text"]
        self.assertNotIn("No guesses about revenue", system)  # old mock-company rule blocked real revenue questions
        self.assertIn("บริษัทฯ", system)  # documents call CPALL "บริษัทฯ"
        self.assertIn("analyst", system)


class AnswerRetryTest(unittest.TestCase):
    def test_stalled_answer_is_retried_once_within_budget(self):
        import socket
        out = {"status": "answered", "message": "m", "citationIds": ["x"]}
        good = fake_urlopen({"candidates": [{"content": {"parts": [{"text": json.dumps(out)}]}}]})
        timeouts = []

        def flaky(request, timeout):
            timeouts.append(timeout)
            if len(timeouts) == 1:
                raise socket.timeout("timed out")
            return good(request, timeout)
        with patch.dict("os.environ", ENV), patch("poc.gemini.urlopen", flaky):
            self.assertEqual(gemini.answer("q", [{"id": "x", "text": "t"}]), out)
        self.assertEqual(len(timeouts), 2)
        # query embedding (5 s) + two answer tries must stay under Vercel's 30 s
        self.assertLessEqual(gemini.QUERY_EMBED_TIMEOUT + sum(timeouts), 26)

    def test_overloaded_503_is_retried_once(self):
        calls = []
        out = {"status": "answered", "message": "m", "citationIds": ["x"]}
        good = fake_urlopen({"candidates": [{"content": {"parts": [{"text": json.dumps(out)}]}}]})

        def busy(request, timeout):
            calls.append(1)
            if len(calls) == 1:
                raise HTTPError(request.full_url, 503, "Unavailable", {}, None)
            return good(request, timeout)
        with patch.dict("os.environ", ENV), patch("poc.gemini.urlopen", busy):
            self.assertEqual(gemini.answer("q", [{"id": "x", "text": "t"}]), out)


class AnswerDeadlineTest(unittest.TestCase):
    def test_no_retry_when_budget_used_up(self):
        import socket
        clock = iter([0.0, 12.0, 12.0])
        calls = []

        def stall(request, timeout):
            calls.append(timeout)
            raise socket.timeout("timed out")
        with patch.dict("os.environ", ENV), patch("poc.gemini.urlopen", stall), \
                patch("poc.gemini.time.monotonic", lambda: next(clock)):
            with self.assertRaises(socket.timeout):
                gemini.answer("q", [])
        self.assertEqual(len(calls), 1)  # 12 s gone: a second 10 s try would pass Vercel's limit


class AnswerInstructionsTotalsTest(unittest.TestCase):
    def test_prompt_forbids_adding_per_format_counts(self):
        from poc import gemini
        self.assertIn("never add them up", gemini.ANSWER_INSTRUCTIONS)
