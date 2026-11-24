# Model 3D AGORA (.glb)

Letakkan file di folder ini. Jika file tidak ada, aplikasi memakai bentuk cadangan
(kapsul untuk karakter, bidang hijau untuk map), jadi tidak ada yang rusak.

| File | Fungsi |
|---|---|
| `character.glb` | Satu model karakter, dipakai ulang untuk ke-50 orang (belum ada) |
| `person1.glb`, `person2.glb` | Sementara: Budi dan Sari (model penuh MPFB, belum ringan), **sudah berangka dengan klip Idle/Walk/Talk/Listen/Think** (dibuat `assets/blender/character-rig/`, jangan diedit manual). Aplikasi memakai keduanya bergantian untuk persona `p1`, `p2`, ... lewat `characterUrlFor` di `models.ts` |
| `map.glb` | Map desa di pulau melayang (alun-alun berbatu, 5 zona, rumah berangka kayu, kincir, sungai, pohon) |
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
- **Animasi:** klip `Idle`, `Walk`, `Talk`, `Listen`, `Think`. Klip yang tidak ada dilewati (karakter tetap tampil).
  Tambahkan extras `agora_walk_speed` (m/s kecepatan rancangan klip Walk) di objek armature agar langkah kaki pas dengan gerak.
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

