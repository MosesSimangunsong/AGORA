# Diorama kebun sayur

Diorama kebun bergaya kartun isometrik yang meniru gambar referensi `examples/image_6d6a2f9b-....webp`.
Semua geometri dibuat prosedural oleh `build_farm.py`, tanpa tekstur (hanya warna material).

## Isi folder

| File | Isi |
|---|---|
| `build_farm.py` | Skrip pembangun scene (seed tetap, hasil selalu sama) |
| `farm_diorama.blend` | Scene Blender hasil skrip (kamera ortografis + matahari sore) |
| `farm_diorama.glb` | Ekspor mentah, 38 objek terpisah dengan nama (±5,9 MB, ±204 ribu segitiga) |
| `farm_diorama.opt.glb` | Versi web (±1,3 MB): meshopt + palet warna, semua mesh digabung |
| `farm_diorama_render.png` | Render 1600×1200 dari kamera scene |

## Membangun ulang

Di Blender (Scripting > Python console):

```
exec(open(r"<repo>/assets/blender/farm-diorama/build_farm.py", encoding="utf-8").read())
```

Atau headless sekaligus ekspor:

```
blender -b --factory-startup --python assets/blender/farm-diorama/build_farm.py -- --export assets/blender/farm-diorama/farm_diorama.glb
cd frontend && npm run glb:optimize -- ../assets/blender/farm-diorama/farm_diorama.glb ../assets/blender/farm-diorama/farm_diorama.opt.glb
```

Skrip **menghapus semua objek di scene** sebelum membangun. Jalankan di file kosong.

## Mode garden (dipakai di website)

Versi kebun saja (pagar, gerbang, 12 bedeng, tanpa alas/rumah/sungai) untuk map desa, menggantikan kebun lama
di barat laut. Dibangun langsung di koordinat map (diputar 90 derajat, skala 0,875, gerbang menghadap timur ke
ujung jalan setapak) dan dengan detail lebih rendah (~60 ribu segitiga).

```
blender -b --factory-startup --python assets/blender/farm-diorama/build_farm.py -- --garden --export garden_raw.glb
cd frontend && npx gltf-transform optimize ../garden_raw.glb public/models/garden.glb --join-named false --simplify false
```

`--join-named false` menjaga nama mesh (`Beds` dipakai frontend untuk mengosongkan rumput 3D di bedeng).
Jika letak atau ukuran kebun diubah (`GARDEN` di skrip), sesuaikan juga rintangan blok bedeng di
`map-generator/scatter.py` lalu bangun ulang map.

## Catatan

- Ukuran alas 26 × 22 m, pusat di titik asal, permukaan tanah di z ≈ 0 (ekspor +Y Up).
- Tata letak (bedeng, rumah, pohon, sungai) diatur lewat konstanta di bagian atas skrip.
- `farm_diorama.opt.glb` kehilangan nama objek karena digabung. Pakai `farm_diorama.glb` jika butuh
  objek terpisah (misalnya untuk klik per bedeng).
