# Material dan tekstur PBR

## Kenapa material terlihat plastik/datar (dan perbaikannya)

| Gejala | Penyebab | Perbaikan bkit |
|---|---|---|
| Permukaan seperti CG | roughness seragam | `rough_var` 0,03 sampai 0,12 (noise 3D) |
| Warna "terlalu bersih" | albedo terlalu jenuh/terang | albedo dielektrik di rentang sRGB 30 sampai 240; putih nyata sekitar #EEE |
| Logam hitam | tidak ada yang dipantulkan | HDRI (`render.world_hdri`), roughness logam jarang < 0,05 |
| Tepi seperti kertas | tepi tajam tanpa highlight | bevel geometri atau `edge_round` (node Bevel, ikut bake normal) |
| Tidak ada "umur" | tidak ada wear/dirt | `edge_wear` (Pointiness) + `dirt` (AO lokal) |
| Pola berulang jelas | tekstur tiling terlihat | koordinat Object + noise skala besar `color_var` |

## Nilai referensi (Principled BSDF, metallic-roughness)

| Bahan | Base color (sRGB) | Metallic | Roughness | Lain |
|---|---|---|---|---|
| Stainless brushed | #B9BAB8 | 1 | 0,28 sampai 0,38 | `brushed` arah gosok, anisotropic 0,5 |
| Krom | #E6E6E6 | 1 | 0,04 sampai 0,08 | |
| Aluminium | #CFD2D4 | 1 | 0,3 sampai 0,4 | |
| Kuningan/tembaga | #D6A85A / #D98A64 | 1 | 0,25 sampai 0,35 | dirt di celah |
| Cat logam | warna cat | 0 | 0,3 sampai 0,45 | coat 0,2, edge_wear ke logam |
| Plastik glossy/matte | | 0 | 0,15 / 0,5 | bump mikro halus untuk matte |
| Karet | #121212 | 0 | 0,8 sampai 0,9 | |
| Kaca | #F2F5F5 | 0 | 0 sampai 0,05 | transmission 1, IOR 1,45 sampai 1,52 |
| Keramik glasir | #F1EEE6 | 0 | 0,1 sampai 0,15 | coat 0,4 |
| Kayu | sesuai jenis | 0 | 0,4 sampai 0,6 | color_var, bump serat, coat untuk furnitur finishing |
| Kain | | 0 | 0,85 sampai 0,95 | sheen 0,5 sampai 0,8 |
| Kulit | | 0 | 0,4 sampai 0,6 | bump pori |
| Beton | #9C9A94 | 0 | 0,8 sampai 0,9 | color_var + dirt |
| Kulit manusia | | 0 | 0,4 sampai 0,5 | subsurface 0,1 sampai 0,2 |

Logam: metallic 1, warna = warna pantulan. Tidak ada nilai metallic "setengah" kecuali transisi
cat-aus. Base color sRGB 8-bit; roughness/metallic/normal Non-Color.

## Tekstur buatan sendiri

`mats.canvas(name, w, h, fn)` membuat gambar dari fungsi numpy `fn(u, v) -> (h, w, 4)`. Dipakai untuk
dial, label, layar, signage, decal, mask. Pasang lewat `mats.decal_material` + `uv.planar_fit`.
Teks tajam di tekstur sulit dengan numpy: gunakan `shapes.text` 3D untuk angka/huruf penting.

Tekstur foto (Poly Haven): MCP `search_assets`/`import_asset` (live) atau unduh set ke folder lalu
`mats.image_material(name, folder)`. Proyeksi BOX tanpa UV untuk preview; bake untuk ekspor.

## Bake untuk glTF/Three.js

Exporter glTF hanya membaca Image Texture yang tersambung langsung ke input Principled. Semua node
prosedural (noise, Pointiness, AO, Bevel) **hilang** tanpa bake. `bake.bake_asset`:

1. Salin mesh ter-evaluasi, sumber diberi nama `src.<nama>` dan disembunyikan (tetap bisa di-bake ulang).
2. UV atlas bersama (`smart_unwrap`, layer `atlas`), cek coverage (target >= 0,55).
3. Base color/roughness/metallic: bake EMIT dengan input BSDF dirutekan sementara ke Emission
   (benar untuk logam; bake DIFFUSE tidak benar untuk metallic).
4. Normal: bake NORMAL tangent (menangkap bump, node Bevel, normal map).
5. AO: bake AO, dipaket ORM (R=AO, G=roughness, B=metallic) + grup "glTF Material Output" untuk occlusion.
6. Satu material `<Asset>_Baked` untuk semua komponen. Material transmisi/alpha/emissive dikecualikan
   (diekspor sebagai faktor konstan): `bkit_keep` untuk memaksa.

Periksa hasil bake dengan render `baked_*` berdampingan dengan `src_*` (runner otomatis).
