# MVP Scope, Priorities & Cut Lines

**Status:** final MVP (v1.1) · **Source of truth:** [PRD](01-PRD.md), [Decisions](14-DECISIONS-ASSUMPTIONS.md)

## 1. Release goal

Satu demo ujung ke ujung: user mengetik prompt bebas, melihat profil skenario, menonton 50 agent berdiskusi di map generik secara real-time, lalu bisa menjelaskan **mengapa** seorang agent berubah sikap. Yang diuji adalah rantai **prompt → profil → interaksi → perubahan sikap → visual → penjelasan**.

## 2. P0 / P1 / Later

| Capability | P0 | P1 | Later |
|---|:---:|:---:|:---:|
| Prompt bebas + aturan topik sensitif | ✅ | | |
| Profil skenario oleh AI + layar konfirmasi (hanya lihat) | ✅ | | |
| 50 agent dari profil, graf sosial | ✅ | | |
| Map generik tanah kosong, 5 zona netral | ✅ | | |
| Pilih agent, kamera, cincin sikap | ✅ | | |
| Engine aturan deterministik, 5 ronde, event log, snapshot | ✅ | | |
| Event P0: ANNOUNCEMENT, DISCUSSION, STANCE_CHANGE (+ meta LLM_FALLBACK) | ✅ | | |
| Streaming SSE, tontonan real-time kecepatan 1x | ✅ | | |
| Inspector, Reason Explorer, timeline opini | ✅ | | |
| Replay dari rekaman, lompat per ronde | ✅ | | |
| Dialog AI selektif + fallback | ✅ | | |
| Laporan ringkas | ✅ | | |
| Event tambahan: PERSUASION, RUMOR, BROADCAST, REACTION | | ✅ | |
| Perbandingan A/B | | ✅ | |
| Aset 3D buatan AI (pengganti low-poly prosedural) | | ✅ | |
| Kontrol kecepatan 0.5x / 2x | | | ✅ |
| Banyak template map dipilih dari prompt | | | ✅ |
| COALITION_EVENT | | | ✅ |
| Edit profil skenario oleh user | | | ✅ |
| Intervensi user di tengah run | | | ✅ |

## 3. Explicit constraints

- **1 map** generik, **50 agent**, **5 ronde**, **3 kategori sikap**.
- **Kecepatan tontonan 1x**, durasi sekitar 3 sampai 5 menit per run.
- **Desktop-first**, kamera isometrik ortografis.
- **Event volume:** 10 sampai 20 interaksi bermakna per ronde (sekitar 50 sampai 100 per run).
- **AI:** maksimal sekitar 30 panggilan per run (1 profil, 1 nama/gaya persona, sekitar 25 dialog, 1 laporan).
- **Database:** SQLite lokal.
- **Tidak ada klaim populasi nyata**; semua persona fiktif.

## 4. Cut line 2 minggu (berlaku)

**Wajib ada:**
- prompt → profil → konfirmasi
- satu run deterministik dengan 50 avatar yang bisa diklik
- diskusi dari event asli
- timeline
- inspector dan alasan perubahan
- laporan ringkas
- replay
- satu fixture cadangan untuk demo

**Dipangkas jika waktu sempit (urutan pemangkasan):**
1. variasi tampilan karakter
2. gaya bicara yang kaya; dialog fallback dari aturan tetap ada
3. efek visual pengumuman
4. lompat per ronde di replay; replay dari awal tetap ada

**Jangan dipangkas:**
- event provenance
- validasi profil dan event
- aturan topik sensitif
- fallback demo

## 5. Out-of-scope

- Replika tempat atau individu nyata.
- Membuat dunia 3D baru dari prompt.
- 50 audio dialog dengan voice AI.
- Agent yang terus berpikir saat tidak ada event.
- Klaim prediksi kebijakan nyata.
- Multi-user real-time.
- Riset web otomatis.

## 6. Release gate checklist

- [ ] Kontrak event dan skema profil disepakati.
- [ ] Fixture bisa diputar tanpa backend AI.
- [ ] Profil tidak valid ditolak atau dikoreksi engine.
- [ ] Engine menghasilkan transisi legal dan event lengkap.
- [ ] UI tidak mengarang pertemuan atau percakapan.
- [ ] Reason Explorer menunjukkan rumus dan bukti yang benar.
- [ ] Replay memperlihatkan keadaan yang sama untuk event yang sama.
- [ ] Prompt sensitif ditolak dengan pesan ramah.
- [ ] Peringatan synthetic terlihat.
