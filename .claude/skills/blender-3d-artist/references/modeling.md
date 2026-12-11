# Modeling: topologi, modifier, hard-surface

## Konvensi aset

- 1 unit = 1 m, ukuran dunia nyata. Skala objek tetap 1 (ukuran ditulis di data mesh), supaya bevel,
  solidify dan tekstur berbasis Object seragam. `inspect` memberi peringatan bila skala belum diterapkan.
- Root = Empty bernama `<Asset>` di origin. Dasar aset di z=0 (inspect: error bila tidak). Depan -Y.
- Nama komponen `<Asset>_<Bagian>[_<Sub>][_NN]`, tanpa spasi/titik. Cutter: `..._<Nama>Cut`.
- Satu komponen fungsional = satu objek (bisa diedit/diganti terpisah). Elemen kecil berulang yang
  tidak pernah diedit sendiri (rib knob, baut satu pelat) digabung (`core.join`) agar node glTF sedikit.

## Memilih teknik

| Bentuk | Teknik bkit | Catatan |
|---|---|---|
| Benda putar (botol, knob, kaki, lampu, cangkir, group head) | `shapes.lathe(profil (r,z))` | profil bawah ke atas; titik r=0 dilas otomatis; sudut profil tajam = edge tajam |
| Pipa, kabel, rangka bengkok, rail, gagang | `shapes.sweep(titik, radius)` | `smooth=False` untuk rail bersudut; `closed=True` untuk loop |
| Siluet samping/depan (sandaran kursi, rangka, pelat) | `shapes.extrude_profile(pts, depth, plane)` | `rounded_rect` untuk kotak bersudut bulat |
| Kotak hard-surface | `shapes.box(bevel=...)` | bevel 1 sampai 4 mm untuk benda tangan, 5 sampai 15 mm untuk furnitur |
| Lubang, alur, panel line, ceruk, ventilasi | `shapes.boolean(target, slot_cutter(...))` | cutter tersembunyi, tetap bisa diedit |
| Pola berulang | `array_linear` (modifier), `radial_copies`, `grid_copies` | cutter ber-Array untuk deret slot |
| Simetri | `shapes.mirror` | modeling setengah, mirror X |
| Organik halus (bantal, jok, tetes) | box/lathe kasar + `shapes.subsurf` | jaga quad, tambah edge support dekat tepi |
| Hamburan (biji, kerikil, daun) | `gn.scatter` | realize sebelum ekspor atau instancing di Three |
| Teks/label/angka | `shapes.text` | ukuran tinggi huruf dalam meter |

## Urutan stack modifier (hard-surface)

`Boolean... -> CleanWeld -> Bevel (limit ANGLE 30 derajat, harden normals) -> WeightedNormal`.
`shapes.boolean` otomatis menyusun urutan ini. Mirror/Array target diletakkan sebelum Boolean.
Subsurf: setelah boolean, sebelum WeightedNormal; hindari boolean di atas subsurf.

## Aturan topologi dan kebersihan mesh

- Quad di permukaan lengkung/berdeformasi; n-gon boleh pada permukaan **datar** (tutup silinder,
  muka panel). `inspect` hanya menandai n-gon non-planar.
- Edge flow mengikuti bentuk: loop di sekitar lubang, cincin pada lathe, support loop dekat tepi subsurf.
- Distribusi poligon: lebih rapat di siluet dan lengkung yang terlihat dekat; datar = sedikit poligon.
  Segmen lathe: 64 untuk hero (diameter > 6 cm, dilihat dekat), 32 sampai 48 standar, 16 sampai 24 kecil.
- Tidak boleh: face luas-nol, vertex lepas, edge wire, normal terbalik, skala negatif, objek bertumpuk.
  Mesh terbuka hanya untuk bidang tipis yang memang satu sisi (kain, daun); selain itu solid.
- Jarak potongan boolean ke fitur lain minimal 2x lebar bevel (terbukti: ceruk 3 mm dari lengkung
  sudut dengan bevel 2,5 mm menghasilkan face luas-nol).
- Benda yang bersentuhan: tempel dengan kontak nyata (selisih 0 sampai 0,5 mm) atau tanam sedikit
  (1 sampai 5 mm) bila tersembunyi. Tidak boleh melayang. Volume transmisi tidak boleh menembus permukaan.
- Cek ruang bebas fungsional secara numerik sebelum render (contoh: cerat portafilter ke bibir cangkir,
  pintu ke kusen, kaki ke lantai).

## Detail yang membuat aset terlihat profesional

1. Tepi tidak pernah tajam sempurna: bevel kecil yang menangkap highlight.
2. Panel line/seam di tempat pabrik menyambung pelat (bukan acak).
3. Komponen pengikat: baut, sekrup, klip, engsel di tempat logis.
4. Variasi skala detail: besar (siluet), sedang (panel, tombol), kecil (gerigi, teks, lubang).
5. Bahan berbeda per fungsi (logam struktural, plastik pegangan, karet kaki).
6. Bukti penggunaan: aus di tepi, kotoran di celah (lewat material, bukan geometri).
7. Konteks: objek pendukung kecil (cangkir, kabel) yang menjelaskan skala dan fungsi.

## Pola kode

```python
core.sync()                      # sebelum membaca matrix_world setelah mengubah transform
o = shapes.lathe("X_Knob", [(0, 0), (0.02, 0), (0.021, 0.01), (0, 0.012)], 48, C, mat,
                 loc=(x, y, z), rot=(90, 0, 0))          # rot dalam derajat; +90 X: sumbu Z ke -Y (depan)
shapes.boolean(body, shapes.slot_cutter("X_Body_SlotCut", (w, d, h), loc, coll=C))
for r in shapes.radial_copies(rib, 18, center=c, axis="Y"): core.apply_modifiers(r)
grip = core.join(ribs, "X_Knob_Grip")                    # lalu hapus ribs sumber
```

Operator `bpy.ops` hanya bila perlu (unwrap, bake, render, ekspor). Pembuatan geometri lewat bmesh
lebih cepat, deterministik dan aman headless.
