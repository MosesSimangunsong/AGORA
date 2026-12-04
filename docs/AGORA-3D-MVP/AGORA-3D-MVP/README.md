# AGORA 3D: A Living Society Simulation

> **A Flight Simulator for Human Decisions.**
> **Status:** dokumentasi desain MVP final (v1.1), belum menyatakan fitur sudah diimplementasikan.
> **Versi dokumen:** 1.1 · 23 November 2026 · **Bahasa:** Indonesia

AGORA adalah **multi-agent social simulation** dengan visualisasi 3D. User mengetik skenario "what-if" bebas, AI menyusun profil skenario, lalu 50 agent sintetis berdiskusi dan berubah sikap secara real-time di sebuah map generik. User bisa klik agent dan melihat **mengapa** sikapnya berubah.

**Pembeda:** **event-driven 3D yang bisa dijelaskan.** Setiap percakapan dan perubahan sikap tercatat di event log; UI hanya memvisualisasikan yang dicatat engine.

> **Batasan klaim:** hasil adalah eksplorasi masyarakat sintetis untuk *decision stress-testing*, **bukan prediksi empiris**.

## Mulai dari mana?

| Urutan | Dokumen | Untuk siapa | Isi |
|---|---|---|---|
| 1 | [Decisions](docs/14-DECISIONS-ASSUMPTIONS.md) | Seluruh tim | **Keputusan final** yang mengubah v1.0 |
| 2 | [PRD](docs/01-PRD.md) | Seluruh tim, mentor | Tujuan, requirements, acceptance criteria |
| 3 | [MVP Scope](docs/02-MVP-SCOPE.md) | PM, tech lead | P0/P1/Later, cut-line 2 minggu |
| 4 | [User Flows & UX](docs/03-USER-FLOWS-UX.md) | Sutradara + UI | Layar, state, user stories |
| 5 | [System Architecture](docs/04-SYSTEM-ARCHITECTURE.md) | Backend, frontend | Komponen, alur, topologi lokal |
| 6 | [Simulation Ruleset](docs/05-SIMULATION-RULESET.md) | Engine | Profil skenario, rumus, invarian |
| 7 | [Agents, Persona & Memory](docs/06-AGENTS-PERSONA-MEMORY.md) | Engine, AI | Populasi dari profil, kontrak AI |
| 8 | [3D Visualization](docs/07-3D-VISUALIZATION.md) | Visual | Map generik, komponen, event → visual |
| 9 | [Data Model](docs/08-DATA-MODEL.md) | Backend | Skema SQLite |
| 10 | [API & Event Contracts](docs/09-API-EVENT-CONTRACTS.md) | Full-stack | Endpoint, event, SSE |
| 11 | [Scenarios & Experiments](docs/10-SCENARIOS-EXPERIMENTS.md) | PM, analyst | Contoh prompt, laporan, A/B |
| 12 | [Roadmap](docs/12-ROADMAP.md) | Tim proyek | Rencana 10 hari, pembagian kerja |

Belum ditulis (menyusul setelah MVP): 11 Testing & Validation, 13 Demo & Pitch, 15 References.

## Ringkasan target MVP

- **Input:** prompt bebas + aturan topik sensitif.
- **Profil skenario:** dibuat AI sekali, divalidasi dan dikunci engine, user hanya melihat.
- **Dunia:** satu map generik tanah kosong, 5 zona netral.
- **Populasi:** 50 agent, peran menyesuaikan prompt.
- **Simulasi:** 5 ronde, engine aturan deterministik, AI hanya untuk profil, nama, dialog terpilih, dan laporan.
- **Tontonan:** real-time lewat SSE, kecepatan 1x, sekitar 3 sampai 5 menit.
- **Explainability:** event feed, timeline opini, inspector, Reason Explorer.
- **Laporan ringkas** di akhir, **replay** tanpa AI.
- **P1:** perbandingan A/B, event tambahan.

## Stack

Vite + React + TypeScript + React Three Fiber · FastAPI + Pydantic + NetworkX · SQLite · SSE · OpenAI. Detail di [PRD](docs/01-PRD.md) bagian 11.

## Prototipe

`prototypes/world-demo/` di root repo: map generik + 5 agent berjalan, dengan struktur komponen yang dipakai MVP (kosakata, karakter, casting, ambient, sutradara).

## Working agreement

- Setiap fitur punya owner, prioritas, acceptance criteria, dan bukti uji.
- Jangan mengubah aturan engine diam-diam demi demo yang lebih dramatis.
- Pisahkan hasil synthetic, asumsi profil, dan fakta di UI serta laporan.
- Perubahan skema atau aturan menaikkan versi dan memperbarui dokumen terkait.

## Rujukan

Terinspirasi MiroFish, Nira Simulation World, dan proyek simulasi agent lain. AGORA **tidak mengklaim** sebagai penemu pertama visualisasi 3D masyarakat agent.
