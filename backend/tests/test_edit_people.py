"""Cek persona sebelum simulasi: sunting watak, tambah orang (AI atau pustaka), dan keluarkan orang."""

import unittest
from unittest import mock

from app import library, live
from app.llm import Mock
from app.personas import INFLUENCE, STUBBORNNESS
from app.population import POPULATION_MIN, population_of
from tests.test_projects import PROMPT, ApiCase, run
from tests.test_places import temp_db

BIMA = {"name": "Bima", "age": 34, "background": "Developer backend senior.", "traits": ["perfeksionis", "skeptis"],
        "speech": "singkat dan teknis", "worry": "kualitas kode", "stubbornness": "high", "influence": "high",
        "activity": "medium", "leaning": "more_oppose"}


def small_plan(size: int = 12) -> dict:
    return live.compile_plan(PROMPT, Mock(), agents=size)


class EditTests(unittest.TestCase):
    def test_edit_recomputes_engine_numbers_and_keeps_the_role(self):
        plan = small_plan()
        before = plan["profile"]["personas"][0]
        live.edit_person(plan, 0, {"name": "Bambang", "age": 50, "traits": "keras kepala, vokal",
                                   "stubbornness": "high", "influence": "low", "leaning": "much_more_oppose",
                                   "background": "  "})  # latar kosong: isi lama dipakai
        after = plan["profile"]["personas"][0]
        self.assertEqual((after["name"], after["age"], after["role_id"]), ("Bambang", 50, before["role_id"]))
        self.assertEqual(after["traits"], ["keras kepala", "vokal"])
        self.assertEqual(after["background"], before["background"])
        self.assertEqual(after["engine"]["stubbornness"], STUBBORNNESS["high"])
        self.assertEqual(after["engine"]["trust_factor"], INFLUENCE["low"])
        role = next(r for r in plan["profile"]["roles"] if r["role_id"] == after["role_id"])
        self.assertEqual(after["engine"]["initial_score"], round(max(-1, min(1, role["impact"] - 0.4)) * 60))

    def test_edit_rejects_bad_values_and_duplicate_names(self):
        plan = small_plan()
        other = plan["profile"]["personas"][1]["name"]
        for raw, message in (({"name": other}, "sudah dipakai"), ({"name": "  "}, "kosong"),
                             ({"stubbornness": "sangat"}, "stubbornness"), ({"age": 5}, "Umur")):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, message):
                live.edit_person(plan, 0, raw)
        with self.assertRaisesRegex(ValueError, "di luar"):
            live.edit_person(plan, 99, {"name": "X"})


class AddRemoveTests(unittest.TestCase):
    def setUp(self):
        self.db = temp_db(self)

    def test_add_person_grows_the_group_and_the_population(self):
        plan = small_plan()
        role = plan["profile"]["roles"][0]
        slot, _ = live.add_person(plan, role["role_id"], Mock())
        profile = plan["profile"]
        self.assertEqual((population_of(profile), plan["population"]), (13, 13))
        self.assertEqual(next(r for r in profile["roles"] if r["role_id"] == role["role_id"])["count"], role["count"] + 1)
        self.assertEqual(profile["personas"][slot]["role_id"], role["role_id"])
        self.assertEqual(len({p["name"] for p in profile["personas"]}), 13)  # nama baru tidak bentrok
        events = run(plan, self.db)
        self.assertTrue(events[-1].startswith("event: done"))  # simulasi berjalan dengan 13 orang
        self.assertIn('"display_name": "%s"' % profile["personas"][slot]["name"], events[0])

    def test_add_person_from_library(self):
        plan = small_plan()
        role = plan["profile"]["roles"][-1]
        slot, notes = live.add_person(plan, role["role_id"], Mock(), BIMA | {"source_role": role["label"]})
        person = plan["profile"]["personas"][slot]
        self.assertEqual((person["name"], person["role_id"], person["from_library"]), ("Bima", role["role_id"], True))
        self.assertEqual(person["engine"]["stubbornness"], STUBBORNNESS["high"])

    def test_remove_person_keeps_every_group_and_the_minimum(self):
        plan = small_plan(11)
        profile = plan["profile"]
        lonely = next((r for r in profile["roles"] if r["count"] == 1), None)
        if lonely is not None:
            slot = next(i for i, p in enumerate(profile["personas"]) if p["role_id"] == lonely["role_id"])
            with self.assertRaisesRegex(ValueError, "minimal satu"):
                live.remove_person(plan, slot)
        big = max(profile["roles"], key=lambda r: r["count"])
        slot = next(i for i, p in enumerate(profile["personas"]) if p["role_id"] == big["role_id"])
        name = profile["personas"][slot]["name"]
        live.remove_person(plan, slot)
        self.assertEqual(plan["population"], 10)
        self.assertNotIn(name, [p["name"] for p in plan["profile"]["personas"]])
        big = max(plan["profile"]["roles"], key=lambda r: r["count"])
        slot = next(i for i, p in enumerate(plan["profile"]["personas"]) if p["role_id"] == big["role_id"])
        with self.assertRaisesRegex(ValueError, f"minimal {POPULATION_MIN}"):
            live.remove_person(plan, slot)

    def test_procedural_world_is_rebuilt_for_the_new_size(self):
        plan = small_plan()
        live.plan_world(plan)
        self.assertIn("world", plan)
        live.add_person(plan, plan["profile"]["roles"][0]["role_id"], Mock())
        self.assertNotIn("world", plan)


class RoleTests(unittest.TestCase):
    def setUp(self):
        self.db = temp_db(self)

    def test_add_group_like_another(self):
        plan = small_plan()
        base = plan["profile"]["roles"][0]
        role_id, _ = live.add_role(plan, "Senior developer", 3, 0.5, base["role_id"], Mock())
        profile = plan["profile"]
        role = next(r for r in profile["roles"] if r["role_id"] == role_id)
        self.assertEqual((role_id, role["label"], role["count"], role["impact"]), ("senior_developer", "Senior developer", 3, 0.5))
        self.assertEqual(role["interest_weights"], base["interest_weights"])
        members = [p for p in profile["personas"] if p["role_id"] == role_id]
        self.assertEqual(len(members), 3)
        self.assertTrue(all(p["engine"]["role_impact"] == 0.5 for p in members))
        self.assertEqual((population_of(profile), len({p["name"] for p in profile["personas"]})), (15, 15))
        for argument in profile["arguments"]:  # argumen awal mengikuti kelompok contoh
            self.assertEqual(role_id in argument["initial_holders"], base["role_id"] in argument["initial_holders"])
        self.assertTrue(run(plan, self.db)[-1].startswith("event: done"))

    def test_group_limits(self):
        plan = small_plan()
        base = plan["profile"]["roles"][0]["role_id"]
        for args, message in ((("Senior developer", 39, 0, base), "Hanya bisa"), (("  ", 1, 0, base), "kosong"),
                              ((plan["profile"]["roles"][1]["label"].upper(), 1, 0, base), "sudah ada"),
                              (("Baru", 1, 2, base), "Sikap"), (("Baru", 1, 0, "tidak-ada"), "tidak ada")):
            with self.subTest(args=args), self.assertRaisesRegex(ValueError, message):
                live.add_role(plan, *args, Mock())
        while len(plan["profile"]["roles"]) < live.ROLES_MAX:
            live.add_role(plan, f"Kelompok {len(plan['profile']['roles'])}", 1, 0, base, Mock())
        with self.assertRaisesRegex(ValueError, "maksimal"):
            live.add_role(plan, "Satu lagi", 1, 0, base, Mock())

    def test_edit_and_remove_group(self):
        plan = small_plan()
        role_id, _ = live.add_role(plan, "Senior developer", 2, 0, plan["profile"]["roles"][0]["role_id"], Mock())
        live.edit_role(plan, role_id, "Tech lead", -0.6)
        role = next(r for r in plan["profile"]["roles"] if r["role_id"] == role_id)
        self.assertEqual((role["label"], role["impact"]), ("Tech lead", -0.6))
        self.assertTrue(all(p["engine"]["role_impact"] == -0.6 for p in plan["profile"]["personas"] if p["role_id"] == role_id))
        live.remove_role(plan, role_id)
        self.assertEqual((plan["population"], len(plan["profile"]["personas"])), (12, 12))
        self.assertFalse(any(role_id in a["initial_holders"] for a in plan["profile"]["arguments"]))
        while len(plan["profile"]["roles"]) > live.ROLES_MIN:
            smallest = min(plan["profile"]["roles"], key=lambda r: r["count"])
            if plan["population"] - smallest["count"] < POPULATION_MIN:
                with self.assertRaisesRegex(ValueError, f"minimal {POPULATION_MIN}"):
                    live.remove_role(plan, smallest["role_id"])
                return
            live.remove_role(plan, smallest["role_id"])
        with self.assertRaisesRegex(ValueError, f"minimal {live.ROLES_MIN} kelompok"):
            live.remove_role(plan, plan["profile"]["roles"][0]["role_id"])


@mock.patch("app.config.LLM_MOCK", True)
class PeopleApiTests(ApiCase):
    def test_role_endpoints(self):
        plan = self.client.post("/api/agents/plan", json={"prompt": PROMPT, "agents": 12}).json()
        url = f"/api/agents/plan/{plan['plan_id']}/roles"
        base = plan["profile"]["roles"][0]["role_id"]
        added = self.client.post(url, json={"label": "Senior developer", "count": 2, "impact": 0.4, "like_role_id": base})
        self.assertEqual((added.status_code, added.json()["plan"]["population"]), (200, 14))
        role_id = added.json()["role_id"]
        edited = self.client.patch(f"{url}/{role_id}", json={"impact": -0.4})
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(self.client.post(url, json={"label": "X", "count": 40, "impact": 0, "like_role_id": base}).status_code, 422)
        self.assertEqual(self.client.delete(f"{url}/{role_id}").json()["plan"]["population"], 12)
        self.assertEqual(self.client.delete(f"{url}/tidak-ada").status_code, 422)

    def test_people_endpoints(self):
        plan = self.client.post("/api/agents/plan", json={"prompt": PROMPT, "agents": 12}).json()
        url = f"/api/agents/plan/{plan['plan_id']}/people"
        edited = self.client.put(f"{url}/0", json={"persona": {"name": "Bambang", "influence": "high"}})
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(edited.json()["plan"]["profile"]["personas"][0]["name"], "Bambang")
        self.assertEqual(self.client.put(f"{url}/0", json={"persona": {"leaning": "?"}}).status_code, 422)

        role_id = plan["profile"]["roles"][0]["role_id"]
        added = self.client.post(url, json={"role_id": role_id})
        self.assertEqual((added.status_code, added.json()["plan"]["population"]), (200, 13))
        character = library.save(BIMA, "Developer")[0]
        from_library = self.client.post(url, json={"role_id": role_id, "character_id": character["id"]}).json()
        self.assertEqual(from_library["plan"]["profile"]["personas"][from_library["slot"]]["name"], "Bima")
        self.assertEqual(self.client.post(url, json={"role_id": role_id, "character_id": 999}).status_code, 404)
        self.assertEqual(self.client.post(url, json={"role_id": "tidak-ada"}).status_code, 422)

        removed = self.client.delete(f"{url}/{from_library['slot']}")
        self.assertEqual((removed.status_code, removed.json()["plan"]["population"]), (200, 13))
        self.assertEqual(self.client.put("/api/agents/plan/hilang/people/0", json={"persona": {}}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
