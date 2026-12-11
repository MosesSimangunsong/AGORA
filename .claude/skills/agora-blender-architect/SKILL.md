---
name: agora-blender-architect
description: >-
  Audit dan rakit aset buatan Blender (skill blender-3d-artist) menjadi map AGORA melalui bpy, ekspor GLB
  dan navigasi Three.js. Gunakan untuk /build-map, normalisasi aset, pemeriksaan
  tabrakan, preview dan integrasi dunia 50 agen di MosesSimangunsong/AGORA.
---

# Senior 3D Environment Artist dan Blender Technical Artist

Baca [kontrak](references/contract.md) dan [standar visual dan integrasi](references/quality.md) seluruhnya.

**Sumber aset:** setiap `raw/<id>.glb` dibangun sendiri dengan skill `blender-3d-artist` (skrip `assets/maps/<slug>/src/<id>.py`, brief di `modeling.md`, perintah build dengan `--publish raw/<id>.glb`). Meshy (`meshy.md`) hanya fallback bila pengguna memintanya secara eksplisit; jangan menyarankannya sebagai langkah default. Jalankan dari root repo. Gunakan Python 3.10+ dan Blender 4.3 dengan import/export glTF dan Cycles CPU. Periksa versi dan lokasi executable. Ganti contoh tema dengan input aktual yang dikutip aman. Gunakan direktori kerja lokal. Pertahankan perubahan pengguna, raw asli dan map aktif.

## Urutan wajib

1. Tentukan slug memakai fungsi di scripts/plan.py. Baca manifest, blueprint dan batas anggaran. Bila manifest hilang, arahkan ke /map. Cocokkan skala, versi serta zona dengan repo aktif. Jalankan perintah berikut secara terpisah. Simpan exit code dan log.

```sh
python .claude/skills/agora-blender-architect/scripts/check_plan.py "rumah sakit"
blender -b --factory-startup --python-exit-code 1 -P .claude/skills/agora-blender-architect/scripts/build.py -- "rumah sakit" --scan
```

2. Baca inventory.json dari path OUTPUT terbaru. Laporkan tersedia, kurang wajib, kurang opsional, ekstra dan rusak. Periksa juga GLB salah ekstensi/nama, duplikasi dan import aktual. Jika wajib kurang, bangun aset tersebut dengan blender-3d-artist mengikuti modeling.md (urutkan wajib dahulu, lalu jalankan ulang scan). Berhenti dan minta keputusan pengguna hanya bila pembangunan diblokir; placeholder tetap butuh izin per daftar. Hanya sesudah izin untuk semua yang kurang, tambahkan --approved-placeholder pada pemanggilan build. Placeholder berwarna jingga dan hasil selalu DRAFT. Untuk GLB rusak, minta pengganti atau perbaiki salinan kerja dan ulangi scan. Lewati opsional yang tidak tersedia serta catat dampaknya.
3. Jalankan build berikut pada proses Blender baru. Untuk perbaikan geometri, material atau UV, buat salinan pohon tema di direktori kerja terpisah, gunakan helper dengan path absolut dari sana, simpan pemetaan sumber dan hash. Pastikan hasil terpilih kembali ke folder tema. Normalisasi otomatis terbatas pada aset statis tegak dengan proporsi mendekati target.

```sh
blender -b --factory-startup --python-exit-code 1 -P .claude/skills/agora-blender-architect/scripts/build.py -- "rumah sakit"
```

4. Terapkan seluruh pemeriksaan kualitas. Bila gagal, identifikasi aset/pasangan, perbaiki sumber kerja atau placement, sinkronkan manifest, blueprint dan prompt, ulangi dari pemeriksaan rancangan. Jangan melonggarkan ambang diam-diam. Run tanpa report.json lengkap atau exit nonzero gagal. Gunakan hanya satu direktori run untuk semua hasil.
5. Buka ketiga PNG, inspeksi scene dan GLB hasil impor ulang. Perbaiki sampai lolos atau nyatakan penghambat. Integrasikan sebagai pilihan tema terisolasi dan uji di browser mengikuti quality.md. Jika akses tulis frontend terbatas, berikan pasangan file dan daftar integrasi yang tertunda.
6. Tulis QA.md di folder run dan ringkas di chat. Cantumkan status BLOCKED, DRAFT, REVIEW REQUIRED atau VERIFIED, versi, SHA, perintah, exit code, log, input, aset hilang, placeholder, perubahan, tris aktual/anggaran, byte, tekstur, temuan visual per sudut, kontak lantai, pasangan AABB, clearance, spawn, uji rute, FPS dan hasil browser. Tautkan GLB, JSON, blend, PNG dan laporan. Pisahkan pemeriksaan otomatis, pengamatan langsung dan yang belum diuji. VERIFIED memerlukan semua pemeriksaan wajib termasuk browser dan tanpa placeholder. Klaim nol tabrakan selalu menyebut cakupan, toleransi dan durasi pengamatan.
