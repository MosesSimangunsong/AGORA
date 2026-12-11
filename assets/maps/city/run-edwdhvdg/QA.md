# QA map city: run-edwdhvdg

**Status: VERIFIED (2026-12-09).** Semua pemeriksaan wajib `agora-blender-architect/SKILL.md` + `quality.md` +
`blender-world-builder/references/qc-checklist.md` dijalankan: scan, build, polish, impor ulang GLB, validator
glTF, inspeksi tekstur, render beauty 3 sudut + hero + 7 close-up, render wireframe + UV checker, QC per aset,
check_nav, npm run build, e2e muat/spawn (desktop + mobile), dan run engine 5 ronde (dua kali). Gerbang simulasi:
jarak tersapu antar agen minimum 1,235 m / 1,228 m (≥ 1,10 m), agen ke box rintangan minimum 0,584 m / 0,587 m
(≥ 0,55 m), 0 pelanggaran, ronde 5 tercapai dalam 360 s pada kedua run. Tidak ada placeholder, tidak ada Meshy.

## Lingkungan
| Item | Nilai |
|---|---|
| Tanggal | 2026-12-09 |
| Blender | 5.3.0 (02f0899d78e3); Cycles GPU (OptiX/CUDA, RTX 3060 Laptop) untuk render polish/QC; build.py preview CPU. Skill menyebut Blender 4.3; build.py berjalan tanpa perubahan. |
| Python / Node | 3.11.9 / v24.20.0 |
| Sumber aset | 31 jenis, semuanya prosedural (`../src/assets.py`, bkit + bkit.arch: wall, glass_pane, column, pitched_roof, stair_straight, sign_panel) |
| Manifest | 31 jenis, 89 instans (`../manifest.json`), walk 72 x 64 m |

## Perintah dan exit code
| Langkah | Perintah | Exit |
|---|---|---|
| Pipeline | `BLENDER=... bash assets/maps/city/src/run_pipeline.sh` | 0 |
| Aset raw | `blender -b --factory-startup --python-exit-code 1 -P assets/maps/city/src/export_raw.py -- --no-render` ([export_raw.log](export_raw.log)) | 0: 31 GLB |
| Lint tata letak | `python assets/maps/city/src/lint_layout.py` | 0 pelanggaran |
| Rancangan | `python .claude/skills/agora-blender-architect/scripts/check_plan.py "city"` | 0 (Planned clearance passed) |
| Scan | `blender ... build.py -- "city" --scan` ([scan.log](scan.log)) | 0: 31/31 present, 0 ekstra, 0 rusak |
| Build | `blender ... build.py -- "city"` ([build.log](build.log)) | 0: 0 tabrakan AABB statis, 89 instans, rasio normalisasi 0,9998–1,0001 |
| Polish | `blender -b <run>/scene.blend --factory-startup --python-exit-code 1 -P assets/maps/city/polish.py -- <run>` ([polish.log](polish.log)) | 0 |
| QC per aset | `blender ... -P assets/maps/city/src/qc_raw.py -- <run>/asset-qc` ([qc.log](qc.log)) | 0: 31 render + [sheet](asset-qc/sheet.png) |
| Navigasi | `node --experimental-strip-types --import <hook resolver .ts> .claude/skills/agora-blender-architect/scripts/check_nav.mjs <run>/map.json` ([nav.log](nav.log)) | 0: `{"freeSpawns":50,"directedRoutes":20}` |
| Impor ulang GLB | skrip impor ke scene kosong ([reimport.log](reimport.log)) | 0 |
| Validator glTF | `npx gltf-transform validate map.glb` ([validate.log](validate.log)) | 0: **0 error** |
| Inspeksi GLB | `npx gltf-transform inspect map.glb --format md` ([inspect.md](inspect.md)) | 0 |
| Frontend build | `npm run build` ([browser/npm-build.log](browser/npm-build.log)) | 0 |
| E2E city | `AGORA_URL=http://localhost:5181 npx playwright test tests/e2e/map-city.spec.ts` ([browser/e2e-city.log](browser/e2e-city.log)) | 0: 4 lulus, 2 dilewati (mobile, sengaja) |
| E2E konfirmasi + regresi | `npx playwright test map-city (run engine) + map-sekolah (muat) + smoke --project=desktop` ([browser/e2e-confirm.log](browser/e2e-confirm.log)) | 0: 6 lulus |

Catatan check_nav: seperti di QA sekolah, `navigation.ts` mengimpor `./mapTheme` tanpa ekstensi sehingga Node murni
gagal resolve; dijalankan dengan hook resolver kecil (menambah `.ts`), logika pemeriksaan tidak diubah.
Catatan e2e: run pertama gagal karena server Vite port 5174 (milik sesi lain) mati di tengah tes
(`ERR_CONNECTION_REFUSED`), bukan karena map. Semua tes diulang pada server Vite terisolasi port 5181 (backend 8010).

## Angka
| Ukuran | Hasil | Batas |
|---|---|---|
| Segitiga map (sesudah polish, termasuk lantai + marka) | 116.083 (sebelum polish 114.961) | 200.000 |
| Byte map.glb | 5.666.112 (sebelum polish 8.371.212) | 16.000.000 |
| Tekstur | 49 gambar JPEG: 48 x 512 px (tileable), 1 x 1024x2048 (decal alun-alun) | sisi ≤ 2048 |
| Material | 69 (sebelum dedupe 296; 236 slot digabung ke material CTY_* bersama) | - |
| Mesh unik / node / primitive (≈ draw call) | 32 / 90 / 307 | - |
| Instancing | mesh dipakai ulang: lampu PJU x15, bangku x9, pohon glodokan x10, mobil 4 model x14, lampu lalu lintas x4, meja kafe x4, pot x4, tempat sampah x4, rambu x3, trembesi/gerobak/motor x2 | - |
| Spawn | 50 unik, jarak min 1,5 m, 0 di luar disk, 0 di sel terblokir | 50 |
| GLB SHA-256 | a2560c06d1555c1bf724da2336875f73446007222a9ba23894b6e64aef52f91d | - |
| map.json SHA-256 | ebc325523993e09de8bdbcc617bafb17f7dae686d250f3824203baca4f9e3f5a | - |

Impor ulang GLB: 90 objek, 32 mesh unik, 116.083 tris (sama dengan Blender), 69 material, 0 slot kosong, 0 gambar
rusak, bbox -36..36 x -32..32 x -0,18..37,1 m (Blender). Validator: 0 error; 68 peringatan
`MESH_PRIMITIVE_GENERATED_TANGENT_SPACE` (normal map tanpa tangent tersimpan; Three menurunkannya di shader, sama
dengan map sekolah) dan 238 info `UNUSED_OBJECT` (TEXCOORD pada primitive tanpa tekstur). Tanpa kompresi
Draco/meshopt (decoder frontend tidak diuji); ekstensi hanya yang dibaca GLTFLoader bawaan.
Material: plester (5 warna, noda hujan), beton, granit, andesit, jati, genteng, sirap, bata, kaca tirai, fasad
apartemen, rolling door, daun, kulit kayu, ubin, aspal, rumput, paving, terakota punya normal map; cat mobil,
kaca, logam, teks, marka cat konstan (disengaja). Logam ≤ 0,5 metalik (pelajaran sekolah: logam penuh hitam di Three).

## Temuan visual per sudut (dibaca langsung)
- [top.png](top.png) (utara di atas): tiga jalan aspal bermarka putus-putus + garis tepi, 6 zebra cross, kotak
  kuning bus, petak parkir, kansteen hitam-putih terbaca; alun-alun dengan mata angin (titik kumpul pusat) dan
  cincin di depan balai kota; promenade terakota di depan 6 ruko; taman hijau dengan setapak salib dan pendopo;
  parkir tenggara. Tidak ada area kosong tanpa makna.
- [entry.png](entry.png) / [hero.png](hero.png) (tenggara, sudut kamera aplikasi): langsung terbaca sebagai pusat
  kota: Menara AGORA di timur laut, balai kota bermenara jam + bendera, apartemen, tugu di tengah, deret ruko
  warna-warni bertoren, bank, halte + angkot, mobil parkir. Bangunan tinggi di belakang tidak menutupi zona.
- [reverse.png](reverse.png) (barat laut): sisi belakang tidak polos: jendela tekstur apartemen, jendela belakang
  balai kota, jendela + pintu servis bank, kantor pos, pendopo.
- Close-up: [close-center](close-center.png) tugu "TUGU KOTA AGORA 17.08.1945", mata angin, taksi, lampu lalu
  lintas bertimer "15", bangku, pot bunga; [close-north](close-north.png) "BALAI KOTA AGORA", jalusi hijau, 4 kolom,
  balkon, jam 4 sisi; [close-east](close-east.png) papan "TOKO EMAS SINAR / APOTEK SEHAT / KEDAI KOPI AGORA / TOKO
  BUKU PELITA / RUMAH MAKAN PADANG / TOKO ELEKTRONIK JAYA" terbaca, kanopi, balkon besi, meja kafe, motor, gerobak
  bakso, rambu "JL. MERDEKA/JL. SUDIRMAN"; [close-south](close-south.png) halte "TRANSAGORA", angkot "03" di kotak
  bus, zebra, PJU; [close-west](close-west.png) pendopo joglo, trembesi, glodokan; [close-street](close-street.png)
  mobil berpelat, kansteen, kisi saluran; [close-tower](close-tower.png) dinding tirai + sirip.
- QC topologi/UV: [qc-wire-hero](qc-wire-hero.png), [qc-wire-east](qc-wire-east.png): topologi kotak bersih, tidak
  ada n-gon/boolean bergerigi; lubang jendela balai kota/kantor pos rapi. [qc-uv-north](qc-uv-north.png),
  [qc-uv-east](qc-uv-east.png): kotak checker seragam di dinding, atap dan lantai (texel density konsisten dari UV
  box berskala dunia), tidak ada peregangan atau UV runtuh.
- Aset tunggal: [asset-qc/sheet.png](asset-qc/sheet.png) (31 render dari raw GLB yang dikirim); kontak lantai
  semua kaki/roda/umpak di z=0 terlihat.
- Browser: [browser/map-city-50-agen-desktop.png](browser/map-city-50-agen-desktop.png) 50 agen di 5 zona; skala
  manusia cocok dengan pintu toko 2,45 m, mobil 1,5 m, bangku 0,45 m. [browser/map-city-desktop.png](browser/map-city-desktop.png),
  [browser/map-city-mobile.png](browser/map-city-mobile.png).

## Iterasi yang dilakukan (masalah ditemukan dari render)
1. Kursi kafe, motor, kursi batu trembesi dan daun pintu balai kota tenggelam/melayang: `.location` diset pada
   kotak yang origin-nya di pusat. Diperbaiki dengan helper `rbox()` (rotasi terhadap titik, z dipertahankan).
2. Balkon lantai 2 ruko menutupi papan nama toko -> balkon dipindah ke lantai 3.
3. Panel belakang tempat sampah tampak seperti papan reklame -> rangka tipis.
4. Kanopi ruko masuk ke dinding (origin pusat) -> posisi dan kemiringan diperbaiki.
5. Iterasi map 1 ([iter1/](iter1/)): bank 3 lantai (14 m) di latar depan menutupi zona selatan dan sisi belakangnya
   kotak polos gelap; Menara AGORA 44 m terlalu dominan; AC outdoor menutupi papan "KEDAI KOPI AGORA" dan "RUMAH
   MAKAN PADANG"; parkir terasa kosong; kamera close-south berada di dalam bank. Perbaikan: bank 2 lantai + jendela
   dan pintu servis belakang, menara 6 lantai (36 m), AC hanya di lantai atas di bawah ambang jendela, detail
   belakang ruko (pintu servis, AC, pipa, kotak meteran), 2 mobil tambahan di parkir, kamera close-south dipindah.
6. Tata letak: 8 pelanggaran lint awal (rambu/pot terlalu dekat disk zona, lampu menimpa halte, lampu lalu lintas
   menimpa pohon) diselesaikan dengan menggeser placement; zona selatan r 4,0 (≥ minimum kontrak 3,64) agar halte
   muat di trotoar.

## Run engine 5 ronde (quality.md integrasi poin 4-5)
Metode identik dengan map-sekolah/map-kantor: seed 20261208, profil `campus-medicine`, engine demo tanpa LLM,
viewport 1440x900, Chromium ANGLE D3D11 (RTX 3060 Laptop), sampling 250 ms, jarak antar agen = disk tersapu antar
sampel, jarak ke rintangan = titik sampel + titik tengah segmen terhadap semua box `bounds`, observasi 360 s.
Ambang ditegakkan sebagai asersi di `frontend/tests/e2e/map-city.spec.ts`.

| Ukuran | Run 1 | Run 2 (konfirmasi) | Ambang |
|---|---|---|---|
| Ronde tercapai / 360 s | 5 (fase chat) | 5 (fase chat) | 5 |
| Jarak tersapu antar agen min | 1,235 m (agent_01/agent_27, t=159,8 s) | 1,228 m (agent_05/agent_19, t=294,7 s) | ≥ 1,10 m |
| Sampel pasangan < 0,6 m | 0 | 0 | 0 |
| Pasangan unik < 1,1 m | 0 | 0 | 0 |
| Agen ke box rintangan min | 0,584 m (agent_43 ~ lampu-jalan_5, t=270,3 s) | 0,587 m (agent_20 ~ lampu-jalan_6, t=59,1 s) | ≥ 0,55 m |
| Sampel agen < 0,55 m dari box | 0 | 0 | 0 |
| FPS rata-rata | 32,3 | 37,4 | - |
| Animasi | idle, listen, stroll, talk, think, turn, walk | sama | walk/talk/listen ada |
| Error konsol | 0 | 0 | 0 |

Data: [browser/map-city-run.json](browser/map-city-run.json), [browser/map-city-run-2.json](browser/map-city-run-2.json),
tangkapan [browser/map-city-run.png](browser/map-city-run.png). Pembanding: sekolah 1,239 m / 0,583 m, kantor 1,233 m /
0,581 m. Ronde 5 tercapai di dalam 360 s tetapi fase akhir masih `chat` (seperti sekolah), jadi waktu tempuh city
setara map lain; memperluas map lebih jauh berisiko. Klaim ini berlaku untuk seed dan durasi di atas, bukan
jaminan untuk semua seed. Tidak ada kode frontend bersama (navigation.ts, Persona.tsx, director.ts) yang diubah.

## Batasan
- Klaim nol tabrakan statis hanya AABB per instans pada z=0, toleransi 0,1 mm, celah 0,25 m, sekali saat build.
- Agen tidak masuk bangunan (badan bangunan = satu AABB). Jalan aspal dapat dilalui agen (tidak ada lalu lintas
  bergerak); mobil statis adalah penghalang. Marka cat 2 cm di atas lantai (bukan lantai kedua).
- FPS 32–37 pada laptop RTX 3060 dengan 50 agen; FPS tidak diukur pada GPU lain.
- `manifest.json` diregenerasi sesudah run hanya untuk teks brief bank (ukuran/placement sama; check_plan ulang lulus).
