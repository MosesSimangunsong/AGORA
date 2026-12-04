# Handoff AGORA: posisi sekarang dan apa yang dilanjutkan

Diperbarui 24 November 2026. Branch `feat/python-simulation-engine`.

Dokumen ini untuk teammate (dan AI coding agent mereka) yang baru clone repo. Setelah membaca, kamu harus tahu: demo ini apa, bagian mana yang sudah asli dan mana yang masih sementara, apa bedanya dengan produk final di PRD, dan apa yang dikerjakan berikutnya.

Acuan produk tetap **PRD final v1.1** di [`docs/AGORA-3D-MVP/AGORA-3D-MVP/`](AGORA-3D-MVP/AGORA-3D-MVP/README.md). Kalau dokumen ini bertentangan dengan PRD, PRD yang menang, kecuali bagian yang ditandai sebagai keputusan sementara.

---

## 1. Ringkasan satu menit

**Yang sudah ada:** engine simulasi Python yang asli dan teruji. Engine menerima *profil skenario* (JSON), membuat 50 agen sintetis, menjalankan 5 ronde diskusi lewat jaringan sosial, menghitung perubahan sikap dengan rumus PRD, dan mencatat setiap kejadian sebagai event berbukti. Event itu dialirkan live (SSE) ke **prototipe dunia 3D**, yang memperagakan agen berjalan, berbicara, dan berubah sikap.

**Yang belum ada:** semua bagian AI dan aplikasi. User belum bisa mengetik prompt bebas, profil masih file JSON yang ditulis manual, dialog masih kalimat cadangan (bukan AI), belum ada database, belum ada API `/api/v1` sesuai PRD, dan UI belum di React.

```text
SEKARANG  profil JSON manual ─► engine Python ─► SSE demo ─► prototipe 3D (Three.js vanilla)
FINAL     prompt ─► AI profil ─► engine ─► SQLite + SSE /api/v1 ─► React 3D + inspector + laporan
```

**Posisi tahap build:**

| Tahap | Isi | Status |
| --- | --- | --- |
| 1. Engine | Populasi, graf, scheduler, rumus, event, snapshot, replay, laporan | **Selesai** |
| 2. Engine live | Event dialirkan satu per satu ke browser | **Selesai untuk demo** (`/api/demo/stream`). Versi PRD `/api/v1` + SQLite belum |
| 3. Prompt ke profil AI | Kotak prompt, cek topik sensitif, AI menyusun profil, layar konfirmasi | Belum |
| 4. Investigasi | Inspector, Reason Explorer, opinion timeline, laporan | Fungsi backend ada (`explain`, `agent_history`), UI belum |
| 5. LLM selektif | Nama/bio, dialog per persona, laporan AI | Hook dialog ada, penulis AI belum |

---

## 2. Menjalankan dalam dua menit

Butuh Node.js 22+ dan [uv](https://docs.astral.sh/uv/). Tidak butuh API key.

```sh
git clone git@github.com:MosesSimangunsong/AGORA.git
cd AGORA
git switch feat/python-simulation-engine
npm run setup
npm run demo
```

Browser terbuka di http://127.0.0.1:8765/. Pilih skenario, tekan **Jalankan simulasi live**. Tekan `Ctrl+C` di terminal untuk berhenti.

Perintah lain:

```sh
npm run demo:engine -- --seed 42            # tabel per ronde + titik balik di terminal
npm run demo:engine -- --seed 42 --dialog   # seluruh percakapan
npm run demo:engine -- --seed 42 --agent Bayu   # riwayat satu agen dan alasan perubahannya
cd backend && uv run python -m unittest discover -s tests   # 29 pengujian
```

Kalau `npm run demo` bilang port 8765 dipakai: tutup server lama dengan `Ctrl+C` di terminalnya, atau di macOS/Linux `kill $(lsof -tiTCP:8765 -sTCP:LISTEN)`.

---

## 3. Apa yang kamu lihat di demo

| Halaman | Alamat | Isi |
| --- | --- | --- |
| Beranda | `/` | Dunia 3D dengan 5 agen jalan santai (dekoratif) dan form pilih skenario |
| Simulasi live | `/prototypes/world-demo/?live=1&profile=campus-motor&seed=…` | Engine dijalankan saat itu juga, event dikirim lewat SSE, label **Live** |
| Cuplikan titik balik | `/demo` | Rekaman seed 42: Nanda berbicara ke Bayu soal ongkos, skor Bayu −20 → −21 (Netral → Menolak). Sekitar 20 detik |
| Replay rekaman | `/prototypes/world-demo/?replay=1` | Rekaman seed 42 diputar penuh, label **Replay**, sekitar 4 menit |

Di layar:

- **Agen** berjalan ke titik temu di zona, saling menghadap, pembicara menampilkan gelembung dialog. Cincin di kaki = sikap (biru setuju, abu netral, merah menolak).
- **Kartu AGORA** (kiri atas): pertanyaan utama, strip 5 ronde, bar distribusi sikap yang bergeser saat ada agen pindah kategori, feed 4 percakapan terbaru dengan chip perubahan skor (kuning = pindah kategori), lalu hasil akhir dan peringatan *synthetic*.
- **Seed** dipilih acak setiap run dan tercatat di kartu serta di alamat. **Putar ulang** mengulang run yang sama persis. Seed bisa dipaksa lewat alamat (`&seed=42`) untuk demo.

Angka acuan seed 42, profil larangan motor: 66 diskusi, 48 perubahan skor, 1 agen pindah kategori, distribusi akhir 4 setuju · 18 netral · 28 menolak.

---

## 4. Demo sekarang dibanding produk final

| Bagian alur | Demo sekarang | Produk final (PRD) |
| --- | --- | --- |
| Input user | Pilih dari daftar profil contoh | Prompt bebas "what-if" (FR-01) |
| Cek topik sensitif | Tidak ada | Wajib, untuk prompt dan dialog (D-15) |
| Profil skenario | File JSON di `backend/examples/` ditulis manual | Dibuat AI dari prompt, divalidasi engine, dikunci (D-07) |
| Layar konfirmasi profil | Tidak ada | Wajib, hanya lihat (FR-03) |
| Validasi profil | **Asli** (`validate_profile`) | Sama |
| 50 agen dan jaringan sosial | **Asli**, nama dari daftar tetap | Sama, nama/bio dari AI (1 panggilan) |
| Simulasi 5 ronde, rumus, bukti | **Asli** | Sama |
| Dialog | Kalimat cadangan dari argumen + 4 variasi pembuka | Ditulis AI per persona, sekitar 25 per run, cadangan jika gagal |
| Penyimpanan | Tidak ada; run dihitung di memori. Satu rekaman contoh di `examples/` | SQLite: scenario, run, event, snapshot (T-04) |
| Streaming | `GET /api/demo/stream` (endpoint demo) | `GET /api/v1/simulations/{id}/stream` + endpoint REST lain (09-API) |
| Sambung ulang | Hitung ulang dengan seed sama lalu lewati event lama | Baca event tersimpan dari `Last-Event-ID` |
| Dunia 3D | Prototipe Three.js vanilla di `prototypes/world-demo/` | React Three Fiber di `frontend/` (T-01) |
| Panel | Kartu AGORA ringkas | Inspector, Reason Explorer, opinion timeline, event feed, playback bar (03-UX) |
| Laporan | Template dari metrik engine | Metrik engine + kalimat AI (1 panggilan) |
| Replay | Dari file rekaman contoh | Dari snapshot + event tersimpan, lompat ronde |
| Seed | Acak otomatis, tidak ditanyakan ke user | Sama, disimpan per run |

---

## 5. Yang masih sementara atau di-hardcode

Daftar ini penting supaya tidak ada yang mengira bagian ini sudah final.

| Hal | Lokasi | Kenapa sementara | Diganti dengan |
| --- | --- | --- | --- |
| Profil skenario manual (2 contoh dari PRD) | `backend/examples/campus-motor.json`, `campus-medicine.json` | AI profile builder belum ada | `POST /api/v1/scenarios` |
| Dialog cadangan + 4 pembuka per gaya bicara | `engine.py`, `OPENERS`, `fallback_dialogue` | Penulis AI belum ada | Fungsi OpenAI di hook `write_dialogue` |
| Rekaman contoh seed 42 | `examples/campus-motor-run.json` | Fixture untuk replay, cuplikan, dan uji | Tetap dipakai sebagai fixture cadangan demo (T-07) |
| Endpoint demo `/api/demo/*` | `backend/app/main.py`, `live.py` | Jalan pintas sebelum API PRD ada | `/api/v1/*` sesuai 09-API; endpoint demo boleh dihapus |
| Tidak ada database | — | Belum dibuat | SQLite + SQLAlchemy, event dan state satu transaksi |
| Daftar nama tetap | `population.py`, `NAMES` | Nama AI belum ada | Nama/bio dari AI, daftar ini jadi cadangan |
| `K = 40`, sebaran sifat agen, 3–6 kenalan, 10–20 diskusi per ronde | `engine.py`, `population.py` | Pilihan awal, belum divalidasi (PRD menyebut K belum divalidasi) | Ditinjau tim; perubahan menaikkan `RULESET_VERSION` |
| 6 diskusi diputar bersamaan, feed 4 baris | `prototypes/world-demo/src/start.js` | Tempo tontonan agar sekitar 4 menit | Pengaturan tempo di player React |
| Port 8765 tetap | `backend/app/serve.py` | Demo lokal | Konfigurasi server |
| Three.js dari CDN | `prototypes/world-demo/index.html` | Prototipe tanpa build | Paket npm di `frontend/` |
| Frontend React starter + WebSocket lama | `frontend/`, `backend/app/simulation.py`, `/ws/simulation` | Peninggalan starter, **tidak dipakai demo** | Dihapus setelah frontend React memakai SSE |
| Label "dialog offline" selalu tampil | `start.js` | Belum ada dialog AI | Ambil dari `dialogue_source` per event |

---

## 6. Cara kerja engine (yang sudah asli)

**Alur satu run** (`backend/app/engine.py`):

1. `validate_profile` memeriksa dan mengoreksi profil (angka di-clamp, total peran dijadikan 50, referensi tidak valid dibuang, profil tidak layak ditolak). Koreksi dicatat di `profile_corrections`.
2. `generate_population` membuat 50 agen dengan PRNG ber-seed: sikap awal `dampak peran × 60 ± 15`, `confidence`, `persuadability`, `influence_strength`, bobot kepentingan, zona, dan pengetahuan awal (hanya argumen ronde 1 milik perannya).
3. `social_graph` membuat graf berarah NetworkX yang terhubung kuat, 3–6 kenalan per agen. Edge `pendengar → pembicara` menyimpan `trust`.
4. Ronde 1 dibuka `ANNOUNCEMENT` ke sepertiga agen.
5. Setiap ronde: argumen dengan `release_round` ronde itu dirilis ke peran pemegangnya; `schedule_slot` memilih pasangan (prioritas argumen yang belum diketahui pendengar, lalu pemerataan giliran; satu percakapan per agen per slot); setiap pasangan menghasilkan `DISCUSSION`, lalu `STANCE_CHANGE` jika skor berubah; snapshot di akhir ronde.
6. `build_report` menghitung metrik per ronde dan hingga 3 titik balik.

**Rumus pengaruh** (PRD 05-SIMULATION-RULESET bagian 7):

```text
delta = K × (arah × kekuatan argumen)
          × (trust pendengar ke pembicara × pengaruh pembicara)
          × (persuadability × (1 − confidence))
          × relevansi argumen bagi kepentingan pendengar
skor_baru = clamp(round(skor_lama + delta), −100, 100)          K = 40
Label: setuju ≥ 21, netral −20..20, menolak ≤ −21
```

**Fungsi yang bisa dipakai bagian lain:**

| Fungsi | File | Kegunaan |
| --- | --- | --- |
| `simulate(profile, seed, write_dialogue=None)` | `engine.py` | Satu run lengkap, kembalikan rekaman |
| `iter_simulate(profile, seed, write_dialogue=None)` | `engine.py` | Generator: `yield` setiap event begitu dicatat, rekaman lengkap sebagai nilai akhir. Dipakai untuk SSE |
| `casting(profile, seed)` | `engine.py` | 50 agen awal sebelum event pertama, identik dengan `agents` di rekaman |
| `write_dialogue(context) -> str \| None` | hook | Konteks: salinan pembicara, pendengar, argumen, argumen yang sudah diketahui pembicara, kalimat cadangan. Tidak memengaruhi jadwal maupun skor. Gagal/kosong/lebih dari 280 karakter → cadangan + `LLM_FALLBACK` (`WRITER_ERROR`, `WRITER_SKIPPED`, `WRITER_INVALID`) |
| `replay(recording, from_round, through_round)` | `replay.py` | Bangun ulang state dari snapshot + event |
| `explain(recording, event_id)` | `explain.py` | Rantai bukti satu perubahan: pembicara, pendengar, argumen, asal pengetahuan, faktor rumus, skor sebelum/sesudah |
| `agent_history(recording, agent_id)` | `explain.py` | Skor per ronde, percakapan, perubahan miliknya beserta penyebab, memori |
| `stream_run(profile, seed, after)` | `live.py` | Teks SSE: `run`, lalu `sim` per event, lalu `done` |

**Peta file:**

| Path | Isi |
| --- | --- |
| `backend/app/population.py` | Validasi profil, populasi, label sikap |
| `backend/app/engine.py` | Graf, scheduler, rumus, run, dialog cadangan, hook, generator, casting |
| `backend/app/replay.py` | Penerapan event ke state, rilis argumen, memori, replay |
| `backend/app/report.py` | Metrik dan laporan |
| `backend/app/explain.py` | `explain`, `agent_history` |
| `backend/app/live.py` | Profil contoh, generator SSE |
| `backend/app/main.py` | FastAPI: `/`, `/api/demo/profiles`, `/api/demo/stream`, `/demo`, rekaman contoh, `/api/health`, dan `/ws/simulation` lama |
| `backend/app/serve.py` | Peluncur `npm run demo` |
| `backend/app/demo.py` | CLI `npm run demo:engine` |
| `backend/tests/` | 29 pengujian |
| `prototypes/world-demo/src/start.js` | Beranda, sumber event live/replay, player per ronde, kartu AGORA |
| `prototypes/world-demo/src/director/Director.js` | Event → animasi (`play`, `enqueue`) |
| `prototypes/world-demo/src/agents/`, `world/` | Karakter, registry, gerak ambient, peta generik 5 zona |

---

## 7. Kontrak data

Jangan ubah tanpa sepakat bersama; engine, rekaman contoh, prototipe, dan tes memakainya.

**Profil skenario** (contoh lengkap `backend/examples/campus-motor.json`):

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

Batas: 3–7 peran (total dikoreksi menjadi 50), 3–8 argumen, minimal 2 argumen berlawanan arah. `appearance`: `casual | formal | uniform | worker | student`. `speech_style`: `informal | formal`. Zona: `center | north | south | east | west`.

**Agen:** `agent_id`, `display_name`, `role_id`, `role_label`, `speech_style`, `appearance`, `zone_id`, `stance_score`, `stance_label`.

**Event schema 1.1:** `event_id`, `run_id`, `sequence_no`, `round`, `type`, `actor_ids`, `target_ids`, `zone_id`, `cause_event_ids`, `payload`, `state_patch`, `created_at`.

| `type` | Isi penting |
| --- | --- |
| `ANNOUNCEMENT` | `payload.text`, `target_ids` = penerima |
| `DISCUSSION` | `payload.argument_id`, `dialogue`, `dialogue_source` (`llm`/`fallback`), `slot`, `argument_origin`, `edge`, `influence_factors` |
| `STANCE_CHANGE` | `cause_event_ids[0]` = diskusi penyebab, `state_patch[agent_id]` = `stance_before/after`, `label_before/after`, `payload.reason_code` |
| `LLM_FALLBACK` | `payload.reason`, `related_event_id` |

**Stream SSE demo:** `event: run` (`mode`, `seed`, `profile`, `agents`) → `event: sim` per event dengan `id: <sequence_no>` → `event: done` (`report`, `metrics`).

**Rekaman run:** `run_id`, `seed`, `profile`, `profile_corrections`, `agents`, `edges`, `events`, `snapshots` (ronde 0–5), `metrics`, `report`, `llm_call_count`, `llm_fallback_count`.

---

## 8. Aturan PRD yang tidak boleh dilanggar

1. AI tidak pernah memberi skor. AI hanya menyusun profil dan menulis kalimat.
2. Frontend tidak mengarang: bicara dan perubahan sikap hanya dari event; dialog hanya dari `payload.dialogue`. Gerak jalan santai boleh dekoratif.
3. Setiap `STANCE_CHANGE` menunjuk diskusi penyebab dan menyimpan faktornya.
4. Profil + seed sama → interaksi dan skor sama. Panggilan AI tidak memakai PRNG engine.
5. Tidak ada telepati: agen hanya menyebut argumen yang sudah ia ketahui.
6. Aturan topik sensitif untuk prompt dan dialog (PRD 14-DECISIONS bagian 4).
7. Label *Synthetic* dan asumsi di setiap layar hasil. Hasil adalah eksplorasi, bukan prediksi.
8. 29 pengujian backend harus tetap lulus.

---

## 9. Worklist berikutnya

Urutan disarankan. Bagian A dan S bisa jalan paralel karena kontraknya sudah tetap.

### A. AI + API (prioritas utama, membuat demo menjadi produk)

1. Model Pydantic untuk profil, agen, event, respons.
2. `POST /api/v1/scenarios`: cek topik sensitif → OpenAI membuat profil JSON (structured output) → `validate_profile` → minta ulang sekali jika ditolak → simpan. Riset web tidak termasuk MVP (D-14).
3. SQLite + SQLAlchemy: tabel scenario, run, event, snapshot; event dan state dalam satu transaksi.
4. `POST /api/v1/simulations` memulai task latar dengan `iter_simulate`, menyimpan setiap event.
5. `GET /api/v1/simulations/{id}/stream` membaca event tersimpan, sambung ulang dari `Last-Event-ID`. Lalu endpoint `agents`, `events`, `snapshots`, `history` (pakai `agent_history`), `explanations/{event_id}` (pakai `explain`), `report`.
6. Penulis dialog LLM (Gemini) untuk hook `write_dialogue`: satu kalimat sesuai persona, hanya dari argumen yang diketahui, lolos aturan topik sensitif, batas waktu, maks 1 retry. Nama/bio AI dan laporan AI. Budget sekitar 30 panggilan per run. Tanpa `GEMINI_API_KEY`, run tetap jalan dengan cadangan.

**Selesai jika:** prompt dari `curl` menghasilkan profil, run dimulai, SSE mengalirkan event berbentuk sama dengan `examples/campus-motor-run.json`.

### S. UI (layar aplikasi)

1. Putuskan: pindah ke React `frontend/` sesuai PRD (disarankan) atau lanjut di prototipe. Kelas `CampusMap`, `Character`, `AgentRegistry`, `Director` adalah Three.js biasa dan bisa dibungkus di React Three Fiber tanpa ditulis ulang.
2. Port player dari `start.js` (sumber event live/replay, rantai diskusi → perubahan sikap, putar per ronde, diskusi satu slot paralel).
3. Layar PRD 03-UX: input prompt, konfirmasi profil, workspace (kartu AGORA, event feed, opinion timeline, playback bar Live/Replay), Agent Inspector, Reason Explorer, laporan, state error.

**Selesai jika:** alur prompt → konfirmasi → live → laporan → replay berjalan di satu aplikasi.

### E. Engine (sisa kecil)

1. Tinjau angka sementara (K, sebaran sifat, ukuran graf) bersama tim; naikkan `RULESET_VERSION` jika berubah.
2. Bantu A memakai `iter_simulate`, `explain`, `agent_history` di endpoint.

### Keputusan tim yang masih terbuka

| Topik | Catatan |
| --- | --- |
| React atau prototipe | PRD memilih React Three Fiber |
| Opini lebih bebas | PRD membatasi argumen pada daftar profil (3–8). AI mengusulkan argumen baru di tengah run memperluas PRD |
| Prompt berupa kejadian (misalnya insiden) | Model AGORA adalah sikap terhadap satu keputusan; kejadian perlu diubah AI menjadi pertanyaan keputusan. Simulasi panik/rumor ada di P1 |
| Intervensi user di tengah run | FR-17, Later. Ini yang membuat simulasi benar-benar interaktif |
| Map sesuai prompt | MVP satu map generik (D-02); template lain setelah MVP (D-03) |

---

## 10. Hal yang sering membingungkan

- **"Live" tapi semua event datang sekaligus.** Engine menghitung satu run dalam sekitar 0,1 detik, jadi event tiba dalam sekejap dan diputar 1x dari antrean. Sesuai PRD. Setelah dialog AI dipasang, latensi AI membuat event datang bertahap.
- **Percakapan satu arah.** Satu `DISCUSSION` = satu kalimat dari pembicara ke pendengar. Pendengar belum membalas; percakapan bolak-balik belum ada di PRD MVP.
- **Sedikit yang pindah kategori.** Hasil sah dari rumus dan profil contoh, bukan bug. Sebagian besar perubahan terjadi di dalam kategori yang sama.
- **Seed bukan masyarakat nyata.** Setiap seed adalah satu kemungkinan masyarakat sintetis dari profil yang sama.
- **3D butuh internet** (Three.js dari CDN). Tanpa WebGL/CDN, viewer menampilkan simulasi dalam teks.
- **Perintah `kill`/`lsof`** hanya untuk macOS/Linux. Di Windows tutup server lewat terminalnya.

---

## 11. Prompt siap tempel untuk AI coding agent

```text
Kamu melanjutkan repo AGORA di branch feat/python-simulation-engine.
Baca docs/HANDOFF-ENGINE.md sampai habis, lalu PRD di docs/AGORA-3D-MVP/AGORA-3D-MVP/docs/
(terutama 01-PRD, 03-USER-FLOWS-UX, 05-SIMULATION-RULESET, 09-API-EVENT-CONTRACTS,
14-DECISIONS-ASSUMPTIONS).

Jalankan dulu: npm run setup, lalu cd backend && uv run python -m unittest discover -s tests
(harus 29 OK). Pahami bagian 5 (yang masih sementara) dan bagian 8 (aturan wajib).

Tugas saya: [isi, misalnya "bagian A langkah 1–3 di worklist"].
Jangan ubah rumus skor, determinisme, atau kontrak event tanpa menyebutkannya.
AI tidak boleh memberi skor. Setiap perubahan baru perlu tes. Laporkan file yang diubah
dan hasil tes. Jangan commit atau push tanpa persetujuan saya.
```
