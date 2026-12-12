import unittest

from poc import embed, gemini


class RetryTest(unittest.TestCase):
    def test_waits_then_succeeds_after_quota(self):
        calls, slept = [], []

        def flaky(x):
            calls.append(x)
            if len(calls) < 3:
                raise gemini.QuotaError("quota")
            return "ok"
        self.assertEqual(gemini.with_retry(flaky, 5, waits=(1, 2, 3), sleep=slept.append), "ok")
        self.assertEqual(slept, [1, 2])
        self.assertEqual(calls, [5, 5, 5])

    def test_gives_up_after_last_wait(self):
        slept = []

        def always(_):
            raise gemini.QuotaError("quota")
        with self.assertRaises(gemini.QuotaError):
            gemini.with_retry(always, 1, waits=(1, 2), sleep=slept.append)
        self.assertEqual(slept, [1, 2])


class EmbedBatchTest(unittest.TestCase):
    def test_small_batches_saved_after_each(self):
        rows = [{"text": str(i)} for i in range(45)]
        sizes, saves, slept = [], [], []

        def fake(texts, task):
            sizes.append(len(texts))
            return [[1.0] for _ in texts]
        count = embed.fill(rows, embedder=fake, on_batch=lambda: saves.append(1), sleep=slept.append)
        self.assertEqual(count, 45)
        self.assertEqual(sizes, [20, 20, 5])
        self.assertEqual(len(saves), 3)
        self.assertEqual(len(slept), 2)

    def test_quota_retried_inside_fill(self):
        rows = [{"text": "a"}]
        tries, slept = [], []

        def fake(texts, task):
            tries.append(1)
            if len(tries) == 1:
                raise gemini.QuotaError("quota")
            return [[1.0]]
        self.assertEqual(embed.fill(rows, embedder=fake, sleep=slept.append), 1)
        self.assertEqual(rows[0]["embedding"], [1.0])
        self.assertEqual(slept, [embed.gemini.QUOTA_WAITS[0]])


if __name__ == "__main__":
    unittest.main()


class SlowModelTest(unittest.TestCase):
    def test_timeout_is_retried(self):
        import socket
        calls, slept = [], []

        def slow():
            calls.append(1)
            if len(calls) == 1:
                raise socket.timeout("The read operation timed out")
            return "ok"
        self.assertEqual(gemini.with_retry(slow, waits=(1,), sleep=slept.append), "ok")
        self.assertEqual(slept, [1])

    def test_card_cli_gives_model_time_and_room(self):
        from poc import card
        self.assertGreaterEqual(card.CARD_PROVIDER.keywords["timeout"], 90)
        self.assertGreaterEqual(card.CARD_PROVIDER.keywords["max_tokens"], 4096)
