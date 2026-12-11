---
name: glb-pipeline
description: Alur ekspor, pemeriksaan, optimasi, dan verifikasi aset GLB (Blender ke website AGORA). Dipakai saat menambah atau mengubah model di frontend/public/models.
---

# Alur aset GLB AGORA

1. **Cek Blender**: MCP `blender` harus terhubung (di Blender: tab N > "MCP for Blender" > Start MCP Server, port 9876). Lihat scene dengan tool scene-info sebelum mengubah apa pun.
1a. **Aset baru?** Bangun sendiri dengan skill `blender-3d-artist` (bkit + `run_asset.py`: render inspeksi, bake atlas PBR, LOD, GLB). Jangan memakai Meshy kecuali diminta pengguna.
1b. **Karakter bergerak?** Model statis tidak bisa berjalan. Pasang rangka dan klip dengan `assets/blender/character-rig/rig_character.py` (lihat README di folder itu), lalu cek 3 sudut di Blender sebelum disalin ke `public/models/`.
2. **Ekspor** dengan glTF I/O: format GLB, "+Y Up". Karakter menghadap +Z (di Blender menghadap -Y). Aturan lengkap ada di `frontend/public/models/README.md`.
3. **Periksa** (dari folder `frontend`): `npm run glb:inspect -- path/model.glb`. Pastikan material, animasi/skeleton, dan morph target yang dibutuhkan masih ada.
4. **Optimasi**: `npm run glb:optimize -- in.glb out.glb` (dedup, prune, meshopt). KTX2 hanya jika tekstur jadi masalah memori GPU, dan itu butuh `KTX-Software` (belum terpasang).
5. **Letakkan** di `frontend/public/models/`, daftarkan di `frontend/src/components/models.ts`. Jangan edit `map.glb`/`map.json` manual; bangun ulang lewat `assets/blender/map-generator/`.
6. **Verifikasi**: `npm run test:e2e` (tangkapan layar desktop dan mobile ada di `frontend/tests/.results/`). Untuk performa scene, pakai MCP `chrome-devtools` (trace) dan `playwright` (screenshot, resize viewport).
