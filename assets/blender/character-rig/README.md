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
| `Walk` | 32 frame (1,07 dtk), loop | Berjalan. Kecepatan rancangan ada di extras `agora_walk_speed` |
| `Idle` | 4 dtk, loop | Berdiri santai (napas, pindah tumpuan) |
| `Talk` | 3,2 dtk, loop | Bicara: gestur tangan, anggukan kepala |
| `Listen` | 4 dtk, loop | Mendengarkan: mengangguk pelan |
| `Think` | 4 dtk, loop | Berpikir saat sikap berubah |

Rangka: `Hips, Spine, Chest, Neck, Head`, lengan `UpperArm/LowerArm/Hand`, kaki `UpperLeg/LowerLeg/Foot`
(sisi `.L` dan `.R`). Tidak ada jari dan tidak ada morph target wajah (mulut tidak bergerak).

## Cara kerja gerak jalan

Kaki memakai IK dua-tulang yang dihitung sendiri. Titik telapak yang menyentuh tanah dibuat diam di dunia
(tumit, lalu telapak rata, lalu ujung jari), jadi kaki tidak meluncur. Hasil ukur: drift pergelangan 1,2 cm
pada fase telapak rata; sepatu naik/turun tidak lebih dari sekitar 1 cm dari lantai.
Frontend menyamakan `timeScale` klip Walk dengan kecepatan gerak nyata.

## Batasan yang diketahui

- Hanya untuk model berpose A, menghadap -Y di Blender (arah bawaan impor glTF).
- Landmark badan dihitung dari bentuk mesh; model baru perlu dicek visual (render 3 sudut).
- Bahan MPFB bermode BLEND; frontend (`CharacterModel.tsx`) membuatnya opak/cutout saat memuat.
