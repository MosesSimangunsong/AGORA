import unittest
from unittest import mock

from fastapi.testclient import TestClient

from app import compare, history, live, projects
from app.llm import Mock
from app.main import app
from app.population import stance_label
from tests.test_places import temp_db
from tests.test_projects import FOLLOW_UP, PROMPT, run


def two_runs(db) -> list[int]:
    """Skenario dan lanjutannya dengan orang dan tempat yang sama, di satu proyek."""
    project = projects.create("Sawit", db)
    run(live.compile_plan(PROMPT, Mock(), project_id=project["id"]), db)
    base = projects.get(project["id"], db)["base"]
    run(live.compile_plan(FOLLOW_UP, Mock(), project_id=project["id"], carry=base), db)
    return [r["id"] for r in history.project_runs(project["id"], db)]


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.db = temp_db(self)
        self.ids = two_runs(self.db)

    def test_same_people_are_compared_person_by_person(self):
        result = compare.build_compare(self.ids, self.db)
        self.assertTrue(result["same_people"])
        self.assertEqual([r["id"] for r in result["runs"]], self.ids)
        population = result["runs"][0]["population"]
        self.assertEqual(len(result["people"]), population)
        for column in result["runs"]:
            self.assertEqual(sum(column["final_distribution"].values()), population)
        # Sebaran akhir dari laporan sama dengan label sikap akhir tiap orang.
        for index, column in enumerate(result["runs"]):
            labels = [p["runs"][index]["label_end"] for p in result["people"]]
            self.assertEqual({k: labels.count(k) for k in ("support", "neutral", "oppose")}, column["final_distribution"])
        for person in result["people"]:
            ends = {r["label_end"] for r in person["runs"]}
            self.assertEqual(person["differs"], len(ends) > 1)
            for item in person["runs"]:
                self.assertEqual(item["label_end"], stance_label(item["end"]))
                self.assertLessEqual(len(item["influencers"]), compare.TOP_INFLUENCERS)
        self.assertEqual(result["differing"], sum(p["differs"] for p in result["people"]))

    def test_bad_selection(self):
        with self.assertRaisesRegex(ValueError, "2 sampai 3"):
            compare.build_compare(self.ids[:1], self.db)
        with self.assertRaisesRegex(ValueError, "2 sampai 3"):
            compare.build_compare([self.ids[0], self.ids[0]], self.db)  # run yang sama dua kali
        with self.assertRaises(LookupError):
            compare.build_compare([self.ids[0], 999], self.db)

    def test_unfinished_run_cannot_be_compared(self):
        stream = live.stream_agents(PROMPT, 7, Mock(), self.db, live.compile_plan(PROMPT, Mock()))
        next(stream)
        next(stream)
        stream.close()
        unfinished = history.list_runs(self.db)[0]["id"]
        with self.assertRaisesRegex(ValueError, "belum selesai"):
            compare.build_compare([self.ids[0], unfinished], self.db)

    def test_different_people_only_shared_names(self):
        run(live.compile_plan("Ruang rapat wajib bebas laptop", Mock()), self.db)  # orang baru, bukan lanjutan
        fresh = history.list_runs(self.db)[0]["id"]
        result = compare.build_compare([self.ids[0], fresh], self.db)
        names = [{a["display_name"] for a in history.get_run(i, self.db)["agents"]} for i in (self.ids[0], fresh)]
        self.assertEqual(result["same_people"], names[0] == names[1])
        self.assertEqual({p["name"] for p in result["people"]}, names[0] & names[1])

    def test_facts_for_ai(self):
        facts = compare.facts_for_ai(compare.build_compare(self.ids, self.db))
        self.assertEqual([s["nomor"] for s in facts["skenario"]], [1, 2])
        text = Mock().compare(facts)
        self.assertEqual(live.unsupported_numbers(text, facts), [])


@mock.patch("app.config.LLM_MOCK", True)
class ApiTests(unittest.TestCase):
    def setUp(self):
        db, connect = temp_db(self), history.connect
        patcher = mock.patch.object(history, "connect", lambda path=None: connect(db))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.ids = two_runs(db)
        self.client = TestClient(app)

    def test_endpoints(self):
        runs = ",".join(map(str, self.ids))
        response = self.client.get(f"/api/agents/compare?runs={runs}")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["same_people"])
        explained = self.client.get(f"/api/agents/compare/explain?runs={runs}").json()
        self.assertTrue(explained["text"].startswith("[tiruan]"))
        self.assertEqual(explained["unsupported_numbers"], [])
        self.assertEqual(self.client.get("/api/agents/compare?runs=1,x").status_code, 422)
        self.assertEqual(self.client.get(f"/api/agents/compare?runs={self.ids[0]}").status_code, 422)
        self.assertEqual(self.client.get(f"/api/agents/compare?runs={self.ids[0]},999").status_code, 404)


if __name__ == "__main__":
    unittest.main()
