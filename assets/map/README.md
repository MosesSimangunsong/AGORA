# Map AGORA

Satu folder per map. Tiap folder berisi:

- `map.glb`: model 3D (lantai di y = 0, pusat di (0, 0, 0), z negatif = utara)
- `map.json`: koordinat zona, batas area jalan, dan rintangan
- `preview.png`: gambar pratinjau

Semua map memakai 5 zona yang sama (`center`, `north`, `east`, `south`, `west`) sebagai objek `zone_<id>`.

| Folder | Tema | Sumber |
|---|---|---|
| `desa-abad-pertengahan` | Desa di pulau melayang (alun-alun, rumah berangka kayu, kincir, sungai) | `assets/blender/map-generator/` |

Map yang dipakai aplikasi disalin ke `frontend/public/models/map.glb`.
