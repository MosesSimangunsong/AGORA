# arch.py — kit arsitektur modular (bkit)

Tambahan di atas `shapes.py`/`core.py`/`mats.py` (lihat modeling.md dan materials.md untuk prinsip
dasar). Dipakai untuk membangun struktur bangunan langsung lewat bpy, supaya map tidak bergantung
pada Meshy untuk dinding/lantai/atap/tangga/kolom/signage — elemen-elemen itu modular, berulang,
dan presisi dimensinya, jadi lebih murah dan lebih konsisten dibuat prosedural daripada di-generate.

Impor: `from bkit import arch` (sudah ada di `sys.path` lewat `run_asset.py`/template aset).

## Fungsi

- `arch.wall(name, length, height, thickness, coll, mat, loc, rot, openings=[...])` — dinding lurus
  sepanjang X, boleh berlubang pintu/jendela. Tiap opening: `{"x", "width", "height", "sill"}` (sill=0
  untuk pintu, >0 untuk jendela). Kusen dan ambang otomatis mengelilingi lubang.
- `arch.glass_pane(...)` / `arch.door_leaf(...)` — pengisi lubang (pasang `mats.preset("glass")` /
  material kayu/metal pada daun pintu). door_leaf punya 2 panel inset + gagang silinder.
- `arch.floor_slab(name, size_x, size_y, coll, mat, loc, thickness)`.
- `arch.column(name, radius, height, coll, mat, loc, capital=True)` — kolom dengan kepala kolom.
- `arch.flat_roof(... parapet=0.5)` — slab atap dengan pagar parapet 4 sisi (gaya gedung modern/RS/mall).
- `arch.pitched_roof(name, width, depth, ridge_height, overhang, coll, mat, loc)` — atap pelana (gaya
  rumah/sekolah/stasiun klasik).
- `arch.stair_straight(name, width, total_rise, step_run, step_rise, coll, mat, loc)` — tangga lurus,
  jumlah anak tangga dihitung otomatis dari total_rise.
- `arch.sign_panel(name, text, width, height, coll, panel_mat, text_mat, loc, rot)` — signage dengan
  teks 3D menempel di panel (dipakai untuk identitas tiap environment: nama sekolah, nomor ruangan,
  nama toko, dsb — wajib menurut blender-world-builder/references/modular-catalog.md).

## Aturan

- Semua fungsi mengikuti kontrak 1 unit = 1 meter, dasar objek z=0 lokal (lihat
  `agora-blender-architect/references/contract.md` bila hasil dipakai sebagai instans map).
- Hasil tiap fungsi adalah satu objek Mesh tunggal (sudah di-join bila terdiri dari beberapa bagian
  kecil) supaya mudah di-`core.parent()` ke root aset/bangunan dan dihitung tris-nya oleh `inspect.py`.
- Opening dipotong dengan boolean (`shapes.boolean`), jadi anggaran tris naik sedikit per lubang;
  pertimbangkan versi low-poly (opening lebih sedikit) untuk LOD jarak jauh lewat `lod.py`.
- Jangan gunakan untuk menggantikan kontrak navigasi map (zona, spawn, NavGrid) — itu tetap domain
  `agora-blender-architect`. arch.py hanya membangun geometri; penempatan tetap lewat manifest/plan.py.

## Catatan perbaikan (map sekolah, 2026-12-08, divalidasi render)

- `stair_straight`: versi lama membuat balok makin panjang ke atas (tangga terbalik/menggantung). Kini tiap
  anak tangga = balok penuh dari z=0, naik ke arah +Y lokal; tinggi dibagi rata agar puncak tepat `total_rise`.
- `sign_panel`: teks dulu rebah (bidang XY) dan `rot` dipakai ganda pada panel+teks. Kini teks diputar berdiri
  menghadap -Y (depan), diskalakan agar muat `width*(1-2*margin)`, `rot` memutar seluruh papan, opsi
  `both_sides`, `text_height`, `margin`. Pemanggil lama yang memberi `rot=(90,0,0)` harus menghapusnya.
- `flat_roof`: dasar slab kini tepat di `loc.z` (dulu pusat slab), nama objek hasil tidak lagi ber-".001".
  Render validasi: slab + parapet bersih, tanpa sobekan.
- Hati-hati saat merakit: jangan menghapus objek ber-`bkit_cutter` milik objek lain sebelum modifier boolean
  diterapkan (dinding jadi tanpa lubang tanpa error). Teks `shapes.text` memakai resolusi kurva bawaan 12
  (slogan panjang >6.000 tris); untuk web turunkan `resolution_u` ke 2-3 (lihat assets/maps/sekolah/src/kit.py).
