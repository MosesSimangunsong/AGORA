# Karakter AGORA

`person1` sampai `person50`: satu folder per karakter.

- `person.glb`: model statis dari MPFB (belum berangka).
- `person_rigged.glb`: hasil `assets/blender/character-rig/rig_character.py` (rangka + klip Idle/Walk/Talk/Listen/Think).
- Versi ringan untuk aplikasi (tekstur 512 px, meshopt): `frontend/public/models/personN.glb`.
- `roster.json`: ciri tiap karakter (jenis kelamin, usia, tampilan, pakaian, rambut, kulit, bentuk badan) untuk casting dari `agent_id`.

`person1` (Budi) dan `person2` (Sari) dibuat tangan oleh tim; `person3` sampai `person50` dibuat otomatis
(seed tetap, bisa diulang) oleh `generate_characters.py`. Rekan satu tim cukup `git pull`; tidak perlu menjalankan ulang apa pun.

## Membuat ulang

Butuh Blender 4.2+, add-on MPFB, dan paket aset "makehuman_system_assets" (CC0, 267 MB) yang dipasang di MPFB
(unduh dari https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html lalu ekstrak
ke folder data MPFB, atau pasang lewat Blender: MPFB > Apply assets > Library settings).

```
blender -b --factory-startup --python assets/blender/character-rig/generate_characters.py -- 3 50
python assets/blender/character-rig/build_characters.py --from 1 --to 50
```

Spesifikasi untuk dipakai aplikasi ada di `frontend/public/models/README.md`.
