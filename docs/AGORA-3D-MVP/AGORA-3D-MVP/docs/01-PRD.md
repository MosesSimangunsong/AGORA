# Product Requirements Document: AGORA 3D

**Nama:** AGORA, A Living Society Simulation
**Tagline:** *A Flight Simulator for Human Decisions*
**Kategori:** Multi-Agent AI Social Simulation / Decision Stress-Testing
**Versi:** PRD v1.1 (final MVP) · 23 November 2026
**Target:** MVP secepatnya, cut-line 2 minggu (P0)
**Jumlah agent:** 50 sintetis · **Ronde:** 5

Keputusan yang mengubah v1.0 tercatat di [Decisions](14-DECISIONS-ASSUMPTIONS.md).

---

## 1. Executive summary

AGORA adalah alat untuk **mengeksplorasi konsekuensi sosial suatu keputusan** lewat masyarakat sintetis. User mengetik skenario "what-if" bebas, AI menyusun profil skenario (siapa terdampak dan argumen apa yang beredar), lalu 50 agent di dunia 3D saling berdiskusi dan berubah sikap selama 5 ronde. User menonton secara real-time, klik agent untuk melihat riwayatnya, dan membaca alasan setiap perubahan sikap.

**Pembeda utama:** setiap interaksi yang terlihat di 3D berasal dari **event log** yang dicatat engine, sehingga bisa ditelusuri dan diputar ulang.

**Janji inti:** *Don't just see what changed. Watch why it changed.*

**Batasan klaim:** AGORA adalah alat eksplorasi, **bukan prediksi** perilaku manusia nyata.

## 2. Problem dan opportunity

**Problem:** pengambil keputusan sulit membayangkan dinamika sosial lanjutan dari suatu kebijakan: penyebaran informasi, tekanan kelompok, dan perubahan dukungan. Survei hanya memotret opini sesaat; grafik jaringan sulit dibaca audiens awam.

**Opportunity:** simulasi yang **mudah ditonton** (karakter 3D) sekaligus **bisa diaudit** (event log, riwayat sikap, penjelasan).

**Problem statement:**
> Bagaimana seseorang bisa mengeksplorasi respons sosial terhadap suatu kebijakan dalam masyarakat sintetis, sambil melihat **siapa berinteraksi dengan siapa, apa yang berubah, dan mengapa** perubahan itu terjadi dalam model?

## 3. Users dan jobs-to-be-done

| Pengguna | Job-to-be-done | Output |
|---|---|---|
| Pengurus kampus / organisasi | Mengeksplorasi reaksi sintetis terhadap aturan | Pergeseran dukungan dan titik konflik dalam model |
| Mahasiswa / peneliti | Mempelajari dinamika opini dan agent-based modeling | Event log, riwayat sikap, penjelasan |
| Tim produk / bisnis (nanti) | Mengeksplorasi reaksi terhadap perubahan produk atau harga | Perbandingan skenario |

**Target utama MVP:** mahasiswa dan mentor saat presentasi dan uji kegunaan.

## 4. Goals, success criteria, non-goals

### Goals
1. User bisa mengetik **prompt bebas** dan mendapat simulasi yang relevan.
2. AI menghasilkan **profil skenario** terstruktur yang divalidasi dan ditampilkan sebelum run.
3. **50 agent** dengan identitas dan sikap unik, **5 ronde**, perubahan sikap yang bisa ditelusuri.
4. Diskusi tampil **real-time** di dunia 3D, setiap animasi sosial punya event asli.
5. User bisa klik agent, melihat riwayat sikap, dan membaca **Reason Explorer**.
6. **Laporan ringkas** di akhir run.

### Demo gates
- Prompt bebas menghasilkan profil yang valid, atau pesan ramah jika ditolak.
- 50 avatar terlihat dan bisa dipilih.
- Satu run selesai ujung ke ujung tanpa event rusak.
- `setuju + netral + menolak = 50` di setiap ronde.
- Minimal satu rantai bisa diikuti: **pengumuman → diskusi → perubahan sikap → penjelasan**.
- Run tersimpan bisa diputar ulang tanpa AI.
- Target **≥30 FPS** di perangkat uji yang dicatat spesifikasinya.

### Non-goals
- Prediksi perilaku nyata atau klaim validitas statistik.
- Replika individu atau tempat nyata.
- Banyak template map (setelah MVP).
- Membuat dunia 3D dari prompt (map dan karakter adalah komponen tetap).
- 50 LLM yang berpikir terus-menerus.
- Kontrol kecepatan selain 1x (setelah MVP).

## 5. Contoh skenario

**Contoh 1:** *"Bagaimana jika kampus melarang motor?"*
**Contoh 2:** *"Bagaimana jika diperbolehkan membawa obat keras ke kampus?"*

Kedua contoh, dan prompt lain di luar kampus, berjalan di **map generik tanah kosong** yang sama. Peran persona menyesuaikan prompt. Detail di [Scenarios](10-SCENARIOS-EXPERIMENTS.md).

## 6. Core experience

1. **Input:** user mengetik prompt bebas.
2. **Konfirmasi:** AI menampilkan profil skenario (pertanyaan utama, peran dan dampak, argumen). User hanya melihat, lalu menekan "Jalankan".
3. **Persiapan:** engine membuat 50 persona dan graf sosial; dunia 3D tampil.
4. **Observe:** event dikirim satu per satu lewat SSE dan dimainkan langsung (kecepatan 1x, sekitar 3 sampai 5 menit).
5. **Inspect:** klik agent untuk melihat profil, riwayat sikap, dan alasan perubahan.
6. **Report:** laporan ringkas di akhir run.
7. **Replay:** putar ulang dari rekaman tanpa memanggil AI.

Spesifikasi layar di [User Flows & UX](03-USER-FLOWS-UX.md).

## 7. Functional requirements

| ID | Fitur | Prioritas | Acceptance criteria inti |
|---|---|---|---|
| FR-01 | Prompt bebas + aturan topik sensitif | P0 | Prompt diterima atau ditolak dengan pesan ramah |
| FR-02 | Profil skenario oleh AI | P0 | Profil terstruktur, divalidasi engine, dikunci, disimpan |
| FR-03 | Layar konfirmasi profil (hanya lihat) | P0 | Menampilkan pertanyaan utama, peran + dampak, argumen, asumsi |
| FR-04 | Pembuatan populasi | P0 | Tepat 50 agent unik dari profil; graf sosial valid |
| FR-05 | Map generik + 50 avatar | P0 | 5 zona netral; avatar bisa dipilih; pan/orbit/zoom |
| FR-06 | Simulation loop | P0 | 5 ronde; transisi legal; event log |
| FR-07 | Visualisasi event | P0 | ANNOUNCEMENT, DISCUSSION, STANCE_CHANGE dimainkan sesuai event |
| FR-08 | Agent inspector | P0 | Profil, sikap, riwayat, referensi event benar |
| FR-09 | Reason Explorer | P0 | Faktor rumus + event penyebab |
| FR-10 | Timeline opini | P0 | 3 kategori per ronde, konsisten dengan snapshot |
| FR-11 | Replay | P0 | Dari event + snapshot, tanpa AI; kecepatan 1x; lompat per ronde |
| FR-12 | Laporan ringkas | P0 | Distribusi akhir, 2 sampai 3 titik balik, asumsi, peringatan synthetic |
| FR-13 | Perbandingan A/B | P1 | Baseline identik; selisih dari hasil run |
| FR-14 | Event tambahan (PERSUASION, RUMOR, BROADCAST, REACTION) | P1 | Masing-masing punya visual dan bukti |
| FR-15 | Kontrol kecepatan 0.5x / 2x | Later | |
| FR-16 | Template map lain dipilih otomatis dari prompt | Later | |
| FR-17 | Intervensi user di tengah run | Later | |

### Perilaku penting
- **Live** berarti event dikirim begitu engine selesai memproses; renderer menginterpolasi gerakan.
- **Gerak ambient** (jalan, diam) boleh dekoratif. Bicara dan perubahan sikap **wajib** punya event.
- **Dialog** hanya dari teks di event; browser tidak mengarang.
- **Pause** menghentikan tontonan, bukan engine.
- **Replay** memakai event dan snapshot yang sama, tanpa AI.

## 8. Simulation requirements

**Model:** profil skenario dari AI (sekali di awal) + engine aturan deterministik + LLM selektif untuk dialog.

- Sikap: skor -100..100. `≤ -21` menolak, `-20..20` netral, `≥ 21` setuju.
- Sikap awal = dampak peran dari profil + variasi per orang (seed).
- Perubahan sikap = kekuatan argumen × kepercayaan × mudahnya dibujuk × relevansi kepentingan.
- Setiap ronde: perceive → schedule → propose → validate → apply → record → broadcast.
- Target 10 sampai 20 interaksi bermakna per ronde.

Detail rumus di [Ruleset](05-SIMULATION-RULESET.md), profil dan persona di [Agents](06-AGENTS-PERSONA-MEMORY.md).

## 9. 3D experience requirements

- **Map:** satu map generik tanah kosong (lapangan, jalan bersilang), low-poly.
- **Zona:** Pusat, Area Utara, Selatan, Timur, Barat.
- **Kamera:** isometrik ortografis, orbit/pan/zoom dibatasi area map, tombol reset.
- **Avatar:** badan generik dengan tampilan dari kosakata tetap; label nama; cincin sikap biru/abu/merah plus ikon teks.
- **State:** IDLE, WALK, TALK, LISTEN, REACT.
- **Fallback:** event list dan timeline tetap terbaca tanpa 3D.

Detail di [3D Visualization](07-3D-VISUALIZATION.md).

## 10. Data, API, analytics

- **Entitas:** Scenario (prompt + profil), SimulationRun, Agent, SocialEdge, SimulationEvent, Snapshot.
- **API:** REST `/api/v1` + SSE untuk event. Reconnect memakai `sequence_no` / `Last-Event-ID`.
- **Metrik:** jumlah per kategori, jumlah perubahan, jumlah interaksi, lintasan sikap per agent.

Detail di [Data Model](08-DATA-MODEL.md) dan [API Contracts](09-API-EVENT-CONTRACTS.md).

## 11. Technical stack

| Layer | Pilihan |
|---|---|
| Web | Vite + React + TypeScript |
| 3D | Three.js + React Three Fiber + Drei |
| State / chart | Zustand + Recharts |
| Backend | Python 3.12 + FastAPI + Pydantic, dikelola `uv` |
| Engine | Custom Python scheduler + rules |
| Graf sosial | NetworkX |
| Database | SQLite + SQLAlchemy + Alembic (siap pindah ke PostgreSQL) |
| Streaming | Server-Sent Events |
| AI | OpenAI (model diatur di `.env`), maks sekitar 30 panggilan per run |
| Testing | Pytest, Vitest, Playwright |

**Tidak dibutuhkan di MVP:** Next.js, PostgreSQL server, Redis, worker terpisah, Unity/Unreal, vector DB, riset web otomatis.

## 12. Non-functional requirements

- **Performance:** ≥30 FPS dengan 50 avatar di perangkat uji yang dicatat.
- **Correctness:** event tervalidasi, urutan stabil, snapshot konsisten.
- **Reliability:** status run queued/running/completed/failed; fallback dialog jika AI gagal; demo dari fixture.
- **Security:** kunci AI hanya di backend; batas panjang prompt, jumlah panggilan, dan waktu per run; aturan topik sensitif.
- **Transparency:** label "synthetic", profil asumsi, dan batasan tampil di UI dan laporan.
- **Portabilitas:** jalan di Windows dan Mac tanpa install database.

## 13. Definition of done (P0)

- [ ] Prompt bebas diterima, atau ditolak dengan pesan ramah.
- [ ] Profil skenario valid tampil di layar konfirmasi.
- [ ] 50 agent dengan state unik muncul dan bisa dipilih.
- [ ] Engine menyelesaikan 5 ronde dengan event log valid.
- [ ] Diskusi tampil real-time dan berasal dari event.
- [ ] Perubahan sikap berasal dari rumus, bukan animasi.
- [ ] Inspector dan Reason Explorer menampilkan data yang benar.
- [ ] Hitungan timeline cocok dengan snapshot setiap ronde.
- [ ] Laporan ringkas tampil di akhir run.
- [ ] Replay lengkap tanpa AI.
- [ ] Fallback dan error teruji; kunci AI tidak bocor ke browser.
- [ ] Peringatan synthetic terlihat jelas.

## 14. Roadmap ringkas

Cut-line 2 minggu. Detail harian di [Roadmap](12-ROADMAP.md).

- **Minggu 1:** kontrak event + fixture, map + 50 avatar memainkan fixture, engine deterministik, profil skenario AI.
- **Minggu 2:** SSE + database + replay, inspector + Reason Explorer + timeline, dialog AI, laporan, pengujian.

## 15. Risks

| Risiko | Mitigasi |
|---|---|
| Profil AI bias atau angkanya aneh | Validasi batas angka; profil ditampilkan ke user; disimpan per run |
| Prompt berbahaya | Aturan topik sensitif + pesan ramah |
| 3D menarik tapi tidak bermakna | Semua klaim sosial didukung event |
| Latensi dan biaya AI | AI hanya untuk profil, nama, dialog terpilih, laporan; batas panggilan; fallback |
| Tenggat sempit | Cut-line P0 ketat; fixture memungkinkan kerja paralel |
| Hasil disalahartikan sebagai prediksi | Label synthetic dan asumsi di setiap layar hasil |

## 16. Dokumen terkait

[MVP Scope](02-MVP-SCOPE.md) · [User Flows](03-USER-FLOWS-UX.md) · [Architecture](04-SYSTEM-ARCHITECTURE.md) · [Ruleset](05-SIMULATION-RULESET.md) · [Agents](06-AGENTS-PERSONA-MEMORY.md) · [3D](07-3D-VISUALIZATION.md) · [Data Model](08-DATA-MODEL.md) · [API](09-API-EVENT-CONTRACTS.md) · [Scenarios](10-SCENARIOS-EXPERIMENTS.md) · [Roadmap](12-ROADMAP.md) · [Decisions](14-DECISIONS-ASSUMPTIONS.md)
