import json
import unittest
from pathlib import Path
from unittest import mock

from app.engine import casting, simulate
from app.live import demo_profiles, stream_run


PROFILE_PATH = Path(__file__).resolve().parents[1] / "examples" / "campus-motor.json"


def parse(chunks):
    """Ubah teks SSE menjadi daftar (event, id, data)."""
    messages = []
    for chunk in chunks:
        fields = dict(line.split(": ", 1) for line in chunk.strip().split("\n"))
        messages.append((fields["event"], fields.get("id"), json.loads(fields["data"])))
    return messages


@mock.patch("app.config.GEMINI_API_KEY", "")  # tes harus offline, jangan memanggil Gemini
class LiveStreamEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
        cls.recording = simulate(cls.profile, seed=42)

    def test_casting_matches_the_agents_of_the_run(self):
        self.assertEqual(casting(self.profile, 42), self.recording["agents"])

    def test_stream_sends_header_every_event_then_report(self):
        messages = parse(stream_run(self.profile, 42))
        kinds = [kind for kind, _, _ in messages]
        self.assertEqual(kinds[0], "run")
        self.assertEqual(kinds[-1], "done")
        self.assertEqual(messages[0][2]["agents"], self.recording["agents"])
        sims = [data for kind, _, data in messages if kind == "sim"]
        strip = lambda e: {k: v for k, v in e.items() if k not in ("run_id", "created_at")}
        self.assertEqual([strip(e) for e in sims], [strip(e) for e in self.recording["events"]])
        self.assertEqual([int(i) for kind, i, _ in messages if kind == "sim"],
                         [e["sequence_no"] for e in sims])
        self.assertEqual(messages[-1][2]["report"], self.recording["report"])

    def test_reconnect_skips_events_already_received(self):
        messages = parse(stream_run(self.profile, 42, after=40))
        sims = [data for kind, _, data in messages if kind == "sim"]
        self.assertEqual(sims[0]["sequence_no"], 41)
        self.assertEqual(len(sims), len(self.recording["events"]) - 40)

    def test_every_example_profile_is_runnable(self):
        profiles = demo_profiles()
        self.assertIn("campus-motor", profiles)
        for name, path in profiles.items():
            with self.subTest(profile=name):
                record = simulate(json.loads(path.read_text(encoding="utf-8")), seed=1)
                self.assertEqual(len(record["agents"]), 50)


if __name__ == "__main__":
    unittest.main()
