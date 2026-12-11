# Mesin espresso (proyek uji skill blender-3d-artist)

Mesin espresso semi-profesional satu group (gaya E61 generik, tanpa merek), dibangun 100% prosedural
dengan `bkit`, tanpa Meshy. Kandidat prop pantry untuk map kantor.

Sumber: [.claude/skills/blender-3d-artist/examples/espresso_machine.py](../../../../.claude/skills/blender-3d-artist/examples/espresso_machine.py)
(analisis referensi dan rencana modeling ada di docstring).

## Membangun ulang

```sh
BL="C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
"$BL" -b --factory-startup --python-exit-code 1 \
  -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- \
  .claude/skills/blender-3d-artist/examples/espresso_machine.py \
  --out assets/blender/props/espresso-machine/final --quality final --bake 2048 --lod
cd frontend && npx gltf-transform optimize ../assets/blender/props/espresso-machine/final/Espresso.glb \
  ../assets/blender/props/espresso-machine/final/Espresso.opt.glb --texture-compress webp --join false
```

## Isi folder

| Path | Isi |
|---|---|
| `final/` | run terpilih: `Espresso.blend` (sumber + versi ter-bake), GLB LOD0/1/2, `textures/`, `renders/`, `inspect.json`, `report.json` |
| `iterations/iterN_sheet.png` | contact sheet tiap iterasi (bukti perbaikan) |

## Riwayat iterasi

| Iterasi | Temuan | Perbaikan |
|---|---|---|
| 1 | tutup sweep tidak terlas (mesh terbuka), face luas-nol di badan, manometer tidak terbaca, seam samping seperti goresan | `shapes.weld` otomatis, modifier CleanWeld, close-up QA, seam dihapus |
| 2 | muka manometer hitam, face luas-nol karena ceruk 3 mm dari lengkung sudut | ceruk disempitkan (aturan 2x bevel), kaca jadi pelat tipis |
| 3 | dial masih hitam: piksel hilang karena colorspace diubah setelah ditulis; close-up belakang di balik backdrop | urutan di `mats.canvas` diperbaiki; panel belakang diberi ventilasi + soket |
| 4 | close-up tidak ter-render setelah bake; tampak belakang gelap kecokelatan | urutan runner diperbaiki; rig studio berputar mengikuti kamera |
| 4 (final lama) | logo terhalang area seduh + garis di kiri huruf A; group head ramping; cangkir di bawah group menggantung di tepi drip tray; belum ada sekrup, tutup reservoir, kabel; LOD tetap atlas 2048 | lihat iterasi 5 |
| 5 (final) | 0 error, 0 peringatan | logo pindah ke muka drip tray; garis di huruf = kaki R dan A dilas (`shapes.text` kini `spacing=1.08`); group head 1,2x lebih lebar; drip tray lebih dalam (0,14 m); 12 sekrup Phillips (1 master + instans linked); tutup reservoir + engsel + tab; kabel IEC + steker; atlas LOD 1024/512; kaca diekspor alpha blend |

## Hasil final (iterasi 5)

85 objek, dimensi 0,304 x 0,855 x 0,479 m (lebar x gagang portafilter s/d steker x tinggi). Run total
sekitar 17 menit (render 5,5 menit, bake 10,8 menit di RTX 3060).

| Berkas | Tris | Ukuran | Atlas | Web (`.opt.glb`, WebP + meshopt) |
|---|---|---|---|---|
| Espresso.glb | 48.952 | 6,91 MB | 2048 | 1,03 MB |
| Espresso_LOD1.glb | 26.644 | 2,99 MB | 1024 | 607 KB |
| Espresso_LOD2.glb | 13.248 | 1,26 MB | 512 | 353 KB |

3 material: `Espresso_Baked` (atlas: baseColor, ORM, normal), `Espresso_Glass` (alpha blend 0,18;
di Cycles tetap transmisi), `Espresso_Lamp` (emissive).

## Uji frontend (Three.js 0.187, loader sama dengan aplikasi)

`frontend/tests/e2e/prop-espresso.spec.ts` lewat `frontend/tests/tools/glb-viewer.html`: 2 tes lulus.
Ketiga LOD termuat tanpa error konsol (25-75 ms), semua peta PBR ada dengan resolusi sesuai LOD,
ukuran nyata dan arah depan (+Z) benar, dasar di y = 0. Tangkapan layar: `frontend/tests/.results/prop-espresso-*.png`.

Temuan uji:
- Kaca transmisi membuat muka manometer HITAM di Three.js dan menambah satu render scene per frame.
  Diperbaiki: `bake.bake_asset(web_glass=True)` mengekspor kaca sebagai alpha blend.
- Dunia AGORA belum memakai environment map, jadi logam tampil hampir hitam (luminans aset 0,06).
  Diperbaiki di aplikasi: `frontend/src/lib/skyEnvironment.ts` (kubah langit senja -> PMREM,
  intensitas 0,5, hemisphere x0,8). Luminans aset kini 0,19 di cahaya aplikasi (studio 0,37).
  Keempat map dibandingkan dengan `node tests/tools/envcheck.mjs`: kecerahan naik 0,4-8%, tanpa error.

Sisa temuan aset: badan stainless di Three.js studio lebih gelap daripada render Cycles (lingkungan
RoomEnvironment lebih redup daripada HDRI); kabel daya berakhir di steker di meja (tidak ke stopkontak).
