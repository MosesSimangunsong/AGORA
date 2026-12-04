import json
import unittest
import unittest.mock
from pathlib import Path
from types import SimpleNamespace

from app.agents import ACTIVE_PER_ROUND, ROUNDS, friedkin_johnsen, simulate_agents
from app.engine import casting
from app.live import stream_agents
from app.llm import Gemini, LLMUnavailable, Mock, RateLimit, parse_json
from app.replay import replay

PROFILE = json.loads((Path(__file__).resolve().parents[1] / "examples" / "campus-motor.json").read_text(encoding="utf-8"))


class Recorder(Mock):
    """Mock yang mencatat konteks yang diterima setiap agen."""

    def __init__(self, override=None):
        self.contexts, self.override = [], override

    def decide(self, context):
        self.contexts.append(context)
        if self.override:
            result = self.override(context)
            if result is not None:
                return result
        return super().decide(context)


class FriedkinJohnsenTests(unittest.TestCase):
    def test_trust_matters_even_with_one_speaker(self):
        low = friedkin_johnsen(-0.8, -0.8, [(0.5, 0.1)], 0.5)
        high = friedkin_johnsen(-0.8, -0.8, [(0.5, 0.9)], 0.5)
        self.assertLess(low, high)

    def test_current_opinion_is_kept(self):
        drifted = friedkin_johnsen(0.3, -0.8, [(-0.8, 0.9)], 0.5)
        self.assertGreater(drifted, -0.8)

    def test_no_speaker_keeps_opinion_and_bounds_hold(self):
        self.assertEqual(friedkin_johnsen(0.2, 0.1, [], 0.5), 0.2)
        for a in (-1, 1):
            for b in (-1, 1):
                for c in (-1, 1):
                    for lam in (0, 0.5, 1):
                        self.assertTrue(-1 <= friedkin_johnsen(a, b, [(c, 0.5)], lam) <= 1)

    def test_order_of_speakers_does_not_matter(self):
        self.assertAlmostEqual(friedkin_johnsen(0, 0, [(1, 0.5), (-1, 0.2)], 0.3),
                               friedkin_johnsen(0, 0, [(-1, 0.2), (1, 0.5)], 0.3))


class AgentRunTests(unittest.TestCase):
    def test_full_run_with_mock(self):
        llm = Recorder()
        record = simulate_agents(PROFILE, 42, llm)
        self.assertEqual(len(record["agents"]), 50)
        self.assertEqual(record["agents"], casting(PROFILE, 42))
        self.assertEqual(record["llm_call_count"], ROUNDS * ACTIVE_PER_ROUND)
        self.assertEqual(len(llm.contexts), ROUNDS * ACTIVE_PER_ROUND)
        self.assertEqual(len(record["snapshots"]), ROUNDS + 1)
        self.assertIn("final_variance", record["report"])

    def test_speech_of_a_becomes_input_of_b_next_round(self):
        llm = Recorder()
        record = simulate_agents(PROFILE, 42, llm)
        first = next(e for e in record["events"] if e["type"] == "DISCUSSION" and e["round"] == 1)
        listener, speech = first["target_ids"][0], first["payload"]["dialogue"]
        later = [c for c in llm.contexts if c["self"]["agent_id"] == listener and c["round"] > 1]
        self.assertTrue(later, "pendengar diprioritaskan mendapat giliran berikutnya")
        self.assertTrue(any(speech in m["text"] for m in later[0]["memories"]))

    def test_agent_sees_only_its_own_opinion(self):
        llm = Recorder()
        simulate_agents(PROFILE, 42, llm)
        context = llm.contexts[0]
        self.assertTrue(all("opinion" not in c for c in context["contacts"]))

    def test_opinions_change_only_through_engine_events(self):
        record = simulate_agents(PROFILE, 7, Recorder())
        changes = [e for e in record["events"] if e["type"] == "STANCE_CHANGE"]
        self.assertTrue(changes)
        for change in changes:
            self.assertEqual(change["payload"]["reason_code"], "FRIEDKIN_JOHNSEN")
            self.assertTrue(all(record["events"][int(c[4:]) - 1]["type"] == "DISCUSSION" for c in change["cause_event_ids"]))

    def test_event_log_rebuilds_final_state(self):
        def actions(context):
            kind = ("approach", "leave", "idle")[len(context["self"]["name"]) % 3]
            if context["round"] == 2:
                return {"action": kind, "target_id": context["contacts"][0]["agent_id"], "emotion": "ragu"}
            return None

        record = simulate_agents(PROFILE, 3, Recorder(actions))
        self.assertTrue(any(e["type"] == "AGENT_ACTION" for e in record["events"]))
        self.assertEqual(replay(record, 0, ROUNDS), record["snapshots"][ROUNDS]["agents_state"])

    def test_invalid_decisions_are_logged_and_change_nothing(self):
        def bad(context):
            name = context["self"]["name"]
            if context["round"] != 1:
                return None
            if len(name) % 3 == 0:
                raise TimeoutError("lambat")
            if len(name) % 3 == 1:
                return {"action": "fly"}
            return {"action": "speak", "target_id": "agent_99", "speech": "Halo"}

        record = simulate_agents(PROFILE, 42, Recorder(bad))
        round_one = [e for e in record["events"] if e["round"] == 1 and e["type"] != "ANNOUNCEMENT"]
        self.assertEqual({e["type"] for e in round_one}, {"LLM_ERROR", "ACTION_REJECTED"})
        scores = lambda r: {a: s["stance_score"] for a, s in record["snapshots"][r]["agents_state"].items()}
        self.assertEqual(scores(1), scores(0))
        self.assertEqual(record["llm_error_count"], ACTIVE_PER_ROUND)

    def test_unknown_argument_is_rejected(self):
        def telepathy(context):
            if context["round"] == 1 and context["contacts"]:
                return {"action": "speak", "target_id": context["contacts"][0]["agent_id"],
                        "speech": "Ada argumen rahasia", "argument_id": "arg_tidak_ada"}
            return None

        record = simulate_agents(PROFILE, 42, Recorder(telepathy))
        self.assertTrue(all(e["type"] == "ACTION_REJECTED" for e in record["events"] if e["round"] == 1 and e["type"] != "ANNOUNCEMENT"))


class StreamTests(unittest.TestCase):
    def test_stream_order_and_narrative(self):
        chunks = list(stream_agents("Bagaimana jika motor dilarang masuk kampus?", 42, Mock()))
        kinds = [c.split("event: ")[1].split("\n")[0] for c in chunks]
        self.assertEqual(kinds[0], "status")
        self.assertEqual(kinds[1], "run")
        self.assertEqual(kinds[-1], "done")
        done = json.loads(chunks[-1].split("data: ", 1)[1])
        self.assertIn("[tiruan]", done["report"]["narrative"])

    def test_out_of_scope_prompt_fails_clearly(self):
        chunks = list(stream_agents("Bagaimana jika harga beras naik?", 42, Mock()))
        self.assertEqual(len(chunks), 2)
        self.assertIn("event: failed", chunks[-1])

    def test_missing_key_is_unavailable(self):
        with unittest.mock.patch("app.config.GEMINI_API_KEY", ""):
            with self.assertRaises(LLMUnavailable):
                Gemini()


class GeminiTests(unittest.TestCase):
    def client(self, *replies):
        replies = list(replies)
        create = lambda **_: SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=replies.pop(0)))])
        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

    def test_parse_json_strips_code_fence(self):
        self.assertEqual(parse_json('```json\n{"a": 1}\n```'), {"a": 1})

    def test_compile_retries_once_after_invalid_profile(self):
        gemini = Gemini(self.client('{"main_question": "x"}', json.dumps(PROFILE)), RateLimit(1000))
        profile, _ = gemini.compile_scenario("motor dilarang")
        self.assertEqual(profile["main_question"], PROFILE["main_question"])

    def test_compile_refusal_is_reported(self):
        gemini = Gemini(self.client('{"error": "bukan soal motor"}'), RateLimit(1000))
        with self.assertRaises(LLMUnavailable):
            gemini.compile_scenario("harga beras")

    def test_decide_returns_parsed_json(self):
        gemini = Gemini(self.client('{"action": "idle"}'), RateLimit(1000))
        self.assertEqual(gemini.decide({"x": 1}), {"action": "idle"})


if __name__ == "__main__":
    unittest.main()
