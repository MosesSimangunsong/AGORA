import json
import unittest
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

import networkx as nx

from app.engine import influence, simulate
from app.population import ZONES, stance_label
from app.replay import replay


PROFILE_PATH = Path(__file__).resolve().parents[1] / "examples" / "campus-motor.json"


def semantic_recording(run):
    """Buang hanya metadata yang sengaja berbeda untuk setiap eksekusi."""
    record = deepcopy(run)
    del record["run_id"]
    for snapshot in record["snapshots"]:
        del snapshot["run_id"]
    for event in record["events"]:
        del event["run_id"], event["created_at"]
    return record


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
        cls.run_data = simulate(cls.profile, seed=42)

    def test_reproducible_results_and_independent_runs(self):
        again = simulate(self.profile, seed=42)
        self.assertNotEqual(self.run_data["run_id"], again["run_id"])
        self.assertEqual(semantic_recording(self.run_data), semantic_recording(again))
        self.assertNotEqual(self.run_data["edges"], simulate(self.profile, seed=43)["edges"])
        with self.assertRaises(ValueError):
            simulate(self.profile, True)

    def test_social_graph_and_scheduling(self):
        record = self.run_data
        ids = {p["agent_id"] for p in record["agents"]}
        graph = nx.DiGraph()
        for edge in record["edges"]:
            listener, speaker = edge["source_agent_id"], edge["target_agent_id"]
            self.assertNotEqual(listener, speaker)
            self.assertFalse(graph.has_edge(listener, speaker))
            for key in ("trust", "influence_weight", "interaction_likelihood"):
                self.assertTrue(0 <= edge[key] <= 1)
            graph.add_edge(listener, speaker, **edge)
        self.assertEqual(set(graph), ids)
        self.assertTrue(nx.is_strongly_connected(graph))
        self.assertTrue(all(3 <= degree <= 6 for _, degree in graph.out_degree))

        occupied = defaultdict(set)
        per_round = Counter()
        seen = set()
        for event in record["events"]:
            if event["type"] != "DISCUSSION":
                continue
            speaker, = event["actor_ids"]
            listener, = event["target_ids"]
            payload = event["payload"]
            triple = (speaker, listener, payload["argument_id"])
            self.assertNotIn(triple, seen)
            seen.add(triple)
            slot = occupied[event["round"], payload["slot"]]
            self.assertTrue(slot.isdisjoint((speaker, listener)))
            slot.update((speaker, listener))
            self.assertEqual(graph[listener][speaker], payload["edge"])
            per_round[event["round"]] += 1
        self.assertTrue(all(10 <= per_round[r] <= 20 for r in range(1, 6)))

    def test_events_explain_every_change_and_exposure(self):
        record = self.run_data
        arguments = {a["argument_id"]: a for a in self.profile["arguments"]}
        snapshots = record["snapshots"]
        self.assertEqual([s["round"] for s in snapshots], list(range(6)))
        self.assertEqual(snapshots[0]["through_sequence_no"], 0)
        initial = snapshots[0]["agents_state"]
        scores = {key: state["stance_score"] for key, state in initial.items()}
        knowledge = {key: set(state["known_information"]) for key, state in initial.items()}
        seen_events = {}
        last_sequence = 0

        for round_no in range(1, 6):
            for agent_id, state in initial.items():
                for arg in arguments.values():
                    if arg["release_round"] == round_no and state["role_id"] in arg["initial_holders"]:
                        knowledge[agent_id].add(arg["argument_id"])
            for event in record["events"]:
                if event["round"] != round_no:
                    continue
                last_sequence += 1
                self.assertEqual(event["sequence_no"], last_sequence)
                self.assertEqual(event["schema_version"], "1.1")
                self.assertEqual(event["run_id"], record["run_id"])
                self.assertNotIn(event["event_id"], seen_events)
                self.assertTrue(set(event["cause_event_ids"]) <= seen_events.keys())
                self.assertTrue(set(event["actor_ids"] + event["target_ids"]) <= initial.keys())
                payload = event["payload"]
                if event["type"] != "STANCE_CHANGE":
                    self.assertEqual(event["state_patch"], {})
                if event["type"] == "ANNOUNCEMENT":
                    self.assertEqual((round_no, event["zone_id"]), (1, "center"))
                    self.assertTrue(0 < len(event["target_ids"]) < len(initial))
                    for target in event["target_ids"]:
                        knowledge[target].add(payload["argument_id"])
                elif event["type"] == "DISCUSSION":
                    speaker, = event["actor_ids"]
                    listener, = event["target_ids"]
                    arg_id = payload["argument_id"]
                    self.assertIn(event["zone_id"], ZONES)
                    self.assertIn(arg_id, knowledge[speaker])
                    self.assertLessEqual(arguments[arg_id]["release_round"], round_no)
                    origin = payload["argument_origin"]
                    if "event_id" in origin:
                        parent = seen_events[origin["event_id"]]
                        self.assertIn(speaker, parent["target_ids"])
                        self.assertEqual(parent["payload"]["argument_id"], arg_id)
                    else:
                        self.assertEqual(origin["role_id"], initial[speaker]["role_id"])
                        self.assertIn(origin["role_id"], arguments[arg_id]["initial_holders"])
                        self.assertEqual(origin["release_round"], arguments[arg_id]["release_round"])
                    knowledge[listener].add(arg_id)
                elif event["type"] == "STANCE_CHANGE":
                    parent_id, = event["cause_event_ids"]
                    parent = seen_events[parent_id]
                    self.assertEqual(parent["type"], "DISCUSSION")
                    self.assertEqual(event["actor_ids"], parent["actor_ids"])
                    self.assertEqual(event["target_ids"], parent["target_ids"])
                    self.assertEqual(payload["argument_id"], parent["payload"]["argument_id"])
                    speaker, = event["actor_ids"]
                    listener, = event["target_ids"]
                    arg = arguments[payload["argument_id"]]
                    traits = initial[listener]
                    weight = sum(traits["interests"][key] for key in arg["interests"]) / len(arg["interests"])
                    delta = (40 * arg["direction"] * arg["strength"] * parent["payload"]["edge"]["trust"]
                             * initial[speaker]["influence_strength"] * traits["persuadability"]
                             * (1 - traits["confidence"]) * weight)
                    self.assertAlmostEqual(delta, payload["influence_factors"]["raw_delta"])
                    before = scores[listener]
                    after = min(100, max(-100, round(before + delta)))
                    self.assertNotEqual(after, before)
                    self.assertEqual(event["state_patch"][listener], {
                        "stance_before": before, "stance_after": after,
                        "label_before": stance_label(before), "label_after": stance_label(after),
                    })
                    scores[listener] = after
                else:
                    self.assertEqual(event["type"], "LLM_FALLBACK")
                    self.assertEqual(seen_events[payload["related_event_id"]]["type"], "DISCUSSION")
                seen_events[event["event_id"]] = event

            snapshot = snapshots[round_no]
            self.assertEqual(snapshot["through_sequence_no"], last_sequence)
            self.assertEqual(snapshot["agents_state"].keys(), initial.keys())
            for agent_id, state in snapshot["agents_state"].items():
                self.assertEqual(state["known_information"], sorted(knowledge[agent_id]))
                self.assertEqual(state["stance_score"], scores[agent_id])
                self.assertLessEqual(len(state["memories"]), 5)
                for memory in state["memories"]:
                    event = seen_events[memory["source_event_id"]]
                    self.assertIn(agent_id, event["actor_ids"] + event["target_ids"])
        self.assertEqual(last_sequence, len(record["events"]))

    def test_replay_from_each_checkpoint_to_each_later_round(self):
        record = self.run_data
        for start in range(6):
            for end in range(start, 6):
                with self.subTest(start=start, end=end):
                    self.assertEqual(replay(record, start, end), record["snapshots"][end]["agents_state"])

    def test_presentation_recording_matches_the_engine(self):
        path = PROFILE_PATH.parents[2] / "examples" / "campus-motor-run.json"
        recording = json.loads(path.read_text(encoding="utf-8"))
        fresh = simulate(self.profile, recording["seed"])
        self.assertEqual(semantic_recording(recording), semantic_recording(fresh))
        self.assertEqual(replay(recording), recording["snapshots"][-1]["agents_state"])

    def test_replay_detects_a_truncated_round(self):
        record = deepcopy(self.run_data)
        record["events"].pop()
        with self.assertRaisesRegex(ValueError, "tidak lengkap"):
            replay(record)

    def test_delayed_argument_releases_leave_rounds_quiet(self):
        profile = deepcopy(self.profile)
        for arg in profile["arguments"]:
            arg["release_round"] = 5
        record = simulate(profile, seed=19)
        for snapshot in record["snapshots"][:5]:
            for state in snapshot["agents_state"].values():
                self.assertTrue(set(state["known_information"]) <= {"arg_announcement"})
        early_events = [event for event in record["events"] if event["round"] < 5]
        self.assertEqual([event["type"] for event in early_events], ["ANNOUNCEMENT"])
        self.assertTrue(any(e["type"] == "DISCUSSION" and e["round"] == 5 for e in record["events"]))
        self.assertEqual(replay(record, 1, 4), record["snapshots"][4]["agents_state"])
        self.assertEqual(replay(record, 2, 5), record["snapshots"][5]["agents_state"])

    def test_numeric_example_and_saturation(self):
        speaker = {"influence_strength": 0.6}
        listener = {"stance_score": -42, "persuadability": 0.7, "confidence": 0.4,
                    "interests": {"x": 0.8, "y": 1.0}}
        arg = {"direction": 1, "strength": 0.6, "interests": ["x", "y"]}
        after, factors = influence(speaker, listener, arg, trust=0.8)
        self.assertEqual(after, -38)
        self.assertAlmostEqual(factors["raw_delta"], 4.35456)
        self.assertEqual(factors["applied_delta"], 4)
        for score, direction, expected in ((99, 1, 100), (-99, -1, -100), (100, 1, 100),
                                           (-20, -1, -24), (20, 1, 24)):
            with self.subTest(score=score, direction=direction):
                after, factors = influence(speaker, {**listener, "stance_score": score},
                                           {**arg, "direction": direction}, trust=0.8)
                self.assertEqual(after, expected)
                self.assertEqual(factors["applied_delta"], expected - score)
