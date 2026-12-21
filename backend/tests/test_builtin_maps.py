"""Map Blender bawaan sebagai tempat siap pakai, dan menyimpan karakter dari run yang sudah dijalankan."""

import unittest
from unittest import mock

from app import history, library, live, places, projects
from app.llm import Mock
from app.scene import SETTINGS, zone_labels
from tests.test_projects import FOLLOW_UP, PROMPT, ApiCase, run
from tests.test_places import temp_db


class BuiltinMapPlanTests(unittest.TestCase):
    def setUp(self):
        self.db = temp_db(self)

    def test_plan_on_a_builtin_map_has_no_layout_and_no_world(self):
        plan = live.compile_plan(PROMPT, Mock(), setting="kantor")
        profile = plan["profile"]
        self.assertEqual(profile["setting"], "kantor")
        self.assertNotIn("layout", profile)
        self.assertEqual(plan["place"], SETTINGS["kantor"]["label"])
        self.assertIsNone(live.plan_world(plan))  # map Blender dimuat browser, bukan dibangun backend

    def test_builtin_map_wins_over_photo_and_layout(self):
        layout = Mock().scan_photo("data:image/png;base64,x")[0]["layout"]
        plan = live.compile_plan(PROMPT, Mock(), image="data:image/png;base64,x", layout=layout, setting="sekolah")
        self.assertEqual(plan["profile"]["setting"], "sekolah")
        self.assertFalse(plan["photo"])
        self.assertFalse(plan["scanned"])

    def test_follow_up_keeps_the_builtin_map_and_the_people(self):
        project = projects.create("Kantor", self.db)
        first = live.compile_plan(PROMPT, Mock(), project_id=project["id"], setting="kantor")
        run(first, self.db)
        base = projects.get(project["id"], self.db)["base"]
        self.assertEqual((base["setting"], base["layout"], base["world_seed"]), ("kantor", None, None))
        self.assertEqual(base["place"], "Kantor")

        follow = live.compile_plan(FOLLOW_UP, Mock(), project_id=project["id"], carry=base)
        self.assertEqual(follow["profile"]["setting"], "kantor")
        self.assertNotIn("layout", follow["profile"])
        self.assertEqual([p["name"] for p in follow["profile"]["personas"]],
                         [p["name"] for p in first["profile"]["personas"]])

    def test_follow_up_keeps_the_people_on_another_place(self):
        project = projects.create("Sawit", self.db)
        first = live.compile_plan(PROMPT, Mock(), project_id=project["id"])
        run(first, self.db)
        base = projects.get(project["id"], self.db)["base"]
        names = [p["name"] for p in first["profile"]["personas"]]

        moved = live.compile_plan(FOLLOW_UP, Mock(), project_id=project["id"], carry=base, setting="sekolah", carry_place=False)
        self.assertEqual((moved["profile"]["setting"], moved["place"]), ("sekolah", "Sekolah"))
        self.assertNotIn("layout", moved["profile"])
        self.assertEqual([p["name"] for p in moved["profile"]["personas"]], names)
        self.assertEqual(moved["population"], first["population"])

        designed = live.compile_plan(FOLLOW_UP, Mock(), project_id=project["id"], carry=base, carry_place=False)
        self.assertEqual(designed["profile"]["setting"], "prosedural")
        self.assertNotEqual(designed["profile"]["layout"], base["layout"])  # tempat baru, bukan denah lama
        self.assertEqual([p["name"] for p in designed["profile"]["personas"]], names)
        self.assertTrue(run(designed, self.db)[-1].startswith("event: done"))
        self.assertEqual(projects.get(project["id"], self.db)["base"]["layout"], designed["profile"]["layout"])

    def test_project_names_the_saved_place_it_last_used(self):
        project = projects.create("Sawit", self.db)
        plan = live.compile_plan(PROMPT, Mock(), project_id=project["id"])
        run(plan, self.db)
        summary = lambda: next(p for p in projects.list_all(self.db) if p["id"] == project["id"])["base"]
        self.assertIsNone(summary()["place_id"])
        base = projects.get(project["id"], self.db)["base"]
        saved, _ = places.save(base["layout"], base["world_seed"], "ai", population=base["population"], path=self.db)
        self.assertEqual(summary()["place_id"], saved["id"])
        places.save(base["layout"], base["world_seed"] + 1, "ai", path=self.db)  # seed lain: tempat lain
        self.assertEqual(summary()["place_id"], saved["id"])

    def test_result_and_history_name_the_builtin_map(self):
        project = projects.create("Desa", self.db)
        plan = live.compile_plan(PROMPT, Mock(), project_id=project["id"], setting="desa")
        run(plan, self.db)
        run_id = history.project_runs(project["id"], self.db)[0]["id"]
        self.assertEqual(history.project_runs(project["id"], self.db)[0]["place"], "Desa")
        result = history.run_result(run_id, self.db)
        self.assertEqual((result["setting"], result["place"]), ("desa", "Desa"))
        self.assertEqual(len(result["people"]), plan["population"])
        self.assertTrue(all(person["name"] and person["role"] for person in result["people"]))


@mock.patch("app.config.LLM_MOCK", True)
class BuiltinMapApiTests(ApiCase):
    def test_builtin_maps_are_listed_with_their_zones(self):
        maps = self.client.get("/api/places/maps").json()
        self.assertEqual([m["id"] for m in maps], list(SETTINGS))
        office = next(m for m in maps if m["id"] == "kantor")
        self.assertEqual(office["zones"], zone_labels("kantor"))
        self.assertTrue(office["label"] and office["description"])

    def test_plan_with_builtin_map(self):
        response = self.client.post("/api/agents/plan", json={"prompt": PROMPT, "setting": "city"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual((response.json()["setting"], response.json()["place"]), ("city", "Pusat kota"))
        response = self.client.post("/api/agents/plan", json={"prompt": PROMPT, "setting": "bulan"})
        self.assertEqual(response.status_code, 422)

    def test_saving_a_place_of_a_builtin_map_is_refused(self):
        plan = self.client.post("/api/agents/plan", json={"prompt": PROMPT, "setting": "kantor"}).json()
        response = self.client.post("/api/places", json={"plan_id": plan["plan_id"]})
        self.assertEqual(response.status_code, 422)
        self.assertIn("map bawaan", response.json()["detail"])

    def test_save_place_and_character_from_a_finished_run(self):
        plan = self.client.post("/api/agents/plan", json={"prompt": PROMPT}).json()
        run(live.get_plan(plan["plan_id"]), self.db)
        run_id = history.project_runs(None, self.db)[-1]["id"]
        result = self.client.get(f"/api/agents/runs/{run_id}/result").json()
        person = result["people"][0]

        saved = self.client.post(f"/api/agents/runs/{run_id}/characters", json={"name": person["name"]})
        self.assertEqual(saved.status_code, 200)
        character = saved.json()["character"]
        self.assertEqual((character["name"], character["source_role"]), (person["name"], person["role"]))
        self.assertNotIn("engine", character)  # angka engine tidak ikut disimpan
        again = self.client.post(f"/api/agents/runs/{run_id}/characters", json={"name": person["name"]}).json()
        self.assertEqual(again["character"]["id"], character["id"])  # tidak tersimpan dua kali
        self.assertEqual(len(library.list_all(self.db)), 1)

        missing = self.client.post(f"/api/agents/runs/{run_id}/characters", json={"name": "Bukan Siapa-siapa"})
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(self.client.post("/api/agents/runs/999/characters", json={"name": "X"}).status_code, 404)

        # Tempat run yang sudah selesai bisa disimpan langsung dari riwayat, tanpa putar ulang.
        place = self.client.post("/api/places", json={"plan_id": f"riwayat-{run_id}"})
        self.assertEqual(place.status_code, 200)
        self.assertEqual(place.json()["place"]["population"], plan["population"])


if __name__ == "__main__":
    unittest.main()
