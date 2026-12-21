import unittest
from unittest import mock

from fastapi.testclient import TestClient

from app import history, live, projects
from app.llm import Mock
from app.main import app
from tests.test_places import temp_db

PROMPT = "Perkebunan sawit diperluas"  # tempat luar ruangan: susunannya bergantung pada seed dunia
FOLLOW_UP = "Bagaimana jika harga beras naik?"  # topik tiruan lain: pertanyaan dan peran tulisan AI berbeda


def run(plan: dict, db) -> list[str]:
    return list(live.stream_agents(plan["prompt"], 7, Mock(), db, plan))


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.db = temp_db(self)

    def test_create_rename_list_and_delete(self):
        first = projects.create("  Kafe   Kopi Senja ", self.db)
        self.assertEqual(first["name"], "Kafe Kopi Senja")
        self.assertIsNone(first["base"])
        second = projects.create("Pasar desa", self.db)
        self.assertEqual([p["name"] for p in projects.list_all(self.db)], ["Pasar desa", "Kafe Kopi Senja"])
        self.assertEqual(projects.rename(first["id"], "Kafe pagi", self.db)["name"], "Kafe pagi")
        self.assertEqual(projects.list_all(self.db)[0]["name"], "Kafe pagi")  # diganti nama = dipakai terakhir
        self.assertIsNone(projects.rename(999, "Tidak ada", self.db))
        with self.assertRaisesRegex(ValueError, "kosong"):
            projects.create("   ", self.db)
        self.assertTrue(projects.delete(second["id"], self.db))
        self.assertFalse(projects.delete(second["id"], self.db))

    def test_deleting_a_project_keeps_its_runs(self):
        project = projects.create("Sawit", self.db)
        plan = live.compile_plan(PROMPT, Mock(), project_id=project["id"])
        run(plan, self.db)
        loose = live.compile_plan(PROMPT, Mock())
        run(loose, self.db)
        listed = projects.list_all(self.db)
        self.assertEqual([(p["id"], p["runs"]) for p in listed], [(project["id"], 1), (None, 1)])
        self.assertEqual(len(history.project_runs(project["id"], self.db)), 1)
        projects.delete(project["id"], self.db)
        self.assertEqual(len(history.project_runs(None, self.db)), 2)  # pindah ke "tanpa proyek"

    def test_old_database_gets_the_project_column(self):
        db = history.connect(self.db)
        db.executescript("DROP TABLE runs; CREATE TABLE runs (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at REAL, "
                         "prompt TEXT, seed INTEGER, llm TEXT, status TEXT, setup TEXT, recording TEXT, error TEXT);")
        db.close()
        db = history.connect(self.db)
        self.assertIn("project_id", {row[1] for row in db.execute("PRAGMA table_info(runs)")})
        db.close()


class CarryTests(unittest.TestCase):
    def setUp(self):
        self.db = temp_db(self)
        self.project = projects.create("Sawit", self.db)

    def test_run_summary_in_project_history(self):
        plan = live.compile_plan(PROMPT, Mock(), project_id=self.project["id"])
        run(plan, self.db)
        [item] = history.project_runs(self.project["id"], self.db)
        self.assertEqual(item["status"], "completed")
        self.assertEqual(item["prompt"], PROMPT)
        self.assertEqual(item["place"], plan["profile"]["layout"]["name"])
        self.assertEqual(sum(item["final_distribution"].values()), item["population"])
        self.assertTrue(item["narrative"])

    def test_follow_up_keeps_people_and_place(self):
        first = live.compile_plan(PROMPT, Mock(), project_id=self.project["id"])
        run(first, self.db)
        base = projects.get(self.project["id"], self.db)["base"]
        self.assertEqual(base["population"], sum(r["count"] for r in first["profile"]["roles"]))
        self.assertNotIn("engine", base["personas"][0])

        follow = live.compile_plan(FOLLOW_UP, Mock(), project_id=self.project["id"], carry=base)
        self.assertTrue(follow["carried"])
        self.assertFalse(follow["scanned"])
        self.assertEqual(follow["profile"]["layout"], first["profile"]["layout"])
        self.assertEqual(live.plan_world(follow), live.plan_world(first))  # susunan dunia sama persis
        keys = ("role_id", "label", "count", "home_zone")
        self.assertEqual([{k: r[k] for k in keys} for r in follow["profile"]["roles"]],
                         [{k: r[k] for k in keys} for r in first["profile"]["roles"]])
        before, after = first["profile"]["personas"], follow["profile"]["personas"]
        self.assertEqual([(p["name"], p["traits"], p["stubbornness"], p["leaning"]) for p in after],
                         [(p["name"], p["traits"], p["stubbornness"], p["leaning"]) for p in before])
        self.assertTrue(all(p["worry"].startswith("[tiruan]") for p in after))  # ditulis ulang untuk skenario baru
        self.assertTrue(all("engine" in p for p in after))  # angka engine dihitung ulang dari sikap peran baru
        self.assertNotEqual(follow["profile"]["main_question"], first["profile"]["main_question"])

        run(follow, self.db)
        self.assertEqual(projects.get(self.project["id"], self.db)["base"]["from_run"],
                         history.project_runs(self.project["id"], self.db)[-1]["id"])

    def test_worry_rewrite_failure_keeps_the_old_worry(self):
        first = live.compile_plan(PROMPT, Mock(), project_id=self.project["id"])
        run(first, self.db)
        base = projects.get(self.project["id"], self.db)["base"]
        llm = Mock()
        llm.rewrite_worries = mock.Mock(side_effect=RuntimeError("putus"))
        follow = live.compile_plan(FOLLOW_UP, llm, project_id=self.project["id"], carry=base)
        self.assertEqual([p["worry"] for p in follow["profile"]["personas"]], [p["worry"] for p in base["personas"]])
        self.assertTrue(any("tidak ditulis ulang" in c for c in follow["profile_corrections"]))


class ApiCase(unittest.TestCase):
    """API dengan database sementara (proyek dan run di API memakai agora.db sungguhan)."""

    def setUp(self):
        db, connect = temp_db(self), history.connect
        self.db = db
        patcher = mock.patch.object(history, "connect", lambda path=None: connect(db))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = TestClient(app)


@mock.patch("app.config.LLM_MOCK", True)
class ApiTests(ApiCase):
    def test_project_flow(self):
        project = self.client.post("/api/projects", json={"name": "Sawit"}).json()
        response = self.client.post("/api/agents/plan", json={"prompt": PROMPT, "project_id": project["id"], "carry": True})
        self.assertEqual(response.status_code, 422)  # belum ada skenario yang dijalankan
        plan = self.client.post("/api/agents/plan", json={"prompt": PROMPT, "project_id": project["id"]}).json()
        self.assertEqual(plan["project_id"], project["id"])
        run(live.get_plan(plan["plan_id"]), self.db)

        detail = self.client.get(f"/api/projects/{project['id']}").json()
        self.assertEqual(len(detail["runs"]), 1)
        self.assertEqual(detail["project"]["base"]["population"], detail["runs"][0]["population"])
        self.assertNotIn("personas", detail["project"]["base"])  # isi lengkap tidak dikirim ke browser

        response = self.client.post("/api/agents/plan", json={"prompt": FOLLOW_UP,
                                                                "project_id": project["id"], "carry": True})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["carried"])

        self.assertEqual(self.client.patch(f"/api/projects/{project['id']}", json={"name": "Sawit 2"}).json()["name"], "Sawit 2")
        self.assertEqual(self.client.get("/api/projects").json()[0]["runs"], 1)
        self.assertEqual(self.client.delete(f"/api/projects/{project['id']}").status_code, 200)
        self.assertEqual(self.client.get(f"/api/projects/{project['id']}").status_code, 404)
        self.assertEqual(len(self.client.get("/api/projects/none").json()["runs"]), 1)

    def test_bad_requests(self):
        self.assertEqual(self.client.post("/api/agents/plan", json={"prompt": PROMPT, "project_id": 999}).status_code, 404)
        self.assertEqual(self.client.post("/api/agents/plan", json={"prompt": PROMPT, "carry": True}).status_code, 422)
        self.assertEqual(self.client.post("/api/projects", json={"name": "   "}).status_code, 422)
        self.assertEqual(self.client.patch("/api/projects/999", json={"name": "X"}).status_code, 404)
        self.assertEqual(self.client.delete("/api/projects/999").status_code, 404)


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.db = temp_db(self)
        self.project = projects.create("Sawit", self.db)
        self.plan = live.compile_plan(PROMPT, Mock(), project_id=self.project["id"])
        self.live = run(self.plan, self.db)
        self.run_id = history.project_runs(self.project["id"], self.db)[-1]["id"]

    def test_replay_sends_the_same_events_and_report(self):
        replay = list(live.stream_replay(self.run_id, self.db))
        kinds = [chunk.split("event: ")[1].split("\n")[0] for chunk in replay]
        self.assertEqual(kinds[0], "run")
        self.assertEqual(kinds[-1], "done")
        original = [c for c in self.live if "event: sim" in c]
        self.assertEqual([c for c in replay if "event: sim" in c], original)  # event sama persis, urutan sama
        self.assertEqual(replay[-1].split("data: ")[1], [c for c in self.live if "event: done" in c][0].split("data: ")[1])

    def test_stored_run_rebuilds_the_same_world(self):
        stored = live.run_plan(f"riwayat-{self.run_id}", self.db)
        self.assertEqual(stored["world_seed"], live.world_seed(self.plan))
        self.assertEqual(live.plan_world(stored), live.plan_world(self.plan))
        self.assertIsNone(live.run_plan("riwayat-999", self.db))
        self.assertIsNone(live.run_plan("riwayat-x", self.db))
        self.assertIsNone(live.run_plan("rencana-1", self.db))

    def test_unfinished_run_ends_with_failed(self):
        stream = live.stream_agents(PROMPT, 7, Mock(), self.db, live.compile_plan(PROMPT, Mock()))
        for chunk in stream:
            if "event: sim" in chunk:
                break
        stream.close()
        last = history.list_runs(self.db)[0]["id"]
        replay = list(live.stream_replay(last, self.db))
        self.assertIn("event: failed", replay[-1])
        self.assertIn("event: failed", list(live.stream_replay(999, self.db))[0])

    def test_result_for_history(self):
        result = history.run_result(self.run_id, self.db)
        self.assertEqual((result["project_id"], result["status"]), (self.project["id"], "completed"))
        self.assertEqual(result["report"]["history_id"], self.run_id)
        self.assertEqual(len(result["names"]), result["report"]["initial_distribution"]["support"]
                         + result["report"]["initial_distribution"]["neutral"] + result["report"]["initial_distribution"]["oppose"])
        self.assertIsNone(history.run_result(999, self.db))


@mock.patch("app.config.LLM_MOCK", True)
class CarryFromOtherProjectTests(ApiCase):
    def test_people_and_place_from_another_project(self):
        donor = self.client.post("/api/projects", json={"name": "Sawit"}).json()
        plan = self.client.post("/api/agents/plan", json={"prompt": PROMPT, "project_id": donor["id"]}).json()
        run(live.get_plan(plan["plan_id"]), self.db)
        other = self.client.post("/api/projects", json={"name": "Desa lain"}).json()
        response = self.client.post("/api/agents/plan", json={"prompt": FOLLOW_UP, "project_id": other["id"], "carry_from": donor["id"]})
        self.assertEqual(response.status_code, 200)
        borrowed = response.json()
        self.assertTrue(borrowed["carried"])
        self.assertEqual(borrowed["project_id"], other["id"])
        self.assertEqual([p["name"] for p in borrowed["profile"]["personas"]], [p["name"] for p in plan["profile"]["personas"]])
        self.assertEqual(self.client.post("/api/agents/plan", json={"prompt": FOLLOW_UP, "carry_from": 999}).status_code, 404)
        empty = self.client.post("/api/projects", json={"name": "Kosong"}).json()
        self.assertEqual(self.client.post("/api/agents/plan", json={"prompt": FOLLOW_UP, "carry_from": empty["id"]}).status_code, 422)

    def test_world_and_result_endpoints(self):
        plan = self.client.post("/api/agents/plan", json={"prompt": PROMPT}).json()
        run(live.get_plan(plan["plan_id"]), self.db)
        run_id = history.list_runs(self.db)[0]["id"]
        self.assertEqual(self.client.get(f"/api/agents/world/riwayat-{run_id}").json(), live.plan_world(live.get_plan(plan["plan_id"])))
        self.assertEqual(self.client.get(f"/api/agents/runs/{run_id}/result").json()["report"]["history_id"], run_id)
        self.assertEqual(self.client.get("/api/agents/runs/999/result").status_code, 404)
        replay = self.client.get(f"/api/agents/runs/{run_id}/replay").text
        self.assertIn("event: done", replay)
        saved = self.client.post("/api/places", json={"plan_id": f"riwayat-{run_id}"})
        self.assertEqual(saved.status_code, 200)  # tempat bisa disimpan dari run lama


if __name__ == "__main__":
    unittest.main()
