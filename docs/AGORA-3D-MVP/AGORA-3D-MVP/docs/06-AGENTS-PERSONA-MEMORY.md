# Agent, Persona, Social Graph & Memory Specification

**Versi:** v1.1 (final MVP)

## 1. Design principle

Setiap agent adalah entitas **stateful** dengan kepentingan, batas informasi, relasi, dan sikap sendiri. 50 agent **bukan** 50 chatbot yang terus menjalankan prompt.

**Persona adalah data, bukan komponen.** Komponen 3D hanya "badan". Persona dipasangkan ke badan saat run dimulai (casting) lewat `agent_id`.

## 2. Populasi dari profil skenario

Komposisi peran **tidak lagi tetap**. AI menentukannya di profil skenario sesuai prompt (lihat [Ruleset](05-SIMULATION-RULESET.md) bagian 3).

| Aturan | Nilai |
|---|---|
| Total agent | Tepat 50 |
| Jumlah peran | 3 sampai 7 |
| Kosakata tampilan (`appearance`) | `casual`, `formal`, `uniform`, `worker`, `student` |
| Gaya bicara (`speech_style`) | `informal` (lu/gue, Jakarta), `formal` (sopan) |

**Contoh untuk "larangan motor di kampus":** mahasiswa 30 (`student`, informal), dosen 8 (`formal`, formal), staf 6 (`uniform`, formal), ketua organisasi 3 (`casual`, informal), vendor 3 (`worker`, informal).

**Contoh untuk prompt di luar kampus, "jam malam di perumahan":** warga 30 (`casual`, informal), satpam 6 (`uniform`, formal), ketua RT/RW 4 (`formal`, formal), pedagang 6 (`worker`, informal), pelajar 4 (`student`, informal).

Distribusi ini **buatan model**, bukan representasi populasi nyata.

## 3. Agent profile fields

| Field | Tipe | Sumber |
|---|---|---|
| `agent_id` | string | Engine (`agent_01` … `agent_50`) |
| `display_name` | string | AI (fiktif), cadangan dari daftar nama lokal |
| `role_id`, `role_label` | string | Profil |
| `appearance` | enum | Profil (peran) |
| `speech_style` | enum | Profil (peran) |
| `bio` | string pendek | AI (opsional) |
| `interests` | bobot per `interest_id` | Profil + variasi seeded |
| `policy_impact` | -1..1 | Profil + variasi seeded |
| `stance_score` | -100..100 | Engine |
| `confidence`, `persuadability`, `influence_strength` | 0..1 | Engine (seeded) |
| `known_information` | argument IDs | Engine |
| `memories` | maks 5 | Engine |
| `zone_id` | enum zona netral | Engine |
| `activity` | enum | Engine / renderer |

Tidak memakai diagnosis psikologis atau kelompok sensitif. Trait adalah abstraksi model.

## 4. Pipeline pembuatan persona

1. Ambil profil terkunci (peran, jumlah, dampak, kepentingan).
2. Buat 50 agent dengan trait numerik seeded (bagian 4 ruleset).
3. **Satu panggilan AI** untuk 50 nama fiktif + bio pendek dalam format terstruktur. Gagal → nama dari daftar cadangan.
4. Validasi Pydantic, sanitasi teks.
5. Simpan populasi dengan `population_version`.

### Contoh profil agent

```json
{
  "agent_id": "agent_21",
  "display_name": "Rani",
  "role_id": "student_medical",
  "role_label": "Mahasiswa butuh obat",
  "appearance": "student",
  "speech_style": "informal",
  "interests": {"health": 0.9, "safety": 0.4, "fairness": 0.6},
  "policy_impact": 0.75,
  "stance_score": 48,
  "confidence": 0.55,
  "persuadability": 0.6,
  "influence_strength": 0.3,
  "zone_id": "east"
}
```

## 5. Social graph

- Graf berarah sparse, semua edge mengacu ke agent valid.
- Jenis relasi umum: `friend`, `colleague`, `neighbor`, `same_group`.
- Atribut: `trust`, `influence_weight`, `interaction_likelihood` (0..1).
- 3 sampai 6 edge keluar per agent (parameter desain); diuji agar terhubung.
- Peran dengan pengaruh besar tidak otomatis menyeragamkan sikap orang lain.

## 6. Memori

`MemoryEntry = { memory_id, source_event_id, argument_id?, summary, round, salience }`

- Maks 5 entri; salience = dampak + kebaruan.
- Event log menyimpan riwayat lengkap; Reason Explorer bisa menelusuri di luar 5 memori.

**Yang diketahui agent:** pengumuman yang ia terima, argumen rilis awal perannya, argumen dari diskusi lewat edge valid, aksinya sendiri.
**Tidak boleh:** memori agent lain, laporan global, event masa depan.

## 7. Kontrak AI

### Profil skenario
Satu panggilan per skenario. Output wajib sesuai skema `ScenarioProfile`. Divalidasi dan dikunci engine.

### Dialog
AI hanya menulis **kalimat**, bukan keputusan.

```json
{
  "speaker_id": "agent_07",
  "listener_id": "agent_21",
  "argument_id": "arg_doctor_note",
  "speech_style": "informal",
  "dialogue": "Kan bisa diwajibin bawa surat dokter, jadi aman."
}
```

Server memastikan pembicara tahu argumennya, kalimat lolos aturan topik sensitif, dan panjangnya wajar. Engine menghitung delta dengan rumus; AI tidak memberi `stance_after`.

### Batch dan cadangan
- Dialog diminta per batch (beberapa interaksi sekaligus) untuk mengurangi jeda.
- Gagal → kalimat cadangan dari `summary` argumen + gaya bicara, ditambah event `LLM_FALLBACK`.

### Pembagian tugas

| Tugas | Pendekatan |
|---|---|
| Profil skenario | AI (sekali) + validasi engine |
| Trait numerik | Generator seeded |
| Graf | NetworkX seeded |
| Penjadwalan | Rumus + PRNG |
| Nama dan bio | AI (sekali), cadangan daftar nama |
| Dialog | AI selektif, cadangan template |
| Delta sikap | Rumus engine |
| Laporan | AI, berdasarkan event tersimpan |
| Gerak per frame | Renderer |

## 8. Budget AI

Sekitar 30 panggilan per run: 1 profil, 1 nama/bio, sekitar 25 dialog (batch), 1 laporan. Batas token per panggilan, maks 1 retry, batas waktu. Semua output disimpan untuk replay. Jika AI tidak tersedia, run tetap koheren dengan kalimat cadangan dan diberi label jujur.

## 9. Acceptance criteria

- [ ] Tidak ada `agent_id` ganda; total tepat 50.
- [ ] Jumlah per peran sama dengan profil.
- [ ] Semua `appearance` dan `speech_style` dari kosakata tetap.
- [ ] Graf tanpa edge yang menggantung.
- [ ] Prompt dialog hanya berisi informasi yang diketahui agent.
- [ ] Memori tidak merujuk event yang tidak ada.
- [ ] Event tetap bisa dijelaskan setelah keluar dari 5 memori.
