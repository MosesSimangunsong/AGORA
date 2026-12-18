import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from app import history, live, places
from app.llm import Mock
from app.main import app
from app.population import population_of


def temp_db(case: unittest.TestCase) -> Path:
    folder = tempfile.TemporaryDirectory()
    case.addCleanup(folder.cleanup)
    return Path(folder.name) / "agora.db"


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.db = temp_db(self)
        self.layout = live.compile_plan("Ruang rapat wajib bebas laptop", Mock())["profile"]["layout"]

    def test_save_list_and_delete(self):
        saved, corrections = places.save(self.layout, 1234, "ai", path=self.db)
        self.assertEqual(corrections, [])
        self.assertEqual(saved["name"], self.layout["name"])  # nama kosong: nama denah
        self.assertEqual((saved["world_seed"], saved["source"]), (1234, "ai"))
        self.assertEqual(saved["layout"], self.layout)
        again, _ = places.save(self.layout, 1234, "ai", path=self.db)
        self.assertEqual(again["id"], saved["id"])  # denah dan seed yang sama tidak disimpan dua kali
        other, _ = places.save(self.layout, 99, "ai", "Kantor versi lain", path=self.db)
        self.assertNotEqual(other["id"], saved["id"])  # seed lain = susunan lain, jadi tempat lain
        self.assertEqual([p["name"] for p in places.list_all(self.db)], ["Kantor versi lain", self.layout["name"]])
        self.assertTrue(places.delete(saved["id"], self.db))
        self.assertFalse(places.delete(saved["id"], self.db))
        self.assertEqual(len(places.list_all(self.db)), 1)

    def test_scan_without_seed_and_invalid_layout(self):
        saved, _ = places.save(self.layout, None, "scan", path=self.db)
        self.assertIsNone(saved["world_seed"])
        with self.assertRaisesRegex(ValueError, "zones"):
            places.save({"name": "Rusak"}, None, "scan", path=self.db)
        with self.assertRaisesRegex(ValueError, "Asal tempat"):
            places.save(self.layout, None, "foto", path=self.db)


class ReuseTests(unittest.TestCase):
    def test_saved_seed_rebuilds_the_same_world(self):
        # Tempat luar ruangan: pohon, rumah, dan warnanya diacak dari seed, jadi seed-nya yang menjaga susunan.
        first = live.compile_plan("Perkebunan sawit diperluas", Mock())
        layout, population = first["profile"]["layout"], population_of(first["profile"])
        world = live.plan_world(first)
        fresh = live.compile_plan("Perkebunan sawit diperluas", Mock(), layout=layout, agents=population)
        self.assertNotEqual(live.plan_world(fresh), world)
        again = live.compile_plan("Perkebunan sawit diperluas", Mock(), layout=layout, agents=population,
                                  world_seed=live.world_seed(first))
        self.assertNotEqual(again["plan_id"], first["plan_id"])
        self.assertEqual(live.plan_world(again), world)

    def test_without_saved_seed_the_seed_comes_from_the_plan(self):
        plan = live.compile_plan("Ruang rapat wajib bebas laptop", Mock())
        self.assertIsNone(plan["world_seed"])
        self.assertEqual(live.world_seed(plan), int.from_bytes(plan["plan_id"].encode(), "little") % live.MAX_SEED)


@mock.patch("app.config.LLM_MOCK", True)
class ApiTests(unittest.TestCase):
    def setUp(self):
        db, connect = temp_db(self), history.connect
        # Pustaka tempat di API memakai agora.db sungguhan; di tes diarahkan ke database sementara.
        patcher = mock.patch.object(places.history, "connect", lambda path=None: connect(db))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = TestClient(app)

    def test_save_from_plan_then_plan_with_the_place(self):
        plan = live.compile_plan("Ruang rapat wajib bebas laptop", Mock())
        response = self.client.post("/api/places", json={"plan_id": plan["plan_id"]})
        self.assertEqual(response.status_code, 200)
        place = response.json()["place"]
        self.assertEqual((place["world_seed"], place["source"]), (live.world_seed(plan), "ai"))
        self.assertEqual(place["population"], population_of(plan["profile"]))
        self.assertEqual([p["id"] for p in self.client.get("/api/places").json()], [place["id"]])

        response = self.client.post("/api/agents/plan", json={"prompt": "Aula dipakai untuk ujian susulan", "place_id": place["id"]})
        self.assertEqual(response.status_code, 200)
        reused = response.json()
        self.assertEqual(reused["profile"]["layout"], plan["profile"]["layout"])
        self.assertEqual(reused["world_seed"], place["world_seed"])

        self.assertEqual(self.client.delete(f"/api/places/{place['id']}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/places/{place['id']}").status_code, 404)
        response = self.client.post("/api/agents/plan", json={"prompt": "Aula dipakai untuk ujian susulan", "place_id": place["id"]})
        self.assertEqual(response.status_code, 404)

    def test_save_scanned_layout_and_bad_requests(self):
        layout = live.compile_plan("Ruang rapat wajib bebas laptop", Mock())["profile"]["layout"]
        response = self.client.post("/api/places", json={"layout": layout, "name": "Ruang kerja lantai 3"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["place"]["name"], "Ruang kerja lantai 3")
        self.assertIsNone(response.json()["place"]["world_seed"])
        self.assertIsNone(response.json()["place"]["population"])
        self.assertEqual(self.client.post("/api/places", json={}).status_code, 422)
        self.assertEqual(self.client.post("/api/places", json={"plan_id": "x", "layout": layout}).status_code, 422)
        self.assertEqual(self.client.post("/api/places", json={"plan_id": "tidak-ada"}).status_code, 404)
        self.assertEqual(self.client.post("/api/places", json={"layout": {"name": "Rusak"}}).status_code, 422)


if __name__ == "__main__":
    unittest.main()
