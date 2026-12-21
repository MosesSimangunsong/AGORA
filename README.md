# AGORA — A Society in a Box

Simulasi "what-if" berbasis multi-agent AI. User mengetik skenario, lalu masyarakat 3D bereaksi secara real-time dan diakhiri laporan dampak.

Desain produk terkini ada di [PRD final v1.1](docs/AGORA-3D-MVP/AGORA-3D-MVP/README.md).

## Demo engine Python

Butuh Node.js dan [uv](https://docs.astral.sh/uv/). Dari root repo:

```sh
npm run setup
npm run demo
```

Browser terbuka di http://127.0.0.1:8765/. Pilih skenario, lalu tekan **Jalankan simulasi live**: engine Python menghitung 50 agen selama 5 ronde dan mengirim setiap event ke dunia 3D lewat SSE begitu dicatat. Setiap run memakai seed acak, jadi masyarakat sintetisnya berbeda-beda. Seed tercatat di kartu dan di alamat halaman, sehingga **Putar ulang** mengulang run yang sama persis. Untuk demo, seed bisa dipaksa lewat alamat, misalnya `?live=1&seed=42`. Dari halaman yang sama tersedia **Cuplikan titik balik** dan **Replay rekaman** seed 42. Tekan `Ctrl+C` di terminal untuk berhenti. Tampilan 3D memuat Three.js dari CDN, jadi butuh internet.

Simulasi di terminal tanpa browser:

```sh
npm run demo:engine -- --seed 42            # tabel per ronde dan titik balik
npm run demo:engine -- --seed 42 --dialog   # seluruh percakapan
npm run demo:engine -- --seed 42 --agent Bayu   # riwayat dan alasan perubahan satu agen
```

Profil skenario ada di [`backend/examples/`](backend/examples/). File JSON baru di folder itu otomatis muncul di pilihan skenario. Opsi `--profile` menerima profil lain dan `--output ../examples/campus-motor-run.json` mengganti rekaman replay; kedua path relatif terhadap `backend/`. Semua berjalan tanpa API key. Dialog masih kalimat cadangan dari argumen; engine sudah menyediakan hook `write_dialogue` untuk dialog AI.

**Keluaran untuk tim visual.** `agents` berisi 50 persona beserta zona dan sikap awal. `events` mengikuti kontrak v1.1. Setiap perubahan skor menunjuk ke percakapan penyebab lewat `cause_event_ids`. Faktor numerik yang dipakai engine tersedia di `payload.influence_factors`. `snapshots` memuat seluruh state pada ronde 0–5, `metrics` memuat distribusi tiap ronde, dan `report` memuat distribusi akhir, asumsi, serta titik balik. Dalam graf, edge dari pendengar ke pembicara menyimpan kepercayaan pendengar pada pembicara.

Profil dan seed yang sama menghasilkan populasi, interaksi, skor, dan laporan yang sama. ID run dan waktu pencatatan dibuat per eksekusi. Jalankan uji engine dengan `uv run --directory backend python -m unittest discover -s tests`.

## Engine agen (prompt -> skenario, agen memutuskan lewat AI)

Di halaman utama, tulis skenario lalu tekan **Buat skenario**. AI (Gemini atau OpenAI) menyusun profil skenario untuk kebijakan atau kejadian apa saja, sekaligus **scene plan**: tempat yang paling cocok dari katalog map (desa, kantor, sekolah, pusat kota) dan zona asal tiap peran. Browser lalu memuat map itu (halaman dimuat ulang ke `?map=<tempat>` bila perlu), lalu setiap ronde 10 dari 50 agen memutuskan sendiri lewat AI: bicara, mendekati, pergi, atau diam. Keputusan memakai structured output: target hanya boleh kenalan agen itu dan argumen hanya yang ia ketahui. Python tetap memvalidasi setiap tindakan dan menghitung opini dengan Friedkin–Johnsen plus bobot diri. Laporan (distribusi, rata-rata per ronde, variansi, agen yang berubah opini, ringkasan tindakan, percakapan paling berpengaruh) dihitung engine; AI hanya menjelaskannya.

- Butuh `GEMINI_API_KEY` atau `OPENAI_API_KEY` (jika dua-duanya terisi, Gemini yang dipakai). Satu run sekitar 52 panggilan (1 skenario + 50 keputusan + 1 laporan); dengan `GEMINI_RPM=15` engine menunggu kuota, jadi satu run sekitar 4 menit di Gemini gratis, atau 1-2 menit di OpenAI (`OPENAI_RPM=60`).
- Tanpa key: isi `LLM_MOCK=1` di `.env` untuk mencoba alurnya dengan jawaban tiruan (diberi label di layar).
- Scene plan (`backend/app/scene.py`): AI hanya memilih dari katalog, tidak membuat map. Python menolak `setting` di luar katalog dan menghapus `home_zone` yang tidak dikenal. Label zona dibaca dari `map.json` tiap map, jadi map baru cukup ditambahkan ke `SETTINGS` di `scene.py` dan `THEMES` di `frontend/src/lib/mapTheme.ts`. Sekitar 60% agen mulai di zona asal perannya; profil tanpa scene plan (misalnya contoh di `backend/examples/`) tetap memakai penempatan lama, dengan hasil seed yang sama. Mode tiruan mengenal topik sawit, motor, obat/klinik, dan kantor/WFO.
- Map prosedural (`backend/app/world.py`, `frontend/src/components/ProceduralMap.tsx`): bila tidak ada map katalog yang cocok, AI memilih `setting: "prosedural"` dan menulis `layout` (nama tempat, jenis tanah, dan label + jenis isi untuk kelima zona: plaza, plantation, forest, field, houses, building, market, water, factory). Python memvalidasi denah lalu membangun dunia secara deterministik: letak sawit, pohon, rumah, gedung, lapak, kolam, beserta rintangan navigasinya dalam format `map.json`, dan lorong dari zona tengah ke tiap zona selalu dikosongkan (diuji di `backend/tests/test_world.py`). Browser membuka `?map=prosedural&world=<plan_id>` dan merender dunia itu dari bentuk dasar Three.js, tanpa Blender atau file .glb. Dunia disimpan bersama scene plan di memori backend, jadi hilang bila backend di-restart.
  Denah juga memuat `environment` (`outdoor` atau `indoor`: ruangan berdinding dengan perabot seperti meja kerja, kursi berderet, sofa, rak, rak server, ranjang), `landmark` di pusat zona tengah (tugu, patung, air mancur, tiang bendera, beringin, pendopo, menara jam, panggung, gapura, podium), dan `palette` warna lantai/dinding/aksen.
- Foto tempat: di layar awal bisa dilampirkan foto (dikecilkan di browser lalu dikirim ke `POST /api/agents/plan`). AI membaca foto itu untuk menulis denah: ruangan atau luar ruangan, jenis isi tiap zona, landmark, dan warna dominannya. Fotonya tidak disimpan. Di mode tiruan, foto apa pun dianggap ruang rapat (`backend/examples/mock/ruang-rapat.json`).
- Scan foto: begitu foto dipilih, `POST /api/agents/scan` meminta AI memindainya dulu. Hasilnya ringkasan tempat dan denah lima zona menurut letaknya di foto (utara = bagian atas/belakang, selatan = bawah/depan, barat = kiri, timur = kanan), masing-masing dengan catatan benda yang terlihat di bagian itu. Hasil scan tampil sebagai kartu yang bisa diedit: label, jenis isi, dan kepadatan tiap zona (sedikit/sedang/banyak), lantai, landmark, warna, serta benda dinding (papan tulis, layar, jam, mading, dan lain-lain). Saat skenario dibuat, denah hasil edit dikirim sebagai `layout` dan dipakai apa adanya; AI hanya menyusun skenarionya. Bila scan gagal, foto tetap bisa dipakai langsung seperti sebelumnya.
- Ruangan (indoor) dibangun lebih kecil daripada pulau luar ruangan, dan ukurannya ikut kepadatan zona: rapat (40×33 m), biasa (46×38 m), atau lapang (53×43 m). Meja, kursi, sofa, rak, server, dan ranjang ditata berbaris lurus dengan lorong 1,4 m, menghadap zonanya seperti bangku kelas. Kamera awal mendekat sesuai ukuran ruangan.
- Jumlah agen fleksibel, 10-50: ketik di kotak samping prompt, sebut di prompt (misalnya "15 orang"), atau kosongkan agar AI memilih sesuai besar tempat (kafe sekitar 10-20, kantor 20-35, desa 40-50). Scan foto ikut memperkirakan jumlahnya (tampil di kotak sebagai "foto ±N"), tetapi perkiraan itu hanya petunjuk: angka yang diketik wajib dipakai, dan jumlah yang disebut prompt (termasuk jumlah per kelompok, misalnya 6 developer + 4 PO) mengalahkan perkiraan foto. Profil menyimpannya sebagai `population` (tanpa kunci itu tetap 50 agen, jadi profil dan rekaman lama tidak berubah); seperlima agen memutuskan tiap ronde. Ruangan, zona, dan jumlah perabot mengecil untuk sedikit agen (skala akar(agen/50), minimal 0,62); pulau luar ruangan tetap ukurannya.
- Persona per agen: setelah skenario disusun, AI menulis persona tiap orang (umur, latar, sifat, gaya bicara, hal yang dipedulikan) dengan satu panggilan per peran, lalu layar "Cek persona" tampil sebelum simulasi jalan (bisa diunduh sebagai .md). Individu yang disebut prompt sebagai bagian kelompok (misalnya "5 developer, satu di antaranya agak perfeksionis") dibuat persis dan diberi tanda "dari prompt". AI hanya memilih level rendah/sedang/tinggi; angkanya tetap dan dihitung Python (`backend/app/personas.py`): keteguhan 0,3/0,55/0,8 = bobot opini awal di Friedkin-Johnsen; pengaruh x0,7/x1/x1,3 mengalikan kepercayaan pendengar kepadanya (maks 1); keaktifan bobot 0,5/1/1,5 membagi antrean giliran ((giliran + 1) / bobot); condong -0,4..+0,4 menggeser dampak peran, opini awal = (dampak peran + condong) x 60. Persona disimpan di profil dan rekaman, jadi replay memakai persona yang sama; profil tanpa `personas` tetap memakai sifat acak seperti dulu. Peran yang gagal dibuat AI memakai watak cadangan dan dicatat di koreksi.
- Pustaka karakter (tabel `characters` di `backend/data/agora.db`, `backend/app/library.py`): di layar Cek persona, "Simpan ke pustaka" menyimpan watak seseorang (tanpa peran dan angka engine), dan "Unggah .md" memasukkan file berformat sama dengan hasil "Unduh .md" (judul `# Nama, Peran`, bagian `## Latar`, `## Sifat`, `## Cara bicara`, `## Yang dipedulikan`, `## Condong`, dan baris `Keteguhan/Pengaruh/Keaktifan: rendah|sedang|tinggi`; yang wajib hanya judul, Latar, dan Sifat). "Ganti dari pustaka" menaruh karakter itu di posisi persona yang dipilih, di peran yang sama (`POST /api/agents/plan/{plan_id}/cast`): watak dan level sifat tetap, opini awal dihitung ulang dari sikap peran di skenario ini, hal yang dipedulikan ditulis ulang AI untuk topik ini, dan latarnya juga bila perannya berbeda dari peran asalnya. Persona buatan AI yang kebetulan senama berganti nama; dua karakter pustaka senama di satu skenario ditolak.
- Ubah plan sebelum simulasi (`backend/app/live.py`): di Cek persona tiap orang bisa diedit (angka engine dihitung ulang dari level sifat), dikeluarkan, atau ditambah ke sebuah kelompok (watak ditulis AI atau dari pustaka); kelompok bisa ditambah (misalnya "Senior developer" yang meniru kepentingan, penampilan, zona, dan argumen awal kelompok contoh), diubah nama dan sikapnya, atau dihapus. Batasnya sama dengan validasi profil: 10-50 orang, 3-7 kelompok, minimal satu orang per kelompok. Plan ada di memori backend, jadi perubahan ini hilang bila backend dimulai ulang sebelum simulasi dijalankan.
- Pustaka tempat (tabel `places` di `backend/data/agora.db`, `backend/app/places.py`): "Simpan tempat ini" di HUD atau laporan menyimpan denah map prosedural beserta seed pengisinya, dan "Simpan ke pustaka" di kartu hasil scan menyimpan denah scan yang sudah disunting. Di layar awal, "Tempat tersimpan" memakai denah itu lagi (`place_id` di `POST /api/agents/plan`): AI hanya menyusun skenario tanpa merancang tempat, dan susunan bendanya sama persis bila jumlah agennya sama dengan saat disimpan (jumlah lain membuat ruangannya membesar atau mengecil). Denah scan yang belum pernah dijalankan belum punya seed, jadi susunannya dibuat saat dipakai.
- Halaman log lengkap (`?log=<id>`, data dari `GET /api/agents/runs/{id}/log`, `backend/app/runlog.py`): semua yang terjadi dalam satu run per ronde, yaitu pengumuman, setiap ucapan (dengan sikap yang diucapkan, emosi, alasan dari AI, argumen, dan siapa yang ikut mendengar), tindakan, keputusan AI yang gagal atau ditolak, dan setiap perubahan opini beserta hitungan engine-nya (rata-rata yang didengar dan rumus keteguhan dengan angka sebenarnya). Bisa disaring per jenis kejadian dan per orang, dicari dengan kata, dan berpindah ke run lain. Dibuka dari tombol "Lihat semua percakapan" di laporan atau tautan "Lihat log lengkap" di riwayat proyek; run yang terputus tetap bisa dibaca sampai kejadian terakhirnya.
- Proyek seperti daftar chat (tabel `projects` dan kolom `runs.project_id`, `backend/app/projects.py`, `/api/projects`): skenario pertama otomatis menjadi proyek yang dinamai dari prompt-nya. Halaman proyek berisi kotak prompt lalu daftar "Riwayat" (terbaru di atas, dengan sebaran sikap akhir dan waktunya); skenario yang sama juga tampil di sidebar di bawah nama proyeknya. Membuka satu skenario menampilkan laporan akhirnya (`GET /api/agents/runs/{id}/result`), tombol log lengkap, dan "Putar ulang 3D": dunia dibangun ulang dari denah dan seed run itu (`?world=riwayat-<id>`) dan event tersimpan diputar lewat `GET /api/agents/runs/{id}/replay` tanpa memanggil AI. Run sebelum fitur ini tidak menyimpan seed dunianya, jadi letak benda luar ruangannya bisa sedikit berbeda saat diputar ulang. "Orang dan tempat" memakai lagi orang dan tempat skenario terakhir proyek mana pun (`carry_from` di `POST /api/agents/plan`): kelompok, jumlah, watak, level sifat, denah, dan susunan dunianya tetap; AI hanya menyusun ulang pertanyaan, sikap tiap kelompok, argumen, dan hal yang dipedulikan tiap orang, lalu opini mulai dari awal lagi. Bawaannya orang dan tempat proyek yang sedang dibuka. Proyek bisa diganti nama dan dihapus (skenarionya pindah ke "Tanpa proyek", tempat run lama juga berada). Proyek yang dibuka diingat browser.
- Map Blender bawaan sebagai tempat (`GET /api/places/maps`, `setting` di `POST /api/agents/plan`): di pilihan **Tempat**, Desa, Kantor, Sekolah, dan Pusat kota bisa dipilih langsung; AI hanya menyusun skenario dan menempatkan tiap kelompok di zona map itu, dan skenario lanjutan di proyek memakai map yang sama. Dari halaman hasil skenario, tempat rancangan AI bisa disimpan ke pustaka tempat dan watak tiap orang ke pustaka karakter (`POST /api/agents/runs/{id}/characters`), juga dari tabel per orang di Bandingkan.
- Bandingkan skenario (`backend/app/compare.py`, `GET /api/agents/compare?runs=1,2`): di Riwayat proyek, centang 2-3 skenario yang selesai lalu "Bandingkan". Tampil sebaran awal dan akhir tiap skenario, sikap awal tiap kelompok, penjelasan AI tentang perbedaannya (`/api/agents/compare/explain`, angka yang tidak ada di data ditandai), dan sikap awal ke akhir tiap orang yang sama di semua skenario beserta hal yang dipedulikannya dan siapa yang paling memengaruhinya. Orang dicocokkan lewat nama, jadi perbandingan per orang paling berguna untuk skenario yang memakai orang dan tempat yang sama. Alur lengkap dan daftar semua fitur ada di [docs/ALUR-DAN-FITUR.md](docs/ALUR-DAN-FITUR.md).
- Landmark `bar`: meja bar pulau kafe di tengah ruangan (kasir, mesin kopi, etalase kue, lampu gantung).
- Denah bebas dari foto ruangan: scan mencatat setiap benda yang terlihat (`layout.objects`: jenis, letak kiri-kanan dan belakang-depan di foto, arah hadap), gaya dinding (`walls`: tembok atau kaca), dan perkiraan ukuran (`size_m`). Map hanya berisi benda itu di letaknya, tanpa landmark, lingkaran zona, jalur, pot, atau tiang tambahan; benda yang bertumpuk digeser sedikit. Lima zona tinggal titik kumpul agen berlabel di lantai kosong dekat benda yang disebut labelnya (misalnya "Area Sofa dan Meja Kopi" di samping sofa), tidak saling tumpuk; label tanpa benda yang dikenal tetap di arahnya. Ruangan mengikuti ukuran dari foto, diperbesar bila terlalu sempit untuk jumlah agennya (6 m2 per agen). Daftar benda bisa diedit di kartu hasil scan (jenis, letak, arah, tambah, hapus) dengan denah mini dari atas.
- Aturan interaksi (asumsi MVP, dijelaskan di `backend/app/agents.py`): agen bisa menyasar kenalan atau orang di zona yang sama; daftar pilihan diacak dengan seed karena AI cenderung memilih yang teratas; maksimal 3 orang di zona yang sama ikut mendengar dengan pengaruh setengah; giliran memutuskan dibagi bergilir.
- Setiap laporan memuat **audit kualitas run** dari event log: jangkauan pesan, bias memilih orang teratas, penumpukan pada satu pasangan, porsi diam, dan keputusan gagal. Pola janggal ditampilkan sebagai peringatan.
- Kegagalan AI tidak diganti diam-diam: tercatat sebagai `LLM_ERROR` atau `ACTION_REJECTED` dan ditampilkan.
- Setiap run disimpan ke SQLite `backend/data/agora.db` (tidak di-commit): event disimpan satu per satu selama run, rekaman lengkap (seed, state per ronde, memori, relasi, event, laporan) di akhir. Lihat daftar run di `/api/agents/runs` dan satu run di `/api/agents/runs/{id}`.
- Kode: `backend/app/agents.py` (engine), `backend/app/llm.py` (Gemini dan tiruan), tes di `backend/tests/test_agents.py`. Skenario siap pakai dengan engine aturan tetap tersedia di halaman yang sama.

## Struktur repo

```
agora/
├── frontend/   React + TypeScript + Vite + React Three Fiber (chatbot, dunia 3D, laporan)
├── backend/    Python + FastAPI + WebSocket (mesin simulasi, persona, riset)
├── assets/     File Blender dan model 3D (.glb)
├── docs/       Tautan ke PRD dan user stories
└── .env.example  Daftar API key yang dibutuhkan
```

## 1. Install sekali saja

Butuh 3 aplikasi. Semuanya jalan di Windows dan Mac.

| Aplikasi | Windows (PowerShell) | Mac (Terminal) |
| --- | --- | --- |
| Git | `winget install Git.Git` | `xcode-select --install` |
| Node.js 22 LTS atau lebih baru | `winget install OpenJS.NodeJS.LTS` | `brew install node` (butuh [Homebrew](https://brew.sh)) |
| uv (pengelola Python) | `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |

Python **tidak perlu** diinstall manual. `uv` otomatis mengunduh Python 3.12 untuk proyek ini.

Setelah install, **tutup lalu buka lagi terminal**, kemudian cek:

```
git --version
node --version     # harus v22 atau lebih baru
uv --version
```

## 2. Siapkan proyek

```
git clone <url-repo-github> agora
cd agora
npm run setup
```

`npm run setup` menginstall semua library frontend dan backend sekaligus.

Lalu buat file `.env` dari contoh:

- Windows: `copy .env.example .env`
- Mac: `cp .env.example .env`

Isi `GEMINI_API_KEY` (key gratis dari Google AI Studio) atau `OPENAI_API_KEY` di file `.env`; backend memilih otomatis, Gemini lebih dulu bila keduanya terisi. Tanpa key, aplikasi tetap jalan dengan dialog dummy, jadi kamu tetap bisa mengerjakan bagian 3D.

> File `.env` berisi rahasia dan **tidak boleh di-commit**. Sudah otomatis diabaikan oleh `.gitignore`.

## 3. Jalankan

```
npm run dev
```

Perintah ini menyalakan backend (port 8010) dan frontend (port 5174) sekaligus. Buka **http://localhost:5174**.

## 4. Cek environment sudah siap ("hello world")

1. Buka http://localhost:5174/api/health. Harus muncul `"status": "ok"`, dan `llm_key_loaded: true` jika key sudah diisi (`llm_provider` menunjukkan AI yang dipakai).
2. Di halaman utama, ketik skenario, misalnya "Bagaimana jika kampus terbakar?", lalu Kirim.
3. Layar berubah menjadi dunia 3D dengan 4 persona. Gelembung chat muncul bergantian, warnanya mengikuti sikap (hijau setuju, merah menolak, abu-abu netral).
4. Kamera bisa digeser, diputar, dan di-zoom dengan mouse/trackpad.
5. Setelah 2 ronde, laporan contoh muncul. Klik "Skenario baru" untuk kembali.

Kalau kelima langkah ini jalan di laptop kamu, environment siap.

## Perintah lain

| Perintah | Fungsi |
| --- | --- |
| `npm run dev:frontend` | Hanya frontend |
| `npm run dev:backend` | Hanya backend |
| `npm run build` | Cek error TypeScript dan build frontend |
| `cd backend && uv add <nama-library>` | Tambah library Python |
| `npm install <nama-library> --prefix frontend` | Tambah library frontend |

## Alur data

```
Chatbot (React)  --skenario-->  WebSocket /ws/simulation  -->  backend/app/simulation.py
Dunia 3D (R3F)   <--status, personas, round, chat, done--  (dikirim satu per satu, real-time)
```

Format pesan dari backend ada di `frontend/src/types.ts`. Kalau menambah jenis pesan baru, ubah di sana dan di `backend/app/simulation.py`.

## Peta file awal

| File | Isi | User story terkait |
| --- | --- | --- |
| `frontend/src/components/ChatScreen.tsx` | Input skenario | US-01 |
| `frontend/src/components/World.tsx` | Dunia 3D, kamera, HUD ronde | US-03, US-04, US-07 |
| `frontend/src/components/Persona.tsx` | Karakter + gelembung chat (masih kapsul placeholder) | US-05, US-06 |
| `frontend/src/components/ReportScreen.tsx` | Laporan akhir | US-11 |
| `backend/app/simulation.py` | Simulasi versi hello world (4 persona, 2 ronde) | US-02, US-05, US-06, US-10 |
| `backend/app/main.py` | Endpoint health dan WebSocket | — |

## Kebiasaan kerja tim

- Jangan kerja langsung di `main`. Buat branch per user story, misalnya `us-06-gelembung-chat`, lalu Pull Request.
- Satu PR = satu user story atau bagiannya, supaya mudah di-review.
- Model .glb di bawah 5 MB per file. Lihat `assets/README.md`.
- Kalau `npm run dev` gagal di satu laptop, cek dulu `node --version` dan `uv --version`.

## Masalah umum

| Gejala | Solusi |
| --- | --- |
| `uv` atau `node` tidak dikenali | Tutup dan buka lagi terminal setelah install |
| PowerShell menolak menjalankan script | Jalankan `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| Port 8010 atau 5174 sudah dipakai | Tutup aplikasi lain yang memakai port itu, atau matikan `npm run dev` yang masih jalan |
| Dunia 3D muncul tapi tidak ada persona | Backend belum jalan; cek terminal bagian `backend` |
| Dialog selalu sama | `GEMINI_API_KEY`/`OPENAI_API_KEY` kosong atau salah; lihat log backend |
