# AGORA — A Society in a Box

Simulasi "what-if" berbasis multi-agent AI. User mengetik skenario, lalu masyarakat 3D bereaksi secara real-time dan diakhiri laporan dampak.

Desain produk terkini ada di [PRD final v1.1](docs/AGORA-3D-MVP/AGORA-3D-MVP/README.md). Untuk melanjutkan pengerjaan, mulai dari [apa yang sudah ada dan siapa melanjutkan apa](docs/LANJUTAN-TIM.md).

## Demo engine Python

Untuk presentasi, jalankan dari root repo dengan Node dan uv terpasang.

```sh
npm run demo:replay
```

Buka [cuplikan perubahan sikap](http://127.0.0.1:8765/demo). Demo memutar [rekaman seed 42](examples/campus-motor-run.json) untuk skenario larangan motor di kampus. Panel menunjukkan percakapan penyebab, skor sebelum dan sesudah, serta distribusi akhir. Pilih **Putar dari awal** untuk mengikuti lima ronde. Tampilan 3D memuat Three.js dari CDN. Panel teks juga bisa memutar rekaman saat WebGL atau CDN tidak tersedia.

Untuk menghitung simulasi baru dan menampilkan laporan di terminal:

```sh
npm run demo:engine -- --seed 42
```

Engine menerima [profil JSON](backend/examples/campus-motor.json) berisi peran, kepentingan, argumen dan ronde rilis. Opsi `--profile` menerima profil lain. Opsi `--output ../examples/campus-motor-run.json` mengganti rekaman yang dibuka viewer. Kedua path relatif terhadap `backend/`. Simulasi dan replay berjalan tanpa API key. Integrasi prompt bebas, SQLite, dan streaming SSE dijadwalkan pada tahap berikutnya.

**Keluaran untuk tim visual.** `agents` berisi 50 persona beserta zona dan sikap awal. `events` mengikuti kontrak v1.1. Setiap perubahan skor menunjuk ke percakapan penyebab lewat `cause_event_ids`. Faktor numerik yang dipakai engine tersedia di `payload.influence_factors`. `snapshots` memuat seluruh state pada ronde 0–5, `metrics` memuat distribusi tiap ronde, dan `report` memuat distribusi akhir, asumsi, serta titik balik. Dalam graf, edge dari pendengar ke pembicara menyimpan kepercayaan pendengar pada pembicara.

Profil dan seed yang sama menghasilkan populasi, interaksi, skor, dan laporan yang sama. ID run dan waktu pencatatan dibuat per eksekusi. Jalankan uji engine dengan `uv run --directory backend python -m unittest discover -s tests`.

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

Isi `OPENAI_API_KEY` di file `.env`. Tanpa key, aplikasi tetap jalan dengan dialog dummy, jadi kamu tetap bisa mengerjakan bagian 3D.

> File `.env` berisi rahasia dan **tidak boleh di-commit**. Sudah otomatis diabaikan oleh `.gitignore`.

## 3. Jalankan

```
npm run dev
```

Perintah ini menyalakan backend (port 8000) dan frontend (port 5173) sekaligus. Buka **http://localhost:5173**.

## 4. Cek environment sudah siap ("hello world")

1. Buka http://localhost:5173/api/health. Harus muncul `"status": "ok"`, dan `openai_key_loaded: true` jika key sudah diisi.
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
| Port 8000 atau 5173 sudah dipakai | Tutup aplikasi lain yang memakai port itu, atau matikan `npm run dev` yang masih jalan |
| Dunia 3D muncul tapi tidak ada persona | Backend belum jalan; cek terminal bagian `backend` |
| Dialog selalu sama | `OPENAI_API_KEY` kosong atau salah; lihat log backend |
