# QA map kantor: run-j5cure0b

**Status: REVIEW REQUIRED (gerbang browser/crowd: VERIFIED per 2026-12-09).** Semua pemeriksaan otomatis wajib lulus (rancangan, build, navigasi, e2e, browser 50 agen × 5 ronde). Penghalang (1) sudah selesai: jarak ke box rintangan 0,22 m dan antar agen 0,49 m berasal dari kode gerak bersama dan sudah diperbaiki. Run ulang menghasilkan 1,233 m antar agen, 0,581 m ke rintangan, 0 pelanggaran, dan ronde 5 tercapai (lihat "Run engine setelah perbaikan crowd"). Yang tersisa hanya (2): beberapa pemeriksaan visual manual belum dijalankan (lihat bagian akhir). Begitu poin itu diselesaikan, status boleh dinaikkan ke VERIFIED.

## Lingkungan dan input

| Item | Nilai |
|---|---|
| Tanggal | 2026-12-08 |
| Branch | `fitur/map-kantor` dari `main` (`f4aeb6e`), perubahan belum di-commit |
| Blender | 5.3.0 (hash 02f0899d78e3). Deviasi: skill mensyaratkan 4.3 |
| Python / Node | 3.11.9 / v24.20.0 |
| Manifest | `assets/maps/kantor/manifest.json`: 20 jenis, 69 instans (65 penghalang terukur) |
| Placeholder | tidak ada |
| Aset hilang | tidak ada (17 wajib + 3 opsional) |
| File ekstra di raw (tidak dipakai) | `low_lobby_coffee_table.glb`, 3 PNG konsep Meshy |
| Browser | Chromium Playwright, ANGLE D3D11, viewport 1440×900 (desktop) dan Pixel 7 (mobile) |

## Perintah dan exit code

| Langkah | Perintah | Exit |
|---|---|---|
| Rancangan | `python .claude/skills/agora-blender-architect/scripts/check_plan.py "kantor"` | 0 |
| Scan | `blender -b --factory-startup --python-exit-code 1 -P .../build.py -- "kantor" --scan` | 0 (setelah unduhan; sebelumnya 1, 3 wajib hilang) |
| Build (repo, sebelum perbaikan) | `blender ... build.py -- "kantor"` | 1: `Blocked gathering area east huddle-whiteboard_0` (bug rotasi helper) |
| Build (repo, setelah perbaikan) | idem | 1: `GLB size budget` (42,5 MB) |
| Build final | idem, dari salinan kerja `E:/tmp/agora-work-kantor`, path helper absolut | **0** |
| Polish | `blender -b <run>/scene.blend --factory-startup --python-exit-code 1 -P assets/maps/kantor/polish.py -- <run>` | **0** |
| Navigasi | `node --experimental-strip-types .claude/skills/agora-blender-architect/scripts/check_nav.mjs assets/maps/kantor/run-j5cure0b/map.json` | **0**: `{"freeSpawns":50,"directedRoutes":20}` |
| Frontend build | `npm run build` (frontend) | 0 |
| Lint | `npm run lint` (frontend) | 0; hanya warning lama di CameraRig/Lighting |
| E2E | `npx playwright test tests/e2e/map-kantor.spec.ts tests/e2e/smoke.spec.ts` | 0: 12 lulus, 2 dilewati (mobile, sengaja) |
| E2E run engine | `npx playwright test tests/e2e/map-kantor.spec.ts -g "run engine\|slot spawn" --project=desktop` | 0: 3 lulus ([log](browser/e2e-run.log)) |

Log: [build.log](build.log), [polish.log](polish.log).

## Perubahan

1. **Bug helper `build.py`** (`.claude/skills/agora-blender-architect/scripts/build.py`): ditambah `o.rotation_mode = "XYZ"` sebelum `rotation_euler`. Importer glTF memakai QUATERNION sehingga yaw semua instans diabaikan (box AABB dan tampilan salah). Berlaku juga untuk tema lain.
2. **Optimasi salinan kerja** (raw asli utuh): tekstur hero/furnitur ≤1024 px, detail kecil ≤512 px, ekspor JPEG kualitas 88 (format inti glTF, tanpa decoder tambahan). Raw 44,0 MB → 3,4 MB. Pemetaan SHA-256 sumber → hasil: [work-map.json](work-map.json).
3. **Polish khusus tema** [`assets/maps/kantor/polish.py`](../polish.py): satu mesh lantai datar di z = 0 (5 material: beton, terrazzo rute/atrium/lobi, karpet sage, papan jati, tepi charcoal; tekstur tile seamless dibuat prosedural) dan teks signage (5 totem dua sisi, "AGORA" dua sisi di dinding logo) yang ditempatkan di permukaan hasil raycast. Teks dicek tetap di dalam AABB induk (toleransi 3 mm). map.json tidak berubah (SHA `61c5dda8…` identik dengan build tanpa polish).
4. **Integrasi frontend** (isolasi tema, map desa tetap bawaan):
   - `frontend/src/lib/mapTheme.ts` (baru): `?map=<tema>` dari daftar putih (`desa`, `kantor`), dipilih sekali saat halaman dimuat; tema tak dikenal kembali ke desa dengan `console.warn`.
   - `models.ts`: URL map dari tema. `navigation.ts`: map.json dari tema; tipe opsional `spawns`, `waypoints`, `bounds`, `clearance`; `assignSpawns()` membagi slot unik per zona menurut urutan ID (deterministik, dibuang saat daftar agen berganti) dengan slot cadangan bila zona penuh (jarak ≥ spawnSpacing, ada jalan ke pusat zona, peringatan jika kapasitas kurang); galat muat map tema dilaporkan ke konsol dan HUD.
   - `MapModel.tsx`: tema non-desa memakai komponen sendiri tanpa kebun, rumput, dan shader alam; galat jika map.glb tema tidak ada. `Persona.tsx`: titik awal dari slot spawn (map lama tetap acak di zona). `World.tsx`: galat map di HUD.
   - Aset: `frontend/public/models/maps/kantor/{map.glb,map.json}` (SHA `22abe1c4…`, `61c5dda8…`).
   - Tes baru: `frontend/tests/e2e/map-kantor.spec.ts`.

## Angka hasil

| Ukuran | Hasil | Batas |
|---|---|---|
| Segitiga map (setelah polish) | 68.320 (aset 54.646 + lantai/teks 13.674) | 200.000 |
| Byte map.glb | 4.031.072 | 16.000.000 |
| Sisi tekstur terbesar | 1024 px | 2048 px |
| Tabrakan AABB statis | 0 dari 65 instans | 0 |
| Rasio koreksi skala | 1,000 semua aset | ≤1,15 |
| Spawn | 50 unik, jarak minimum 1,500 m, semua di dalam disk dan sel bebas | 50 |

Cakupan klaim nol tabrakan statis: AABB per instans di z = 0, toleransi 0,1 mm, celah 0,25 m, radius agen 0,55 m, sekali saat build; bukan uji bentuk cekung atau dinamis.

Material: semua aset punya base color, metallic-roughness dan normal map. Lantai dan teks tanpa normal map (permukaan datar, disengaja).

## Browser (seed 20261208, profil `campus-medicine`, engine demo tanpa LLM)

| | Kantor | Desa (pembanding) |
|---|---|---|
| Durasi observasi | 360 s | 360 s |
| Ronde tercapai | 5 (fase laporan belum tercapai dalam 360 s) | 5 (idem) |
| Animasi teramati | idle, listen, stroll, talk, think, turn, walk | sama |
| FPS rata-rata (rAF) | 41,6 | 39,3 |
| Jarak tersapu antar agen minimum | 0,487 m (agent_03/agent_05, t = 323 s) | 0,402 m |
| Sampel pasangan < 0,6 m | 83 | 103 |
| Pasangan unik < 1,1 m | 279 | 332 |
| Jarak agen ke box rintangan minimum | 0,224 m (agent_12, totem 0, t = 225 s) | tidak terukur (map desa tanpa `bounds`) |
| Sampel agen < 0,55 m dari box | 3.807 | tidak terukur |
| Error konsol / pageerror | 0 | 0 |

Data mentah: [map-kantor-run.json](browser/map-kantor-run.json), [map-desa-run.json](browser/map-desa-run.json). GPU dan frame time per frame tidak direkam (hanya FPS rata-rata). Sampling 250 ms; jarak antar agen memakai disk tersapu antar sampel, jarak ke rintangan memakai titik sampel dan titik tengah segmen. Hasil berlaku untuk seed dan durasi ini saja.

**Tafsiran:** jarak antar agen di kantor tidak lebih buruk dari map desa dengan seed sama, jadi kedekatan < 0,6 m berasal dari penghindaran lokal crowd yang sudah ada (percakapan juga sengaja berdiri 0,9 sampai 2,2 m). Jarak 0,22 m ke box rintangan konsisten dengan NavGrid lama: sel 0,5 m diblokir bila pusat sel < 0,55 m dari rintangan, sehingga posisi di dalam sel bebas bisa sekitar 0,35 m lebih dekat. Box AABB juga lebih besar dari bentuk asli (mis. totem yang tipis). Perbaikan (sel lebih kecil atau uji jarak kontinu di Persona) mengubah navigasi semua map, jadi belum dilakukan tanpa keputusan tim.

Uji lain: `?map=kantor` memuat `/models/maps/kantor/map.glb` (model/gltf-binary) dan map.json, tidak meminta `/models/map.glb`, `/models/map.json` atau `garden.glb`; NavGrid 64 × 52 m, 5 zona, 50 slot. `?map=../../etc` kembali ke desa dengan peringatan. Smoke test map bawaan tetap lulus.

Tabel di atas adalah run 2026-12-08 sebelum perbaikan. Datanya disimpan di [map-kantor-run-before-crowdfix.json](browser/map-kantor-run-before-crowdfix.json) dan [map-desa-run-before-crowdfix.json](browser/map-desa-run-before-crowdfix.json). Tafsiran di atas sudah dikonfirmasi: penyebabnya ada di kode bersama, bukan tata letak kantor.

## Run engine setelah perbaikan crowd (2026-12-09)

Perubahan ada di kode bersama; map.glb/map.json kantor tidak berubah:
- `frontend/src/lib/navigation.ts`: `isBlocked()` memakai jarak kontinu ke rintangan (indeks ember 2 m), bukan grid 0,5 m yang diuji di pusat sel. Clearance 0,60 m = r + margin 0,05. Biaya A* lebih tinggi untuk lorong satu baris. Ada `planAround()` untuk memutari orang yang berdiri.
- `frontend/src/components/Persona.tsx`: jarak antar agen 1,25 m (2r + 0,15) dijaga sebagai batasan keras tiap langkah, termasuk terhadap lawan bicara. Arah menghindar dipilih berbasis waktu-sampai-kontak. Saat macet, agen menepi atau mengambil jalan memutar.
- `frontend/src/lib/director.ts`: titik temu dipilih yang bebas rintangan dan longgar.
- `frontend/src/lib/wander.ts`: tujuan jalan santai tidak dipilih di lorong sempit.

Metode ukur tidak diubah. Perintah: `npx playwright test` (seluruh suite, backend port 8010), exit 0: 23 lulus, 11 dilewati (mobile, disengaja). Log: [e2e-full-crowdfix.log](browser/e2e-full-crowdfix.log). Data: [map-kantor-run.json](browser/map-kantor-run.json), [map-desa-run.json](browser/map-desa-run.json).

| | Kantor sebelum | Kantor sesudah (suite penuh) | Kantor sesudah (konfirmasi ke-2) | Desa sesudah | Ambang |
|---|---|---|---|---|---|
| Ronde tercapai | 5 | 5 (fase laporan tercapai pada 344 s) | 5 | 5 | 5 |
| Jarak tersapu antar agen min | 0,487 m | 1,233 m (agent_20/agent_49, t=284 s) | 1,235 m | 1,236 m (sebelumnya 0,402) | ≥ 1,10 m |
| Sampel pasangan < 0,6 m | 83 | 0 | 0 | 0 | 0 |
| Pasangan unik < 1,1 m | 279 | 0 | 0 | 0 | 0 |
| Agen ke box rintangan min | 0,224 m | 0,581 m (agent_16, glass-partition_9, t=275 s) | 0,584 m | tidak terukur (tanpa `bounds`) | ≥ 0,55 m |
| Sampel agen < 0,55 m dari box | 3.807 | 0 | 0 | - | 0 |
| FPS rata-rata | 41,6 | 43,4 | 51,1 | 35,0 | - |
| Error konsol | 0 | 0 | 0 | 0 | 0 |

`check_nav.mjs` dengan navigation.ts baru: exit 0, `{"freeSpawns":50,"directedRoutes":20}`. Klaim ini berlaku untuk seed dan durasi di atas.

## Inspeksi visual langsung

Blender: [top](top.png), [entry](entry.png), [reverse](reverse.png); close-up [utara](close-north.png), [timur](close-east.png), [barat](close-west.png), [selatan](close-south.png), [tengah](close-center.png); signage [logo depan](sign-logo.png), [logo belakang](sign-logo-back.png), [totem utara](sign-north.png), [totem timur](sign-east.png). Browser: [default](browser/browser-kantor-default.png), [zoom](browser/browser-kantor-zoom.png), [run kantor](browser/map-kantor-run.png).

- **Top/entry:** lima zona terbaca dari lantai: karpet sage (rapat, kerja), jati (pantri), terrazzo (rute, atrium, lobi), beton di sisa area. Rotasi tribun 45°, pod timur 90°, stool, totem dan partisi samping benar.
- **Close-up:** semua aset menapak di lantai, tanpa bagian melayang atau terbalik; palet sesuai brief. Kaca partisi tampak berbintik di render Cycles 24 sampel (noise render, bukan tekstur).
- **Signage:** teks charcoal di kedua sisi, tidak terbalik, berada di panel putih; "RUANG RAPAT" dan "AREA KERJA" dua baris.
- **Browser:** map tampil utuh di atas awan, bayangan benar, 50 agen berjalan di rute dan zona tanpa model desa. Lantai beton tampak keunguan karena langit senja dari Lighting.tsx; pencahayaan aplikasi belum disesuaikan per tema.
- **Screenshot run engine** tertutup layar skenario karena tes memanggil `startEngine` langsung tanpa mengganti fase; dunia tetap berjalan di belakangnya.

## Belum diuji / catatan

1. Wireframe, Face Orientation, UV checker, uji raycast per kaki, dan perbandingan visual tekstur sebelum/sesudah optimasi.
2. Validator glTF resmi.
3. Waypoint map.json belum dipakai sebagai kandidat jalur (A* tetap dipakai; `check_nav` membuktikan 20 rute berarah tercapai).
4. Frame time per frame, info GPU, dan run sampai fase laporan.
5. Branch dibuat dari `main`; `fitur/perbaikan-jalan` punya 3 commit yang juga mengubah MapModel/World (rumah desa), jadi gabungan nanti mungkin perlu penyelesaian konflik.
6. Folder tak terlacak `assets/blender/houses/` muncul setelah pindah branch (sisa dari branch lain, bukan dari pekerjaan ini).

## File

[map.glb](map.glb) · [map.json](map.json) · [scene.blend](scene.blend) · [report.json](report.json) · [inventory.json](inventory.json) · [raw-audit.json](raw-audit.json) · [work-map.json](work-map.json)
