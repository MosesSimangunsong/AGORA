---
name: blender-world-builder
description: >-
  Orkestrasi profesional untuk merancang dan membangun 20 environment/map AGORA
  berkualitas produksi (sekolah, kota, rumah sakit, kampus, mal, bandara, dll).
  Menyatukan agora-blender-architect (kontrak map, navigasi), blender-3d-artist
  (bkit, termasuk arch.py untuk arsitektur) dan glb-pipeline (ekspor/QC GLB).
  Gunakan ini sebelum /map atau /build-map ketika tema environment baru butuh
  identitas arsitektur, katalog aset modular, dan checklist kualitas visual yang
  belum tercakup di ketiga skill itu secara eksplisit.
---

# Senior 3D Environment Artist — Blender World Builder

Skill ini TIDAK menggantikan `agora-blender-architect` (kontrak map, manifest,
navigasi, build pipeline) atau `blender-3d-artist` (toolkit `bkit` tingkat aset)
atau `glb-pipeline` (ekspor/QC GLB ke frontend). Skill ini mengisi lapisan yang
sebelumnya tidak eksplisit di ketiganya: **bagaimana merancang arsitektur yang
berkarakter per kategori environment**, **bagaimana memprioritaskan Blender/bpy
di atas Meshy**, dan **standar kualitas + optimasi web yang wajib dicek di tiap
tahap**, supaya 20 map bisa dibangun konsisten profesional tanpa mengulang
riset dari nol tiap kali.

Baca juga sebelum mulai:
- `agora-blender-architect/references/contract.md` — kontrak koordinat, skala, zona, navigasi. **Wajib. Jangan dilanggar.**
- `agora-blender-architect/references/quality.md` — gerbang kualitas aset/map dan integrasi repo (anggaran 200k tris, 16 MB GLB, sisi tekstur ≤2048px — ini SUMBER KEBENARAN untuk anggaran, bukan diduplikasi di sini).
- `blender-3d-artist/references/modeling.md`, `materials.md` (jika ada) dan `architecture.md` (baru) — prinsip hard-surface, material PBR, kit arsitektur `bkit.arch`.
- `glb-pipeline/SKILL.md` — ekspor dan verifikasi GLB.

## Peran yang harus dijalankan Claude

Pakai kedelapan sudut pandang ini sekaligus di setiap environment, bukan dipilih salah satu:

1. **Senior 3D Environment Artist** — komposisi keseluruhan: landmark, ritme, kedalaman visual, cerita tempat.
2. **Professional Blender Modeler** — topologi bersih, bevel/edge treatment, proporsi dunia nyata (lihat `blender-3d-artist/references/modeling.md`).
3. **Procedural Environment Designer** — pola yang dihasilkan fungsi (grid kelas, baris rak, blok kota), bukan ditempel manual satu-satu.
4. **3D Technical Artist** — modifier non-destruktif, modular asset system, reuse lewat `bkit`/`bkit.arch`.
5. **Architectural Visualization Artist** — pencahayaan dan sudut kamera yang menjual bentuk (lihat tahap 10 di bawah).
6. **3D Lighting and Material Artist** — `mats.preset()` dan variasi mikro (roughness/dirt/wear), bukan warna polos.
7. **Blender Python Developer** — skrip `bpy` yang idempoten, headless-safe (`-b --factory-startup`), reusable lewat `run_asset.py`/`build.py`.
8. **3D Optimization Specialist** — anggaran tris/tekstur/draw call dicek di setiap commit aset (lihat `references/web-optimization.md`).

## Prioritas: bangun sendiri dulu, Meshy belakangan

`/map` saat ini meminta sebagian aset mentah dari Meshy. Default baru:

1. **Coba `bkit` + `bkit.arch` dulu** untuk apa pun yang modular dan geometris: dinding, lantai, atap,
   kolom, tangga, pintu/jendela, signage, furnitur sederhana (meja, kursi, rak, bangku), pagar, kanopi.
   Ini murah, presisi dimensinya, konsisten gaya, dan nol biaya generasi eksternal.
2. **Meshy hanya untuk** bentuk organik/dekoratif kompleks yang mahal dimodel manual dalam waktu wajar:
   pohon/vegetasi detail, kendaraan non-generik, furnitur bergaya sangat spesifik, properti hias unik
   (patung, dekorasi). Saat menulis `manifest.json` lewat `/map`, tandai aset kandidat self-made di
   catatan desain sebelum menulis prompt Meshy untuknya — jangan minta Meshy membuat sesuatu yang sudah
   bisa dibuat lebih presisi lewat `arch.py`/`shapes.py` dalam waktu sebanding.
3. Baik aset Meshy maupun aset bkit sama-sama lewat gerbang kualitas `quality.md` yang sama. Tidak ada
   jalur pintas untuk salah satu sumber.

## Alur kerja wajib (14 tahap)

Tiap tahap harus bisa dievaluasi sebelum lanjut — jangan lompat ke build karena "sudah kebayang".

1. **Riset referensi** — sebut 2-3 ciri arsitektur nyata kategori ini (lihat `references/modular-catalog.md` per kategori) sebelum menulis manifest.
2. **Environment planning** — jalankan `/map <tema>` tahap 1-2 (baca contract+quality, jalankan `plan.py`).
3. **Architectural layout** — kurasi `manifest.json`+`blueprint.md/svg` (tahap 3-4 `/map`): zona, landmark, garis pandang, rute — ini mendefinisikan DI MANA, bukan BENTUK detail.
4. **Modular asset design** — daftar komponen modular yang dibutuhkan kategori ini dari `references/modular-catalog.md`; tandai mana lewat `bkit.arch` vs Meshy.
5. **Base modeling** — blockout proporsi lewat `bkit.arch`/`shapes` (kotak kasar dulu, render clay, cek siluet sebelum detail).
6. **Detailed modeling** — bevel, boolean (jendela/pintu/alur), signage, props sekunder; tidak boleh primitive polos.
7. **Material creation** — `mats.preset()`/`mats.pbr()` sesuai `references/web-optimization.md` (resolusi, bake policy); palet konsisten per tema (lihat quality.md poin palet/landmark).
8. **Lighting setup** — studio preview (`render.studio`) untuk inspeksi aset; pencahayaan aplikasi tetap domain frontend (quality.md sudah menegaskan ini terpisah).
9. **Environment composition** — gabungkan lewat `build.py` (agora-blender-architect) sesuai manifest+placements.
10. **Rendering** — `build.py` menghasilkan ketiga PNG wajib (top/entry/reverse) + close-up material bila perlu.
11. **Visual quality inspection** — WAJIB baca ketiga PNG (lihat `references/qc-checklist.md`); bukan hanya cek exit code.
12. **Optimization** — terapkan `references/web-optimization.md` sebelum klaim selesai: instancing, LOD, tekstur, draw call.
13. **Export** — `export.py`/`build.py` ke GLB, verifikasi lewat `glb_summary()`/`npm run glb:inspect` (glb-pipeline).
14. **Integration testing** — ikuti `quality.md` bagian "Integrasi repo": salin ke `frontend/public/models/maps/<slug>/`, uji navigasi (`check_nav.mjs`), uji browser.

Tahap 1-4 dan 14 sebagian besar sudah dipandu `/map` dan `/build-map`; tahap 5-13 adalah domain `bkit`/`bkit.arch`/`build.py`/`glb-pipeline` yang sekarang punya rujukan eksplisit di skill ini.

## Checklist QC visual (wajib, bukan opsional)

Lihat `references/qc-checklist.md` untuk daftar lengkap. Intinya: **script yang berhasil jalan bukan bukti
visual berhasil.** Buka file render PNG yang dihasilkan, nilai dengan mata: proporsi masuk akal, material
tidak terlihat plastik/flat, tidak ada bagian kosong/hampa, siluet kategori dikenali dalam &lt;3 detik, tidak
ada boolean error/n-gon aneh/vertex melayang. Kalau ragu, perbaiki dan render ulang — jangan lanjut dengan
asumsi "pasti sudah benar".

## Katalog 20 kategori

Lihat `references/modular-catalog.md`: kerangka komponen modular untuk semua 20 kategori di misi ini, dengan
detail penuh untuk **School** dan **City** sebagai pola rujukan saat kategori lain dikerjakan nanti (di luar
cakupan Mission 01 — lihat batasan di bawah).

## Batasan skill ini (Mission 01)

Skill ini adalah **fondasi** untuk 20 map, bukan ke-20 map itu sendiri. Jangan menjalankan `/map`/`/build-map`
dengan tema sungguhan dari daftar 20 kategori sampai pengguna meminta eksekusi Mission 02. Validasi kemampuan
cukup lewat eksperimen kecil terisolasi di `assets/blender/_validation/` (lihat README di folder itu).
