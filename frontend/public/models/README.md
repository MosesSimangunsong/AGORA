# Model 3D AGORA (.glb)

Letakkan file di folder ini. Jika file tidak ada, aplikasi memakai bentuk cadangan
(kapsul untuk karakter, bidang hijau untuk map), jadi tidak ada yang rusak.

| File | Fungsi |
|---|---|
| `character.glb` | Satu model karakter, dipakai ulang untuk ke-50 orang (belum ada) |
| `person1.glb` sampai `person50.glb` | 50 karakter berbeda, **berangka dengan klip Walk, Stroll, TurnStep, Idle, IdleShift, LookAround, Talk, Talk2, Listen, Think** (Walk dan Stroll adalah rekaman manusia CMU Mocap yang di-retarget, lihat `assets/animation/cmu/README.md`), tekstur 512 px, ~0,6 MB per file (total ~29 MB). Dibuat `assets/blender/character-rig/` (`build_characters.py`), jangan diedit manual. Persona `p1`..`p50` memakai `personN` lewat `characterUrlFor` di `models.ts` |
| `map.glb` | Map desa di pulau melayang (alun-alun berbatu, 5 zona, rumah berangka kayu, kincir, sungai, pohon) |
| `garden.glb` | Kebun sayur berpagar (12 bedeng) di barat laut map, sudah di koordinat map (x -36..-25, z -9..5), ~60 ribu segitiga, ~0,36 MB. Dibuat `assets/blender/farm-diorama/build_farm.py --garden`, jangan diedit manual. Mesh `Beds` dipakai untuk mengosongkan rumput 3D di bedeng |
| `houses/*.glb` | 5 rumah desa bertekstur (timber_house, cottage_thatch, townhouse_slate, farmhouse_porch, cottage_red), ~1,1-1,6 MB per file, titik asal di tengah denah, pintu menghadap +Z. Dibuat `assets/blender/houses/` (lihat README di sana), jangan diedit manual. Posisi dan putaran di `src/components/houses/houses.json`; slotnya di `map.glb` hanya berisi rintangan. Mesh `Foundation_*` dipakai untuk mengosongkan rumput 3D di bawah rumah |
| `map.json` | Koordinat map: batas area jalan, titik tengah + radius 5 zona, alun-alun, dan daftar rintangan (rumah, pagar, sungai, pohon) |

`map.glb` dan `map.json` dihasilkan oleh skrip di `assets/blender/map-generator/` (lihat README di sana),
dengan koordinat sama seperti `prototypes/world-demo/src/vocab.js`. Jangan diedit manual; ubah skripnya
lalu bangun ulang. Tiap zona adalah objek bernama `zone_<id>` (`zone_center`, `zone_north`, ...) supaya bisa
disorot per nama. Koordinat di `map.json` memakai sumbu Three.js (z negatif = utara).

## character.glb

- **Menghadap sumbu +Z** (di Blender: menghadap -Y, lalu export dengan "+Y Up").
- **Kaki di bawah, tegak lurus.** Ukuran bebas; aplikasi menskalakan otomatis ke tinggi 1,8.
- **Low-poly:** targetkan di bawah 3.000 segitiga. Ada 50 salinan di layar.
- **Bahan baju bernama `Shirt`** (atau mengandung `baju`/`cloth`). Hanya bahan ini yang
  diwarnai berbeda untuk tiap orang. Bahan lain (kulit, rambut, celana) tetap.
- **Animasi:** klip `Walk`, `Stroll`, `TurnStep`, `Idle`, `IdleShift`, `LookAround`, `Talk`, `Talk2`, `Listen`, `Think`. Klip yang tidak ada diganti klip terdekat (`Stroll`->`Walk`, `IdleShift`->`Idle`, dst. di `CharacterModel.tsx`) atau dilewati; karakter tetap tampil.
  Tambahkan extras `agora_walk_speed` dan `agora_stroll_speed` (m/s kecepatan rancangan klip Walk dan Stroll) di objek armature agar langkah kaki pas dengan gerak.
  Cara membuatnya: lihat `assets/blender/character-rig/README.md`.
- Gunakan warna polos atau satu texture kecil (maks 1024px).

## map.glb

- Lantai di tinggi y = 0, pusat map di (0, 0, 0).
- Sumbu: Z negatif = utara. Lima zona: `center`, `north`, `south`, `east`, `west`.
- Pulau berukuran sekitar 100 x 80 satuan; area jalan agent 80 x 60. Rumah, pagar, sungai, dan pohon
  di dalam area itu tercatat di `map.json` sebagai rintangan (belum dipakai frontend).
- Sekitar 430 ribu segitiga dan 17 MB (tekstur WebP). Jangan menambah detail sebelum FPS di perangkat uji tim diukur.

## Export dari Blender

File > Export > glTF 2.0 (.glb), lalu:
- Format: **glTF Binary (.glb)**
- Include > Selected Objects (jika perlu), Transform > **+Y Up**
- Mesh: Apply Modifiers aktif; Animation: aktif untuk `character.glb`

## Dari Meshy/Tripo (AI)

Unduh dalam format `.glb`, lalu cek di Blender: tinggi, arah hadap, dan nama bahan baju.
Model AI sering terlalu berat; kurangi dengan Decimate atau:

```
npx gltf-transform optimize character.glb character.glb --texture-compress webp
```


## Pencahayaan

Cahaya **tidak** ikut di `map.glb` (`export_lights=False`); browser memakai mesin cahaya real-time sendiri.
Suasana sore yang hangat dibuat di Blender oleh `assets/blender/map-generator/lighting.py` (matahari rendah jingga,
langit senja, cahaya isi, pantulan tanah, tone mapping AgX). Skrip itu menulis `frontend/src/lib/lighting.json`
(warna linear dan arah matahari) yang dibaca `frontend/src/components/Lighting.tsx`. Ubah suasana di skrip Blender,
jalankan ulang, jangan edit JSON manual.
