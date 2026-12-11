# Aset kompleks multi-komponen

Prinsip: pecah objek menjadi sub-sistem fungsional, tiap sub-sistem jadi fungsi Python sendiri
(`_cup()`, `_wheel()`, `_door()`), parameter di konstanta atas skrip, hierarki Empty per sub-sistem
bila lebih dari sekitar 10 bagian. Bangun dari dalam ke luar: struktur/rangka, panel/kulit,
komponen fungsional, pengikat dan detail, konteks.

## Kendaraan (mobil/motor/sepeda)

- Blockout dari 3 tampak (blueprint dimensi: panjang, wheelbase, track, tinggi, ground clearance).
- Badan: `extrude_profile` siluet samping (plane XZ) setebal lebar, lalu boolean wheel arch, kaca,
  pintu (panel line); alternatif mesh kasar + `subsurf` dengan edge support untuk lengkung organik.
- Roda: lathe ban (profil sidewall + tapak), velg lathe + `radial_copies` jari-jari, cakram + kaliper.
- Interior: dashboard extrude, setir torus + jari-jari, jok (box + subsurf), kaca transmisi.
- Lampu: lathe reflektor krom + lensa transmisi + emissive (kecualikan dari bake).

## Bangunan dan ruangan

- Gunakan `bkit.arch` (references/architecture.md): dinding berlubang, kusen, lantai, atap, tangga.
- Modular grid (misal 0,5 m atau 1 m), modul dinding diulang, variasi lewat bukaan dan material.
- Detail arsitektur: list plafon, plint, kusen dalam, talang, signage; jangan dinding polos panjang.
- Interior: furnitur sebagai aset terpisah (skrip sendiri), dirakit lewat placement.

## Furnitur

- Konstruksi nyata: kaki, rangka/apron, dudukan/top, sambungan (dowel, baut, braket), bantalan.
- Kayu: arah serat konsisten (`wood_*` koordinat Object), tepi sedikit membulat.
- Jok kain/kulit: box + subsurf, kerutan via bump/normal, jahitan dengan sweep tipis.

## Elektronik dan mekanis

- Casing kotak bersudut bulat + panel line + ventilasi (cutter Array) + port (boolean) + label (teks).
- Tombol: lathe/box kecil dengan rocker miring; layar: `canvas` + emissive lemah atau gloss gelap.
- Mekanis: roda gigi (lathe + radial rib), poros, pegas (sweep heliks), baut kepala hex (cylinder 6 sisi).

## Environment dan landscape

- Terrain: grid bmesh + noise (lihat `assets/blender/map-generator/island.py`), material dengan mask kemiringan.
- Vegetasi/kerikil/sampah: `gn.scatter` dengan density dan seed; instancing di Three untuk jumlah besar.
- Komposisi: landmark per zona, ruang negatif untuk jalur, sesuai kontrak map agora-blender-architect.

## Dekoratif artistik

- Vas/patung: lathe profil kaya + displacement ringan (modifier Displace + tekstur noise), bake normal.
- Ornamen relief: teks/kurva diekstrusi, boolean union pada panel.

## Karakter manusia

Membangun anatomi manusia dari primitif menghasilkan kualitas rendah. Pakai MPFB (MakeHuman untuk
Blender, open-source) yang sudah menjadi pipeline proyek: `assets/blender/character-rig/`
(`generate_characters.py`, `rig_character.py`, jalan dari mocap CMU). Skill ini dipakai untuk
aksesori (tas, helm, kacamata, lanyard) dan props yang dipegang, bukan tubuh.
