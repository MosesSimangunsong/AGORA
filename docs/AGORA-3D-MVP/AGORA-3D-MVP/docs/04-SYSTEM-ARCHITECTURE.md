# System Architecture: AGORA 3D

**Versi:** v1.1 (final MVP) · **Gaya:** event-driven, server-authoritative; waktu simulasi dipisah dari waktu tontonan.

## 1. High-level diagram

```mermaid
flowchart TB
    USER[User] --> WEB[Vite + React + R3F + Zustand]
    WEB -- REST --> API[FastAPI + Pydantic]
    API --> PROFILE[AI Profile Builder]
    PROFILE --> LLM[OpenAI]
    API --> DB[(SQLite)]
    API --> TASK[Background simulation task]
    TASK --> GRAPH[NetworkX social graph]
    TASK --> RULES[Deterministic scheduler + rules]
    TASK --> DIALOG[Selective dialog writer]
    DIALOG --> LLM
    TASK --> DB
    TASK --> STREAM[SSE publisher]
    STREAM --> WEB
    WEB --> DIRECTOR[Director: event to commands]
    DIRECTOR --> SCENE[3D components: map + characters]
    WEB --> PANEL[Inspector + Reason Explorer]
    WEB --> CHARTS[Timeline + Report]
```

**Sumber kebenaran:** state simulasi di backend dan event log tersimpan. Frontend tidak menentukan sikap atau efek informasi.

## 2. Responsibilities

| Komponen | Tanggung jawab | Tidak boleh |
|---|---|---|
| Safety filter | Menolak prompt sensitif | Menjalankan simulasi untuk prompt yang ditolak |
| AI Profile Builder | Prompt → profil skenario terstruktur | Menulis state agent atau event |
| Profile validator | Cek batas angka, jumlah peran = 50, koreksi atau tolak | Menerima profil kosong |
| Simulation task | Populasi, scheduler, event, mutasi state tervalidasi | Memakai output AI mentah sebagai mutasi |
| Rules module | Delta sikap, eksposur, kepercayaan | Mengakses transform 3D |
| Dialog writer | Kalimat dialog dari konteks yang diketahui agent | Menentukan perubahan sikap |
| Persistence | Event log immutable + snapshot per ronde + profil | Kehilangan urutan sequence |
| SSE publisher | Mengirim event yang sudah commit | Mengirim state spekulatif |
| Director (frontend) | Antrean event, menerjemahkan event ke perintah komponen | Membuat event sosial baru |
| 3D components | Animasi dan transform representasional | Mengubah sikap |

## 3. Key workflows

### Prompt sampai run

```mermaid
sequenceDiagram
    participant U as User
    participant W as Web
    participant A as API
    participant L as OpenAI
    participant D as SQLite
    participant S as Sim task
    U->>W: Ketik prompt
    W->>A: POST /scenarios {prompt}
    A->>A: Safety filter
    A->>L: Minta profil terstruktur
    L-->>A: Profil
    A->>A: Validasi + koreksi
    A->>D: Simpan scenario + profil (terkunci)
    A-->>W: scenario_id + profil
    U->>W: Jalankan
    W->>A: POST /simulations {scenario_id, seed}
    A->>D: Run queued
    A-->>W: run_id
    A->>S: Mulai task latar
    W->>A: GET /simulations/{id}/stream (SSE)
    loop Setiap ronde
        S->>S: Schedule, validate, apply
        S->>D: Commit event + state
        S-->>W: Event lewat SSE
    end
    S->>D: Snapshot akhir, status completed
```

### Live vs tontonan

- Engine menghitung per ronde; event dikirim begitu commit.
- Frontend mengantrekan event dan memainkannya di **kecepatan 1x** (tempo sekitar 3 sampai 5 menit per run).
- Event datang lebih cepat dari animasi: diantrekan, tidak dibuang.
- Engine lebih lambat: gerak ambient tetap jalan, label "belum ada event baru".
- Pause hanya menghentikan tontonan.

### Replay

1. Ambil metadata run, snapshot terdekat, dan event berurutan.
2. Kursor tontonan menunjuk `sequence_no`, bukan jam dinding.
3. Director memainkan event dengan cara yang sama seperti live.
4. Replay **tidak pernah** memanggil AI.

## 4. Runtime topology (lokal)

```text
frontend  (Vite dev server, :5174, proxy /api ke :8010)
backend   (FastAPI, :8010, task simulasi berjalan di proses yang sama)
database  (file SQLite di backend/data/)
```

- Satu perintah: `npm run dev`.
- Tidak butuh Docker, PostgreSQL, atau Redis.
- Jika backend restart di tengah run, run ditandai `failed`; log parsial tetap bisa dibaca.

### Atomicity

- Event + perubahan state di-commit dalam satu transaksi per interaksi.
- `(run_id, sequence_no)` unik dan monoton.
- Event dikirim hanya setelah commit.
- Snapshot di akhir setiap ronde.

## 5. Security & resource limits

- Kunci OpenAI hanya di backend (`.env`).
- Batas: panjang prompt, sekitar 30 panggilan AI per run, token per panggilan, batas waktu per run.
- Satu run aktif per sesi untuk demo lokal.
- Persona fiktif, tanpa data pribadi nyata.
- Dialog dirender sebagai teks aman, tidak pernah sebagai HTML.

## 6. Observability

Setiap run mencatat: `run_id`, `scenario_id`, `seed`, `ruleset_version`, `profile_version`, model AI, jumlah panggilan AI, `fallback_count`, `event_count`, `duration_ms`, status. FPS di browser dicatat terpisah.

## 7. Readiness gate

- [ ] Run tersimpan tetap terlihat setelah browser di-refresh.
- [ ] Reconnect SSE dari event ID tidak menggandakan atau melewatkan event.
- [ ] Replay menghasilkan sikap akhir yang sama.
- [ ] Jalan di Windows dan Mac dengan `npm run setup` + `npm run dev`.
- [ ] Performa diukur di perangkat target.
