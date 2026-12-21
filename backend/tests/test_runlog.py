import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from app import history, runlog
from app.live import stream_agents
from app.llm import Mock
from app.main import app

PROMPT = "Bagaimana jika motor dilarang masuk kampus?"


class Clumsy(Mock):
    """Mock yang sesekali gagal (LLM_ERROR) dan sesekali memilih target asing (ACTION_REJECTED)."""

    def decide(self, context: dict) -> dict:
        name = context["self"]["name"]
        if context["round"] == 2 and name.startswith(("A", "B")):
            raise RuntimeError("kuota habis")
        if context["round"] == 3 and name.startswith(("C", "D")):
            return {"action": "speak", "target_id": "agent_99", "speech": "Halo orang asing.", "emotion": "tenang",
                    "reason_summary": "Mencoba bicara.", "expressed_stance": "neutral"}
        return super().decide(context)


def history_id(chunks: list[str]) -> int:
    run = next(c for c in chunks if c.startswith("event: run"))
    return json.loads(run.split("data: ", 1)[1])["history_id"]


class LogTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "runs.db"

    def test_every_event_becomes_a_readable_entry(self):
        run_id = history_id(list(stream_agents(PROMPT, 42, Clumsy(), self.db)))
        record = history.get_run(run_id, self.db)
        log = runlog.build_log(run_id, self.db)
        entries = [e for r in log["rounds"] for e in r["entries"]]
        self.assertEqual([e["seq"] for e in entries], [e["sequence_no"] for e in record["events"]])
        self.assertEqual(log["run"]["status"], "completed")
        self.assertEqual(log["run"]["prompt"], PROMPT)
        self.assertEqual(log["run"]["main_question"], record["profile"]["main_question"])
        self.assertEqual(sum(log["counts"].values()), len(entries))
        for kind in ("announcement", "discussion", "stance", "rejected", "error"):
            self.assertGreater(log["counts"][kind], 0, kind)

        names = {a["agent_id"]: a["display_name"] for a in record["agents"]}
        arguments = {a["argument_id"]: a["summary"] for a in record["profile"]["arguments"]}
        for event, entry in zip(record["events"], entries):
            with self.subTest(seq=entry["seq"], kind=entry["kind"]):
                if entry["kind"] == "discussion":
                    self.assertEqual(entry["actor"]["name"], names[event["actor_ids"][0]])
                    self.assertEqual(entry["target"]["name"], names[event["target_ids"][0]])
                    self.assertEqual(entry["text"], event["payload"]["dialogue"])
                    self.assertEqual(entry["argument"], arguments.get(event["payload"]["argument_id"]))
                    self.assertEqual(entry["mismatch"], event["payload"]["internal_stance"] != event["payload"]["expressed_stance"])
                elif entry["kind"] == "stance":
                    (agent_id, patch), = event["state_patch"].items()
                    change = entry["changes"][0]
                    self.assertEqual((change["agent"]["name"], change["before"], change["after"]),
                                     (names[agent_id], patch["stance_before"], patch["stance_after"]))
                    self.assertTrue(entry["influences"])
                    self.assertEqual(entry["calculation"]["result"], patch["stance_after"])  # hitungan log = engine
                    self.assertTrue(all(i["agent"]["name"] in names.values() for i in entry["influences"]))
                elif entry["kind"] == "rejected":
                    self.assertIn("agent_99", entry["text"])
                    self.assertEqual(entry["attempt"]["speech"], "Halo orang asing.")
                elif entry["kind"] == "error":
                    self.assertIn("kuota habis", entry["text"])

    def test_unfinished_run_is_readable_up_to_its_last_event(self):
        stream = stream_agents(PROMPT, 42, Mock(), self.db)
        chunks = []
        while "event: sim" not in (chunks[-1] if chunks else ""):
            chunks.append(next(stream))
        stream.close()
        log = runlog.build_log(history_id(chunks), self.db)
        self.assertTrue(log["run"]["status"].startswith("failed"))
        self.assertTrue(log["rounds"][0]["entries"])

    def test_unknown_run(self):
        self.assertIsNone(runlog.build_log(12345, self.db))
        connect = history.connect
        with mock.patch.object(history, "connect", lambda path=None: connect(self.db)):
            self.assertEqual(TestClient(app).get("/api/agents/runs/12345/log").status_code, 404)


if __name__ == "__main__":
    unittest.main()
