"""Pustaka karakter di SQLite (tabel `characters` di agora.db): watak yang disimpan dari persona atau diunggah
sebagai .md, untuk dipakai ulang di skenario lain tanpa membuat persona baru."""

import json
import time
from pathlib import Path

from . import history
from .personas import clean_character

SOURCE_ROLE_CHARS = 60
COLUMNS = "id, created_at, source_role, data"


def _row(row) -> dict:
    character_id, created_at, source_role, data = row
    return {"id": character_id, "created_at": created_at, "source_role": source_role, **json.loads(data)}


def save(raw: dict, source_role: str, path: Path = history.DB_PATH) -> tuple[dict, list[str]]:
    """Simpan karakter; karakter yang sama (nama dan latar sama) tidak disimpan dua kali."""
    character, corrections = clean_character(raw)
    source_role = (source_role or "").strip()[:SOURCE_ROLE_CHARS] or "-"
    db = history.connect(path)
    try:
        for row in db.execute(f"SELECT {COLUMNS} FROM characters WHERE name = ?", (character["name"],)):
            existing = _row(row)
            if existing["background"] == character["background"]:
                return existing, corrections
        with db:
            character_id = db.execute(
                "INSERT INTO characters (created_at, name, source_role, data) VALUES (?, ?, ?, ?)",
                (time.time(), character["name"], source_role, json.dumps(character, ensure_ascii=False)),
            ).lastrowid
    finally:
        db.close()
    return get(character_id, path), corrections


def list_all(path: Path = history.DB_PATH) -> list[dict]:
    db = history.connect(path)
    rows = db.execute(f"SELECT {COLUMNS} FROM characters ORDER BY name, id").fetchall()
    db.close()
    return [_row(row) for row in rows]


def get(character_id: int, path: Path = history.DB_PATH) -> dict | None:
    db = history.connect(path)
    row = db.execute(f"SELECT {COLUMNS} FROM characters WHERE id = ?", (character_id,)).fetchone()
    db.close()
    return _row(row) if row else None


def delete(character_id: int, path: Path = history.DB_PATH) -> bool:
    db = history.connect(path)
    with db:
        deleted = db.execute("DELETE FROM characters WHERE id = ?", (character_id,)).rowcount
    db.close()
    return deleted > 0
