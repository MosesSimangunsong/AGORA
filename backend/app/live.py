"""Stream live untuk demo: engine mengirim event lewat Server-Sent Events begitu dicatat."""

import json
import re
import secrets
from collections import OrderedDict
from collections.abc import Iterator
from pathlib import Path

from . import config
from .agents import iter_agents
from .dialogue import make_writer
from .engine import casting, iter_simulate
from . import history, projects
from .llm import LLMUnavailable
from .personas import build_personas, carry_personas, cast_persona
from .population import NAMES, population_of, validate_profile
from .scene import PROCEDURAL, place_name
from .world import build_world

PROFILE_DIR = config.ROOT_DIR / "backend" / "examples"
MAX_SEED = 2**31 - 1
# Scene plan yang sudah disusun LLM, menunggu stream-nya dibuka (setelah browser memuat map yang dipilih).
# shortcut: disimpan di memori proses, jadi hilang bila backend di-restart; pindahkan ke SQLite bila perlu.
PLAN_LIMIT = 32
_plans: OrderedDict[str, dict] = OrderedDict()


def compile_plan(prompt: str, llm, image: str | None = None, layout: dict | None = None,
                 agents: int | None = None, agents_hint: int | None = None, world_seed: int | None = None,
                 project_id: int | None = None, carry: dict | None = None) -> dict:
    """Prompt (dan foto tempat opsional) -> profil + scene plan (satu panggilan LLM). Dipakai ulang lewat `plan_id`.

    Fotonya tidak disimpan; yang disimpan hanya denah hasil bacaan AI. `layout` + `world_seed` dari pustaka tempat
    membangun ulang dunia yang sama persis seperti saat tempat itu disimpan. `carry` (base proyek, lihat projects.py)
    memakai lagi orang dan tempat skenario sebelumnya: kelompok, jumlah, persona, denah, dan susunan dunianya.
    """
    roles = None
    if carry is not None:
        image, layout, world_seed = None, carry["layout"], carry["world_seed"]
        agents, agents_hint, roles = carry["population"], None, carry["roles"]
    extra = {key: value for key, value in (("image", image), ("layout", layout), ("agents", agents),
                                           ("agents_hint", agents_hint), ("roles", roles)) if value is not None}
    profile, corrections = llm.compile_scenario(prompt, **extra)
    plan_id = secrets.token_urlsafe(9)
    # Persona tiap agen dibuat sebelum simulasi supaya bisa dicek dulu; disimpan di profil, jadi run dan replay memakainya.
    if carry is not None:
        personas, notes = carry_personas(llm, prompt, profile, carry["personas"])
    else:
        personas, notes = build_personas(llm, prompt, profile, int.from_bytes(plan_id.encode(), "little") % MAX_SEED, NAMES)
    profile, fixes = validate_profile(profile | {"personas": personas})
    corrections = corrections + notes + fixes
    plan = {
        "plan_id": plan_id, "prompt": prompt, "llm": llm.name, "photo": image is not None,
        "scanned": layout is not None and carry is None, "world_seed": world_seed,
        "project_id": project_id, "carried": carry is not None,
        "setting": profile.get("setting"), "place": place_name(profile), "population": population_of(profile),
        "profile": profile, "profile_corrections": corrections,
    }
    _plans[plan["plan_id"]] = plan
    while len(_plans) > PLAN_LIMIT:
        _plans.popitem(last=False)
    return plan


def get_plan(plan_id: str) -> dict | None:
    return _plans.get(plan_id)


def public_plan(plan: dict) -> dict:
    """Plan untuk browser, tanpa dunia map yang sudah dibangun (diambil terpisah lewat /api/agents/world)."""
    return {key: value for key, value in plan.items() if key != "world"}


def cast_character(plan: dict, slot: int, character: dict, llm) -> list[str]:
    """Ganti persona urutan `slot` dengan karakter pustaka, di peran yang sama.

    Watak dan level sifatnya tetap; angka engine dihitung ulang dari sikap peran di skenario ini, hal yang
    dipedulikannya ditulis ulang AI untuk topik ini, dan latarnya juga bila perannya berbeda dari peran asalnya
    (bila gagal, yang lama dipakai dan dicatat).
    """
    profile = plan["profile"]
    personas = profile.get("personas") or []
    if not 0 <= slot < len(personas):
        raise ValueError("Urutan persona di luar jumlah agen.")
    role = next(r for r in profile["roles"] if r["role_id"] == personas[slot]["role_id"])
    persona, notes, personas = cast_persona(character, role), [], [dict(p) for p in personas]
    for index, other in enumerate(personas):
        if index == slot or other["name"] != persona["name"]:
            continue
        if other.get("from_library"):
            raise ValueError(f"Nama {persona['name']} sudah dipakai karakter pustaka lain di skenario ini.")
        # Nama karakter pustaka dipilih pengguna, jadi persona buatan AI yang kebetulan senama yang berganti nama.
        # Nama persona yang digantikan ikut bebas, jadi selalu ada nama yang tersisa walau semua NAMES terpakai.
        taken = {p["name"] for i, p in enumerate(personas) if i != slot} | {persona["name"]}
        spare = [personas[slot]["name"], *NAMES]
        other["name"] = next((name for name in spare if name not in taken), f"Agen {index + 1}")
        notes.append(f"Nama {persona['name']} dipakai karakter pustaka; persona lain berganti nama menjadi {other['name']}.")
    adapt = getattr(llm, "adapt_character", None)
    # Peran baru (misalnya developer dipakai sebagai barista): latarnya ikut disesuaikan, wataknya tetap.
    new_role = str(character.get("source_role", "")).strip().lower() != role["label"].strip().lower()
    if adapt is not None:
        try:
            adapted = adapt(plan["prompt"], profile, role, persona, new_role)
            persona["worry"] = str(adapted["worry"]).strip()
            if new_role and str(adapted.get("background", "")).strip():
                persona["background"] = str(adapted["background"]).strip()
        except Exception as error:  # noqa: BLE001 - latar dan kekhawatiran lama tetap dipakai
            notes.append(f"Persona {persona['name']}: latar dan yang dipedulikan tidak ditulis ulang ({type(error).__name__}).")
    updated, fixes = validate_profile(profile | {"personas": [*personas[:slot], persona, *personas[slot + 1:]]})
    plan["profile"] = updated
    plan["profile_corrections"] = plan["profile_corrections"] + notes + fixes
    return notes


def plan_world(plan: dict) -> dict | None:
    """Dunia map prosedural untuk satu plan (dibangun sekali, seed dari plan_id); None untuk map katalog."""
    profile = plan["profile"]
    if profile.get("setting") != PROCEDURAL:
        return None
    if "world" not in plan:
        plan["world"] = build_world(profile["layout"], world_seed(plan), population_of(profile))
    return plan["world"]


RUN_WORLD = "riwayat-"  # id dunia run tersimpan: "riwayat-<run_id>", dipakai di ?world= untuk putar ulang


def run_plan(plan_id: str, path=None) -> dict | None:
    """Plan semu dari run tersimpan, supaya dunianya bisa dibangun ulang (putar ulang dan simpan tempat).

    Run sejak ada proyek menyimpan seed dunianya, jadi susunannya sama persis. Run lama tidak menyimpannya; seed-nya
    diturunkan dari id ini, jadi denah dan zonanya sama tetapi letak benda luar ruangan bisa berbeda.
    """
    number = plan_id.removeprefix(RUN_WORLD)
    if not plan_id.startswith(RUN_WORLD) or not number.isdigit():
        return None
    found = history.run_setup(int(number), path or history.DB_PATH)
    if found is None:
        return None
    _, setup = found
    return {"plan_id": plan_id, "prompt": "", "profile": setup["profile"], "world_seed": setup.get("world_seed"),
            "scanned": setup.get("scanned", False), "history_id": int(number)}


def find_plan(plan_id: str) -> dict | None:
    """Plan yang masih di memori, atau plan semu dari run tersimpan ("riwayat-<id>")."""
    return get_plan(plan_id) or run_plan(plan_id)


def stream_replay(run_id: int, path=None) -> Iterator[str]:
    """Putar ulang run tersimpan lewat SSE dengan bentuk yang sama seperti stream asli, tanpa memanggil AI.

    `run` (setup), `sim` per event tersimpan, lalu `done` dengan laporan; run yang terputus diakhiri `failed`.
    """
    path = path or history.DB_PATH
    found = history.run_setup(run_id, path)
    if found is None:
        yield sse("failed", {"text": "Run itu tidak ditemukan."})
        return
    status, setup = found
    run = history.get_run(run_id, path)
    yield sse("run", setup | {"history_id": run_id, "replay": True})
    for event in run["events"]:
        yield sse("sim", event, event["sequence_no"])
    if status == "completed":
        yield sse("done", {"report": run["report"], "metrics": run["metrics"]})
    else:
        yield sse("failed", {"text": "Run ini terputus sebelum selesai; pemutaran berhenti di kejadian terakhir yang tersimpan."})


def world_seed(plan: dict) -> int:
    """Seed pengisi denah: dari pustaka tempat bila ada, selain itu dari plan_id."""
    if plan.get("world_seed") is not None:
        return plan["world_seed"]
    return int.from_bytes(plan["plan_id"].encode(), "little") % MAX_SEED


def demo_profiles() -> dict[str, Path]:
    """Profil contoh yang boleh dipilih dari browser, berdasarkan nama file tanpa .json."""
    return {path.stem: path for path in sorted(PROFILE_DIR.glob("*.json"))}


def sse(kind: str, data: dict, event_id: int | None = None) -> str:
    head = f"id: {event_id}\n" if event_id is not None else ""
    return f"{head}event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def stream_run(profile: dict, seed: int, after: int = 0) -> Iterator[str]:
    """`run` (profil + agen), lalu satu `sim` per event, lalu `done` (laporan).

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


def stream_agents(prompt: str, seed: int, llm, db_path=None, plan: dict | None = None) -> Iterator[str]:
    """Engine agen: `status`, `run`, `sim` per event, `done`; atau `failed` bila LLM tidak bisa dipakai.

    Setiap event disimpan ke SQLite (`history`) begitu terjadi; rekaman lengkap disimpan di akhir.
    shortcut: stream yang putus tidak bisa disambung ulang (run baru memanggil LLM lagi); hasil yang sudah
    tersimpan tetap bisa dibaca lewat /api/agents/runs. Tambahkan resume bila run jadi panjang.
    """
    if plan is not None:  # scene plan sudah disusun lewat /api/agents/plan: LLM tidak dipanggil lagi
        prompt, profile, corrections = plan["prompt"], plan["profile"], plan["profile_corrections"]
    else:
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
    if plan is not None and profile.get("setting") == PROCEDURAL:
        # Untuk putar ulang dan simpan tempat dari riwayat: dunia dibangun ulang dengan seed yang sama.
        setup |= {"world_seed": world_seed(plan), "scanned": plan.get("scanned", False)}
    project_id = plan.get("project_id") if plan is not None else None
    log = history.RunLog(prompt, seed, llm.name, setup, db_path or history.DB_PATH, project_id)
    if project_id is not None and profile.get("setting") == PROCEDURAL:
        # Orang dan tempat skenario ini menjadi dasar skenario lanjutan berikutnya di proyek yang sama.
        projects.set_base(project_id, projects.base_of(plan, world_seed(plan), log.id), db_path or history.DB_PATH)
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
