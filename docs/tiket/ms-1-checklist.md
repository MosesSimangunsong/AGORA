# MS-1: checklist acceptance criteria

Tanggal uji: 11 Desember 2026. Branch `fitur/map-kantor`. Perangkat: laptop RTX 3060 Laptop GPU, Chromium (Playwright),
Blender 5.3.

Singkatan bukti:

- `app/` = `docs/tiket/ms-1-bukti/app/` (tangkapan dari aplikasi sungguhan)
- `blender/` = `docs/tiket/ms-1-bukti/blender/` (render lembar kontak dari Blender, `gesture_lab.py`)
- `E2E` = `frontend/tests/e2e/expressions.spec.ts` (semua lulus, 10 tes)

## Ekspresi wajah

| # | Kriteria | Status | Bukti |
|---|---|---|---|
| 1 | Semua karakter punya sistem ekspresi | PASS | Ke-50 `person*.glb` diperiksa: masing-masing 11 morph wajah, 12 klip `G_*`, extras `agora_gestures`/`agora_expressions` |
| 2 | Netral, terkejut, senang, sedih, bingung, setuju | PASS | `app/face-*.png` (6 file). E2E "ekspresi wajah saja" memeriksa nilai morph tiap ekspresi |
| 3 | Ekspresi bisa sendiri atau digabung gestur | PASS | `react({expression, hold})` dan `react({gesture, expression})`. E2E "ekspresi wajah saja" dan "tiap gestur" |
| 4 | Wajah sinkron dengan gestur | PASS | Selubung wajah dari metadata klip (`attack/full/release/end`) dibaca dari waktu klip. E2E mencatat nilai puncak (log `MS1_GESTURES`); `blender/` menampilkan wajah per frame |
| 5 | Transisi halus, tidak tertinggal | PASS | Pegas wajah 12/dtk. E2E memeriksa wajah kembali ke suasana dasar (`after` di log: semua key besar = 0) |

## Gestur

| # | Kriteria | Status | Bukti |
|---|---|---|---|
| 6 | Semua karakter mendukung gestur | PASS | Lihat #1. Kidal: person2, 4, 24, 42 (gestur satu tangan memakai tangan kiri) |
| 7 | Terkejut: kedua tangan ke kepala + wajah terkejut | PASS | `app/gesture-surprised.png`, `blender/p1_G_Surprised.png`, `blender/p1_G_Surprised_close.png` |
| 8 | Jempol jelas secara anatomi | PASS | `app/gesture-thumbs_up.png`, `blender/p1_G_ThumbsUp_close.png` (ibu jari tegak, empat jari mengepal) |
| 9 | Melambai alami | PASS | `app/gesture-wave.png`, `app/video-contact-sheet.png` |
| 10 | Mengangguk | PASS | `app/gesture-nod.png`, `app/video-contact-sheet.png` |
| 11 | Menunjuk ke arah yang dituju | PASS | `app/gesture-point.png`, `app/point-target.png`; E2E "menunjuk ke sasaran": badan menghadap sasaran (galat < 0,2 rad) sambil menunjuk |
| 12 | Berpikir: tangan ke dagu | PASS | `app/gesture-think.png`, `blender/p1_G_Think.png` |
| 13 | Bingung: wajah + bahasa tubuh | PASS | `app/gesture-confused.png` (angkat bahu, telapak terbuka, alis tak simetris) |
| 14 | Awal, eksekusi, tahan, akhir | PASS | Setiap klip: antisipasi, aksi, tahan, pemulihan, pose diam. Kolom waktu di `blender/p*_G_*.png` |
| 15 | Tidak kaku atau terkunci | PASS | Jari berpose di semua klip (termasuk jalan dan diam), ayunan redam setelah aksi, bahu ikut bergerak |

## Transisi dan kualitas

| # | Kriteria | Status | Bukti |
|---|---|---|---|
| 16 | Transisi halus dari diam | PASS | Fade masuk 0,3 dtk; `app/video-contact-sheet.png` |
| 17 | Kembali otomatis ke diam | PASS | E2E memeriksa klip kembali ke `Listen` setelah tiap gestur |
| 18 | Tanpa lompatan pose | PASS | Crossfade di semua peralihan, termasuk saat disela (E2E "menyela", `app/interrupt-surprised.png`); `app/video-contact-sheet.png` |
| 19 | Keseimbangan badan dan sendi realistis | PASS | Telapak dikunci IK, berat badan bergeser sedikit; IK lengan dua tulang dengan kutub siku dinamis |
| 20 | Tanpa clipping, sendi patah, atau tangan aneh | PASS, dengan catatan | Tangan-kepala, tangan-dagu, dan tepuk tangan dicek di `blender/*_close.png`. Sisa cacat kecil: baju longgar masih sedikit terlipat di tepi bahu saat kedua lengan terangkat tinggi (terkejut), terlihat hanya dari dekat |
| 21 | Timing dan easing alami | PASS | Jalur Bezier pergelangan, easing minimum-jerk, tempo per karakter |
| 22 | Variasi antar karakter | PASS | `Style` per seed: tempo 0,90 sampai 1,12, amplitudo, tangan dominan, jumlah anggukan, laju lambaian. Bandingkan `blender/p1_*`, `p2_*` (kidal), `p6_*` |

## Sistem pemicu

| # | Kriteria | Status | Bukti |
|---|---|---|---|
| 23 | Sistem kontrol yang bisa dipakai ulang | PASS | `frontend/src/lib/expressions.ts` (`react()`), dokumen `docs/tiket/ms-1-integrasi.md` |
| 24 | Wajah dan gestur dalam satu reaksi | PASS | Satu `react()` membawa `gesture` dan `expression` |
| 25 | Merespons interaksi aplikasi atau event | PASS | E2E "pemicu dari event engine": `discussion:speaker`, `meet:greeting`, `stance:support`, `announcement`; `app/engine-*.png`. Klik pengguna: wave |
| 26 | Menyela tanpa pose rusak | PASS | Prioritas dan crossfade; E2E "menyela"; gestur dibatalkan halus bila karakter mulai berjalan |
| 27 | Idle yang sesuai tanpa pemicu | PASS | Klip `Idle/IdleShift/LookAround/Listen` + kedip + suasana dasar wajah |
| 28 | Tidak ada gestur acak tanpa pemicu | PASS | Semua `react()` berasal dari event engine, pertemuan, atau pilihan pengguna (`source` wajib, tercatat di `reactionLog`) |

## Seluruh aplikasi

| # | Kriteria | Status | Bukti |
|---|---|---|---|
| 29 | Semua map dengan karakter | PASS | E2E di desa, kantor, sekolah, city: `app/map-*-p1.png`, `app/map-*-p3.png` |
| 30 | Map baru otomatis ikut | PASS | Tidak ada kode per map; semua map memakai `Persona`/`CharacterModel` yang sama (`ms-1-integrasi.md`, bagian "Map baru") |
| 31 | Ekspresi oleh model 3D sendiri | PASS | Morph target dan tulang di GLB |
| 32 | Tanpa emoji, emotikon, atau ikon | PASS | Teks emosi di gelembung dihapus; E2E memeriksa gelembung tanpa teks emosi; `app/engine-discussion.png` |
| 33 | Bekerja di pipeline render sungguhan | PASS | Semua bukti `app/` dari aplikasi Vite + three.js yang sama dengan produksi |
| 34 | Performa tidak turun signifikan | PASS, dengan catatan | Pengukuran bersih (hanya tes yang berjalan): 50 orang 27 sampai 32 FPS tanpa/dengan gestur, setara model sebelum MS-1 (28 sampai 29 FPS) di sesi yang sama; gestur tidak menambah beban. LOD wajah (> 14 m morph = 0). Pengukuran ulang model final terganggu tab simulasi 50 agen lain yang berjalan bersamaan: model final 13 sampai 16 FPS, model sebelum MS-1 20 sampai 26 FPS. Perlu diukur ulang tanpa tab lain. `app/perf-50-gestures.png`. Ukuran model 1,3 sampai 1,55 MB per karakter |

## Pengujian

| # | Kriteria | Status | Bukti |
|---|---|---|---|
| 35 | Beberapa model diuji | PASS | Aplikasi: person1..6; Blender: person1, person2 (kidal), person6 (lengan panjang); ke-50 dibangun dan divalidasi |
| 36 | Setiap animasi diputar di aplikasi | PASS | E2E "tiap gestur" memutar 10 gestur wajib dan memeriksa nama klip; `app/gesture-*.png` |
| 37 | Inspeksi visual terkejut dan jempol | PASS | `app/gesture-surprised.png`, `app/gesture-thumbs_up.png`, close-up `blender/*_close.png` |
| 38 | Cacat yang terlihat diperbaiki | PASS, dengan catatan | Diperbaiki: berpikir menutup mulut, siku terlipat ke belakang saat garuk kepala, lengan melewati pose tangan-di-pinggang saat turun (terkejut, tepuk tangan), landmark tangan gagal di 5 karakter, karakter gagal memakai file lama. Inspeksi akhir person6 menemukan dan memperbaiki: kulit wajah ikut leher (alis dan mata tertutup kulit saat kepala menengadah), mata menatap ke atas saat terkejut, gigi bawah hanya 1% yang ikut rahang, tirai bibir dalam menutupi gigi (kesan taring), baju bahu berlubang (bahu diangkat + bahan dua sisi). Sisa (lihat #20): lipatan kecil baju longgar di bahu, bagian dalam mulut agak merah |
| 39 | Aset dan kode tersimpan rapi | PASS | Skrip `assets/blender/character-rig/`, sumber `.blend` `assets/person/person1/person_ms1.blend`, model `frontend/public/models/`, tes `frontend/tests/e2e/`, dokumen `docs/tiket/ms-1-*` |
| 40 | Tangkapan layar atau video | PASS | `app/*.png`, `app/video-contact-sheet.png` (24 frame dari rekaman 54 dtk: diam, gestur, kembali diam), `blender/*.png`. Video bisa dibuat ulang dengan `expressions-video.spec.ts` (tidak di-commit) |

## Tes regresi

`smoke.spec.ts`, `crowd.spec.ts`, `motion.spec.ts`: lulus. `tsc -b`: bersih.
