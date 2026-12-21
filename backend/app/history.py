"""Riwayat run engine agen di SQLite: event disimpan satu per satu selama run, rekaman lengkap di akhir.

Rekaman lengkap memuat skenario, seed, state awal dan per ronde (opini, emosi, memori), relasi sosial,
semua event (ucapan, tindakan, keputusan yang ditolak, perubahan opini), dan laporan.
"""

import json
import sqlite3
import time
from pathlib import Path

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
    """)
    return db


class RunLog:
    def __init__(self, prompt: str, seed: int, llm: str, setup: dict, path: Path = DB_PATH):
        self.db = connect(path)
        with self.db:
            self.id = self.db.execute(
                "INSERT INTO runs (created_at, prompt, seed, llm, status, setup) VALUES (?, ?, ?, ?, 'running', ?)",
                (time.time(), prompt, seed, llm, json.dumps(setup, ensure_ascii=False)),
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
