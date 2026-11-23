# REST API, SSE Streaming & Event Contracts

**Versi:** v1.1 (final MVP) · **Prefix:** `/api/v1` · **Encoding:** JSON UTF-8 · **Otoritas:** backend

Kontrak TypeScript di frontend (`frontend/src/types.ts`) dan model Pydantic di backend wajib diubah bersamaan.

## 1. Endpoint

| Method | Path | Fungsi | Prioritas |
|---|---|---|---|
| POST | `/api/v1/scenarios` | Prompt → cek sensitif → profil | P0 |
| GET | `/api/v1/scenarios/{id}` | Baca skenario + profil | P0 |
| POST | `/api/v1/simulations` | Mulai run | P0 |
| GET | `/api/v1/simulations/{id}` | Status dan metadata | P0 |
| GET | `/api/v1/simulations/{id}/agents` | Daftar 50 agent (casting) | P0 |
| GET | `/api/v1/simulations/{id}/agents/{agent_id}` | Data inspector | P0 |
| GET | `/api/v1/simulations/{id}/agents/{agent_id}/history` | Riwayat sikap, memori, event | P0 |
| GET | `/api/v1/simulations/{id}/events?after_seq=N&limit=200` | Event berhalaman | P0 |
| GET | `/api/v1/simulations/{id}/snapshots?round=N` | Snapshot akhir ronde | P0 |
| GET | `/api/v1/simulations/{id}/stream` | SSE | P0 |
| GET | `/api/v1/simulations/{id}/metrics` | Metrik per ronde | P0 |
| GET | `/api/v1/simulations/{id}/explanations/{event_id}` | Bukti Reason Explorer | P0 |
| GET | `/api/v1/simulations/{id}/report` | Laporan ringkas | P0 |
| POST | `/api/v1/experiments/compare` | Perbandingan A/B | P1 |

## 2. Membuat skenario

**Request**
```json
{ "prompt": "Bagaimana jika diperbolehkan membawa obat keras ke kampus?" }
```

**Response 201 (diterima)**
```json
{
  "scenario_id": "scn_01",
  "status": "accepted",
  "profile_version": "1.0",
  "profile": {
    "main_question": "Apakah membawa obat resep ke kampus sebaiknya diizinkan?",
    "announcement": "Mulai bulan depan, obat resep pribadi boleh dibawa ke area kampus.",
    "interests": [
      {"id": "health", "label": "Kesehatan"},
      {"id": "safety", "label": "Keamanan"},
      {"id": "fairness", "label": "Keadilan"}
    ],
    "roles": [
      {"role_id": "student_medical", "label": "Mahasiswa butuh obat", "count": 8,
       "appearance": "student", "speech_style": "informal", "impact": 0.8,
       "interest_weights": {"health": 0.9, "safety": 0.3, "fairness": 0.6}}
    ],
    "arguments": [
      {"argument_id": "arg_daily_need", "summary": "Penderita asma butuh obat setiap hari",
       "direction": 1, "strength": 0.8, "interests": ["health"],
       "initial_holders": ["student_medical"], "release_round": 1}
    ],
    "assumptions": ["Obat keras berarti obat resep dokter, bukan narkotika ilegal."]
  },
  "corrections": []
}
```
(Contoh dipendekkan; profil asli berisi semua peran dengan total 50.)

**Response 422 (ditolak)**
```json
{ "error": { "code": "PROMPT_REJECTED", "message": "Skenario ini tidak bisa disimulasikan. Coba topik kebijakan lain." } }
```

**Response 502 (profil gagal)**
```json
{ "error": { "code": "PROFILE_FAILED", "message": "Profil skenario gagal dibuat. Coba ubah kalimat prompt." } }
```

## 3. Memulai run

**Request:** `{ "scenario_id": "scn_01", "seed": 42 }`
**Response 202:** `{ "run_id": "run_01", "status": "queued" }`

Agent 50 dan ronde 5 tetap, tidak bisa diatur dari request.

## 4. Skema event universal

```json
{
  "schema_version": "1.1",
  "event_id": "evt_025",
  "run_id": "run_01",
  "sequence_no": 25,
  "round": 3,
  "type": "STANCE_CHANGE",
  "actor_ids": ["agent_07"],
  "target_ids": ["agent_21"],
  "zone_id": "east",
  "cause_event_ids": ["evt_024"],
  "payload": {
    "argument_id": "arg_doctor_note",
    "reason_code": "TRUSTED_NEW_ARGUMENT",
    "influence_factors": {
      "strength": 0.6, "trust": 0.8, "influence_strength": 0.6,
      "persuadability": 0.7, "confidence": 0.4, "relevance": 0.9,
      "k": 40, "applied_delta": 24
    }
  },
  "state_patch": {
    "agent_21": {
      "stance_before": -42, "stance_after": -18,
      "label_before": "oppose", "label_after": "neutral"
    }
  },
  "created_at": "2026-11-23T09:00:00+07:00"
}
```

Angka di atas ilustrasi. Delta dihitung engine, tidak pernah dibuat di UI.

### Aturan tipe
- `sequence_no`: integer positif, monoton per run.
- `round`: 0..5.
- `type` P0: `ANNOUNCEMENT`, `DISCUSSION`, `STANCE_CHANGE`, `LLM_FALLBACK`.
- `zone_id`: `center`, `north`, `south`, `east`, `west`, atau null.
- `actor_ids`, `target_ids`: agent valid. `STANCE_CHANGE` wajib berisi agent terdampak di `target_ids`.
- `cause_event_ids`: event lebih awal di run yang sama.
- `state_patch`: kosong untuk event tanpa mutasi skor.

## 5. Payload per event P0

**ANNOUNCEMENT**
```json
{ "type": "ANNOUNCEMENT", "round": 1, "zone_id": "center", "actor_ids": [],
  "target_ids": ["agent_01", "agent_05"],
  "payload": { "text": "Mulai bulan depan, obat resep pribadi boleh dibawa ke area kampus.",
               "argument_id": "arg_announcement" } }
```

**DISCUSSION**
```json
{ "type": "DISCUSSION", "round": 3, "zone_id": "east",
  "actor_ids": ["agent_07"], "target_ids": ["agent_21"],
  "payload": { "argument_id": "arg_doctor_note",
               "dialogue": "Kan bisa diwajibin bawa surat dokter, jadi aman.",
               "dialogue_source": "llm" } }
```
`dialogue_source`: `llm` atau `fallback`. Diskusi mencatat eksposur argumen ke pendengar; replay menurunkannya dari payload.

**LLM_FALLBACK**
```json
{ "type": "LLM_FALLBACK", "payload": { "reason": "TIMEOUT", "related_event_id": "evt_024" } }
```

## 6. Pesan casting (awal run)

`GET /simulations/{id}/agents` mengembalikan 50 persona untuk dipasangkan ke badan karakter:

```json
[{ "agent_id": "agent_21", "display_name": "Rani", "role_label": "Mahasiswa butuh obat",
   "appearance": "student", "zone_id": "east", "stance_score": -42, "stance_label": "oppose" }]
```

Tidak ada koordinat. Posisi ditentukan frontend dari `zone_id`.

## 7. SSE

```text
id: 25
event: simulation_event
data: {"event_id":"evt_025","sequence_no":25,"type":"STANCE_CHANGE",...}

```

Jenis pesan:
- `simulation_event`: event yang sudah commit
- `run_status`: queued / running / completed / failed
- `heartbeat`: penanda koneksi, tanpa isi sosial

Reconnect: browser mengirim `Last-Event-ID`, atau client mengambil `/events?after_seq=N` lalu berlangganan lagi. Deduplikasi berdasarkan `(run_id, sequence_no)`.

## 8. Replay

1. Ambil snapshot dengan `through_sequence_no ≤ target`.
2. Ambil event setelah snapshot sampai target.
3. Terapkan berurutan; mainkan di kecepatan 1x.
4. Tidak memanggil AI.

## 9. Error model

```json
{ "error": { "code": "VALIDATION_ERROR", "message": "...", "details": {} } }
```

| Kode | HTTP |
|---|---|
| `VALIDATION_ERROR` | 422 |
| `PROMPT_REJECTED` | 422 |
| `PROFILE_FAILED` | 502 |
| `NOT_FOUND` | 404 |
| `RUN_CONFLICT` | 409 |
| `RATE_LIMITED` | 429 |
| `INTERNAL_ERROR` | 500 |

Jangan pernah mengembalikan kunci API, prompt sistem lengkap, atau jejak internal.

## 10. Contract tests

- [ ] Pydantic memvalidasi profil, persona, dan semua event.
- [ ] Prompt sensitif menghasilkan `PROMPT_REJECTED`.
- [ ] Profil dengan total peran ≠ 50 dikoreksi dan `corrections` terisi.
- [ ] Reconnect SSE tidak melewatkan atau menggandakan event.
- [ ] Setiap `STANCE_CHANGE` punya parent, before/after, dan faktor rumus.
- [ ] UI tidak menghitung sikap dari teks.
- [ ] Replay dari snapshot menghasilkan state akhir yang sama.
