"""Pustaka tempat di SQLite (tabel `places` di agora.db): denah hasil rancangan AI atau scan foto yang disimpan,
untuk dipakai ulang di skenario lain tanpa merancang tempatnya lagi.

`world_seed` menyimpan seed pengisi denah, jadi susunan bendanya sama persis seperti saat disimpan (untuk jumlah agen
yang sama; ruangan ikut mengecil atau membesar bila jumlah agennya berbeda). Denah dari scan yang belum pernah
dijalankan tidak punya seed: susunannya baru dibuat saat dipakai.
"""

import json
import time
from pathlib import Path

from . import history
from .world import validate_layout

NAME_CHARS = 60
SOURCES = ("ai", "scan")
COLUMNS = "id, created_at, name, data"


def _row(row) -> dict:
    place_id, created_at, name, data = row
    return {"id": place_id, "created_at": created_at, "name": name, **json.loads(data)}


def save(raw_layout: dict, world_seed: int | None, source: str, name: str = "", population: int | None = None,
         path: Path = history.DB_PATH) -> tuple[dict, list[str]]:
    """Simpan denah; denah dan seed yang sama tidak disimpan dua kali. Denah tidak valid -> ValueError.

    `population`: jumlah agen saat tempat ini disimpan; susunannya sama persis bila dipakai dengan jumlah yang sama.
    """
    layout, corrections = validate_layout(raw_layout)
    if source not in SOURCES:
        raise ValueError(f"Asal tempat harus salah satu dari {', '.join(SOURCES)}.")
    name = (name or "").strip()[:NAME_CHARS] or layout["name"]
    data = {"layout": layout, "world_seed": world_seed, "source": source, "population": population}
    db = history.connect(path)
    try:
        for row in db.execute(f"SELECT {COLUMNS} FROM places"):
            existing = _row(row)
            if existing["layout"] == layout and existing["world_seed"] == world_seed:
                return existing, corrections
        with db:
            place_id = db.execute(
                "INSERT INTO places (created_at, name, data) VALUES (?, ?, ?)",
                (time.time(), name, json.dumps(data, ensure_ascii=False)),
            ).lastrowid
    finally:
        db.close()
    return get(place_id, path), corrections


def list_all(path: Path = history.DB_PATH) -> list[dict]:
    db = history.connect(path)
    rows = db.execute(f"SELECT {COLUMNS} FROM places ORDER BY created_at DESC, id DESC").fetchall()
    db.close()
    return [_row(row) for row in rows]


def get(place_id: int, path: Path = history.DB_PATH) -> dict | None:
    db = history.connect(path)
    row = db.execute(f"SELECT {COLUMNS} FROM places WHERE id = ?", (place_id,)).fetchone()
    db.close()
    return _row(row) if row else None


def delete(place_id: int, path: Path = history.DB_PATH) -> bool:
    db = history.connect(path)
    with db:
        deleted = db.execute("DELETE FROM places WHERE id = ?", (place_id,)).rowcount
    db.close()
    return deleted > 0
