import json
import unittest
from collections import Counter
from pathlib import Path

from app import live
from app.agents import AgentRun, simulate_agents
from app.engine import _Run
from app.llm import Mock
from app.personas import build_personas, engine_numbers, template_persona, validate_personas
from app.population import NAMES, validate_profile

PROFILE = json.loads((Path(__file__).resolve().parents[1] / "examples" / "campus-motor.json").read_text(encoding="utf-8"))


def with_personas(profile: dict, llm=None, prompt: str = "motor dilarang") -> dict:
    base, _ = validate_profile(profile)
    personas, _ = build_personas(llm or Mock(), prompt, base, 7, NAMES)
    result, _ = validate_profile(base | {"personas": personas})
    return result


class EngineNumberTests(unittest.TestCase):
    def test_levels_become_fixed_numbers(self):
        role = {"role_id": "dev", "label": "Developer", "impact": -0.5}
        persona = {"stubbornness": "high", "influence": "low", "activity": "high", "leaning": "more_oppose"}
        self.assertEqual(engine_numbers(persona, role), {
            "stubbornness": 0.8, "trust_factor": 0.7, "talk_weight": 1.5, "role_impact": -0.5,
            "leaning": -0.2, "impact": -0.7, "initial_score": -42,
        })

    def test_leaning_is_capped_at_the_opinion_bounds(self):
        role = {"role_id": "po", "label": "PO", "impact": 0.9}
        numbers = engine_numbers({"stubbornness": "low", "influence": "medium", "activity": "medium",
                                  "leaning": "much_more_support"}, role)
        self.assertEqual((numbers["impact"], numbers["initial_score"]), (1.0, 60))


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.roles = [{"role_id": "dev", "label": "Developer", "impact": -0.5, "count": 3},
                      {"role_id": "po", "label": "PO", "impact": 0.5, "count": 1}]

    def test_counts_names_and_levels_are_repaired(self):
        raw = [
            {"role_id": "dev", "name": "Raka", "stubbornness": "sangat", "influence": "high", "activity": "low",
             "leaning": "role", "traits": ["perfeksionis"], "from_prompt": True, "prompt_note": "agak perfeksionis"},
            {"role_id": "dev", "name": "Raka"},
            {"role_id": "po", "name": "Sari"}, {"role_id": "po", "name": "Tio"},
            {"role_id": "hacker", "name": "Zed"},
        ]
        corrections = []
        personas = validate_personas(raw, self.roles, NAMES, corrections)
        self.assertEqual([p["role_id"] for p in personas], ["dev", "dev", "dev", "po"])
        self.assertEqual(len({p["name"] for p in personas}), 4)
        self.assertEqual(personas[0]["stubbornness"], "medium")  # level tidak dikenal -> cadangan
        self.assertTrue(personas[0]["from_prompt"])
        self.assertEqual(personas[0]["prompt_note"], "agak perfeksionis")
        self.assertTrue(any("Developer: 2 untuk 3" in c for c in corrections))
        self.assertTrue(any("PO: 2 untuk 1" in c for c in corrections))

    def test_trait_of_the_whole_group_is_not_marked_as_an_individual(self):
        group = [{"role_id": "dev", "name": n, "from_prompt": True, "prompt_note": "3 developer yang antusias"}
                 for n in ("Raka", "Dewi", "Bagas")]
        two = [{"role_id": "po", "name": "Sari", "from_prompt": True, "prompt_note": "satu tegas"}]
        personas = validate_personas(group + two, self.roles, NAMES, [])
        self.assertEqual([p["from_prompt"] for p in personas], [False, False, False, True])
        one_of_group = [{"role_id": "dev", "name": "Raka", "from_prompt": True, "prompt_note": "tiga developer yang antusias"},
                        {"role_id": "dev", "name": "Dewi", "from_prompt": True, "prompt_note": "2 di antaranya baru lulus"},
                        {"role_id": "dev", "name": "Bagas"}]
        personas = validate_personas(one_of_group, self.roles, NAMES, [])
        self.assertEqual([p["from_prompt"] for p in personas[:3]], [False, True, False])
        mixed = [{"role_id": "dev", "name": "Raka", "from_prompt": True, "prompt_note": "satu tegas"},
                 {"role_id": "dev", "name": "Dewi", "from_prompt": True, "prompt_note": "satu santai"},
                 {"role_id": "dev", "name": "Bagas"}]
        personas = validate_personas(mixed, self.roles, NAMES, [])
        self.assertEqual([p["from_prompt"] for p in personas[:3]], [True, True, False])

    def test_revalidation_changes_nothing(self):
        profile = with_personas(PROFILE)
        again, corrections = validate_profile(profile)
        self.assertEqual(again["personas"], profile["personas"])
        self.assertEqual(corrections, [])

    def test_failed_role_uses_fallback_and_says_so(self):
        class Broken(Mock):
            def write_personas(self, prompt, profile, role, names):
                if role["role_id"] == profile["roles"][0]["role_id"]:
                    raise TimeoutError("lambat")
                return super().write_personas(prompt, profile, role, names)

        base, _ = validate_profile(PROFILE)
        personas, notes = build_personas(Broken(), "motor dilarang", base, 7, NAMES)
        self.assertEqual(len(personas), 50)
        self.assertEqual(len(notes), 1)
        self.assertIn("watak cadangan (TimeoutError)", notes[0])


class EngineUseTests(unittest.TestCase):
    def test_population_uses_persona_numbers_and_keeps_the_same_graph(self):
        profile = with_personas(PROFILE)
        plain, personal = _Run(validate_profile(PROFILE)[0], 3), _Run(profile, 3)
        self.assertEqual(sorted(plain.graph.edges), sorted(personal.graph.edges))
        for index, (agent_id, state) in enumerate(personal.states.items()):
            persona = profile["personas"][index]
            self.assertEqual(personal.agents[agent_id]["display_name"], persona["name"])
            self.assertEqual(state["confidence"], persona["engine"]["stubbornness"])
            self.assertEqual(state["stance_score"], persona["engine"]["initial_score"])
            self.assertEqual(state["trust_factor"], persona["engine"]["trust_factor"])

    def test_influence_multiplies_trust_up_to_one(self):
        run = AgentRun(with_personas(PROFILE), 3, Mock())
        listener, speaker = next(iter(run.graph.edges))
        edge = run.graph[listener][speaker]["trust"]
        for factor in (0.7, 1.3):
            run.states[speaker]["trust_factor"] = factor
            self.assertEqual(run.trust(listener, speaker), round(min(1.0, edge * factor), 4))

    def test_active_people_get_more_turns_than_quiet_people(self):
        profile = with_personas(PROFILE)
        weights = {f"agent_{i + 1:02}": p["engine"]["talk_weight"] for i, p in enumerate(profile["personas"])}
        recording = simulate_agents(profile, 5, Mock())
        turns = Counter(e["actor_ids"][0] for e in recording["events"]
                        if e["type"] in ("DISCUSSION", "AGENT_ACTION"))

        def average(weight):
            group = [a for a, w in weights.items() if w == weight]
            return sum(turns[a] for a in group) / len(group)

        self.assertGreater(average(1.5), average(1.0))
        self.assertGreater(average(1.0), average(0.5))

    def test_stance_change_shows_the_influence_factor(self):
        recording = simulate_agents(with_personas(PROFILE), 5, Mock())
        change = next(e for e in recording["events"] if e["type"] == "STANCE_CHANGE")
        self.assertIn("influence_factor", change["payload"]["influence_factors"]["influences"][0])


class PlanTests(unittest.TestCase):
    def test_plan_has_a_persona_per_agent_and_the_agent_reads_it(self):
        captured = []

        class Spy(Mock):
            def decide(self, context):
                captured.append(context["self"])
                return super().decide(context)

        plan = live.compile_plan("Kantor mewajibkan WFO, satu karyawan agak perfeksionis", Spy())
        personas = plan["profile"]["personas"]
        self.assertEqual(len(personas), plan["population"])
        self.assertTrue(any(p["from_prompt"] and "perfeksionis" in p["traits"] for p in personas))
        simulate_agents(plan["profile"], 4, Spy())
        self.assertEqual(set(captured[0]["persona"]), {"umur", "latar", "sifat", "cara_bicara", "yang_dipedulikan"})

    def test_llm_without_persona_writer_gets_templates(self):
        class Old:
            name = "old"

            def compile_scenario(self, prompt, **kwargs):
                return Mock().compile_scenario(prompt, **kwargs)

        plan = live.compile_plan("motor dilarang", Old())
        role = plan["profile"]["roles"][0]
        first = plan["profile"]["personas"][0]
        self.assertEqual(first["traits"], template_persona(role, first["name"], 0)["traits"])




class MarkIndividualsTests(unittest.TestCase):
    def test_missing_marks_are_filled_in_order_with_unused_quotes(self):
        from app.llm import mark_individuals
        people = [{"name": "Indra"}, {"name": "Mira", "from_prompt": True, "prompt_note": "satu rajin"}, {"name": "Indah"}]
        mark_individuals(people, ["satu pemalas", "satu rajin", "satu pendiam"])
        self.assertEqual([(p.get("from_prompt"), p.get("prompt_note")) for p in people],
                         [(True, "satu pemalas"), (True, "satu rajin"), (True, "satu pendiam")])

    def test_nothing_changes_without_individuals_or_when_all_marked(self):
        from app.llm import mark_individuals
        people = [{"name": "A"}, {"name": "B"}]
        self.assertEqual(mark_individuals(people, []), [{"name": "A"}, {"name": "B"}])
        self.assertEqual(mark_individuals(people, None), [{"name": "A"}, {"name": "B"}])
        marked = [{"name": "A", "from_prompt": True, "prompt_note": "x"}, {"name": "B"}]
        mark_individuals(marked, ["x"])
        self.assertNotIn("from_prompt", marked[1])
        mark_individuals(people, ["satu", "dua", "tiga"])  # lebih banyak kutipan dari orang: semua ditandai, tidak error
        self.assertTrue(all(p["from_prompt"] for p in people))


if __name__ == "__main__":
    unittest.main()
