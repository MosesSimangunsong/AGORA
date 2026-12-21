"""Proyek: satu percakapan berisi beberapa skenario, seperti satu chat. Disimpan di tabel `projects` di agora.db.

Setiap run tahu proyeknya (`runs.project_id`). `base` adalah orang dan tempat dari skenario terakhir yang dijalankan
di proyek ini; skenario lanjutan memakainya lagi supaya hasilnya bisa dibandingkan (opini mulai dari awal lagi).
"""

import json
import time
from pathlib import Path

from . import history, places
from .scene import place_name

NAME_CHARS = 80
COLUMNS = "id, created_at, updated_at, name, base"
# Bagian peran yang tetap di skenario lanjutan; dampak dan bobot kepentingan disusun ulang untuk prompt barunya.
FIXED_ROLE_FIELDS = ("role_id", "label", "count", "home_zone", "appearance", "speech_style")


def _row(row) -> dict:
    project_id, created_at, updated_at, name, base = row
    return {"id": project_id, "created_at": created_at, "updated_at": updated_at, "name": name,
            "base": json.loads(base) if base else None}


def _name(name: str) -> str:
    name = " ".join(str(name or "").split())[:NAME_CHARS]
    if not name:
        raise ValueError("Nama proyek tidak boleh kosong.")
    return name


def create(name: str, path: Path = history.DB_PATH) -> dict:
    name, now = _name(name), time.time()  # nama dicek sebelum database dibuka
    db = history.connect(path)
    with db:
        project_id = db.execute("INSERT INTO projects (created_at, updated_at, name) VALUES (?, ?, ?)",
                                (now, now, name)).lastrowid
    db.close()
    return get(project_id, path)


def get(project_id: int, path: Path = history.DB_PATH) -> dict | None:
    db = history.connect(path)
    row = db.execute(f"SELECT {COLUMNS} FROM projects WHERE id = ?", (project_id,)).fetchone()
    db.close()
    return _row(row) if row else None


def list_all(path: Path = history.DB_PATH) -> list[dict]:
    """Proyek terbaru dipakai dulu, dengan jumlah skenario yang pernah dijalankan; `base` diringkas."""
    db = history.connect(path)
    rows = db.execute(f"SELECT {COLUMNS} FROM projects ORDER BY updated_at DESC, id DESC").fetchall()
    counts = dict(db.execute("SELECT project_id, COUNT(*) FROM runs WHERE project_id IS NOT NULL GROUP BY project_id"))
    loose = db.execute("SELECT COUNT(*) FROM runs WHERE project_id IS NULL").fetchone()[0]
    db.close()
    saved = places.list_all(path)
    projects = [summary(_row(row), saved) | {"runs": counts.get(row[0], 0)} for row in rows]
    return projects + ([{"id": None, "name": "Tanpa proyek", "runs": loose, "base": None}] if loose else [])


def saved_place_id(base: dict, saved: list[dict]) -> int | None:
    """Tempat tersimpan yang sama persis dengan tempat terakhir proyek (denah dan seed), supaya pilihan tempat di
    browser tidak menampilkan tempat yang sama dua kali."""
    if base.get("layout") is None:
        return None
    return next((p["id"] for p in saved if p["layout"] == base["layout"] and p["world_seed"] == base.get("world_seed")), None)


def summary(project: dict, saved: list[dict] = ()) -> dict:
    """Proyek tanpa isi lengkap `base` (denah dan persona), cukup untuk daftar dan judul. `saved`: pustaka tempat,
    untuk `place_id` (tempat tersimpan yang sama dengan tempat terakhirnya)."""
    base = project.get("base")
    return project | {"base": None if base is None else {
        "place": base.get("place"), "population": base.get("population"), "from_run": base.get("from_run"),
        "place_id": saved_place_id(base, list(saved)),
        "roles": [{"label": r["label"], "count": r["count"]} for r in base.get("roles", [])],
    }}


def rename(project_id: int, name: str, path: Path = history.DB_PATH) -> dict | None:
    name = _name(name)
    db = history.connect(path)
    with db:
        changed = db.execute("UPDATE projects SET name = ?, updated_at = ? WHERE id = ?",
                             (name, time.time(), project_id)).rowcount
    db.close()
    return get(project_id, path) if changed else None


def delete(project_id: int, path: Path = history.DB_PATH) -> bool:
    """Hapus proyek; run-nya tidak ikut terhapus, hanya pindah ke "tanpa proyek"."""
    db = history.connect(path)
    with db:
        db.execute("UPDATE runs SET project_id = NULL WHERE project_id = ?", (project_id,))
        deleted = db.execute("DELETE FROM projects WHERE id = ?", (project_id,)).rowcount
    db.close()
    return deleted > 0


def base_of(plan: dict, world_seed: int | None, run_id: int) -> dict:
    """Orang dan tempat sebuah plan yang dijalankan, untuk skenario lanjutan di proyek yang sama.

    Map prosedural menyimpan denah dan seed dunianya; map Blender bawaan cukup id `setting`-nya.
    """
    profile = plan["profile"]
    return {
        "setting": profile["setting"], "layout": profile.get("layout"), "world_seed": world_seed,
        "place": place_name(profile),
        "population": sum(role["count"] for role in profile["roles"]),
        "roles": [{key: role[key] for key in FIXED_ROLE_FIELDS if key in role} for role in profile["roles"]],
        "personas": [{k: v for k, v in persona.items() if k != "engine"} for persona in profile.get("personas", [])],
        "from_run": run_id,
    }


def set_base(project_id: int, base: dict, path: Path = history.DB_PATH) -> None:
    db = history.connect(path)
    with db:
        db.execute("UPDATE projects SET base = ?, updated_at = ? WHERE id = ?",
                   (json.dumps(base, ensure_ascii=False), time.time(), project_id))
    db.close()
