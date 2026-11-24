# AGORA: apa yang sudah ada dan siapa melanjutkan apa

Diperbarui 24 November 2026. Branch `feat/python-simulation-engine`.

Dokumen ini untuk tim yang melanjutkan AGORA dengan vibe coding. Isinya apa yang sudah dibangun, kontrak data yang sudah disepakati kode, dan empat bagian kerja yang bisa jalan paralel. Setiap bagian punya prompt siap tempel untuk AI coding agent masing-masing.

Acuan produk tetap PRD final v1.1 di `docs/AGORA-3D-MVP/AGORA-3D-MVP/docs/`. Gambaran alur produk end-to-end tersedia di halaman *Alur Produk AGORA* yang dibagikan terpisah.

## 1. Ringkasnya

Yang sudah jalan: **engine simulasi Python**. Engine menerima profil skenario JSON, membuat 50 agen, menjalankan 5 ronde diskusi, menghitung perubahan sikap dengan rumus PRD, dan menghasilkan event log, snapshot, metrik, serta laporan. Hasilnya bisa diputar di **prototipe dunia 3D** sebagai replay.

Yang belum: semua yang membuat ini menjadi aplikasi. Belum ada prompt dari user, profil dari AI, dialog dari AI, database, API run, streaming live (SSE), dan UI React.

```text
SUDAH    profil JSON manual ─► engine ─► file rekaman JSON ─► prototipe 3D (replay)
TARGET   prompt ─► AI profil ─► engine live ─► SQLite + SSE ─► React 3D + panel (live)
```

## 2. Yang sudah dibangun

| File | Isi | Status |
| --- | --- | --- |
| `backend/app/population.py` | `validate_profile(raw)` memvalidasi dan mengoreksi profil. `generate_population(profile, rng)` membuat 50 agen | Selesai, teruji |
| `backend/app/engine.py` | `simulate(profile, seed=42)`: graf sosial NetworkX, scheduler, rumus pengaruh `K = 40`, pencatatan event | Selesai, teruji. Dialog masih template |
| `backend/app/replay.py` | `replay(recording, from_round, through_round)` membangun ulang state dari snapshot + event | Selesai, teruji |
| `backend/app/report.py` | `build_report(...)`: distribusi, perubahan, titik balik | Selesai, teruji |
| `backend/app/demo.py` | CLI `npm run demo:engine -- --seed 42` | Selesai |
| `backend/app/main.py` | FastAPI: menyajikan prototipe dan rekaman demo. Endpoint `/ws/simulation` masih milik starter lama | Perlu diganti |
| `backend/tests/` | 15 pengujian: validasi, populasi, determinisme, graf, scheduler, rumus, bukti event, replay 21 kombinasi checkpoint, fixture | Lulus |
| `backend/examples/campus-motor.json` | Profil contoh larangan motor (4 argumen, contoh dari PRD) | Contoh |
| `examples/campus-motor-run.json` | **Fixture**: satu run lengkap seed 42 (66 diskusi, 48 perubahan skor) | Pakai untuk frontend sebelum API siap |
| `prototypes/world-demo/` | Three.js vanilla: peta generik 5 zona, 50 karakter, gelembung, cincin sikap, `Director`, pemutar rekaman paralel, kartu AGORA | Prototipe, belum di React |
| `frontend/` | Starter React Three Fiber + WebSocket lama | Belum memakai engine baru |

Menjalankan:

```sh
npm run setup                          # sekali di mesin baru
npm run demo:engine -- --seed 42       # engine di terminal
npm run demo:replay                    # buka http://127.0.0.1:8765/demo
cd backend && uv run python -m unittest discover -s tests
```

## 3. Kontrak yang sudah dipakai kode

Semua bagian membangun di atas kontrak ini. Ubah hanya jika disepakati bersama, karena engine, fixture, dan prototipe sudah memakainya.

**Profil skenario** (dihasilkan AI, divalidasi `validate_profile`). Contoh lengkap di `backend/examples/campus-motor.json`.

```json
{
  "main_question": "Apakah ... sebaiknya diterapkan?",
  "announcement": "Kalimat pengumuman kebijakan",
  "interests": [{ "id": "cost", "label": "Biaya" }],
  "roles": [{ "role_id": "student", "label": "Mahasiswa", "count": 30,
              "appearance": "student", "speech_style": "informal",
              "impact": -0.5, "interest_weights": { "cost": 0.9 } }],
  "arguments": [{ "argument_id": "arg_cost", "summary": "Ongkos ke kampus naik.",
                  "direction": -1, "strength": 0.7, "interests": ["cost"],
                  "initial_holders": ["student"], "release_round": 1 }],
  "assumptions": ["..."]
}
```

Batas: 3–7 peran (total `count` dikoreksi menjadi 50), 3–8 argumen, minimal 2 argumen dengan arah berbeda. `appearance`: `casual | formal | uniform | worker | student`. `speech_style`: `informal | formal`.

**Agen** (casting untuk frontend): `agent_id`, `display_name`, `role_id`, `role_label`, `speech_style`, `appearance`, `zone_id`, `stance_score`, `stance_label`. Zona: `center | north | south | east | west`. Label: `support` (≥ 21), `neutral` (−20..20), `oppose` (≤ −21). Frontend menentukan koordinat dari zona.

**Event** (schema `1.1`): `event_id`, `run_id`, `sequence_no`, `round`, `type`, `actor_ids`, `target_ids`, `zone_id`, `cause_event_ids`, `payload`, `state_patch`, `created_at`.

| `type` | Isi penting |
| --- | --- |
| `ANNOUNCEMENT` | `payload.text`, `target_ids` = penerima |
| `DISCUSSION` | `payload.argument_id`, `payload.dialogue`, `payload.dialogue_source` (`llm` / `fallback`), `payload.slot`, `payload.influence_factors` |
| `STANCE_CHANGE` | `cause_event_ids[0]` = diskusi penyebab, `state_patch[agent_id]` = `stance_before/after`, `label_before/after` |
| `LLM_FALLBACK` | `payload.reason`, `payload.related_event_id` |

**Rekaman run** (keluaran `simulate`, juga bentuk fixture): `run_id`, `seed`, `profile`, `agents`, `edges`, `events`, `snapshots` (ronde 0–5), `metrics`, `report`.

**Endpoint target** (PRD 09-API-EVENT-CONTRACTS): `POST /api/v1/scenarios`, `POST /api/v1/simulations`, `GET /api/v1/simulations/{id}/agents`, `/events?after_seq=N`, `/stream` (SSE), `/agents/{agent_id}/history`, `/explanations/{event_id}`, `/report`.

## 4. Aturan yang tidak boleh dilanggar

1. **AI tidak pernah memberi skor sikap.** AI hanya membuat profil dan menulis kalimat. Skor hanya dari rumus engine.
2. **Frontend tidak mengarang.** Bicara dan perubahan sikap hanya tampil jika ada event. Dialog hanya dari `payload.dialogue`. Gerak jalan santai boleh dekoratif.
3. **Setiap `STANCE_CHANGE` menunjuk diskusi penyebabnya** dan menyimpan faktor angkanya.
4. **Determinisme:** profil + seed yang sama menghasilkan interaksi dan skor yang sama. Panggilan AI tidak boleh memakai atau menggeser PRNG engine.
5. **Agen hanya menyebut argumen yang sudah ia ketahui** (tidak ada telepati).
6. **Aturan topik sensitif** berlaku untuk prompt dan dialog (PRD 14-DECISIONS bagian 4).
7. Label **Synthetic** dan asumsi tampil di setiap layar hasil.
8. Pengujian backend (`cd backend && uv run python -m unittest discover -s tests`) harus tetap lulus sebelum merge.

## 5. Empat bagian kerja

Bagian E harus menyelesaikan hook-nya lebih dulu sebelum bagian A bisa menyambungkan dialog AI dan SSE. Bagian S dan V langsung bisa mulai memakai fixture.

```text
E (hook engine) ──► A (API, AI, SQLite, SSE) ──┐
                                               ├──► integrasi live
S (UI + Director React) ◄── fixture ──┐        │
V (dunia 3D React)      ◄── fixture ──┴────────┘
```

### E. Engine: membuat engine bisa live dan menjelaskan dirinya

**Yang dikerjakan**

- Ubah `simulate` agar ada versi generator, misalnya `iter_simulate(profile, seed, write_dialogue=None)`, yang `yield` event satu per satu saat dicatat. `simulate` tetap ada dan hasilnya identik.
- Tambahkan hook `write_dialogue(speaker, listener, argument, context) -> str | None`. Jika `None` atau gagal, pakai template dan catat `LLM_FALLBACK` seperti sekarang. Jika berhasil, `dialogue_source = "llm"` dan tidak ada `LLM_FALLBACK`.
- Fungsi penjelas untuk Reason Explorer dan inspector: `explain(recording, event_id)` (diskusi penyebab, pembicara, argumen, faktor rumus) dan `agent_history(recording, agent_id)` (riwayat skor, memori, event terkait).
- Pengujian: generator menghasilkan event sama dengan `simulate`, hook dialog tidak mengubah skor, fungsi penjelas cocok dengan fixture.

**File:** `backend/app/engine.py`, `backend/app/replay.py`, `backend/tests/`.
**Selesai jika:** semua tes lama dan baru lulus, `iter_simulate` dengan writer palsu menghasilkan skor identik dengan tanpa writer.

### A. AI + API: prompt sampai event mengalir ke browser

**Yang dikerjakan**

- Model Pydantic untuk profil, agen, event, dan respons API, mengikuti kontrak di atas.
- `POST /api/v1/scenarios`: cek topik sensitif, panggil OpenAI untuk membuat profil JSON (structured output), jalankan `validate_profile`, minta ulang sekali jika ditolak, simpan.
- SQLite (SQLAlchemy): tabel scenario, run, event, snapshot. Event dan state ditulis dalam satu transaksi.
- `POST /api/v1/simulations` memulai task latar yang memakai `iter_simulate`, menyimpan setiap event, lalu mempublikasikannya.
- `GET /api/v1/simulations/{id}/stream` (SSE) dengan reconnect dari `Last-Event-ID` / `sequence_no`.
- Endpoint baca: agents, events, snapshots, history, explanations, report.
- Penulis dialog AI untuk hook `write_dialogue`: satu kalimat sesuai persona dan gaya bicara, hanya dari argumen yang diketahui, lolos aturan topik sensitif, batas waktu dan maksimal 1 retry. Nama/bio AI (1 panggilan) dan laporan AI (1 panggilan) dari event tersimpan. Budget sekitar 30 panggilan per run.
- Hapus `/ws/simulation` dan `simulation.py` starter setelah frontend pindah.

**File:** `backend/app/main.py`, modul baru di `backend/app/` (misalnya `api.py`, `models.py`, `db.py`, `llm.py`), `.env` (`OPENAI_API_KEY`, `OPENAI_MODEL`).
**Selesai jika:** dari `curl`, prompt menghasilkan profil, run dimulai, dan SSE mengalirkan event yang bentuknya sama dengan fixture. Tanpa API key, run tetap jalan dengan dialog template.

### S. Sutradara + UI: layar aplikasi di React

**Yang dikerjakan**

- Ganti transport WebSocket starter di `frontend/` dengan dua sumber event yang bentuknya sama: fixture `examples/campus-motor-run.json` (sekarang) dan `EventSource` SSE (setelah A siap).
- Port logika pemutar dari `prototypes/world-demo/src/start.js`: susun rantai `DISCUSSION → STANCE_CHANGE`, putar diskusi satu slot secara paralel, antrean tanpa membuang event, kecepatan 1x.
- Layar sesuai PRD 03-USER-FLOWS-UX: input prompt, konfirmasi profil (hanya lihat, tombol Jalankan), workspace (kartu AGORA dengan bar opini, event feed, opinion timeline, playback bar dengan label Live/Replay), Agent Inspector, Reason Explorer ("Kenapa berubah?"), laporan ringkas, state error.
- Pakai desain kartu AGORA dari prototipe (bar opini, strip ronde, feed dengan chip perubahan) sebagai titik awal.

**File:** `frontend/src/`. Acuan: `prototypes/world-demo/src/start.js`, `prototypes/world-demo/style.css`.
**Selesai jika:** fixture terputar penuh di React dengan semua panel, lalu cukup ganti sumber ke SSE untuk mode live.

### V. 3D / Visual: dunia di React Three Fiber

**Yang dikerjakan**

- Bawa peta dan karakter dari `prototypes/world-demo/src/` ke `frontend/`. Kelas `CampusMap`, `Character`, `AgentRegistry`, dan `Director` adalah Three.js biasa, jadi bisa dibungkus di R3F (misalnya lewat `<primitive>` atau ref ke scene) tanpa ditulis ulang.
- 50 avatar tetap lancar (ukur FPS), klik agen membuka inspector, label nama, gelembung dialog, cincin dan ikon sikap, sorot zona saat pengumuman, kamera pan/orbit/zoom, reduced motion.
- Map tetap generik 5 zona (keputusan D-02).

**File:** `frontend/src/components/World.tsx` dan komponen baru. Acuan: `prototypes/world-demo/src/`.
**Selesai jika:** `Director` di React menerima event dari bagian S dan memperagakannya sama seperti prototipe.

## 6. Keputusan yang masih terbuka

| Topik | Pilihan | Catatan |
| --- | --- | --- |
| Frontend | Pindah ke React `frontend/` (sesuai PRD) atau lanjut di prototipe vanilla | Rekomendasi: React, dengan membungkus kelas prototipe agar cepat |
| Opini lebih bebas | Argumen hanya dari profil (PRD) atau AI boleh mengusulkan argumen baru di tengah run | Opsi kedua memperluas PRD, perlu validasi engine dan event baru |
| Riset data nyata | Tanpa riset web (D-14) atau tambah setelah MVP | Profil saat ini berdasar pengetahuan AI dan diberi label asumsi |
| Intervensi user di tengah run | Later di PRD (FR-17) | Ini yang membuat simulasi benar-benar real-time |

## 7. Prompt siap tempel untuk AI coding agent

Setiap orang menempelkan prompt bagiannya. Semua prompt mengasumsikan agent bekerja di repo AGORA, branch turunan dari `feat/python-simulation-engine`.

**E. Engine**

```text
Baca docs/LANJUTAN-TIM.md dan backend/app/engine.py. Kerjakan bagian E.
Tambahkan iter_simulate(profile, seed, write_dialogue=None) yang yield event saat dicatat,
dengan simulate() tetap menghasilkan rekaman identik. Tambahkan hook write_dialogue; jika
None atau gagal pakai template + LLM_FALLBACK seperti sekarang. Tambahkan explain(recording,
event_id) dan agent_history(recording, agent_id). Hook dialog tidak boleh memakai PRNG engine
atau mengubah skor. Tambahkan pengujian, jalankan
`cd backend && uv run python -m unittest discover -s tests`, dan pastikan semuanya lulus.
```

**A. AI + API**

```text
Baca docs/LANJUTAN-TIM.md, PRD docs/AGORA-3D-MVP/AGORA-3D-MVP/docs/09-API-EVENT-CONTRACTS.md
dan 14-DECISIONS-ASSUMPTIONS.md. Kerjakan bagian A di backend FastAPI: model Pydantic,
POST /api/v1/scenarios (cek topik sensitif, profil dari OpenAI, validate_profile, retry
sekali), SQLite dengan event dan state dalam satu transaksi, POST /api/v1/simulations sebagai
task latar memakai iter_simulate, SSE /stream dengan reconnect Last-Event-ID, endpoint baca,
dan penulis dialog AI untuk hook write_dialogue. AI tidak boleh memberi skor. Tanpa
OPENAI_API_KEY, run tetap jalan dengan template. Bentuk event harus sama dengan
examples/campus-motor-run.json.
```

**S. Sutradara + UI**

```text
Baca docs/LANJUTAN-TIM.md dan PRD 03-USER-FLOWS-UX.md. Kerjakan bagian S di frontend/ (React).
Ganti transport WebSocket dengan sumber event yang bisa memutar fixture
examples/campus-motor-run.json dan nanti EventSource SSE dengan bentuk event yang sama. Port
logika pemutar dari prototypes/world-demo/src/start.js (rantai diskusi -> perubahan sikap,
diskusi satu slot paralel, antrean 1x). Buat layar prompt, konfirmasi profil, workspace
dengan kartu AGORA (bar opini, strip ronde, feed), event feed, opinion timeline, playback
bar Live/Replay, inspector, Reason Explorer, laporan. Frontend tidak boleh menghitung skor
atau mengarang dialog.
```

**V. 3D / Visual**

```text
Baca docs/LANJUTAN-TIM.md dan PRD 07-3D-VISUALIZATION.md. Kerjakan bagian V di frontend/.
Bawa CampusMap, Character, AgentRegistry dan Director dari prototypes/world-demo/src/ ke
React Three Fiber dengan membungkus kelas Three.js yang ada, bukan menulis ulang. Pastikan 50
avatar lancar, klik agen, label, gelembung dialog, cincin sikap, sorot zona, kamera dan
reduced motion. Director menerima event dari pemutar bagian S dan memperagakannya sama
seperti prototipe.
```
