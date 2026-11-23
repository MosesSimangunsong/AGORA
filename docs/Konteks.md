# CLAUDE.md: Konteks Proyek AGORA

File ini dibaca otomatis oleh Claude Code. Isinya konteks produk, keputusan final, dan aturan kerja. Sumber kebenaran lengkap ada di paket dokumen `docs/AGORA-3D-MVP/AGORA-3D-MVP/` (README + `docs/01` sampai `docs/14`). Mulai dari `docs/14-DECISIONS-ASSUMPTIONS.md` (keputusan final). Jika file ini bertentangan dengan paket tersebut, **paket tersebut yang menang**.

Versi file ini diperbarui 23 November 2026 untuk mengikuti PRD v1.1 (final MVP). Isi lama (simulasi bebas kebakaran/banjir lewat chatbot) sudah **tidak berlaku**.

## Cara berkomunikasi

- Gunakan **Bahasa Indonesia** saat menjelaskan ke tim. Komentar kode juga Bahasa Indonesia.
- Nama variabel, fungsi, dan file tetap Bahasa Inggris.
- Tim: 4 fullstack engineer (3 laptop Windows, 1 Mac). Semua perintah dan script harus jalan di keduanya: hindari script khusus bash/PowerShell, utamakan npm scripts dan `uv`.

## Produk dalam 1 paragraf

AGORA 3D ("A Flight Simulator for Human Decisions") adalah alat **eksplorasi dan stress-test keputusan** lewat masyarakat sintetis. Pengguna mengetik skenario "what-if" bebas (contoh: *"Bagaimana jika kampus melarang motor?"*), AI menyusun profil skenario yang ditampilkan untuk dikonfirmasi, lalu pengguna menonton **50 agent sintetis** di map 3D generik saling berdiskusi secara real-time dan berubah sikap selama **5 ronde**. Pengguna bisa klik agent, melihat riwayat sikap, dan membuka **Reason Explorer** untuk tahu *mengapa* sikap berubah. Semua kejadian sosial berasal dari **event log** yang dicatat engine; UI hanya memvisualisasikannya.

**Janji inti:** *Don't just see what changed. Watch why it changed.*

**Batasan klaim:** hasil adalah eksplorasi masyarakat sintetis, **bukan prediksi** perilaku nyata. Peringatan "synthetic" harus terlihat jelas di UI dan laporan.

## Keputusan final

| Topik | Keputusan |
| --- | --- |
| Input | **Prompt bebas (P0)** + aturan topik sensitif. Prompt di luar kampus tetap dijalankan |
| Profil skenario | AI membuat profil terstruktur sekali (pertanyaan utama, peran + dampak, kepentingan, argumen). Engine memvalidasi lalu mengunci. User **hanya melihat**, tidak mengedit |
| Populasi | Tepat 50 agent; peran (3 sampai 7) ditentukan profil sesuai prompt. Data fiktif |
| Tenggat | Secepatnya, cut-line 2 minggu (P0). Rencana harian di `12-ROADMAP.md` |
| Ronde | 5 ronde, target 10 sampai 20 interaksi bermakna per ronde |
| Sikap | Skor -100..100. `<= -21` oppose, `-20..20` neutral, `>= 21` support. Label diturunkan dari skor |
| Engine | Aturan deterministik + seed. Rumus pengaruh ada di `05-SIMULATION-RULESET.md`. Hanya engine yang boleh mengubah sikap |
| LLM | OpenAI, maks sekitar 30 panggilan per run: profil, nama/bio, dialog terpilih, laporan. Tidak boleh mengubah state atau menentukan skor. Jika gagal, kalimat cadangan + `LLM_FALLBACK` |
| Gaya bicara | Peran kasual informal Jakarta (lu/gue); peran formal (dosen, pejabat, aparat) sopan |
| Event P0 | `ANNOUNCEMENT`, `DISCUSSION`, `STANCE_CHANGE`, meta `LLM_FALLBACK`. Event lain P1/Later |
| Peran user | Menonton **dan menyelidiki**: klik agent, inspector, Reason Explorer, event feed, timeline, playback |
| Visual | **Satu map generik tanah kosong** untuk semua prompt (template map lain setelah MVP). Low-poly, kamera isometrik ortografis, 5 zona netral (`center`, `north`, `south`, `east`, `west`). Badan karakter generik dari kosakata `appearance`. Cincin sikap biru/abu/merah plus ikon teks. Prototipe: `prototypes/world-demo/` |
| Tontonan | Real-time, **kecepatan 1x saja**, sekitar 3 sampai 5 menit per run |
| Laporan | Ringkas (P0): distribusi akhir, 2 sampai 3 titik balik, asumsi profil, peringatan synthetic |
| Aturan visual | Idle/jalan boleh dekoratif. Bicara, bisik, aliansi, perubahan sikap **wajib** punya event asli. Browser tidak boleh mengarang |
| Streaming | SSE (`/api/v1/simulations/{id}/stream`) dengan `sequence_no` dan `Last-Event-ID`. Kontrak di `09-API-EVENT-CONTRACTS.md` |
| Replay | Dari event + snapshot tiap ronde, **tanpa memanggil LLM** |
| Pause | Menghentikan playback visual, bukan worker |
| Penyimpanan | SQLite (SQLAlchemy + Alembic), skema siap pindah ke PostgreSQL |
| Backend | Python + FastAPI + Pydantic, simulasi sebagai proses latar di FastAPI, NetworkX untuk graf sosial, logika agent dibuat sendiri |
| Frontend | Vite + React + TypeScript + React Three Fiber + Drei + Zustand + Recharts (tidak pindah ke Next.js) |
| Demo | Live, dengan fixture rekaman sebagai cadangan, di laptop siapa pun di tim |

**Di luar MVP:** banyak template map, kontrol kecepatan selain 1x, edit profil oleh user, intervensi di tengah simulasi, riset web otomatis, voice, multi-user.

**P1 (jika waktu cukup):** perbandingan A/B, event tambahan (PERSUASION, RUMOR, BROADCAST, REACTION), aset 3D buatan AI.

## Prinsip yang tidak boleh dilanggar

1. **Event provenance:** setiap perubahan sikap punya `STANCE_CHANGE` dengan `cause_event_ids`, sebelum/sesudah, dan faktor aturan.
2. **Tidak ada event palsu:** jika tidak ada interaksi yang valid, jangan buat animasi supaya terlihat ramai.
3. **Frontend bukan sumber kebenaran:** tidak menghitung sikap dari teks atau posisi 3D.
4. **Invarian:** `support + neutral + oppose = 50` di setiap snapshot; skor di [-100,100]; `sequence_no` monoton dan unik per run; replay menghasilkan state akhir identik.
5. **Agent tidak telepati:** hanya boleh mengutip informasi yang sudah diterima lewat jalur valid.
6. **Perubahan aturan/skema** wajib menaikkan versi ruleset/kontrak dan memperbarui dokumen terkait.
7. Jangan ubah aturan engine diam-diam demi demo yang lebih dramatis.

## Perintah

```
npm run setup          # install semua (sekali)
npm run dev            # backend :8000 + frontend :5173 sekaligus
npm run build          # cek TypeScript + build frontend
cd backend && uv add <lib>               # tambah library Python
npm install <lib> --prefix frontend      # tambah library frontend
```

Cek cepat: `http://localhost:5173/api/health`.

## Status kode saat ini (starter hello world, belum sesuai paket baru)

Kode di repo masih dari versi lama: chatbot lalu WebSocket `/ws/simulation`, 4 persona kapsul, gelembung chat, laporan contoh. Ini **belum** memakai event log, SSE, database, 50 agent, atau inspector. Perlu dimigrasi bertahap (lihat rencana migrasi yang disepakati tim).

Komponen map generik dan karakter sudah diprototipekan di `prototypes/world-demo/` (Three.js biasa, dibuka dengan Live Server). Saat dipindah ke frontend, logika karakter, ambient, sutradara, dan kosakata dipakai ulang; scene, kamera, dan label diganti R3F + Drei.
## Hal yang perlu diperhatikan

- **Performa:** target minimal 30 FPS dengan 50 avatar di perangkat uji yang dicatat spesifikasinya. Tanpa fisika per agent, batasi cahaya/bayangan/partikel, interpolasi posisi di frame loop (bukan re-render React per frame).
- **Kejujuran status UI:** tampilkan `Live updates` hanya jika benar-benar menerima SSE, `Replay` jika dari rekaman. Saat menunggu engine, tampilkan "belum ada event baru", jangan pura-pura ada percakapan.
- **Biaya API:** batas panggilan LLM, token, dan waktu per run. Simpan keluaran LLM agar replay setia.
- **Rahasia:** jangan commit `.env`. Tambahkan variabel baru ke `.env.example`. Kunci LLM hanya di backend.
- **Teks dialog:** render sebagai teks aman, jangan pernah sebagai HTML.

## Kebiasaan kerja

- Branch per user story, lalu Pull Request ke `main`.
- Sebelum PR: `npm run build` lolos dan demo dari fixture masih jalan.
- Commit kecil dan sering; pesan commit Bahasa Indonesia singkat.
- Setiap fitur punya owner, prioritas (P0/P1), acceptance criteria, dan bukti pengujian.
