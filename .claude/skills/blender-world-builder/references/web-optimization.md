# Optimasi untuk web (Three.js / GLB)

Anggaran per-map resmi sudah ada di `agora-blender-architect/references/quality.md`: **200.000 tris
total map (termasuk instans)**, **16 MB per GLB**, **sisi tekstur ≤2048 px** (detail kecil 512-1024 px).
Jangan buat anggaran kedua yang berbeda di sini — bagian ini hanya menjabarkan CARA mencapainya per
jenis aset, supaya tidak dihabiskan di objek yang salah.

## Alokasi anggaran tris (panduan, bukan aturan keras)

| Peran objek | Anggaran tris wajar (sebelum instancing) |
|---|---|
| Struktur utama (dinding gedung, lantai, atap) per modul 1-2 m² | 500 - 3.000 |
| Furnitur/prop berulang (meja, kursi, rak, tiang lampu) | 1.000 - 8.000 |
| Hero/landmark tunggal per zona (menara jam, lobi utama, signage besar) | 8.000 - 25.000 |
| Detail kecil (gagang pintu, dekorasi, ventilasi) | 50 - 500, atau gabung ke mesh induk |

Hero per zona boleh lebih tinggi SELAMA total map tetap di bawah 200k — hitung total sebelum commit ke
hero mewah di banyak zona sekaligus.

## Instancing

- Semua objek berulang (kursi kelas, lampu jalan, pohon, tiang, bangku taman) WAJIB satu mesh dasar
  dipakai ulang via `placements` di manifest (lihat contract.md), bukan mesh unik per instans.
  `build.py`/Three.js menangani penempatan; tugas Blender hanya memastikan satu sumber bersih per jenis.
- Variasi terkendali (warna/rotasi acak kecil) dilakukan di level placement/material, bukan dengan
  menduplikasi geometri per instans.

## LOD

- Pakai `bkit.lod.make_lods()` untuk objek besar yang dilihat dari jauh (gedung, massa bangunan, pohon
  besar). Rasio default `lod.py`: LOD1 ~50%, LOD2 ~20-25%. Bandingkan render clay tiap LOD sebelum dipakai
  — jangan percaya persentase angka saja, siluet bisa rusak pada bentuk tipis (kusen, railing).
- Objek kecil (<200 tris, lihat `lod.py: min_tris`) tidak perlu LOD — potensi hemat kecil, risiko rusak bentuk.
- Map AGORA dilihat dari sudut isometrik/atas yang relatif tetap (lihat contract.md) — LOD jarak paling
  berguna untuk environment luas (City, Industrial, Airport) yang punya banyak massa bangunan latar belakang.

## Tekstur

- Sisi maksimum 2048 px untuk permukaan hero/dekat kamera, 512-1024 px untuk detail kecil dan permukaan
  berulang jauh (quality.md sudah menetapkan ini — cek lagi sebelum bake).
- Lebih baik SATU atlas tekstur per tema/kategori (bake banyak objek ke satu set gambar) daripada banyak
  material unik dengan tekstur sendiri-sendiri — ini juga menurunkan jumlah material = draw call.
- Node prosedural (`mats.pbr()`) tidak ikut terekspor glTF — WAJIB `bake.bake_asset()` sebelum ekspor
  untuk aset yang dipakai di web (lihat docstring `bkit/mats.py` dan `bkit/bake.py`).
- KTX2/Basis hanya kalau GPU memory jadi masalah nyata (lihat `glb-pipeline/SKILL.md` poin 4) — butuh
  KTX-Software yang belum terpasang; jangan aktifkan default tanpa memverifikasi decoder frontend.

## Draw calls dan material

- Gabungkan (`core.join`) potongan kecil yang berbagi material dan tidak perlu terpisah secara logis
  (mis. banyak papan lantai kayu identik) — TAPI jangan join lintas objek yang masih punya modifier
  boolean/bevel hidup tanpa `core.apply_modifiers()` dulu (lihat catatan di `bkit/arch.py`: `core.join()`
  membaca mesh mentah pre-modifier, bukan hasil evaluasi — kalau lupa, geometri hasil join jadi salah
  bentuk/bolong, bukan cuma "kurang halus").
- Batasi jumlah slot material per objek gabungan; satu material per kelompok permukaan sejenis (dinding,
  lantai, trim logam) cukup, jangan satu material per potongan kecil.
- Hitung draw call kasar = jumlah primitive (lihat `export.glb_summary()["primitives"]`) — bandingkan
  sebelum/sesudah optimasi, bukan hanya ukuran file.

## Jangan over-optimize

Instruksi misi eksplisit: jangan korbankan kualitas visual berlebihan demi performa. Urutan yang benar:
capai kualitas visual dulu (tahap 6-11 di SKILL.md), baru optimasi (tahap 12) sambil mengawasi siluet
sebelum/sesudah tidak berubah drastis. Anggaran yang terlampaui sedikit demi detail yang benar-benar
menambah pengenalan tempat (landmark, signage) lebih baik daripada map yang pas anggaran tapi terlihat
kosong — tapi tetap wajib lapor dan usahakan turun kalau melebihi plafon `quality.md`.
