import unittest
from types import SimpleNamespace
from unittest import mock

from app import dialogue
from app.dialogue import GeminiWriter


def context(n=1):
    return {
        "round": 1, "main_question": "Apakah motor dilarang?",
        "speaker": {"agent_id": f"agent_{n:02}", "display_name": "Budi", "role_label": "Mahasiswa", "speech_style": "informal"},
        "listener": {"agent_id": "agent_99", "display_name": "Sari", "role_label": "Dosen", "speech_style": "formal"},
        "argument": {"argument_id": "arg_x", "summary": "Jalan kampus jadi lebih aman."},
    }


class FakeClient:
    def __init__(self, text="Jalan kampus jadi lebih aman, gue setuju.", error=None):
        self.requests, self.text, self.error = 0, text, error
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **_):
        self.requests += 1
        if self.error:
            raise self.error
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self.text))])


class GeminiWriterTests(unittest.TestCase):
    def setUp(self):
        dialogue._cache.clear()
        dialogue._recent_calls.clear()
        patcher = mock.patch("app.config.GEMINI_RPM", 1000)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_stops_after_the_per_run_budget(self):
        client = FakeClient()
        writer = GeminiWriter("run", max_calls=30, client=client)
        results = [writer(context(n)) for n in range(1, 41)]
        self.assertEqual(client.requests, 30)
        self.assertEqual(sum(r is not None for r in results), 30)
        self.assertTrue(all(r is None for r in results[30:]))

    def test_rate_limit_returns_none_without_calling(self):
        client = FakeClient()
        with mock.patch("app.config.GEMINI_RPM", 2):
            writer = GeminiWriter("run", client=client)
            results = [writer(context(n)) for n in range(1, 6)]
        self.assertEqual(client.requests, 2)
        self.assertEqual([r is not None for r in results], [True, True, False, False, False])

    def test_gives_up_after_repeated_failures(self):
        client = FakeClient(error=RuntimeError("429"))
        writer = GeminiWriter("run", client=client)
        for n in range(1, 10):
            self.assertIsNone(writer(context(n)))
        self.assertEqual(client.requests, 3)

    def test_same_sentence_is_cached_and_free(self):
        client = FakeClient()
        writer = GeminiWriter("run", client=client)
        first, again = writer(context()), GeminiWriter("run", client=client)(context())
        self.assertEqual(first, again)
        self.assertEqual(client.requests, 1)

    def test_no_writer_without_api_key(self):
        with mock.patch("app.config.GEMINI_API_KEY", ""):
            self.assertIsNone(dialogue.make_writer({}, 42))


if __name__ == "__main__":
    unittest.main()
