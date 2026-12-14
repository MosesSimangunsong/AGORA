import json
import unittest
from collections import Counter
from pathlib import Path
from random import Random

from app.population import POPULATION_MAX, POPULATION_MIN, generate_population, stance_label, validate_profile


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "campus-motor.json"


class ProfileAndPopulationTests(unittest.TestCase):
    def setUp(self):
        self.raw = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def test_population_can_be_smaller_and_every_role_keeps_an_agent(self):
        profile, corrections = validate_profile(self.raw | {"population": 12})
        self.assertEqual(profile["population"], 12)
        self.assertEqual(sum(r["count"] for r in profile["roles"]), 12)
        self.assertTrue(all(r["count"] >= 1 for r in profile["roles"]))
        self.assertTrue(any("total 12" in c for c in corrections))
        casting, states = generate_population(profile, Random(3))
        self.assertEqual(len(casting), 12)
        self.assertEqual(len({a["display_name"] for a in casting}), 12)

    def test_population_outside_the_range_is_clamped(self):
        for raw, expected in ((5, POPULATION_MIN), (80, POPULATION_MAX), ("dua puluh", 50), (12.5, 50)):
            with self.subTest(raw=raw):
                profile, corrections = validate_profile(self.raw | {"population": raw})
                self.assertEqual(sum(r["count"] for r in profile["roles"]), expected)
                self.assertTrue(any(c.startswith("population") for c in corrections))

    def test_default_profile_is_unchanged_without_population(self):
        profile, _ = validate_profile(self.raw)
        self.assertNotIn("population", profile)  # profil dan rekaman lama tetap sama persis
        self.assertEqual(sum(r["count"] for r in profile["roles"]), 50)

    def test_corrects_numbers_counts_vocabulary_and_references_without_mutating_input(self):
        role = self.raw["roles"][0]
        role.update(count=80, impact=-1.5, appearance="motorist", speech_style="casual")
        role["interest_weights"]["unrelated"] = 0.3
        argument = self.raw["arguments"][0]
        argument["release_round"] = 8
        argument["interests"].append("unrelated")
        profile, corrections = validate_profile(self.raw)
        self.assertTrue(corrections)
        self.assertEqual([r["count"] for r in profile["roles"]], [41, 4, 3, 1, 1])
        self.assertEqual(profile["roles"][0]["impact"], -1)
        self.assertEqual(profile["roles"][0]["appearance"], "casual")
        self.assertEqual(profile["roles"][0]["speech_style"], "informal")
        self.assertNotIn("unrelated", profile["roles"][0]["interest_weights"])
        self.assertEqual(profile["arguments"][0]["interests"], ["safety"])
        self.assertEqual(profile["arguments"][0]["release_round"], 5)
        self.assertEqual(role["impact"], -1.5)
        self.assertEqual(argument["interests"], ["safety", "unrelated"])
        self.assertEqual(validate_profile(profile), (profile, []))

    def test_rejects_unusable_profiles(self):
        for mutate in (
            lambda p: p.update(roles=p["roles"][:2]),
            lambda p: p["roles"][0].update(impact=float("nan")),
            lambda p: p["roles"][0].update(count=True),
            lambda p: p["arguments"][0].update(argument_id=p["arguments"][1]["argument_id"]),
            lambda p: p["arguments"][0].update(interests=["unrelated"]),
            lambda p: p["arguments"][0].update(argument_id="arg_announcement"),
            lambda p: [argument.update(direction=1) for argument in p["arguments"]],
        ):
            with self.subTest(mutation=mutate):
                raw = json.loads(EXAMPLE.read_text(encoding="utf-8"))
                mutate(raw)
                with self.assertRaises(ValueError):
                    validate_profile(raw)

    def test_rescaling_keeps_small_roles_represented(self):
        self.raw["roles"][0]["count"] = 100_000
        profile, corrections = validate_profile(self.raw)
        self.assertTrue(corrections)
        self.assertEqual([role["count"] for role in profile["roles"]], [46, 1, 1, 1, 1])
        for role in self.raw["roles"]:
            role["count"] = 0
        with self.assertRaises(ValueError):
            validate_profile(self.raw)

    def test_seeded_casting_counts_traits_and_knowledge_match_the_profile(self):
        profile, corrections = validate_profile(self.raw)
        self.assertEqual(corrections, [])
        cast, states = generate_population(profile, Random(42))
        self.assertEqual((cast, states), generate_population(profile, Random(42)))
        self.assertNotEqual(cast, generate_population(profile, Random(43))[0])
        self.assertEqual([agent["agent_id"] for agent in cast], [f"agent_{i:02}" for i in range(1, 51)])
        self.assertEqual(len({agent["display_name"] for agent in cast}), 50)
        self.assertEqual(Counter(agent["role_id"] for agent in cast),
                         {role["role_id"]: role["count"] for role in profile["roles"]})
        for persona in cast:
            state = states[persona["agent_id"]]
            expected = sorted(arg["argument_id"] for arg in profile["arguments"]
                              if arg["release_round"] == 1 and persona["role_id"] in arg["initial_holders"])
            self.assertEqual(state["known_information"], expected)
            self.assertEqual(state["memories"], [])
            self.assertEqual(persona["stance_score"], state["stance_score"])
            self.assertEqual(persona["stance_label"], stance_label(state["stance_score"]))
            for key in ("confidence", "influence_strength", "persuadability"):
                self.assertTrue(0 <= state[key] <= 1)
        states["agent_01"]["known_information"].append("extra")
        self.assertNotIn("extra", states["agent_02"]["known_information"])

    def test_stance_thresholds(self):
        self.assertEqual([stance_label(score) for score in (-21, -20, 20, 21)],
                         ["oppose", "neutral", "neutral", "support"])
