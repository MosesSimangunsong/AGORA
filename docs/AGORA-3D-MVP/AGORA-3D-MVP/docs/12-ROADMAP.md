# Delivery Roadmap (cut-line 2 minggu)

**Versi:** v1.1 · **Tenggat:** secepatnya (D-09) · **Perkiraan:** 10 hari kerja. Jika mulai Senin 23 November 2026, target demo Jumat 4 Desember 2026.

## 1. Prinsip

- **Kontrak dulu.** Hari 1 menyepakati kosakata, skema profil, dan format event, supaya 4 orang bisa kerja paralel.
- **Fixture dulu.** Tim visual tidak menunggu engine; memakai file event contoh.
- **Selalu bisa didemokan.** Setiap merge ke `main` menjaga alur ujung ke ujung tetap jalan.

## 2. Peran

| Kode | Peran |
|---|---|
| **V** | 3D / Visual |
| **S** | Sutradara + UI |
| **E** | Engine |
| **A** | AI + API |

## 3. Rencana harian

### Minggu 1: fondasi dan alur fixture

| Hari | V | S | E | A |
|---|---|---|---|---|
| 1 | Sepakati kosakata zona + appearance | Sepakati format event + store | Sepakati skema profil + state agent | Sepakati endpoint + tulis fixture JSON (1 run lengkap) |
| 2 | Port map generik + karakter dari prototipe ke R3F | Director + antrean di React, memutar fixture | Generator populasi dari profil (seeded) | Safety filter + prompt profil skenario |
| 3 | 50 avatar, label, cincin sikap | Event feed + label Live/Replay | Graf sosial (NetworkX) + scheduler | Validator profil + endpoint `POST /scenarios` |
| 4 | Animasi talk/listen/react, gelembung | Layar input prompt + konfirmasi profil | Rumus pengaruh + event DISCUSSION / STANCE_CHANGE | SQLite + tabel + simpan event |
| 5 | Kamera, batas map, klik agent | Inspector (data dari fixture) | 5 ronde + snapshot + invarian (pytest) | Endpoint run + agents + events |

**Target akhir minggu 1:** prompt → profil tampil; fixture diputar lengkap di 3D; engine menghasilkan event valid via test.

### Minggu 2: integrasi live dan penyelesaian

| Hari | V | S | E | A |
|---|---|---|---|---|
| 6 | Optimasi 50 avatar (ukur FPS) | Sambung store ke SSE | Integrasi engine ke task latar | SSE + reconnect `Last-Event-ID` |
| 7 | Efek pengumuman, highlight zona | Reason Explorer | Endpoint explanation + history | Dialog AI batch + fallback + `LLM_FALLBACK` |
| 8 | Polesan visual, reduced motion | Timeline opini + lompat ronde (replay) | Metrik per ronde | Nama/bio AI + laporan AI |
| 9 | Bug fix visual | Laporan ringkas + state error | Uji replay = state akhir | Batas biaya + uji 3 contoh prompt |
| 10 | Uji ujung ke ujung bersama, rekam fixture cadangan, latihan demo | | | |

**Target akhir minggu 2:** semua Definition of Done P0 di [PRD](01-PRD.md) terpenuhi.

## 4. Titik integrasi kritis

| Kapan | Apa | Risiko jika telat |
|---|---|---|
| Hari 1 | Kontrak disepakati | Semua kerja paralel terhambat |
| Hari 5 | Fixture diputar penuh di 3D | Visual tidak siap untuk data live |
| Hari 6 | Engine → SSE → frontend tersambung | Tidak ada demo live |
| Hari 9 | Fixture cadangan direkam | Demo bergantung internet/AI |

## 5. Urutan pemangkasan jika telat

1. Variasi tampilan karakter.
2. Gaya bicara kaya (pakai kalimat cadangan).
3. Efek pengumuman.
4. Lompat ronde (replay dari awal tetap ada).

**Tidak boleh dipangkas:**
- event provenance
- validasi
- aturan topik sensitif
- fallback demo

## 6. Definition of done per fitur

- Punya owner dan prioritas.
- Acceptance criteria di dokumen terkait terpenuhi.
- Ada bukti uji (test otomatis atau langkah manual yang tercatat).
- `npm run build` lolos dan alur fixture tetap jalan.
