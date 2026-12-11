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

## Jalan dari mocap manusia CMU (bawaan)

Klip `Walk` dan `Stroll` diambil dari rekaman manusia sungguhan (CMU Motion Capture Database, BVH) lewat
`retarget_walk.py` mode natural. Penjelasan lengkap, lisensi, atribusi, dan cara menambah klip ada di
`assets/animation/cmu/README.md`.

```
python assets/blender/character-rig/build_characters.py                       # mocap CMU (bawaan)
python assets/blender/character-rig/build_characters.py --walk-src FILE.glb   # animasi kartun Quaternius (retarget)
python assets/blender/character-rig/build_characters.py --formula-walk        # jalan dari rumus (cara lama)
```

Skrip mencetak `RETARGET ...` per klip: kecepatan, luncuran telapak (`slip_mps`), tekuk lutut penumpu, naik-turun pinggul,
korelasi lengan-kaki (negatif = berlawanan), korelasi dada-pinggul (negatif = counter-rotation), dan `loop_seam_ratio`
(sekitar 1 = sambungan loop tidak terlihat).

Mode natural tidak memakai koreksi kartun di bawah ini. Koreksi itu hanya berlaku untuk `--walk-src` (Quaternius):

| Masalah pada sumber kartun | Perbaikan |
|---|---|
| Telapak yang menapak mundur dengan kecepatan berbentuk sinus, jadi pasti terseret di game | **Foot locking** (juga dipakai mode natural): pergelangan bergerak lurus dengan kecepatan tetap selama menapak, paha dan lutut dihitung ulang dengan IK |
| Kaki bengkok sepanjang langkah | Tinggi pinggul dari jangkauan kaki penumpu (`STANCE_REACH`), naik-turun diredam (`BOB_GAIN`) |
| Lengan menggantung jauh dari badan, siku hampir tetap | Hanya sudut ayun diambil; siku, pergelangan, dan lengkung ayunan dibentuk ulang |
| Pinggul hampir tidak berputar | Pinggul +-5 derajat mengikuti paha, dada 60% dan berlawanan |
| Langkah mengangkang | Posisi samping telapak dipersempit (`STEP_WIDTH_GAIN`) |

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

Ditambah 12 klip gestur `G_*` (MS-1, lihat bagian di bawah).

Rangka (51 tulang): `Hips, Spine, Chest, Neck, Head`, bahu `Shoulder`, lengan `UpperArm/LowerArm/Hand`, jari
`Thumb1..3, Index1..3, Middle1..3, Ring1..3, Pinky1..3`, mata `Eye`, kaki `UpperLeg/LowerLeg/Foot` (sisi `.L` dan `.R`).
Wajah punya 11 shape key (morph target), lihat bagian MS-1.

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
- Baju bisa sedikit terlipat di bahu saat kedua lengan diangkat tinggi (gestur terkejut). MPFB menghapus kulit badan di
  bawah baju, jadi bobot baju tidak bisa disalin dari badan. Dikurangi dengan mengangkat klavikula (ritme
  skapulohumeral) dan bahan pakaian dua sisi di browser, tetapi tidak hilang sepenuhnya pada baju longgar.
- Bagian dalam mulut (saat `JawOpen`) memakai bahan bawaan MPFB yang agak kemerahan. Saat mulut terbuka yang lebih
  terlihat adalah gigi bawah; gigi atas sebagian besar tertutup bibir atas.

## MS-1: ekspresi wajah dan gestur

Semua dibuat di Blender lewat bpy, tanpa generator AI. Modul:

| File | Isi |
|---|---|
| `anatomy.py` | Landmark tangan (pangkal dan ujung tiap jari dari bentuk mesh) dan wajah (mata, alis, mulut, rahang) |
| `expressive.py` | Tulang bahu, jari, dan mata; bobot kulitnya; 11 shape key wajah; IK lengan; pose jari (`HAND_POSES`); preset ekspresi (`EXPRESSIONS`) |
| `gestures.py` | 12 klip gestur dan metadata waktu wajah per klip; gaya per karakter (`Style`) |
| `gesture_lab.py` | Render lembar kontak gestur dan close-up tangan untuk inspeksi visual |

**Shape key wajah** (bisa digabung): `BrowUp_L`, `BrowUp_R`, `BrowInnerUp`, `BrowDown`, `EyeWide`, `Blink`, `Squint`,
`Smile_L`, `Smile_R`, `Frown`, `JawOpen`. Dibuat dari medan perpindahan halus di sekitar landmark wajah dan diterapkan
sama pada kulit, alis, bulu mata, gigi, dan lidah. Gigi bawah dan lidah ikut `JawOpen`.

Detail wajah yang penting:

- **Batas kepala-leher berupa bidang miring** (`skin_meshes`): di depan setinggi bawah dagu, di belakang di pangkal
  tengkorak. Seluruh wajah ikut tulang `Head` saja. Tanpa ini kulit dahi dan pipi ikut tertarik `Neck`/`Chest`, jadi
  saat kepala menengadah kulit tertinggal dan menutupi alis serta bola mata.
- **Gigi bawah dikenali per komponen**: gigi MPFB terdiri dari 32 gigi dan 4 gusi terpisah; median pusat komponen
  memisahkan rahang atas dan bawah (histogram per verteks gagal karena gigi bertumpuk saat mulut tertutup).
- **Faces bibir dalam yang menjembatani bibir atas dan bawah dihapus** (`open_mouth_slit`). Saat mulut terbuka faces
  itu meregang menjadi tirai di depan gigi seri sehingga hanya gigi di sudut terlihat (kesan taring).
- Bobot awal semua shape key = 0 (wajah netral di GLB).

**Preset ekspresi** (campuran shape key, diekspor ke extras `agora_expressions` agar browser memakai angka yang sama):
`neutral`, `surprised`, `happy`, `sad`, `confused`, `approval`, plus `thinking`, `engaged`, `neutral_focus`.

**Klip gestur**: `G_Surprised` (kedua tangan ke kepala), `G_ThumbsUp`, `G_Wave`, `G_Nod`, `G_Point`, `G_Think`
(tangan ke dagu), `G_Confused`, `G_Scratch`, `G_Clap`, `G_FistPump`, `G_Sad`, `G_Explain`. Tiap klip berisi fase
antisipasi, aksi, tahan, pemulihan, lalu kembali tepat ke pose diam. Cara pembuatannya:

- Pergelangan tangan bergerak di jalur kurva Bezier (bukan garis lurus), lengan dihitung IK dua tulang tiap frame.
- Arah siku diatur kutub (*pole*) yang berpindah halus antara posisi lengan turun dan terangkat (`pole_low`), supaya
  lengan tidak melewati pose tangan-di-pinggang saat turun.
- Target sentuh (tangan di kepala, jari di dagu) dihitung di ruang kepala, jadi tangan ikut kepala yang bergerak.
- Telapak kaki dikunci (IK kaki) dan berat badan bergeser sedikit, jadi badan tetap seimbang.
- Ada sedikit ayunan dan redaman (*settle*) setelah aksi, jadi tidak berhenti kaku.

**Variasi per karakter** (seed = nomor karakter): tempo 0,90 sampai 1,12 kali, amplitudo 0,86 sampai 1,10, jumlah anggukan (2 atau 3), laju lambaian, arah miring kepala, dan tangan dominan (sekitar
14% kidal, misalnya person2, person4, person24, person42). Metadata waktu wajah per klip (`attack`, `full`, `release`,
`end`, `duration`, `hand`) ada di extras `agora_gestures` dan sudah disesuaikan dengan tempo karakter.

**Opsi baru `rig_character.py`**:

- `--no-gestures`: lewati klip gestur (lebih cepat saat hanya menguji jalan).
- `--save-blend FILE.blend`: simpan sumber `.blend` (rangka, bobot, shape key, semua klip) sebelum ekspor.

`build_characters.py` kini menjalankan Blender dengan `--python-exit-code 1` dan menghapus hasil lama dulu, jadi
karakter yang gagal dibangun tidak lagi diam-diam memakai file lama.

**Inspeksi visual**:

```
blender -b --factory-startup -noaudio --python assets/blender/character-rig/gesture_lab.py --   assets/person/person1/person.glb OUT_DIR --clips G_Surprised,G_ThumbsUp --frames 8 --hands
```

`--clips` dipisah koma. Jalankan satu proses Blender sekaligus (RAM).

**Ukuran file**: sekitar 1,3 sampai 1,55 MB per karakter (sebelumnya sekitar 0,6 MB). Kenaikan terbesar dari
morph target wajah. `gltf-transform` (meshopt dan kuantisasi) mengubah morph sparse menjadi penuh, jadi memotong ekor
perpindahan kecil tidak mengecilkan file. Total 50 karakter sekitar 67 MB, dimuat bertahap.
