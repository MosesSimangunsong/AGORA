"""Stream live untuk demo: engine mengirim event lewat Server-Sent Events begitu dicatat."""

import json
from collections.abc import Iterator
from pathlib import Path

from . import config
from .agents import iter_agents
from .dialogue import make_writer
from .engine import casting, iter_simulate
from .llm import LLMUnavailable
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


def stream_agents(prompt: str, seed: int, llm) -> Iterator[str]:
    """Engine agen: `status`, `run`, `sim` per event, `done`; atau `failed` bila LLM tidak bisa dipakai.

    shortcut: tidak bisa disambung ulang (setiap run memanggil LLM lagi) dan belum disimpan ke SQLite;
    browser menutup stream saat koneksi putus. Tambahkan penyimpanan run sebelum dipakai banyak orang.
    """
    try:
        yield sse("status", {"text": "Menyusun skenario dari prompt..."})
        profile, corrections = llm.compile_scenario(prompt)
    except LLMUnavailable as error:
        yield sse("failed", {"text": str(error)})
        return
    yield sse("run", {
        "mode": "agents", "llm": type(llm).__name__.lower(), "seed": seed, "profile": profile,
        "profile_corrections": corrections, "agents": casting(profile, seed),
    })
    stream = iter_agents(profile, seed, llm)
    while True:
        try:
            item = next(stream)
        except StopIteration as finished:
            recording = finished.value
            break
        if "status" in item:
            yield sse("status", {"text": item["status"]})
        else:
            yield sse("sim", item, item["sequence_no"])
    report = recording["report"]
    report["llm_error_count"] = recording["llm_error_count"]
    yield sse("status", {"text": "Menyusun penjelasan laporan..."})
    try:
        report["narrative"] = llm.explain({k: report[k] for k in (
            "main_question", "initial_distribution", "final_distribution", "final_percentages",
            "distribution_change", "final_variance")} | {"average_by_round": [m["average_stance"] for m in recording["metrics"]]})
    except Exception as error:  # noqa: BLE001 - laporan angka tetap dikirim; kegagalan ditampilkan
        report["narrative_error"] = f"Penjelasan AI gagal: {type(error).__name__}"
    yield sse("done", {"report": report, "metrics": recording["metrics"]})
