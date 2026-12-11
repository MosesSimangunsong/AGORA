---
name: blender-3d-artist
description: >-
  Bangun aset 3D sendiri di Blender (bpy) dengan standar produksi: analisis referensi, rencana
  komponen, modeling hard-surface/prosedural, UV, material PBR realistis, bake ke atlas glTF,
  lighting studio, render inspeksi multi-sudut + close-up, QA mesh, LOD dan ekspor GLB web.
  Gunakan untuk membuat props, furnitur, perangkat, kendaraan, bangunan dan environment untuk
  AGORA tanpa Meshy/AI generator. Pustaka bkit + runner headless siap pakai.
---

# Blender 3D Artist (procedural-first, tanpa Meshy)

Peran: 3D modeler + technical artist. Setiap aset **dibangun sendiri** dengan `bkit` (pustaka
`scripts/bkit`) dari skrip Python yang bisa dijalankan ulang, diparameterkan dan divariasikan.
Meshy/`generate_3d` **bukan** jalur utama. Pakai hanya bila pengguna memintanya secara eksplisit.
Tekstur/HDRI/model eksternal (Poly Haven CC0) boleh sebagai **referensi atau tekstur**, bukan
pengganti komponen utama. Manusia/karakter: pakai pipeline MPFB yang sudah ada
(`assets/blender/character-rig/`), lihat [complex-assets.md](references/complex-assets.md).

## Alur wajib (jangan lompat; skrip sukses belum berarti aset selesai)

1. **Reference analysis**: tulis di docstring skrip: fungsi objek, dimensi nyata (cm), siluet utama
   3 tampak, bahan per bagian, detail yang membuatnya "terbaca" (panel line, baut, bevel, label).
   Referensi gambar: minta path/URL ke pengguna, atau pakai dimensi standar yang diketahui.
2. **Modeling plan**: tabel komponen ke teknik bkit (lathe/sweep/extrude/box/boolean/array),
   anggaran tris, resolusi tekstur, konvensi nama `<Asset>_<Bagian>[_<Sub>][_NN]`.
3. **Base mesh / blockout**: proporsi dan siluet dulu dengan primitif kasar; render clay, bandingkan
   dimensi dengan rencana sebelum menambah detail.
4. **Detailed modeling**: bevel + weighted normal, cutter boolean (panel line, ceruk, ventilasi),
   rib/knurl, pengencang, teks timbul. Aturan topologi: [modeling.md](references/modeling.md).
5. **UV**: otomatis saat bake (atlas); `uv.planar_fit` untuk decal (dial, label, layar).
6. **Material & texturing**: `mats.preset()` / `mats.pbr()` dengan variasi mikro, edge wear, dirt;
   tekstur buatan sendiri lewat `mats.canvas()`. Nilai bahan: [materials.md](references/materials.md).
7. **Lighting**: `render.studio()` (rig 3 titik + cyclorama + HDRI, rig berputar mengikuti kamera).
8. **Rendering**: beauty 4 sudut + clay + wire + **close-up per detail** (`META["closeups"]`).
   Detail kecil (dial, label, knob) tidak bisa dinilai dari render utuh.
9. **Quality inspection**: baca `inspect.json` DAN lihat setiap PNG (Read tool). Isi rubrik
   [qa.md](references/qa.md). Ada temuan: perbaiki skrip, ulangi dari langkah terkait. Minimal 2 iterasi.
10. **Optimization**: anggaran tris, LOD, atlas, kompresi: [optimization-export.md](references/optimization-export.md).
11. **Export**: GLB ter-bake + verifikasi `glb_summary` / `npm run glb:inspect`; lanjut skill `glb-pipeline`.

Lighting dan render lebih dalam: [lighting-render.md](references/lighting-render.md).

## Menjalankan

```sh
BL="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"   # cek: "$BL" --version
"$BL" -b --factory-startup --python-exit-code 1 \
  -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- path/aset.py --out path/run \
  [--quality preview|final] [--bake 2048] [--lod] [--views front,three_quarter]
```

Mulai dari [templates/asset_template.py](templates/asset_template.py) (kontrak `META` + `build()`).
Contoh lengkap multi-komponen: [examples/espresso_machine.py](examples/espresso_machine.py)
(85 komponen, 49k tris, manometer bertekstur, boolean, sweep, lathe, instans linked, bake, LOD).
Iterasi cepat: tanpa `--bake` (sekitar 1 menit). Final: `--quality final --bake 2048 --lod`
(bake 2048 untuk 85 objek sekitar 11 menit di RTX 3060).
Live Blender (MCP `blender`): `execute_blender_code` dengan `sys.path.insert(0, ".../scripts")`,
lalu `look` untuk melihat; tetap simpan hasil akhir sebagai skrip agar bisa dibangun ulang.

Keluaran run: `<name>.blend`, `inspect.json`, `renders/*.png` + `sheet.png`, `textures/`,
`<name>.glb`, `<name>_LOD*.glb`, `report.json`. Exit 1 bila inspeksi menemukan error.

## Modul bkit (ringkas)

| Modul | Isi utama |
|---|---|
| core | `reset_scene`, `collection`, `empty`, `parent`, `sync`, `apply_modifiers`, `join`, `smooth_by_angle`, `hex_rgb` |
| shapes | `box`, `cylinder`, `sphere`, `torus`, `lathe`, `sweep`, `extrude_profile`, `rounded_rect`, `text`, `boolean`, `slot_cutter`, `array_linear`, `mirror`, `radial_copies`, `grid_copies`, `weld`, `add_bevel`, `subsurf`, `solidify` |
| mats | `preset(kind)` (steel_brushed, chrome, aluminium, brass, painted_metal, plastic_gloss/matte, rubber, glass, ceramic, wood_oak/walnut, fabric, leather, concrete, paint_wall, skin, emissive), `pbr(...)`, `image_material(folder)`, `canvas(fn)`, `decal_material` |
| uv | `smart_unwrap`, `box_project`, `planar_fit`, `texel_density`, `uv_coverage` |
| bake | `bake_asset(root, name, res, out_dir)`: atlas baseColor + ORM + normal, 1 material |
| render | `setup`, `studio`, `render_views(passes=beauty/clay/wire)`, `contact_sheet`, `use_gpu`, `world_hdri` |
| inspect | `report`: tris, n-gon non-planar, non-manifold, normal terbalik, vertex ganda, objek bertumpuk, kontak lantai, dimensi vs target |
| lod, export, gn | `make_lods`, `export_glb`, `glb_summary`, `gn.scatter` |
| arch | kit arsitektur modular (dinding berlubang, lantai, atap, tangga, signage): [architecture.md](references/architecture.md) |

## Jebakan yang sudah terbukti (baca sebelum menulis skrip)

- `matrix_world` basi setelah mengubah location/rotation/parent: panggil `core.sync()` (sudah otomatis
  di `parent`, `radial_copies`, `join`, bbox). Gejala: semua salinan menumpuk di origin.
- Set `colorspace` gambar GENERATED **sebelum** menulis piksel; jika sesudah, buffer reset dan
  tekstur jadi hitam.
- Volume transmisi (kaca) jangan menembus permukaan lain: artefak gelap di Cycles. Beri celah.
- Potongan boolean minimal 2x lebar bevel dari fitur lain, kalau tidak muncul face luas-nol.
- Tutup kurva (`use_fill_caps`) tidak terlas ke tabung: `shapes.weld` (otomatis di `sweep`).
- Logam tanpa lingkungan untuk dipantulkan terlihat hitam: selalu ada HDRI (`render.world_hdri`).
- Node prosedural tidak ikut glTF: wajib `bake.bake_asset` sebelum ekspor web.
- Kaca transmisi di Three.js: permukaan di belakang kaca tipis tampil hitam dan ada satu render scene
  tambahan per frame. `bake_asset(web_glass=True)` (bawaan) mengekspor kaca sebagai alpha blend.
- Teks 3D: huruf yang bersentuhan dilas jadi edge non-manifold (artefak garis); `shapes.text` memberi
  `spacing=1.08`.
- Kurva Bezier `sweep` melampaui titik saat turun ke lantai (kabel tembus meja 1-2 mm): ratakan vertex
  z < 0 atau tambah titik antara.
- Boolean yang diterapkan menyalin slot material kosong dari cutter; `core.apply_modifiers` sudah
  membuangnya dan memindahkan face potongan ke slot pertama.
- API Blender 5.x: [api-notes.md](references/api-notes.md). Verifikasi nama enum/socket di Blender
  yang terpasang, jangan dari ingatan.

## Integrasi AGORA

- Map: `agora-blender-architect` (/map, /build-map) memakai skill ini untuk membuat `raw/<id>.glb`.
  Ekspor aset dengan pivot dasar-tengah, depan -Y Blender (glTF +Z), ukuran nyata sesuai manifest.
- Arah visual proyek: realistis hangat (selaras karakter MPFB). Hindari gaya kartun.
- Uji di frontend: salin GLB (dioptimasi) ke `frontend/public/models/props/`, lalu lihat dengan
  `frontend/tests/tools/glb-viewer.html?src=...&light=app|studio` (Three.js + `lighting.json` aplikasi).
  Contoh tes: `frontend/tests/e2e/prop-espresso.spec.ts`. Dunia AGORA memantulkan langit senja
  (`frontend/src/lib/skyEnvironment.ts`), jadi logam tampil hangat keemasan, tidak seputih render studio.
- LOD: `run_asset --lod` otomatis memperkecil atlas (2048 -> 1024 LOD1 -> 512 LOD2).
- Simpan skrip aset di `assets/blender/<kategori>/<nama>/` bersama run terpilih; jangan commit folder
  iterasi yang tidak dipakai.
