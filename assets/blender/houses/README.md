# Rumah desa AGORA (Blender → GLB)

Lima rumah bertekstur PBR yang menggantikan rumah kotak lama di map. Setiap rumah mengikuti satu gambar referensi
di `examples/` dan dimuat frontend sebagai GLB terpisah (`frontend/public/models/houses/<id>.glb`), di luar `map.glb`.

| id | Referensi | Posisi (Three.js x, z) | Ciri |
|---|---|---|---|
| `timber_house` | `Meshy_AI_medieval_timber_house.png` | -27, -19 | 2 lantai, lantai atas menjorok, genteng merah, jendela atap, daun jendela biru |
| `cottage_thatch` | `Meshy_AI_medieval_cottage_diorama.png` | -4, -27 | 1 lantai, atap jerami, pintu di dinding segitiga, daun jendela hijau |
| `townhouse_slate` | `Meshy_AI_medieval_timber_townhouse.png` | 19, -22 | 2 lantai, batu sabak, 2 jendela atap, atap kecil di atas pintu, pintu belakang |
| `farmhouse_porch` | `Meshy_AI_Medieval Farmhouse Cottage.png` | -27, 18 | 1 lantai, atap jerami menaungi beranda kayu (bangku, lentera, keset) |
| `cottage_red` | `Meshy_AI_medieval_cottage_concept.png` | -13.2, 20.8 | 1 lantai, genteng merah, pintu lengkung batu + lentera, fondasi 0.3 m |

Rumah papan di (34, 12) belum punya gambar referensi, jadi masih rumah lama di `map.glb`.

## File

| File | Isi |
|---|---|
| `kit.py` | Komponen bersama: material bertekstur (Poly Haven CC0), `Builder` (mesh + UV dalam meter), dinding, rangka kayu, jendela, pintu, lentera, tangga, cerobong, atap genteng/sabak/jerami, jendela atap, perabot |
| `designs.py` | Satu fungsi per rumah (`DESIGNS`), disusun dari komponen `kit.py`. Mengembalikan ukuran dan volume pemeriksaan |
| `build.py` | Bangun, ekspor GLB, tulis `frontend/src/components/houses/houses.json` (posisi, putaran, volume). `SLOTS` = posisi, `MOVED` = rumah yang dipindah dari slot lamanya |
| `check_map.py` | Uji tabrakan rumah terhadap isi map (lihat di bawah). Keluar dengan kode 1 jika ada masalah |
| `work/` | Tekstur turunan (jerami emas, cat kayu), dibuat ulang otomatis; tidak masuk git |

Tekstur sumber dibaca dari `assets/blender/map-generator/work/ph/textures` (unduh dengan `fetch_assets.py`).

## Alur kerja (dari root repo)

```bash
B="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
# 1. bangun + ekspor (satu rumah dengan --only id, atau semua)
"$B" -b --factory-startup --python assets/blender/houses/build.py -- --only cottage_red --export
# 2. optimasi (dari folder frontend), lalu hapus file mentah
npx gltf-transform optimize public/models/houses/cottage_red.raw.glb public/models/houses/cottage_red.glb \
    --join-named false --simplify false --texture-compress webp --texture-size 1024
rm public/models/houses/cottage_red.raw.glb
# 3. uji tabrakan: harus "HASIL: 0 masalah"
"$B" -b --factory-startup --python assets/blender/houses/check_map.py
# 4. bangun ulang map (slot rumah baru jadi "shell": rintangan saja, tanpa geometri)
"$B" -b --factory-startup --python assets/blender/map-generator/build_all.py
```

Pratinjau di Blender yang sedang terbuka: lihat docstring `build.py` (`exec(...)` dengan `ARGS`).

## Aturan penempatan di map

- **Rintangan navigasi tidak berubah.** Ukuran denah tiap rumah sama dengan rumah lama di slotnya, jadi
  `map.json` tetap sama. Beranda `farmhouse_porch` ada di dalam denah lama.
- **Pintu di ujung jalan setapak.** Posisi pintu diukur dari `PATHS` di `island.py`. Jalur 8 menembus slot
  `townhouse_slate` dari pintu depan ke dinding belakang, jadi rumah itu punya pintu belakang di ujung jalur 8.
- **Urutan acak map tidak bergeser.** Semua perubahan di `scatter.py` tetap memakai undian acak yang sama.
  Yang diubah hanya hasil gambarnya: tanaman dan tunggul di bawah rumah baru tidak digambar, semak di sekeliling
  rumah baru digeser 0,6 m keluar, dan pohon tepi pulau (tanpa rintangan) yang tajuknya menyentuh rumah digeser
  ke tempat bebas terdekat.
- **Rumah yang dipindah.** Slot lama `cottage_red` (-14, 25.5) terlalu dekat sungai: tanah turun 0,5 m dan batu
  tepi sungai berada di dalam denah. Rumah dipindah 4,7 m ke (-13.2, 20.8) (`MOVED` di `build.py`, `replaces`
  di `houses.json`). Rintangannya dipindah di `scatter.py` setelah semua penaburan acak, di indeks yang sama.
  Di `map.json` hanya poligon rintangan itu yang berubah.

## Apa yang diuji `check_map.py`

1. **Geometri:** setiap titik mesh map (pohon, semak, batu, tong, pagar, air, kincir, rumah lain) di dekat
   rumah diuji terhadap mesh rumah dengan BVH. Titik dianggap di dalam jika menempel (< 1 cm), atau jika
   normalnya menunjuk ke dalam **dan** ada bagian rumah di atas serta di bawahnya. Syarat kedua mencegah
   salah deteksi di tepi lapisan jerami yang terbuka.
2. **Denah:** bagian yang menyentuh tanah tidak boleh mengenai jalan setapak, sungai (< 2,8 m dari tengah),
   alun-alun, lingkaran zona, tepi pulau, atau rumah baru lain. Atap diuji terhadap sungai dan tepi pulau.
   Jalan di area tangga/paving atau di volume `lorong` yang dideklarasikan desain dianggap disengaja.
3. **Tanah:** tanah di bawah denah tidak boleh di bawah 0 (alas melayang), kecuali sampai 60% kedalaman
   fondasi (`foundation`). Tanah juga tidak boleh menyentuh dinding plester (di atas 0,45 m).

Volume tiap rumah ada di `houses.json` (koordinat lokal Blender: x kanan, y belakang, z atas, pintu di -y):
`badan` (alas + lantai dasar), `lantai atas`, `tangga+paving`, `lorong` (datar, z 0..0), dan `atap`.
