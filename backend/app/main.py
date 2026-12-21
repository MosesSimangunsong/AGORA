"""Server backend AGORA.

Jalankan dari root repo:  npm run dev
atau khusus backend:      cd backend && uv run uvicorn app.main:app --reload --port 8010
"""

import json

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import compare, config, history, library, places, projects, runlog, simulation
from .engine import casting
from .live import (MAX_SEED, add_person, add_role, cast_character, compile_plan, demo_profiles, edit_person, edit_role,
                   find_plan, get_plan, plan_world, public_plan, remove_person, remove_role,
                   sse, stream_agents, stream_replay, stream_run, unsupported_numbers, world_seed)
from .personas import parse_markdown
from .llm import LLMUnavailable, make_llm
from .population import POPULATION_MAX, POPULATION_MIN, population_of
from .scene import PROCEDURAL, SETTINGS, builtin_maps
from .world import layout_options, validate_layout

app = FastAPI(title="AGORA Backend")
app.mount(
    "/prototypes/world-demo",
    StaticFiles(directory=config.ROOT_DIR / "prototypes" / "world-demo", html=True),
    name="world-demo",
)


@app.get("/", include_in_schema=False)
async def home():
    return RedirectResponse("/prototypes/world-demo/")


@app.get("/api/demo/profiles")
def list_demo_profiles() -> list[dict]:
    """Profil contoh untuk pilihan skenario di halaman awal demo."""
    return [
        {"id": name, "main_question": json.loads(path.read_text(encoding="utf-8"))["main_question"]}
        for name, path in demo_profiles().items()
    ]


@app.get("/api/demo/stream")
def demo_stream(
    request: Request,
    profile: str = "campus-motor",
    seed: int = Query(42, ge=0, le=MAX_SEED),
) -> StreamingResponse:
    """Jalankan engine dan kirim setiap event lewat SSE begitu dicatat."""
    path = demo_profiles().get(profile)
    if path is None:
        raise HTTPException(404, f"Profil '{profile}' tidak ada.")
    data = json.loads(path.read_text(encoding="utf-8"))
    try:
        casting(data, seed)  # Tolak profil rusak sebelum stream dibuka.
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    last = request.headers.get("last-event-id", "")
    after = int(last) if last.isdigit() else 0
    return StreamingResponse(
        stream_run(data, seed, after), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/agents/runs")
def agent_runs() -> list[dict]:
    """Run engine agen yang tersimpan di SQLite, terbaru dulu."""
    return history.list_runs()


@app.get("/api/agents/runs/{run_id}")
def agent_run(run_id: int) -> dict:
    """Rekaman satu run: skenario, seed, state per ronde, relasi, semua event, dan laporan."""
    run = history.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run tidak ditemukan.")
    return run


def _comparison(runs: str) -> dict:
    try:
        run_ids = [int(part) for part in runs.split(",") if part.strip()]
    except ValueError as error:
        raise HTTPException(422, "runs berisi id run dipisah koma, misalnya 28,29.") from error
    try:
        return compare.build_compare(run_ids)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.get("/api/agents/compare")
def agents_compare(runs: str = Query(..., max_length=100)) -> dict:
    """Bandingkan 2-3 run selesai: sebaran sikap, rata-rata opini per ronde, dan sikap tiap orang yang sama."""
    return _comparison(runs)


@app.get("/api/agents/compare/explain")
def agents_compare_explain(runs: str = Query(..., max_length=100)) -> dict:
    """Penjelasan AI tentang perbedaan run yang dibandingkan; angka yang tidak ada di data ditandai."""
    facts = compare.facts_for_ai(_comparison(runs))
    try:
        text = make_llm().compare(facts)
    except Exception as error:  # noqa: BLE001 - perbandingan angka tetap bisa dibaca tanpa penjelasan
        raise HTTPException(502, f"Penjelasan AI gagal: {type(error).__name__}") from error
    return {"text": text, "unsupported_numbers": unsupported_numbers(text, facts)}


@app.get("/api/agents/runs/{run_id}/result")
def agent_run_result(run_id: int) -> dict:
    """Hasil satu run dari riwayat proyek: laporan akhir, nama agen, tempat, dan map-nya (untuk putar ulang)."""
    result = history.run_result(run_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Run tidak ditemukan.")
    return result


class RunCharacter(BaseModel):
    name: str = Field(min_length=1, max_length=60)


@app.post("/api/agents/runs/{run_id}/characters")
def save_run_character(run_id: int, body: RunCharacter) -> dict:
    """Simpan watak satu orang dari run yang sudah dijalankan ke pustaka karakter, tanpa membuat persona baru."""
    found = history.run_setup(run_id)
    if found is None:
        raise HTTPException(404, "Run tidak ditemukan.")
    profile = found[1].get("profile", {})
    persona = next((p for p in profile.get("personas") or [] if p.get("name") == body.name), None)
    if persona is None:
        raise HTTPException(404, f"{body.name} tidak punya persona di run ini.")
    role = next((r["label"] for r in profile.get("roles", []) if r["role_id"] == persona.get("role_id")), "")
    try:
        character, corrections = library.save(persona, role)
    except ValueError as error:
        raise HTTPException(422, f"Karakter tidak valid: {error}") from error
    return {"character": character, "corrections": corrections}


@app.get("/api/agents/runs/{run_id}/replay")
def agent_run_replay(run_id: int) -> StreamingResponse:
    """Putar ulang run tersimpan di dunia 3D: event SSE sama seperti /api/agents/stream, tanpa panggilan AI."""
    return StreamingResponse(stream_replay(run_id), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/agents/runs/{run_id}/log")
def agent_run_log(run_id: int) -> dict:
    """Log lengkap satu run untuk halaman log: semua event dengan nama orang, peran, zona, dan teks argumen."""
    log = runlog.build_log(run_id)
    if log is None:
        raise HTTPException(status_code=404, detail="Run tidak ditemukan.")
    return log


@app.get("/api/agents/plan")
def agents_plan(prompt: str = Query(..., min_length=5, max_length=500),
                agents: int | None = Query(None, ge=POPULATION_MIN, le=POPULATION_MAX)) -> dict:
    """Prompt -> profil skenario + scene plan (tempat dan zona asal tiap peran), tanpa menjalankan simulasi.

    Browser memakai `setting` untuk memuat map yang tepat, lalu membuka /api/agents/stream?plan=<plan_id>.
    `agents`: jumlah agen pilihan pengguna; tanpa itu AI memilih sesuai besar tempat.
    """
    try:
        return compile_plan(prompt.strip(), make_llm(), agents=agents)
    except LLMUnavailable as error:
        raise HTTPException(422, str(error)) from error


# Foto tempat dikirim sebagai data URL; frontend sudah mengecilkannya (sisi terpanjang 1024 px, JPEG).
PHOTO_PREFIXES = ("data:image/jpeg;base64,", "data:image/png;base64,", "data:image/webp;base64,")
PHOTO_MAX_CHARS = 4_000_000


class PlanRequest(BaseModel):
    prompt: str = Field(min_length=5, max_length=500)
    image: str | None = Field(None, max_length=PHOTO_MAX_CHARS)
    layout: dict | None = None  # denah hasil scan yang sudah ditinjau pengguna; menggantikan foto
    place_id: int | None = None  # tempat dari pustaka; menggantikan foto dan denah
    setting: str | None = None  # map Blender bawaan (GET /api/places/maps); menggantikan foto, denah, dan pustaka
    project_id: int | None = None  # proyek tempat skenario ini disimpan (run-nya masuk riwayat proyek)
    carry: bool = False  # skenario lanjutan: orang dan tempat dari skenario terakhir proyek ini (menggantikan semuanya)
    carry_from: int | None = None  # orang dan tempat dari proyek lain (universal); menggantikan semuanya seperti carry
    # False: hanya orangnya yang dibawa; tempatnya dari setting, place_id, layout, foto, atau dirancang AI.
    carry_place: bool = True
    agents: int | None = Field(None, ge=POPULATION_MIN, le=POPULATION_MAX)  # None: AI memilih
    # Perkiraan jumlah orang dari scan foto: hanya petunjuk, kalah oleh jumlah yang disebut prompt.
    agents_hint: int | None = Field(None, ge=POPULATION_MIN, le=POPULATION_MAX)


class ScanRequest(BaseModel):
    image: str = Field(max_length=PHOTO_MAX_CHARS)


def check_photo(image: str | None) -> None:
    if image is not None and not image.startswith(PHOTO_PREFIXES):
        raise HTTPException(422, "Foto harus berupa gambar JPEG, PNG, atau WebP.")


@app.post("/api/agents/scan")
def agents_scan(body: ScanRequest) -> dict:
    """Foto tempat -> ringkasan + denah per zona (dengan catatan bagian foto mana), untuk ditinjau dan diedit.

    Belum menyusun skenario; denah yang disetujui dikirim ke POST /api/agents/plan sebagai `layout`.
    """
    check_photo(body.image)
    try:
        scan, corrections = make_llm().scan_photo(body.image)
    except LLMUnavailable as error:
        raise HTTPException(422, str(error)) from error
    return {**scan, "corrections": corrections, "options": layout_options()}


@app.post("/api/agents/plan")
def agents_plan_with_photo(body: PlanRequest) -> dict:
    """Sama seperti GET /api/agents/plan, ditambah foto tempat atau denah hasil scan (opsional)."""
    check_photo(body.image)
    carry = None
    if body.project_id is not None and projects.get(body.project_id) is None:
        raise HTTPException(404, "Proyek tidak ditemukan.")
    source = body.carry_from if body.carry_from is not None else (body.project_id if body.carry else None)
    if body.carry and body.project_id is None and body.carry_from is None:
        raise HTTPException(422, "Skenario lanjutan butuh project_id.")
    if source is not None:
        donor = projects.get(source)
        if donor is None:
            raise HTTPException(404, "Proyek asal orang dan tempat tidak ditemukan.")
        if donor["base"] is None:
            raise HTTPException(422, "Proyek itu belum punya skenario yang dijalankan, jadi belum ada orang dan tempat untuk dipakai lagi.")
        carry = donor["base"]
    if body.setting is not None and body.setting not in SETTINGS:
        raise HTTPException(422, f"Map bawaan harus salah satu dari {', '.join(SETTINGS)}.")
    raw_layout, seed = (None, None) if body.setting is not None else (body.layout, None)
    if body.place_id is not None and body.setting is None:
        place = places.get(body.place_id)
        if place is None:
            raise HTTPException(404, "Tempat tidak ditemukan di pustaka.")
        raw_layout, seed = place["layout"], place["world_seed"]
    layout = None
    if raw_layout is not None:
        try:
            layout, _ = validate_layout(raw_layout)
        except ValueError as error:
            raise HTTPException(422, f"Denah tidak valid: {error}") from error
    try:
        return compile_plan(body.prompt.strip(), make_llm(), None if layout else body.image, layout, body.agents,
                            body.agents_hint, seed, body.project_id, carry, body.setting, body.carry_place)
    except LLMUnavailable as error:
        raise HTTPException(422, str(error)) from error


class CharacterSave(BaseModel):
    character: dict
    source_role: str = Field("", max_length=60)  # peran asal, hanya keterangan di pustaka


class CharacterImport(BaseModel):
    markdown: str = Field(min_length=1, max_length=20_000)


class CastRequest(BaseModel):
    slot: int = Field(ge=0, lt=POPULATION_MAX)  # urutan persona di plan (sama dengan urutan agen)
    character_id: int


@app.get("/api/characters")
def characters() -> list[dict]:
    """Pustaka karakter, urut nama."""
    return library.list_all()


@app.post("/api/characters")
def save_character(body: CharacterSave) -> dict:
    """Simpan watak sebuah persona ke pustaka (peran dan angka engine tidak ikut disimpan)."""
    try:
        character, corrections = library.save(body.character, body.source_role)
    except ValueError as error:
        raise HTTPException(422, f"Karakter tidak valid: {error}") from error
    return {"character": character, "corrections": corrections}


@app.post("/api/characters/import")
def import_character(body: CharacterImport) -> dict:
    """File .md (format sama dengan hasil "Unduh .md") -> karakter di pustaka."""
    try:
        raw = parse_markdown(body.markdown)
        character, corrections = library.save(raw, raw.get("source_role", ""))
    except ValueError as error:
        raise HTTPException(422, f"File .md tidak bisa dibaca: {error}") from error
    return {"character": character, "corrections": corrections}


@app.delete("/api/characters/{character_id}")
def delete_character(character_id: int) -> dict:
    if not library.delete(character_id):
        raise HTTPException(404, "Karakter tidak ditemukan.")
    return {"deleted": character_id}


class ProjectName(BaseModel):
    name: str = Field(min_length=1, max_length=200)


@app.get("/api/projects")
def project_list() -> list[dict]:
    """Proyek, terbaru dipakai dulu; run lama tanpa proyek dikumpulkan di entri "Tanpa proyek" (id null)."""
    return projects.list_all()


@app.post("/api/projects")
def project_create(body: ProjectName) -> dict:
    try:
        return projects.create(body.name)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.get("/api/projects/none")
def project_none() -> dict:
    """Riwayat run yang tidak masuk proyek mana pun (run sebelum ada proyek)."""
    return {"project": {"id": None, "name": "Tanpa proyek", "base": None}, "runs": history.project_runs(None)}


@app.get("/api/projects/{project_id}")
def project_detail(project_id: int) -> dict:
    """Satu proyek dengan riwayat skenarionya (lama ke baru) dan ringkasan hasil tiap run."""
    project = projects.get(project_id)
    if project is None:
        raise HTTPException(404, "Proyek tidak ditemukan.")
    return {"project": projects.summary(project, places.list_all()), "runs": history.project_runs(project_id)}


@app.patch("/api/projects/{project_id}")
def project_rename(project_id: int, body: ProjectName) -> dict:
    try:
        project = projects.rename(project_id, body.name)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    if project is None:
        raise HTTPException(404, "Proyek tidak ditemukan.")
    return projects.summary(project)


@app.delete("/api/projects/{project_id}")
def project_delete(project_id: int) -> dict:
    """Hapus proyek; skenarionya tidak terhapus, hanya pindah ke "Tanpa proyek"."""
    if not projects.delete(project_id):
        raise HTTPException(404, "Proyek tidak ditemukan.")
    return {"deleted": project_id}


class PlaceSave(BaseModel):
    plan_id: str | None = Field(None, max_length=64)  # tempat dunia sebuah skenario (denah + seed pengisinya)
    layout: dict | None = None  # atau denah hasil scan yang belum pernah dijalankan
    name: str = Field("", max_length=60)  # kosong: nama denah


@app.get("/api/places/maps")
def builtin_places() -> list[dict]:
    """Map Blender bawaan: tempat siap pakai yang tidak perlu dirancang AI."""
    return builtin_maps()


@app.get("/api/places")
def saved_places() -> list[dict]:
    """Pustaka tempat, terbaru dulu."""
    return places.list_all()


@app.post("/api/places")
def save_place(body: PlaceSave) -> dict:
    """Simpan tempat sebuah skenario (dengan seed dunianya, jadi susunannya sama persis) atau denah hasil scan."""
    if (body.plan_id is None) == (body.layout is None):
        raise HTTPException(422, "Isi salah satu: plan_id atau layout.")
    if body.plan_id is not None:
        plan = find_plan(body.plan_id)
        if plan is None:
            raise HTTPException(404, "Tempat skenario ini sudah tidak ada di memori backend (backend mungkin di-restart).")
        if plan["profile"].get("setting") != PROCEDURAL:
            raise HTTPException(422, "Skenario ini memakai map bawaan, yang sudah selalu ada di pilihan tempat.")
        raw, seed, source = plan["profile"]["layout"], world_seed(plan), "scan" if plan["scanned"] else "ai"
        population = population_of(plan["profile"])
    else:
        raw, seed, source, population = body.layout, None, "scan", None
    try:
        place, corrections = places.save(raw, seed, source, body.name, population)
    except ValueError as error:
        raise HTTPException(422, f"Denah tidak valid: {error}") from error
    return {"place": place, "corrections": corrections}


@app.delete("/api/places/{place_id}")
def delete_place(place_id: int) -> dict:
    if not places.delete(place_id):
        raise HTTPException(404, "Tempat tidak ditemukan.")
    return {"deleted": place_id}


class PersonEdit(BaseModel):
    persona: dict


class PersonAdd(BaseModel):
    role_id: str = Field(min_length=1, max_length=60)
    character_id: int | None = None  # None: watak baru ditulis AI


def _editable_plan(plan_id: str) -> dict:
    plan = get_plan(plan_id)
    if plan is None:
        raise HTTPException(404, "Rencana skenario sudah tidak ada (backend mungkin di-restart). Buat skenario lagi.")
    return plan


class RoleAdd(BaseModel):
    label: str = Field(min_length=1, max_length=40)
    count: int = Field(ge=1, le=40)
    impact: float = Field(ge=-1, le=1)
    like_role_id: str = Field(min_length=1, max_length=60)


class RoleEdit(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=40)
    impact: float | None = Field(default=None, ge=-1, le=1)


@app.post("/api/agents/plan/{plan_id}/roles")
def add_plan_role(plan_id: str, body: RoleAdd) -> dict:
    """Kelompok baru sebelum simulasi (misalnya Senior developer), mirip kelompok yang sudah ada."""
    plan = _editable_plan(plan_id)
    try:
        role_id, notes = add_role(plan, body.label, body.count, body.impact, body.like_role_id, make_llm())
    except (ValueError, LLMUnavailable) as error:
        raise HTTPException(422, str(error)) from error
    return {"plan": public_plan(plan), "notes": notes, "role_id": role_id}


@app.patch("/api/agents/plan/{plan_id}/roles/{role_id}")
def edit_plan_role(plan_id: str, role_id: str, body: RoleEdit) -> dict:
    plan = _editable_plan(plan_id)
    try:
        notes = edit_role(plan, role_id, body.label, body.impact)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return {"plan": public_plan(plan), "notes": notes}


@app.delete("/api/agents/plan/{plan_id}/roles/{role_id}")
def remove_plan_role(plan_id: str, role_id: str) -> dict:
    plan = _editable_plan(plan_id)
    try:
        notes = remove_role(plan, role_id)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return {"plan": public_plan(plan), "notes": notes}


@app.put("/api/agents/plan/{plan_id}/people/{slot}")
def edit_plan_person(plan_id: str, slot: int, body: PersonEdit) -> dict:
    """Sunting watak satu orang di plan yang belum dijalankan."""
    plan = _editable_plan(plan_id)
    try:
        notes = edit_person(plan, slot, body.persona)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return {"plan": public_plan(plan), "notes": notes}


@app.post("/api/agents/plan/{plan_id}/people")
def add_plan_person(plan_id: str, body: PersonAdd) -> dict:
    """Tambah satu orang ke sebuah kelompok sebelum simulasi (watak baru dari AI, atau karakter pustaka)."""
    plan = _editable_plan(plan_id)
    character = None
    if body.character_id is not None:
        character = library.get(body.character_id)
        if character is None:
            raise HTTPException(404, "Karakter tidak ditemukan di pustaka.")
    try:
        slot, notes = add_person(plan, body.role_id, make_llm(), character)
    except (ValueError, LLMUnavailable) as error:
        raise HTTPException(422, str(error)) from error
    return {"plan": public_plan(plan), "notes": notes, "slot": slot}


@app.delete("/api/agents/plan/{plan_id}/people/{slot}")
def remove_plan_person(plan_id: str, slot: int) -> dict:
    """Keluarkan satu orang sebelum simulasi."""
    plan = _editable_plan(plan_id)
    try:
        notes = remove_person(plan, slot)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return {"plan": public_plan(plan), "notes": notes}


@app.post("/api/agents/plan/{plan_id}/cast")
def cast_into_plan(plan_id: str, body: CastRequest) -> dict:
    """Ganti satu persona di plan yang belum dijalankan dengan karakter dari pustaka."""
    plan = get_plan(plan_id)
    if plan is None:
        raise HTTPException(404, "Rencana skenario sudah tidak ada (backend mungkin di-restart). Buat skenario lagi.")
    character = library.get(body.character_id)
    if character is None:
        raise HTTPException(404, "Karakter tidak ditemukan di pustaka.")
    try:
        notes = cast_character(plan, body.slot, character, make_llm())
    except (ValueError, LLMUnavailable) as error:
        raise HTTPException(422, str(error)) from error
    return {"plan": public_plan(plan), "notes": notes}


@app.get("/api/agents/world/{plan_id}")
def agents_world(plan_id: str) -> dict:
    """Map prosedural untuk scene plan (atau run tersimpan, "riwayat-<id>"): data navigasi berformat map.json + benda."""
    plan = find_plan(plan_id)
    if plan is None:
        raise HTTPException(404, "Rencana skenario sudah tidak ada (backend mungkin di-restart). Buat skenario lagi.")
    world = plan_world(plan)
    if world is None:
        raise HTTPException(404, "Skenario ini memakai map katalog, bukan map prosedural.")
    return world


@app.get("/api/agents/stream")
def agents_stream(
    prompt: str | None = Query(None, min_length=5, max_length=500),
    plan: str | None = Query(None, max_length=64),
    seed: int = Query(42, ge=0, le=MAX_SEED),
) -> StreamingResponse:
    """Engine agen: prompt (atau scene plan yang sudah disusun) -> agen memutuskan lewat LLM -> event lewat SSE."""
    planned = get_plan(plan) if plan else None
    try:
        if plan and planned is None:
            raise LLMUnavailable("Rencana skenario sudah tidak ada (backend mungkin di-restart). Buat skenario lagi.")
        if planned is None and not prompt:
            raise LLMUnavailable("Isi prompt atau plan.")
        stream = stream_agents((prompt or "").strip(), seed, make_llm(), plan=planned)
    except LLMUnavailable as error:  # dikirim sebagai event agar browser bisa menampilkan alasannya
        stream = iter([sse("failed", {"text": str(error)})])
    return StreamingResponse(
        stream, media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/demo", include_in_schema=False)
async def presentation():
    return RedirectResponse("/prototypes/world-demo/?replay=1&focus=turning-point")


@app.get("/examples/campus-motor-run.json", response_class=FileResponse)
async def demo_recording():
    return FileResponse(config.ROOT_DIR / "examples" / "campus-motor-run.json", media_type="application/json")


@app.get("/api/health")
async def health() -> dict:
    """Cek cepat bahwa backend hidup dan API key terbaca."""
    return {
        "status": "ok",
        "llm_provider": config.LLM_PROVIDER,
        "llm_key_loaded": bool(config.LLM_API_KEY),
        "llm_model": config.LLM_MODEL,
        "llm_mock": config.LLM_MOCK,
        "tavily_key_loaded": bool(config.TAVILY_API_KEY),
    }


@app.websocket("/ws/simulation")
async def simulation_socket(websocket: WebSocket) -> None:
    """Menerima skenario, lalu mengirim persona dan percakapan secara real-time."""
    await websocket.accept()
    try:
        message = await websocket.receive_json()
        scenario = str(message.get("scenario", "")).strip()
        if message.get("type") != "start" or not scenario:
            await websocket.send_json({"type": "error", "text": "Skenario kosong."})
            return
        await simulation.run(scenario, websocket.send_json)
    except WebSocketDisconnect:
        pass
