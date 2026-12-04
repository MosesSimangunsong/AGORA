# Rig dan animasi karakter

Model karakter dari MPFB (`assets/person/personN/person.glb`) diekspor **tanpa rangka**, jadi tidak bisa
bergerak. Skrip ini memasang rangka humanoid, menghitung bobot kulit, dan membuat 5 klip animasi.

## Alur lengkap

1. `generate_characters.py`: membuat 48 karakter statis dengan MPFB (bentuk badan, kulit, rambut, pakaian acak dengan seed tetap).
2. `rig_character.py`: memasang rangka dan animasi (di bawah).
3. `build_characters.py`: menjalankan rig untuk semua karakter lalu mengecilkan hasilnya (tekstur 512 px, meshopt) ke `frontend/public/models/`.

## Membangun ulang satu model

```
blender -b --factory-startup -noaudio --python assets/blender/character-rig/rig_character.py -- \
  assets/person/person1/person.glb assets/person/person1/person_rigged.glb
```

Lalu salin hasilnya ke `frontend/public/models/person1.glb`. Butuh Blender 4.2+ (diuji di 5.3).
Di Windows jalankan `blender.exe` dengan path lengkap; skrip sama untuk Mac.

## Isi hasilnya

| Klip | Panjang | Dipakai untuk |
|---|---|---|
| `Walk` | sekitar 1 dtk, loop | Jalan bertujuan (menuju lawan bicara, perjalanan jauh). Kecepatan rancangan di extras `agora_walk_speed` |
| `Stroll` | sekitar 1,25 dtk, loop | Jalan santai: langkah lebih pendek, ayun lengan kecil, lebih banyak goyang pinggul. Extras `agora_stroll_speed` |
| `TurnStep` | 0,9 dtk, loop | Berputar di tempat sambil melangkah bergantian (dimainkan saat badan berputar > sekitar 30 derajat) |
| `Idle` | 4 dtk, loop | Berdiri santai: napas, sesekali menoleh sekilas |
| `IdleShift` | 6 dtk, loop | Berdiri sambil memindahkan tumpuan kaki, satu tangan pelan ke depan perut |
| `LookAround` | 6 dtk, loop | Memandang sekeliling: menoleh kiri, tahan, kanan, tahan |
| `Talk` / `Talk2` | 3,2 / 3,6 dtk, loop | Bicara. `Talk`: tangan kanan aktif. `Talk2`: kedua tangan terbuka bergantian |
| `Listen` | 4 dtk, loop | Mendengarkan: mengangguk pelan |
| `Think` | 4 dtk, loop | Berpikir saat sikap berubah |

Rangka: `Hips, Spine, Chest, Neck, Head`, lengan `UpperArm/LowerArm/Hand`, kaki `UpperLeg/LowerLeg/Foot`
(sisi `.L` dan `.R`). Tidak ada jari dan tidak ada morph target wajah (mulut tidak bergerak).

## Cara kerja gerak

**Kaki memakai IK dua-tulang 3D** (`LegIK`): untuk tiap frame, posisi dan pitch telapak ditentukan di dunia, lalu sudut
paha, lutut, dan telapak dihitung. Karena itu telapak tetap menapak walau pinggul bergoyang ke samping, miring, atau
naik-turun. Semua klip (jalan, berdiri, bicara) memakai IK yang sama. Hasil ukur (`--check`): saat berdiri telapak tidak
bergeser (selisih 0 mm); pada jalan, tinggi pergelangan terendah = tinggi telapak rata (tidak menembus lantai).

**Jalan**: pinggul berputar dan miring bergantian, bergeser ke kaki penumpu (goyang 1,6 sampai 2,8 cm), dada berputar
melawan pinggul, kepala menstabilkan pandangan ke depan, lengan mengayun berlawanan dengan kaki (siku menekuk lebih banyak
saat lengan di depan, tangan sedikit tertinggal).

**Gaya per karakter**: parameter jalan (panjang langkah, irama, ayun lengan, goyang, condong badan, lebar jejak, tinggi
angkat kaki) diacak dengan seed = nomor karakter (`make_style`), jadi 50 orang tidak berjalan serempak dan sama persis.

**Lapisan prosedural di browser** (`CharacterModel.tsx`, di atas klip): kepala menoleh ke lawan bicara atau arah jalan,
badan condong ke dalam tikungan dan ke depan saat berakselerasi. Klip berdiri dan bicara berganti variasi otomatis.

## Memeriksa hasil

```
blender -b --factory-startup -noaudio --python assets/blender/character-rig/rig_character.py --   assets/person/person1/person.glb out.glb --check --preview folder_pratinjau
```

- `--check`: mencetak ukuran telapak (tinggi pergelangan, geser horizontal) tiap klip.
- `--preview DIR`: merender tiap klip (8 frame, tampak samping dan depan) menjadi `pN_<klip>.png` dengan Workbench.
- `--seed N`: paksa seed gaya jalan (default: nomor di path `personN`).

## Batasan yang diketahui

- Hanya untuk model berpose A, menghadap -Y di Blender (arah bawaan impor glTF).
- Landmark badan dihitung dari bentuk mesh; model baru perlu dicek visual (render 3 sudut).
- Bahan MPFB bermode BLEND; frontend (`CharacterModel.tsx`) membuatnya opak/cutout saat memuat.
- Tidak ada tulang bahu dan jari, jadi bahu tidak bisa naik-turun dan tangan berbentuk tetap.
