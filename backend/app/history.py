"""Riwayat run engine agen di SQLite: event disimpan satu per satu selama run, rekaman lengkap di akhir.

Rekaman lengkap memuat skenario, seed, state awal dan per ronde (opini, emosi, memori), relasi sosial,
semua event (ucapan, tindakan, keputusan yang ditolak, perubahan opini), dan laporan.
"""

import json
import sqlite3
import time
from pathlib import Path

from .scene import place_name

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "agora.db"


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, check_same_thread=False)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at REAL NOT NULL,
            prompt TEXT NOT NULL,
            seed INTEGER NOT NULL,
            llm TEXT NOT NULL,
            status TEXT NOT NULL,
            setup TEXT NOT NULL,
            recording TEXT
        );
        CREATE TABLE IF NOT EXISTS events (
            run_id INTEGER NOT NULL REFERENCES runs(id),
            sequence_no INTEGER NOT NULL,
            type TEXT NOT NULL,
            event TEXT NOT NULL,
            PRIMARY KEY (run_id, sequence_no)
        );
        CREATE TABLE IF NOT EXISTS characters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at REAL NOT NULL,
            name TEXT NOT NULL,
            source_role TEXT NOT NULL,
            data TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS places (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at REAL NOT NULL,
            name TEXT NOT NULL,
            data TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL,
            name TEXT NOT NULL,
            base TEXT
        );
    """)
    # Database lama: kolom proyek ditambahkan ke runs; run lama tanpa proyek (NULL).
    if "project_id" not in {row[1] for row in db.execute("PRAGMA table_info(runs)")}:
        with db:
            db.execute("ALTER TABLE runs ADD COLUMN project_id INTEGER")
    return db


class RunLog:
    def __init__(self, prompt: str, seed: int, llm: str, setup: dict, path: Path = DB_PATH, project_id: int | None = None):
        self.db = connect(path)
        with self.db:
            self.id = self.db.execute(
                "INSERT INTO runs (created_at, prompt, seed, llm, status, setup, project_id) "
                "VALUES (?, ?, ?, ?, 'running', ?, ?)",
                (time.time(), prompt, seed, llm, json.dumps(setup, ensure_ascii=False), project_id),
            ).lastrowid

    def event(self, event: dict):
        with self.db:
            self.db.execute("INSERT INTO events VALUES (?, ?, ?, ?)",
                            (self.id, event["sequence_no"], event["type"], json.dumps(event, ensure_ascii=False)))

    def finish(self, recording: dict):
        with self.db:
            self.db.execute("UPDATE runs SET status = 'completed', recording = ? WHERE id = ?",
                            (json.dumps(recording, ensure_ascii=False), self.id))
        self.db.close()

    def fail(self, reason: str):
        with self.db:
            self.db.execute("UPDATE runs SET status = ? WHERE id = ?", (f"failed: {reason}"[:300], self.id))
        self.db.close()


def list_runs(path: Path = DB_PATH) -> list[dict]:
    db = connect(path)
    rows = db.execute("SELECT id, created_at, prompt, seed, llm, status FROM runs ORDER BY id DESC LIMIT 100").fetchall()
    db.close()
    return [dict(zip(("id", "created_at", "prompt", "seed", "llm", "status"), row)) for row in rows]


def project_runs(project_id: int | None, path: Path = DB_PATH) -> list[dict]:
    """Run satu proyek (None: run tanpa proyek), lama ke baru, dengan ringkasan hasil untuk riwayat percakapan."""
    db = connect(path)
    rows = db.execute(
        "SELECT id, created_at, prompt, seed, llm, status, setup, recording FROM runs WHERE project_id IS ? ORDER BY id",
        (project_id,)).fetchall()
    db.close()
    result = []
    for run_id, created_at, prompt, seed, llm, status, setup, recording in rows:
        profile = json.loads(setup).get("profile", {})
        item = {"id": run_id, "created_at": created_at, "prompt": prompt, "seed": seed, "llm": llm, "status": status,
                "main_question": profile.get("main_question"), "place": place_name(profile),
                "population": sum(role.get("count", 0) for role in profile.get("roles", []))}
        if recording:
            report = json.loads(recording).get("report", {})
            item |= {key: report.get(key) for key in ("initial_distribution", "final_distribution", "narrative")}
        result.append(item)
    return result


def run_setup(run_id: int, path: Path = DB_PATH) -> tuple[str, dict] | None:
    """Status dan setup satu run (profil, persona, agen, seed dunia), tanpa event; None bila tidak ada."""
    db = connect(path)
    row = db.execute("SELECT status, setup FROM runs WHERE id = ?", (run_id,)).fetchone()
    db.close()
    return (row[0], json.loads(row[1])) if row else None


def run_result(run_id: int, path: Path = DB_PATH) -> dict | None:
    """Hasil satu run untuk dibuka lagi dari riwayat: laporan, nama agen, dan tempatnya, tanpa event dan snapshot."""
    db = connect(path)
    row = db.execute("SELECT id, created_at, prompt, seed, llm, status, setup, recording, project_id FROM runs WHERE id = ?",
                     (run_id,)).fetchone()
    db.close()
    if row is None:
        return None
    run_id, created_at, prompt, seed, llm, status, setup, recording, project_id = row
    setup = json.loads(setup)
    profile = setup.get("profile", {})
    return {
        "id": run_id, "created_at": created_at, "prompt": prompt, "seed": seed, "llm": llm, "status": status,
        "project_id": project_id, "setting": profile.get("setting"),
        "place": place_name(profile),
        "main_question": profile.get("main_question"),
        "names": {a["agent_id"]: a["display_name"] for a in setup.get("agents", [])},
        "people": [{"name": a["display_name"], "role": a["role_label"]} for a in setup.get("agents", [])],
        "report": json.loads(recording).get("report") if recording else None,
    }


def run_meta(run_id: int, path: Path = DB_PATH) -> dict | None:
    """Baris tabel runs tanpa rekamannya: prompt, waktu, seed, LLM, dan status."""
    db = connect(path)
    row = db.execute("SELECT id, created_at, prompt, seed, llm, status FROM runs WHERE id = ?", (run_id,)).fetchone()
    db.close()
    return dict(zip(("id", "created_at", "prompt", "seed", "llm", "status"), row)) if row else None


def get_run(run_id: int, path: Path = DB_PATH) -> dict | None:
    """Rekaman lengkap bila run selesai; bila belum, setup ditambah event yang sudah tersimpan."""
    db = connect(path)
    row = db.execute("SELECT status, setup, recording FROM runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        db.close()
        return None
    status, setup, recording = row
    if recording:
        db.close()
        return json.loads(recording) | {"history_status": status}
    events = [json.loads(e) for (e,) in db.execute("SELECT event FROM events WHERE run_id = ? ORDER BY sequence_no", (run_id,))]
    db.close()
    return json.loads(setup) | {"events": events, "history_status": status}
