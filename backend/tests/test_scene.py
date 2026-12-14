import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from random import Random
from unittest import mock

from fastapi.testclient import TestClient

from app import live, scene
from app.llm import Mock, example_with_scene
from app.main import app
from app.population import generate_population, validate_profile

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "campus-motor.json"


def raw_profile() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def events(chunks):
    return [(c.split("event: ")[1].split("\n")[0], json.loads(c.split("data: ", 1)[1])) for c in chunks]


class SceneValidationTests(unittest.TestCase):
    def test_profile_without_scene_is_unchanged(self):
        profile, _ = validate_profile(raw_profile())
        self.assertNotIn("setting", profile)
        self.assertTrue(all("home_zone" not in role for role in profile["roles"]))

    def test_setting_and_home_zone_are_kept(self):
        profile, corrections = validate_profile(example_with_scene("campus-motor"))
        self.assertEqual(profile["setting"], "sekolah")
        self.assertEqual({r["role_id"]: r["home_zone"] for r in profile["roles"]}["vendor"], "east")
        self.assertEqual(corrections, [])

    def test_setting_outside_catalog_is_rejected(self):
        raw = example_with_scene("campus-motor") | {"setting": "rumah_sakit"}
        with self.assertRaises(ValueError):
            validate_profile(raw)

    def test_unknown_home_zone_is_dropped_with_a_correction(self):
        raw = example_with_scene("campus-motor")
        raw["roles"][0]["home_zone"] = "atap"
        profile, corrections = validate_profile(raw)
        self.assertNotIn("home_zone", profile["roles"][0])
        self.assertTrue(any("home_zone" in c for c in corrections))

    def test_zone_labels_come_from_the_map_files(self):
        self.assertEqual(scene.zone_labels("kantor")["north"], "Ruang Rapat Kaca")
        self.assertEqual(scene.zone_labels("sekolah")["east"], "Kantin")
        self.assertEqual(scene.zone_labels("desa")["center"], "Lapangan tengah desa")  # map desa tanpa label
        for setting in scene.SETTINGS:
            self.assertIn(f'"{setting}"', scene.catalog_for_prompt())

    def test_every_example_scene_names_known_roles_and_zones(self):
        for name, plan in scene.EXAMPLE_SCENES.items():
            raw = json.loads((EXAMPLE.parent / f"{name}.json").read_text(encoding="utf-8"))
            self.assertEqual(set(plan["home_zone"]), {r["role_id"] for r in raw["roles"]}, name)
            self.assertIn(plan["setting"], scene.SETTINGS)
            self.assertTrue(set(plan["home_zone"].values()) <= set(scene.ZONE_IDS))


class HomeZonePlacementTests(unittest.TestCase):
    def test_most_agents_start_in_their_home_zone(self):
        profile, _ = validate_profile(example_with_scene("campus-motor"))
        casting, _ = generate_population(profile, Random(7))
        homes = {r["role_id"]: r["home_zone"] for r in profile["roles"]}
        at_home = sum(agent["zone_id"] == homes[agent["role_id"]] for agent in casting)
        self.assertGreater(at_home, len(casting) / 2)

    def test_home_zone_changes_only_the_zones(self):
        # Satu undian zona yang sama dipakai di kedua cabang: skor, nama, dan sifat agen tidak ikut berubah.
        plain, _ = validate_profile(raw_profile())
        placed, _ = validate_profile(example_with_scene("campus-motor"))
        a, _ = generate_population(plain, Random(42))
        b, _ = generate_population(placed, Random(42))
        drop = lambda agents: [{k: v for k, v in x.items() if k != "zone_id"} for x in agents]
        self.assertEqual(drop(a), drop(b))
        self.assertNotEqual([x["zone_id"] for x in a], [x["zone_id"] for x in b])


class MockPlanTests(unittest.TestCase):
    def test_mock_picks_a_place_from_the_prompt(self):
        profile, _ = Mock().compile_scenario("Bagaimana jika karyawan wajib WFO lima hari?")
        self.assertEqual(profile["setting"], "kantor")
        profile, _ = Mock().compile_scenario("Bagaimana jika motor dilarang masuk kampus?")
        self.assertEqual(profile["setting"], "sekolah")


class PlanStreamTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "runs.db"

    def test_stream_with_a_plan_does_not_compile_again(self):
        llm = Mock()
        plan = live.compile_plan("Kantor mewajibkan WFO", llm)
        with mock.patch.object(Mock, "compile_scenario", side_effect=AssertionError("LLM dipanggil lagi")):
            messages = events(live.stream_agents("", 42, Mock(), self.db, plan=plan))
        kinds = [kind for kind, _ in messages]
        self.assertEqual(kinds[0], "run")  # tanpa status "Menyusun skenario"
        self.assertEqual(kinds[-1], "done")
        run = messages[0][1]
        self.assertEqual(run["profile"]["setting"], "kantor")
        self.assertEqual(live.get_plan(plan["plan_id"])["prompt"], "Kantor mewajibkan WFO")

    def test_agents_know_their_place(self):
        captured = []

        class Spy(Mock):
            def decide(self, context):
                captured.append(context["self"])
                return super().decide(context)

        plan = live.compile_plan("Kantor mewajibkan WFO", Spy())
        list(live.stream_agents("", 42, Spy(), self.db, plan=plan))
        self.assertEqual(captured[0]["place"], "Kantor")
        self.assertIn(captured[0]["zone_label"], scene.zone_labels("kantor").values())

    def test_plan_cache_is_bounded(self):
        for _ in range(live.PLAN_LIMIT + 5):
            live.compile_plan("motor dilarang", Mock())
        self.assertLessEqual(len(live._plans), live.PLAN_LIMIT)


@mock.patch("app.config.LLM_MOCK", True)
class PlanEndpointTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_plan_endpoint_returns_the_setting(self):
        res = self.client.get("/api/agents/plan", params={"prompt": "Bagaimana jika karyawan wajib WFO?"})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["setting"], "kantor")
        self.assertIn(body["plan_id"], live._plans)

    def test_rejected_prompt_is_a_clear_error(self):
        res = self.client.get("/api/agents/plan", params={"prompt": "Bagaimana jika harga beras naik?"})
        self.assertEqual(res.status_code, 422)
        self.assertIn("Prompt ditolak", res.json()["detail"])

    def test_unknown_plan_fails_inside_the_stream(self):
        res = self.client.get("/api/agents/stream", params={"plan": "tidak-ada", "seed": 1})
        self.assertIn("event: failed", res.text)
        self.assertIn("Buat skenario lagi", res.text)


if __name__ == "__main__":
    unittest.main()
