# Optimasi dan ekspor (web/game)

## Anggaran awal (sesuaikan dengan quality.md agora-blender-architect untuk map)

| Kelas aset | Tris LOD0 | Tekstur atlas | Contoh |
|---|---|---|---|
| Hero prop dilihat dekat | 30k sampai 90k | 2048 | mesin espresso, kendaraan utama |
| Prop standar | 3k sampai 15k | 1024 | kursi, meja, lampu |
| Prop kecil berulang | 200 sampai 2k | 256 sampai 512 atau atlas bersama | cangkir, buku, pot |
| Modul arsitektur | 50 sampai 2k per modul | trim sheet/tiling | dinding, lantai |

Untuk map AGORA (kamera isometrik jauh, 50 karakter): utamakan LOD1/LOD2 atau aset kelas prop standar.

## Mengurangi biaya tanpa merusak bentuk

1. Turunkan segmen lathe/sweep di parameter skrip (lebih bersih dari decimate).
2. Bevel: segmen 2 sampai 3 cukup; detail tepi kecil pindah ke `edge_round` (bake normal).
3. Komponen tersembunyi (di dalam badan) tidak dimodel; bidang tak terlihat dihapus.
4. LOD otomatis `lod.make_lods(root, (0.5, 0.2))` (Decimate collapse; objek < 200 tris dilewati).
   Bandingkan siluet clay per LOD; LOD2 untuk jarak isometrik map.
5. Gabung komponen statis bermaterial sama di engine (`gltf-transform join`) setelah bake:
   1 material atlas = 1 draw call.

## Tekstur

- Texel density seragam (`uv.texel_density`): 256 sampai 512 px/m props map, sekitar 1024 px/m hero close-up.
- Coverage atlas >= 0,55 (`uv.uv_coverage`); margin island 4 sampai 8 px pada 2048.
- Ukuran file didominasi PNG: kompres ke WebP/KTX2 di frontend.

```sh
cd frontend
npx gltf-transform optimize ../in.glb ../out.glb --texture-compress webp --texture-size 2048
npm run glb:inspect -- ../out.glb
```

KTX2 (Basis) hanya setelah decoder diuji di frontend (lihat glb-pipeline).

## Ekspor

`export.export_glb(root, path)`: GLB, +Y up, modifier diterapkan, cutter dikecualikan, tanpa kamera/lampu.
`export.glb_summary(path)` membaca JSON GLB: tris, primitive, material, ukuran gambar, ekstensi, nama node.
Periksa: jumlah material sesuai rencana (atlas + kaca + emissive), tidak ada gambar yang tidak dipakai,
nama node bersih, bbox sesuai dimensi (Y-up: tinggi di sumbu Y).
