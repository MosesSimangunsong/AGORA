import json
import unittest
from collections import Counter
from pathlib import Path
from random import Random

from app.population import check_playable, generate_population, stance_label, validate_profile


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "campus-motor.json"


class ProfileAndPopulationTests(unittest.TestCase):
    def setUp(self):
        self.raw = json.loads(EXAMPLE.read_text(encoding="utf-8"))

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

    def test_playable_check_rejects_lopsided_profiles_but_accepts_the_examples(self):
        for name in ("campus-motor", "campus-medicine"):
            raw = json.loads((EXAMPLE.parent / f"{name}.json").read_text(encoding="utf-8"))
            check_playable(validate_profile(raw)[0])
        for mutate in (
            lambda p: p.update(announcement=p["main_question"].upper()),
            lambda p: [role.update(impact=abs(role["impact"]) + 0.1) for role in p["roles"]],
            lambda p: [role.update(impact=-abs(role["impact"]) - 0.1) for role in p["roles"]],
            lambda p: [a.update(release_round=2) for a in p["arguments"] if a["direction"] == -1],
            lambda p: [a.update(initial_holders=[]) for a in p["arguments"] if a["direction"] == 1],
        ):
            with self.subTest(mutation=mutate):
                raw = json.loads(EXAMPLE.read_text(encoding="utf-8"))
                mutate(raw)
                profile, _ = validate_profile(raw)  # format tetap sah; hanya syarat permainan yang menolak
                with self.assertRaises(ValueError):
                    check_playable(profile)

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
