"""Stream live untuk demo: engine mengirim event lewat Server-Sent Events begitu dicatat."""

import json
import re
from collections.abc import Iterator
from pathlib import Path

from . import config
from .agents import iter_agents
from .dialogue import make_writer
from .engine import casting, iter_simulate
from . import history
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


def unsupported_numbers(text: str, facts: dict) -> list[str]:
    """Angka di penjelasan LLM yang tidak ada di data engine (dibandingkan juga dalam bentuk persen)."""
    allowed = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", json.dumps(facts))]
    allowed += [a * 100 for a in allowed]
    found = re.findall(r"-?\d+(?:[.,]\d+)?", text)
    return [n for n in found if not any(abs(abs(float(n.replace(",", "."))) - abs(a)) < 0.051 for a in allowed)]


def stream_agents(prompt: str, seed: int, llm, db_path=None) -> Iterator[str]:
    """Engine agen: `status`, `run`, `sim` per event, `done`; atau `failed` bila LLM tidak bisa dipakai.

    Setiap event disimpan ke SQLite (`history`) begitu terjadi; rekaman lengkap disimpan di akhir.
    shortcut: stream yang putus tidak bisa disambung ulang (run baru memanggil LLM lagi); hasil yang sudah
    tersimpan tetap bisa dibaca lewat /api/agents/runs. Tambahkan resume bila run jadi panjang.
    """
    try:
        yield sse("status", {"text": "Menyusun skenario dari prompt..."})
        profile, corrections = llm.compile_scenario(prompt)
    except LLMUnavailable as error:
        yield sse("failed", {"text": str(error)})
        return
    setup = {
        "mode": "agents", "llm": llm.name, "seed": seed, "profile": profile,
        "profile_corrections": corrections, "agents": casting(profile, seed),
    }
    log = history.RunLog(prompt, seed, llm.name, setup, db_path or history.DB_PATH)
    yield sse("run", setup | {"history_id": log.id})
    stream = iter_agents(profile, seed, llm)
    try:
        while True:
            try:
                item = next(stream)
            except StopIteration as finished:
                recording = finished.value
                break
            if "status" in item:
                yield sse("status", {"text": item["status"]})
            else:
                log.event(item)
                yield sse("sim", item, item["sequence_no"])
    except BaseException as error:  # termasuk browser menutup stream (GeneratorExit): tandai run tidak selesai
        log.fail(type(error).__name__)
        raise
    report = recording["report"]
    report["llm_error_count"] = recording["llm_error_count"]
    yield sse("status", {"text": "Menyusun penjelasan laporan..."})
    try:
        facts = {k: report[k] for k in (
            "main_question", "initial_distribution", "final_distribution", "final_percentages",
            "distribution_change", "final_variance", "action_counts")} | {
            "population": sum(report["final_distribution"].values()), "rounds": len(report["average_by_round"]) - 1,
            "average_opinion_level_by_round": report["average_by_round"],
            "average_opinion_change_total": round(report["average_by_round"][-1] - report["average_by_round"][0], 3),
            "agents_changed_opinion": len(report["opinion_changes"]),
            "agents_changed_group": sum(c["label_before"] != c["label_after"] for c in report["opinion_changes"]),
            "largest_changes": report["opinion_changes"][:3],
        }
        report["narrative"] = llm.explain(facts)
        report["narrative_unsupported_numbers"] = unsupported_numbers(report["narrative"], facts)
    except Exception as error:  # noqa: BLE001 - laporan angka tetap dikirim; kegagalan ditampilkan
        report["narrative_error"] = f"Penjelasan AI gagal: {type(error).__name__}"
    report["history_id"] = log.id
    log.finish(recording)
    yield sse("done", {"report": report, "metrics": recording["metrics"]})
