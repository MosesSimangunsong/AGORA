# Generator map desa AGORA

Skrip Blender (Python) yang membangun map 3D "desa di pulau melayang" lalu mengekspornya ke
`frontend/public/models/map.glb` + `map.json`. Referensi gaya: `docs/Meshy_AI_MedievalVillageMap.png`.

Map dibuat dari kode supaya bisa diubah dan dibangun ulang oleh siapa pun di tim (Windows atau Mac),
tanpa menyimpan file `.blend` besar di git.

## Cara pakai

Butuh Blender 4.2 atau lebih baru dan Python 3.

```bash
cd assets/blender/map-generator
python fetch_assets.py                        # sekali saja: unduh aset CC0 (sekitar 150 MB) ke ./work/ph
blender --background --python build_all.py    # bangun map dan ekspor ke frontend/public/models/
```

Variabel opsional: `AGORA_WORKDIR` (folder kerja berisi `ph/`) dan `AGORA_EXPORT_DIR` (folder keluaran).
Folder `work/` diabaikan git.

Untuk melihat hasilnya di Blender, jalankan file secara berurutan (urutan ada di `build_all.py`) lalu
`preview.py` untuk render pratinjau isometrik atau kamera dekat (`PREVIEW = dict(persp=(lokasi, lensa), look=titik)`).

## Pencahayaan sore (golden hour)

```bash
blender -b --factory-startup --python lighting.py -- --render ./preview            # render pratinjau
blender -b --factory-startup --python lighting.py -- --blend ../agora_golden.blend  # simpan scene (opsional)
```

`lighting.py` mengimpor `map.glb`, memasang matahari rendah berwarna jingga (tinggi 18 derajat, dari barat daya),
langit senja (Nishita/Multiple scattering), cahaya isi biru ungu dari sisi berlawanan, pantulan hangat dari tanah,
dan tone mapping AgX. Semua angka (arah, warna, kekuatan) ada di bagian atas skrip. Skrip menulis
`frontend/src/lib/lighting.json`, yang dipakai dunia 3D di browser (`components/Lighting.tsx`), sehingga Blender
adalah satu-satunya sumber kebenaran suasana. Cahaya tidak diekspor ke `.glb`.

## Isi

| File | Fungsi |
|---|---|
| `core.py` | Material PBR, pembuat geometri (UV dalam meter), bentuk pulau, tebing, alun-alun, jalan setapak |
| `island.py` | Menyusun pulau, tebing, alun-alun berbatu, lima zona, jalan setapak |
| `buildings.py` | Rumah berangka kayu, kincir angin, sumur, kios, lentera, spanduk zona |
| `village.py` | Penataan: rumah, pagar, sungai, jembatan batu, air terjun. Kebun sayur hanya rintangannya; geometrinya ada di `frontend/public/models/garden.glb` (lihat `assets/blender/farm-diorama/`). Rumah yang tercantum di `frontend/src/components/houses/houses.json` dibuat sebagai "shell" (rintangan saja); modelnya dari `assets/blender/houses/` |
| `library_import.py`, `library_prep.py` | Impor model Poly Haven lalu pangkas segitiganya |
| `scatter.py` | Pohon procedural, semak, bunga, batu, tong, peti, bangku; juga menulis `map.json` |
| `export_map.py` | Perkecil tekstur dan ekspor `.glb` (tekstur WebP) |
| `fetch_assets.py` | Unduh tekstur dan model CC0 dari Poly Haven |
| `lighting.py` | Pencahayaan sore + `frontend/src/lib/lighting.json` |

## Tata letak dan koordinat

- Koordinat zona, batas area jalan, dan sumbu (z negatif = utara) sama dengan `prototypes/world-demo/src/vocab.js`.
- Lima zona (`center`, `north`, `east`, `south`, `west`) adalah objek bernama `zone_<id>` di `map.glb`,
  jadi frontend bisa menyorotnya per nama. Tiap zona punya spanduk warna (biru, oranye, hijau, ungu).
- `map.json` berisi: titik tengah dan radius zona, alun-alun, batas area jalan, dan daftar rintangan
  (poligon untuk rumah, pagar, sungai; lingkaran untuk pohon, sumur, tong). Rintangan belum dipakai
  frontend; agent akan menembus rumah dan pohon sampai logika `clamp` diterapkan.
- Lantai walkable berada di y = 0, kecuali bukit kincir di pojok utara-timur (rintangan).

## Anggaran performa (terakhir diukur)

- Sekitar 428 ribu segitiga, 311 node, 58 material, `map.glb` sekitar 17 MB (tekstur WebP 1024 px untuk
  material utama, 512 px untuk properti kecil). Ukur FPS di perangkat uji tim sebelum menambah detail.
- Jumlah pohon, semak, dan tanaman diatur di `scatter.py` (angka `scatter(...)`).

## Lisensi aset

Semua tekstur dan model dari Poly Haven berlisensi CC0 (bebas dipakai, atribusi tidak wajib).
Pohon, batu, bangunan, dan benda lain dibuat procedural oleh skrip ini.
