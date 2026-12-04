"""Stream live untuk demo: engine mengirim event lewat Server-Sent Events begitu dicatat."""

import json
from collections.abc import Iterator
from pathlib import Path

from . import config
from .dialogue import make_writer
from .engine import casting, iter_simulate
from .population import validate_profile

PROFILE_DIR = config.ROOT_DIR / "backend" / "examples"
MAX_SEED = 2**31 - 1


def demo_profiles() -> dict[str, Path]:
    """Profil contoh yang boleh dipilih dari browser, berdasarkan nama file tanpa .json."""
    return {path.stem: path for path in sorted(PROFILE_DIR.glob("*.json"))}


def sse(kind: str, data: dict, event_id: int | None = None) -> str:
    head = f"id: {event_id}\n" if event_id is not None else ""
    return f"{head}event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def stream_run(profile: dict, seed: int, after: int = 0) -> Iterator[str]:
    """`run` (profil + 50 agen), lalu satu `sim` per event, lalu `done` (laporan).

    `after` adalah sequence_no terakhir yang sudah diterima browser (Last-Event-ID).
    shortcut: sambung ulang menghitung ulang run dengan seed yang sama lalu melewati event
    lama; ganti dengan membaca event tersimpan begitu SQLite dibuat.
    """
    validated, corrections = validate_profile(profile)
    yield sse("run", {
        "mode": "live", "seed": seed, "profile": validated,
        "profile_corrections": corrections, "agents": casting(profile, seed),
    })
    stream = iter_simulate(profile, seed, make_writer(profile, seed))
    while True:
        try:
            event = next(stream)
        except StopIteration as finished:
            recording = finished.value
            break
        if event["sequence_no"] > after:
            yield sse("sim", event, event["sequence_no"])
    yield sse("done", {"report": recording["report"], "metrics": recording["metrics"]})
