# Data Model & Persistence Design

**Versi:** v1.1 (final MVP) · **Database:** SQLite (SQLAlchemy + Alembic), skema kompatibel PostgreSQL · **Pola:** event log + snapshot per ronde

## 1. Entity relationship

```mermaid
erDiagram
  SCENARIO ||--o{ SIMULATION_RUN : configures
  SIMULATION_RUN ||--o{ AGENT : contains
  SIMULATION_RUN ||--o{ SOCIAL_EDGE : contains
  SIMULATION_RUN ||--o{ SIMULATION_EVENT : logs
  SIMULATION_RUN ||--o{ SNAPSHOT : checkpoints
  EXPERIMENT ||--o{ SIMULATION_RUN : compares
```

`EXPERIMENT` hanya untuk P1 (A/B).

## 2. Tipe data di SQLite

| Konsep | SQLite | PostgreSQL nanti |
|---|---|---|
| UUID | TEXT | UUID |
| JSON | TEXT berisi JSON (SQLAlchemy `JSON`) | JSONB |
| Waktu | TEXT ISO 8601 | TIMESTAMPTZ |

Lokasi file: `backend/data/agora.db` (tidak di-commit).

## 3. Tabel

### `scenarios`

| Field | Tipe | Catatan |
|---|---|---|
| `id` | UUID PK | |
| `prompt` | TEXT | Teks asli user |
| `status` | TEXT | `accepted` / `rejected` / `profile_failed` |
| `rejection_reason` | TEXT NULL | Kode alasan, tanpa detail sensitif |
| `profile` | JSON | `ScenarioProfile` terkunci (lihat ruleset bagian 3) |
| `profile_version` | TEXT | Versi skema profil, misalnya `1.0` |
| `profile_model` | TEXT | Model AI yang membuat profil |
| `profile_corrections` | JSON | Daftar koreksi validator (clamp, skala jumlah) |
| `created_at` | waktu | |

Profil **tidak boleh diubah** setelah disimpan.

### `simulation_runs`

| Field | Tipe | Catatan |
|---|---|---|
| `id` | UUID PK | |
| `scenario_id` | UUID FK | |
| `experiment_id` | UUID FK NULL | P1 |
| `seed` | INTEGER | |
| `status` | TEXT | queued / running / completed / failed |
| `current_round` | INT | 0..5 |
| `ruleset_version` | TEXT | misalnya `0.2.0` |
| `population_version` | TEXT | |
| `model_config` | JSON | model, batas panggilan |
| `llm_call_count` | INT | |
| `llm_fallback_count` | INT | |
| `report` | JSON NULL | Laporan ringkas setelah selesai |
| `created_at`, `updated_at` | waktu | |

### `agents`

| Field | Tipe | Catatan |
|---|---|---|
| `run_id` | UUID FK | PK gabungan |
| `agent_id` | TEXT | PK gabungan, `agent_01` … `agent_50` |
| `persona` | JSON | nama, role_id, role_label, appearance, speech_style, bio |
| `initial_state` | JSON | |
| `current_state` | JSON | Diperbarui dalam transaksi yang sama dengan event |

### `social_edges`

`(run_id, source_agent_id, target_agent_id, relation_type, trust, influence_weight, interaction_likelihood)`. Unik `(run_id, source_agent_id, target_agent_id)`.

### `simulation_events`

| Field | Tipe | Catatan |
|---|---|---|
| `id` | UUID PK | |
| `run_id` | UUID FK | |
| `sequence_no` | INTEGER | Monoton, unik per run |
| `round` | INT | 0..5 (0 = persiapan) |
| `type` | TEXT | P0: ANNOUNCEMENT, DISCUSSION, STANCE_CHANGE, LLM_FALLBACK |
| `actor_ids` | JSON | |
| `target_ids` | JSON | |
| `zone_id` | TEXT NULL | center / north / south / east / west |
| `payload` | JSON | dialog, argument_id, faktor pengaruh |
| `state_patch` | JSON | before/after |
| `cause_event_ids` | JSON | |
| `created_at` | waktu | |
| `schema_version` | TEXT | `1.1` |

Unik `(run_id, sequence_no)`; index `(run_id, round, sequence_no)` dan `(run_id, type)`.

### `snapshots`

`(id, run_id, round, through_sequence_no, agents_state, created_at)`. Unik `(run_id, round)`. Snapshot ronde 0 = state awal.

### `experiments` (P1)

`(id, baseline_seed, population_version, baseline_hash, scenario_a_id, scenario_b_id, run_a_id, run_b_id, created_at)`.

## 4. Invarian tersimpan

- Event mengacu ke run valid; actor/target ada di run yang sama.
- `sequence_no` unik dan tanpa celah dalam satu run.
- `current_state` sama dengan hasil replay event sampai sequence terakhir.
- `STANCE_CHANGE` wajib punya `cause_event_ids`.
- Profil skenario tidak berubah setelah run dibuat.

## 5. Strategi

- `current_state` untuk baca cepat; event immutable untuk jejak; snapshot per ronde untuk lompat dan replay.
- Semua penulisan state lewat satu service; AI dan frontend tidak menulis state langsung.
- Fixture demo disimpan sebagai file JSON (`examples/`) yang bisa dimuat ke database.

## 6. Contoh snapshot (dipendekkan)

```json
{
  "run_id": "run_demo_a",
  "round": 3,
  "through_sequence_no": 25,
  "agents_state": {
    "agent_21": {
      "stance_score": -18,
      "confidence": 0.55,
      "known_information": ["arg_announcement", "arg_doctor_note"],
      "zone_id": "east"
    }
  }
}
```

Snapshot asli berisi **semua 50 agent**.
