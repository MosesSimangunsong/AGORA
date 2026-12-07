# Mocap jalan CMU

Sumber cara jalan 50 karakter AGORA: rekaman manusia sungguhan dari **CMU Graphics Lab Motion Capture Database**
(mocap.cs.cmu.edu), konversi BVH oleh Bruce Hahne (cgspeed.com). Teks asli dari penyedia ada di `CMU-READMEFIRST.txt`.

## Lisensi dan atribusi

CMU: "This data is free for use in research and commercial projects worldwide." Penyedia meminta, bila hasil
dipublikasikan, menambahkan teks berikut di bagian ucapan terima kasih (laporan, makalah, halaman tentang aplikasi):

> The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.

## Isi

| File | Isi |
|---|---|
| `07_*.bvh`, `08_04.bvh` | Klip asli (subjek 07 dan 08, jalan lurus), 120 fps. Frame 0 adalah T-pose tambahan dari konversi cgspeed |
| `walk-set.json` | Siklus langkah terpilih per klip: `t0` (frame awal) dan `length` (frame satu siklus), beserta kecepatan, ayunan lengan, selisih sambungan loop |

Set sekarang: **Walk** `07_08, 07_07, 07_06, 07_01, 07_02` (1,2 sampai 1,4 m/s), **Stroll** `08_04, 07_03` (sekitar 1,0 m/s).
Karakter nomor N memakai Walk ke `N mod 5` dan Stroll ke `(N div 2) mod 2`, supaya kerumunan tidak berjalan seragam.

## Cara kerja

1. **Memilih siklus** (`analyze_cmu_walk.py`, jalankan di Blender). Untuk tiap klip dicari potongan satu siklus langkah
   yang pose awal dan akhirnya paling mirip (posisi sendi dan kecepatannya), arah jalannya lurus, dan jauh dari ujung
   klip. Hasil: tabel kecepatan, ayunan lengan, dan selisih sambungan.
2. **Retarget** (`retarget_walk.py`, mode natural, dipanggil lewat `rig_character.py --walk-mocap`):
   - Rotasi dunia tiap tulang disalin dari rekaman (pose diam sumber = T-pose frame 0), arah jalan diputar ke -Y.
   - Gerak maju pinggul dibuang secara linear (karakter bergerak di game), goyang samping dan naik-turun alami tetap.
   - Ujung siklus di-crossfade ke pose sebelum jendela agar loop mulus.
   - Kontak lantai dihitung dari tumit dan ujung kaki (bukan pergelangan), jadi tumit yang menapak lebih dulu tidak
     tenggelam. Foot locking + IK dua-tulang menghilangkan sisa luncuran akibat beda ukuran tubuh.
   - Koreksi khusus kartun (ayunan lengan dibentuk ulang, putaran pinggul paksa, langkah dipersempit) **dimatikan**:
     rekaman manusia sudah memilikinya secara alami.
3. **Build**: `python assets/blender/character-rig/build_characters.py` (mocap CMU adalah bawaan).

## Memilih klip baru

```
# unduh BVH (mirror GitHub sfd158/cmu-mocap, folder data/<subjek>/), lalu:
blender -b --factory-startup --python assets/blender/character-rig/analyze_cmu_walk.py -- <folder_bvh> cycles.json
```

Pilih klip dengan arah lurus (`arah` < 0,5°), selisih sambungan kecil (`err_rata` < 4°), dan **ayunan lengan jelas**
(`lengan` > 30°). Subjek 35 sengaja tidak dipakai: ayunan lengannya hanya 12 sampai 18°, sehingga tangan terlihat
terkunci. Klip `07_04` dikeluarkan: ayunan lengannya lemah dan dada tidak berputar berlawanan dengan pinggul.
Tambahkan hasilnya ke `walk-set.json` (salin `t0`, `length`, dan file BVH-nya).

## Angka hasil (karakter uji person1)

| Pemeriksaan | Walk | Stroll | Rumus lama |
|---|---|---|---|
| Luncuran telapak saat menapak (m/s) | 0,00 sampai 0,006 | 0,003 sampai 0,005 | 0,67 (sebelum foot locking) |
| Lengan berlawanan dengan kaki (korelasi) | -0,94 sampai -0,97 | -0,94 sampai -0,95 | - |
| Dada berlawanan dengan pinggul (korelasi) | -0,74 sampai -0,96 | -0,80 sampai -0,82 | - |
| Sambungan loop (rasio terhadap lompatan biasa) | 0,85 sampai 1,18 | 1,09 sampai 1,22 | - |
