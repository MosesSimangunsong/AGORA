# QA map sekolah: run-9xgdgpit

**Status: VERIFIED (2026-12-09, setelah perbaikan crowd/NavGrid bersama).** Semua pemeriksaan statis, e2e muat/spawn, dan run engine 5 ronde di browser lulus. Run ulang (tanpa perubahan map): jarak tersapu antar agen minimum 1,239 m (≥ 1,10 m), agen ke box rintangan minimum 0,583 m (≥ 0,55 m), 0 pelanggaran, ronde 5 tercapai dalam 360 s. Lihat bagian "Run engine setelah perbaikan crowd" di bawah.

Riwayat: run pertama (2026-12-08) GAGAL dengan 0,396 m / 0,237 m dan hanya 4 ronde. Penyebabnya ada di kode gerak bersama semua map (frontend), bukan tata letak sekolah: (1) `NavGrid.isBlocked()` hanya membaca grid 0,5 m yang diuji di pusat sel, sehingga agen bisa ~0,35 m lebih dekat ke rintangan daripada radius 0,55 m; (2) jarak antar agen di `Persona.tsx` hanya dijaga pegas lemah dengan `PERSONAL_SPACE = 0,85 m` (< 2r) yang kalah oleh dorongan jalan, dan lawan bicara dikecualikan.

## Lingkungan
| Item | Nilai |
|---|---|
| Tanggal | 2026-12-08 |
| Blender | 5.3.0 (02f0899d78e3), Cycles GPU (RTX 3060 Laptop) untuk render polish. Skill menyebut Blender 4.3; build.py berjalan tanpa perubahan. |
| Python / Node | 3.11.9 / v24.20.0 |
| Sumber aset | 18 jenis, semuanya prosedural (`../src/assets.py`, bkit + bkit.arch). Tidak ada aset Meshy, tidak ada placeholder. |
| Manifest | 18 jenis, 59 instans (`../manifest.json`) |

## Perintah dan exit code
| Langkah | Perintah | Exit |
|---|---|---|
| Aset raw | `blender -b --factory-startup --python-exit-code 1 -P assets/maps/sekolah/src/export_raw.py -- --no-render` | 0 |
| Rancangan | `python .claude/skills/agora-blender-architect/scripts/check_plan.py "sekolah"` | 0 |
| Scan | `blender ... build.py -- "sekolah" --scan` ([scan.log](scan.log)) | 0: 18/18 present, 0 ekstra, 0 rusak |
| Build | `blender ... build.py -- "sekolah"` ([build.log](build.log)) | 0: 0 tabrakan AABB statis, 59 instans |
| Polish | `blender -b <run>/scene.blend --factory-startup --python-exit-code 1 -P assets/maps/sekolah/polish.py -- <run>` ([polish.log](polish.log)) | 0 |
| Navigasi | `node --experimental-strip-types --import <hook .ts> .../check_nav.mjs <run>/map.json` ([nav.log](nav.log)) | 0: `{"freeSpawns":50,"directedRoutes":20}` |
| Impor ulang GLB | skrip impor ulang ke scene kosong ([reimport.log](reimport.log)) | 0 |
| Frontend build | `npm run build` (frontend) | 0 |
| E2E | `npx playwright test tests/e2e/map-sekolah.spec.ts tests/e2e/smoke.spec.ts` ([e2e.log](e2e.log)) | 0: 9 lulus, 1 dilewati (mobile, sengaja) |

Catatan check_nav: `frontend/src/lib/navigation.ts` sekarang mengimpor `./mapTheme` tanpa ekstensi, sehingga `check_nav.mjs` gagal di Node murni (ERR_MODULE_NOT_FOUND). Dijalankan dengan hook resolver kecil (menambah `.ts`); logika pemeriksaan tidak diubah. Perlu perbaikan di skrip/ impor (di luar cakupan map ini).
Catatan e2e: tanpa backend (port 8010) muncul 2 error konsol 502 dari proxy /api (bukan dari map); dengan backend berjalan, 0 error.

## Angka
| Ukuran | Hasil | Batas |
|---|---|---|
| Segitiga map (sesudah polish, termasuk lantai + teks) | 171.086 | 200.000 |
| Byte map.glb | 5.170.672 (sebelum polish 7.404.908) | 16.000.000 |
| Tekstur | 33 gambar JPEG; 30 x 512 px (tileable), 3 x 1024 px (decal lapangan, basket, patio) | sisi <= 2048 |
| Material | 41 (sebelum dedupe 174; 140 slot digabung ke material SCH_* bersama) | - |
| Mesh unik / node / primitive (≈ draw call) | 27 / 68 / 191 | - |
| Instancing | mesh dipakai ulang: kelas x4, pagar x8, lampu x8, bangku x7, pohon x6, pot x6, meja x5, bedeng x3, tempat sampah x3 | - |
| Rasio normalisasi build.py | ~1,000 (ukuran manifest = ukuran terukur) | <= 1,15 |
| Spawn | 50 unik, jarak min 1,5 m, 0 di luar disk, 0 di sel terblokir | 50 |
| GLB SHA-256 | 611d3c6e744f93e549084f85fe9a6edc75d0642241a4cfcf9b9f14cc2b496692 | - |
| map.json SHA-256 | 31ba20bddb12a0ed8d8e4d251320e1e2de633df34f0f64726b366b2ee3a48e3e | - |

Impor ulang GLB: 68 objek, 27 mesh unik, 171.086 tris (sama dengan Blender), 41 material, 0 slot kosong, 0 gambar rusak, bbox -33..33 x -28..28 x -0,18..8,96 m. Ekstensi: hanya `KHR_materials_emissive_strength` (didukung GLTFLoader Three, tidak perlu decoder). Kompresi meshopt/Draco tidak dipakai (decoder frontend belum diuji).
Material: plester, keramik, beton, kayu, genteng, bata, daun, kulit kayu, paving, rumput, aspal bertekstur + normal map; cat/plastik/kaca/teks konstan tanpa normal map (disengaja). Metalik dibatasi (aluminium 0,15, emas 0,35) karena logam penuh tampak hitam di Three tanpa env map (terlihat di uji browser pertama, sudah diperbaiki).

## Temuan visual per sudut (dibaca langsung)
- [top.png](top.png): utara di atas. Huruf U terbaca: 4 kelas cutaway dengan 15 meja ganda per kelas, ruang guru (2 klaster meja), kantin beratap pelana, gerbang + pagar di selatan, lapangan hijau bergaris di tengah, lapangan basket biru di tenggara, patio bermedalion di timur, rumput dan pohon ketapang di kuadran. Tidak ada area polos luas yang tak bermakna.
- [entry.png](entry.png) / [hero.png](hero.png): dari tenggara semua fasad depan terbaca; atap genteng, kolom selasar, papan nama, bendera merah putih menjadi titik fokus. Bayangan kontak jelas, tidak ada sisi hitam.
- [reverse.png](reverse.png): dari barat laut terlihat dinding belakang berjendela (tidak polos) dan interior kelas dari atas.
- Close-up: [close-north](close-north.png) papan "KELAS VII-B/VIII-A" di lisplang terbaca, slogan "JUJUR . DISIPLIN . SANTUN . BERPRESTASI" tidak cermin; [close-classroom](close-classroom.png) papan tulis "Matematika - Bab 3 / 2x + 3 = 11 / x = 4", Garuda + foto, papan gabus, lemari, jam, lampu TL, bendera kecil; [close-south](close-south.png) gerbang "SMP NEGERI 1 AGORA", plakat NPSN/alamat, pos satpam, parkir sepeda; [close-east](close-east.png) "KANTIN SEHAT" + 3 kios; [close-west](close-west.png) "RUANG GURU", mading; [close-center](close-center.png) lapangan + tiang bendera.
- Aset tunggal: [asset-qc/sheet.png](asset-qc/sheet.png) (18 render dari raw GLB yang dikirim).
- Browser: [browser/map-sekolah-50-agen-desktop.png](browser/map-sekolah-50-agen-desktop.png) 50 agen berdiri di 5 zona, skala manusia cocok dengan pintu 2,15 m dan dinding 3,2 m.

## Iterasi yang dilakukan (masalah ditemukan dari render)
1. Dinding tanpa lubang jendela: `module()` menghapus semua cutter di scene saat merakit meja -> boolean dinding kosong. Diperbaiki (hanya cutter milik bagian yang dijoin).
2. Meja/kursi tenggelam 0,3 m: origin modul hasil join = origin bagian pertama. Diperbaiki (bake ke origin 0).
3. Kolom selasar menembus atap emper; kaki bangku pohon di bawah tanah. Diperbaiki.
4. Teks font 6.000+ tris per slogan -> resolusi kurva 2; bevel 3 segmen -> 1 segmen: kelas 44k -> 17,8k tris.
5. Slogan/menu/visi-misi tercermin (menghadap salah). Diperbaiki.
6. Nama kelas di atas pintu tertutup atap emper -> ditambah papan di lisplang (terbaca dari kamera).
7. Pohon awal seperti cemara -> tajuk ketapang bertingkat mendatar dengan batang terlihat.
8. Ukuran GLB build pertama melebihi 16 MB (tekstur PNG terduplikasi per aset) -> JPEG di raw + dedupe material di polish: 5,2 MB.
9. Patio kantin polos -> decal keramik + medalion zona. Top render terbalik 180 derajat -> kamera atas diperbaiki.

## Run engine 5 ronde (quality.md integrasi poin 4-5)
Perintah: `npx playwright test tests/e2e/map-sekolah.spec.ts -g "run engine" --project=desktop` (backend port 8010). Metode disalin dari `map-kantor.spec.ts`: seed 20261208, profil `campus-medicine`, engine demo tanpa LLM, viewport 1440x900, Chromium ANGLE D3D11, sampling 250 ms, jarak antar agen = disk tersapu antar sampel, jarak ke rintangan = titik sampel + titik tengah segmen, observasi 360 s. Data: [browser/map-sekolah-run.json](browser/map-sekolah-run.json), [browser/map-sekolah-run.png](browser/map-sekolah-run.png).

| Ukuran | Sekolah | Kantor (QA kantor) | Desa | Ambang |
|---|---|---|---|---|
| Ronde tercapai / 360 s | 4 (fase chat) | 5 | 5 | 5 (asersi tes) |
| FPS rata-rata | 45,3 | 41,6 | 39,3 | - |
| Jarak tersapu antar agen min | 0,396 m (agent_21/agent_40, t=280 s) | 0,487 m | 0,402 m | >= 1,10 m (2 x 0,55) |
| Sampel pasangan < 0,6 m | 108 | 83 | 103 | 0 |
| Pasangan unik < 1,1 m | 307 | 279 | 332 | 0 |
| Agen ke box rintangan min | 0,237 m (agent_32 ~ pohon-ketapang_2, t=151 s) | 0,224 m | tidak terukur | >= 0,55 m |
| Sampel agen < 0,55 m dari box | 4.193 | 3.807 | - | 0 |
| Animasi | idle, listen, stroll, talk, think, turn, walk | sama | sama | walk/talk/listen ada |

Data run pertama ini disimpan di [browser/map-sekolah-run-before-crowdfix.json](browser/map-sekolah-run-before-crowdfix.json). Hasil: GAGAL (tes Playwright gagal pada asersi ronde 5; jarak di bawah ambang). Analisis: pelanggaran terjadi pada lampu, bangku, pohon di semua kuadran (bukan satu titik sempit) dan antar agen di tengah lapangan terbuka; angkanya setara kantor/desa yang tata letaknya berbeda. Mengubah tata letak tidak bisa menaikkan jarak antar agen; perbaikan ada di reservasi tujuan + penghindaran lokal crowd (frontend bersama semua map), yang di luar cakupan map ini dan tidak diubah. Ronde 4 vs 5 kemungkinan karena durasi percakapan/jarak tempuh; tidak diperpanjang agar metode tetap sama dengan kantor.

## Run engine setelah perbaikan crowd (2026-12-09)
Perbaikan ada di kode bersama; map.glb/map.json sekolah tidak berubah. File yang diubah: `frontend/src/lib/navigation.ts` (uji jarak kontinu ke rintangan dengan clearance 0,60 m = r + margin 0,05; biaya A* untuk lorong satu baris; `planAround`), `frontend/src/components/Persona.tsx` (jarak antar agen 1,25 m = 2r + 0,15 sebagai batasan keras tiap langkah, termasuk lawan bicara; pemilihan arah menghindar berbasis waktu-sampai-kontak; menepi atau jalan memutar saat macet), `frontend/src/lib/director.ts` (titik temu bebas rintangan dan longgar), dan `frontend/src/lib/wander.ts` (tujuan jalan santai tidak dipilih di lorong sempit). Metode ukur tidak diubah (seed 20261208, profil `campus-medicine`, 1440x900, sampling 250 ms, disk tersapu, 360 s).

Perintah: `npx playwright test` (seluruh suite, backend port 8010), exit 0: 23 lulus, 11 dilewati (mobile, disengaja). Log: [browser/e2e-full-crowdfix.log](browser/e2e-full-crowdfix.log). Data: [browser/map-sekolah-run.json](browser/map-sekolah-run.json), [browser/map-sekolah-run.png](browser/map-sekolah-run.png).

| Ukuran | Sebelum | Sesudah (run suite penuh) | Sesudah (run konfirmasi ke-2) | Ambang |
|---|---|---|---|---|
| Ronde tercapai / 360 s | 4 | 5 | 5 | 5 |
| Jarak tersapu antar agen min | 0,396 m | 1,239 m (agent_13/agent_40, t=246 s) | 1,232 m | ≥ 1,10 m |
| Sampel pasangan < 0,6 m | 108 | 0 | 0 | 0 |
| Pasangan unik < 1,1 m | 307 | 0 | 0 | 0 |
| Agen ke box rintangan min | 0,237 m | 0,583 m (agent_16 ~ lampu-taman_2, t=196 s) | 0,586 m | ≥ 0,55 m |
| Sampel agen < 0,55 m dari box | 4.193 | 0 | 0 | 0 |
| FPS rata-rata | 45,3 | 39,4 | 44,4 | - |
| Error konsol | 0 | 0 | 0 | 0 |

`check_nav.mjs` dengan navigation.ts baru: exit 0, `{"freeSpawns":50,"directedRoutes":20}`. Klaim ini berlaku untuk seed dan durasi di atas, bukan jaminan untuk semua seed.

## Batasan
- Klaim nol tabrakan hanya AABB statis per instans pada z=0, toleransi 0,1 mm, celah 0,25 m, sekali saat build.
- Agen tidak masuk ke dalam kelas/ruang guru (bangunan = satu AABB penghalang); interior bersifat visual.
- Satu lantai saja (sekolah satu tingkat); tangga hanya tangga teras 3 anak tangga (non-walkable, bagian aset).
