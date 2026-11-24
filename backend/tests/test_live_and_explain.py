import json
import unittest
from pathlib import Path

from app.engine import iter_simulate, simulate
from app.explain import agent_history, explain


PROFILE_PATH = Path(__file__).resolve().parents[1] / "examples" / "campus-motor.json"


def scores(record):
    return [{agent_id: state["stance_score"] for agent_id, state in snapshot["agents_state"].items()}
            for snapshot in record["snapshots"]]


def social_events(record):
    """Event yang menentukan isi simulasi, tanpa kalimat dan catatan penulisan dialog."""
    return [(e["type"], e["round"], e["actor_ids"], e["target_ids"], e["payload"].get("argument_id"),
             e["state_patch"]) for e in record["events"] if e["type"] != "LLM_FALLBACK"]


class LiveStreamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
        cls.offline = simulate(cls.profile, seed=42)

    def test_stream_yields_every_event_in_order_and_returns_the_recording(self):
        stream = iter_simulate(self.profile, seed=42)
        streamed = []
        while True:
            try:
                streamed.append(next(stream))
            except StopIteration as finished:
                recording = finished.value
                break
        self.assertEqual([e["sequence_no"] for e in streamed], list(range(1, len(streamed) + 1)))
        self.assertEqual(streamed, recording["events"])
        self.assertEqual(social_events(recording), social_events(self.offline))
        self.assertEqual(scores(recording), scores(self.offline))

    def test_stream_emits_discussion_before_its_stance_change(self):
        seen = set()
        for event in iter_simulate(self.profile, seed=42):
            for cause in event["cause_event_ids"]:
                self.assertIn(cause, seen)
            seen.add(event["event_id"])

    def test_dialogue_writer_changes_words_but_never_scores(self):
        calls = []

        def writer(context):
            calls.append(context)
            # Penulis hanya boleh menerima argumen yang sudah diketahui pembicara.
            known = {argument["argument_id"] for argument in context["known_arguments"]}
            self.assertIn(context["argument"]["argument_id"], known)
            return f'{context["speaker"]["display_name"]}: {context["argument"]["summary"]}'

        written = simulate(self.profile, seed=42, write_dialogue=writer)
        self.assertEqual(social_events(written), social_events(self.offline))
        self.assertEqual(scores(written), scores(self.offline))
        discussions = [e for e in written["events"] if e["type"] == "DISCUSSION"]
        self.assertEqual(len(calls), len(discussions))
        self.assertTrue(all(e["payload"]["dialogue_source"] == "llm" for e in discussions))
        self.assertFalse(any(e["type"] == "LLM_FALLBACK" for e in written["events"]))
        self.assertEqual(written["llm_call_count"], len(discussions))
        self.assertEqual(written["llm_fallback_count"], 0)

    def test_failed_or_unusable_writer_output_falls_back_honestly(self):
        def broken(context):
            raise TimeoutError("model tidak menjawab")

        cases = ((broken, "WRITER_ERROR"), (lambda c: None, "WRITER_SKIPPED"),
                 (lambda c: "   ", "WRITER_INVALID"), (lambda c: "x" * 500, "WRITER_INVALID"))
        for writer, reason in cases:
            with self.subTest(reason=reason):
                record = simulate(self.profile, seed=42, write_dialogue=writer)
                self.assertEqual(scores(record), scores(self.offline))
                fallbacks = [e for e in record["events"] if e["type"] == "LLM_FALLBACK"]
                self.assertTrue(fallbacks)
                self.assertTrue(all(e["payload"]["reason"] == reason for e in fallbacks))
                self.assertEqual(record["llm_call_count"], 0)

    def test_writer_cannot_mutate_engine_state(self):
        def vandal(context):
            context["speaker"]["display_name"] = "DIUBAH"
            context["argument"]["strength"] = 1.0
            context["known_arguments"].clear()
            return "Kalimat biasa."

        record = simulate(self.profile, seed=42, write_dialogue=vandal)
        self.assertEqual(scores(record), scores(self.offline))
        self.assertNotIn("DIUBAH", {agent["display_name"] for agent in record["agents"]})

    def test_offline_dialogue_varies_without_touching_the_schedule(self):
        lines = {e["payload"]["dialogue"] for e in self.offline["events"] if e["type"] == "DISCUSSION"}
        # Dua gaya bicara × empat argumen menghasilkan 8 kalimat jika tanpa variasi pembuka.
        self.assertGreater(len(lines), 2 * len(self.profile["arguments"]))
        again = simulate(self.profile, seed=42)
        self.assertEqual([e["payload"].get("dialogue") for e in again["events"]],
                         [e["payload"].get("dialogue") for e in self.offline["events"]])


class ExplainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = simulate(json.loads(PROFILE_PATH.read_text(encoding="utf-8")), seed=42)
        cls.turning_point = cls.record["report"]["turning_points"][0]

    def test_explains_a_stance_change_from_its_cause(self):
        evidence = explain(self.record, self.turning_point["event_id"])
        self.assertEqual(evidence["discussion_event_id"], self.turning_point["cause_event_ids"][0])
        self.assertEqual(evidence["listener"]["agent_id"], self.turning_point["agent_id"])
        self.assertEqual(evidence["speaker"]["agent_id"], self.turning_point["speaker_id"])
        change = evidence["stance_change"]
        self.assertEqual(change["stance_after"] - change["stance_before"],
                         evidence["influence_factors"]["applied_delta"])
        self.assertTrue(change["switched_category"])

    def test_discussion_without_effect_has_no_stance_change(self):
        changed = {e["cause_event_ids"][0] for e in self.record["events"] if e["type"] == "STANCE_CHANGE"}
        quiet = next(e for e in self.record["events"]
                     if e["type"] == "DISCUSSION" and e["event_id"] not in changed)
        self.assertIsNone(explain(self.record, quiet["event_id"])["stance_change"])

    def test_rejects_unknown_or_unexplainable_events(self):
        with self.assertRaisesRegex(ValueError, "tidak ada"):
            explain(self.record, "evt_9999")
        with self.assertRaisesRegex(ValueError, "ANNOUNCEMENT"):
            explain(self.record, "evt_0001")

    def test_agent_history_matches_snapshots_and_only_own_changes(self):
        agent_id = self.turning_point["agent_id"]
        history = agent_history(self.record, agent_id)
        self.assertEqual([row["stance_score"] for row in history["stance_by_round"]],
                         [s["agents_state"][agent_id]["stance_score"] for s in self.record["snapshots"]])
        self.assertTrue(history["stance_changes"])
        for change in history["stance_changes"]:
            self.assertEqual(change["listener"]["agent_id"], agent_id)
        first, last = history["stance_by_round"][0], history["stance_by_round"][-1]
        total = sum(c["stance_change"]["stance_after"] - c["stance_change"]["stance_before"]
                    for c in history["stance_changes"])
        self.assertEqual(last["stance_score"] - first["stance_score"], total)
        with self.assertRaisesRegex(ValueError, "tidak ada"):
            agent_history(self.record, "agent_99")


if __name__ == "__main__":
    unittest.main()
