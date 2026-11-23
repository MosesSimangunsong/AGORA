# Decisions, Assumptions & Open Questions

**Status:** final untuk MVP · **Diperbarui:** 23 November 2026

Dokumen ini mencatat keputusan tim yang mengubah atau melengkapi paket dokumen awal (v1.0). Jika dokumen lain bertentangan dengan file ini, **file ini yang berlaku**.

## 1. Keputusan produk

| ID | Keputusan | Alasan | Mengganti |
|---|---|---|---|
| D-01 | **Prompt bebas adalah P0.** User mengetik skenario "what-if" apa pun | Inti pengalaman produk adalah mengetik prompt lalu melihat masyarakat bereaksi | FR-12 (dulu P1), template motor sebagai satu-satunya input |
| D-02 | **Semua prompt memakai satu map generik "tanah kosong"** (lapangan dengan jalan bersilang). Prompt di luar kampus tetap dijalankan | Cepat dibangun dan bisa dipakai untuk konteks apa pun | Campus diorama 5 zona kampus |
| D-03 | Template map tambahan (misalnya kampus, permukiman, pasar) dibuat **setelah MVP** dan dipilih otomatis sesuai prompt | Fondasi komponen reusable dulu, variasi belakangan | |
| D-04 | **Zona memakai nama netral:** `center` (Pusat), `north`, `south`, `east`, `west` (Area Utara/Selatan/Timur/Barat) | Nama zona kampus tidak cocok untuk prompt di luar kampus | Zona administration, plaza, cafeteria, classroom, student_org |
| D-05 | **Sikap tetap 3 kategori:** setuju / netral / menolak, terhadap **satu pertanyaan utama** per skenario | Sederhana, mudah dibaca, cocok dengan rumus skor | |
| D-06 | **Peran persona ditentukan AI** sesuai prompt (misalnya warga, pedagang, aparat). Badan karakter tetap generik, dipilih dari kosakata tampilan tetap | Prompt bebas butuh peran yang relevan, komponen 3D harus tetap reusable | Komposisi tetap 30/8/6/3/3 |
| D-07 | **Profil skenario dibuat AI sekali di awal**, divalidasi engine, dikunci, dan disimpan. User **hanya melihat** profil di layar konfirmasi, tidak bisa mengubah | Rumus butuh angka dampak; untuk prompt bebas harus ada yang mengisi secara terstruktur | |
| D-08 | Jumlah agent tetap **50**, ronde tetap **5** | Sesuai paket awal, mudah divalidasi | |
| D-09 | **Tenggat: secepatnya.** Memakai cut-line **2 minggu** (P0 saja) | Permintaan tim | Target 2 sampai 4 minggu |
| D-10 | **Tempo tontonan sekitar 3 sampai 5 menit per run, kecepatan hanya 1x** | Terasa seperti diskusi manusia; kontrol kecepatan menyusul | Pilihan 0.5x / 1x / 2x |
| D-11 | **Gaya bicara:** peran kasual (mahasiswa, warga, pedagang) memakai bahasa informal Jakarta (lu/gue); peran formal (dosen, pejabat, aparat) memakai bahasa formal dan sopan | Dialog terasa hidup dan membedakan peran | |
| D-12 | **Laporan ringkas adalah P0:** distribusi sikap akhir, 2 sampai 3 titik balik dengan bukti event, asumsi profil, peringatan synthetic | Penutup demo harus jelas | Report sebagai P1 |
| D-13 | Perbandingan skenario A/B tetap **P1** | Fokus ke alur utama dulu | |
| D-14 | **Riset data otomatis (Tavily/Exa) dihapus dari MVP** | Menambah risiko dan biaya, tidak ada di paket | Keputusan lama US-02 |
| D-15 | **Aturan topik sensitif** berlaku untuk prompt dan dialog (lihat bagian 4) | Prompt bebas bisa memancing isi berbahaya | |
| D-16 | **LLM: OpenAI**, model murah diatur lewat `.env`, batas sekitar **30 panggilan per run** | Sudah terpasang di starter, biaya terkendali | Provider-agnostic |

## 2. Keputusan teknis

| ID | Keputusan | Alasan | Mengganti |
|---|---|---|---|
| T-01 | Frontend tetap **Vite + React + TypeScript + React Three Fiber** | Sudah ada di starter; aplikasi satu halaman tidak butuh fitur Next.js | Next.js |
| T-02 | Database **SQLite** dulu (SQLAlchemy + Alembic), skema siap pindah ke PostgreSQL | Demo harus jalan di laptop siapa pun tanpa install database | PostgreSQL wajib |
| T-03 | Event dikirim lewat **SSE** | Aliran satu arah, sederhana, mendukung reconnect dengan `Last-Event-ID` | WebSocket di starter |
| T-04 | Simulasi berjalan sebagai **proses latar di FastAPI** (satu proses) | Cukup untuk demo lokal | Worker terpisah |
| T-05 | Aset 3D **low-poly prosedural** dulu (seperti `prototypes/world-demo/`), aset buatan AI menyusul | Alur ujung ke ujung lebih penting dari detail visual | |
| T-06 | Event P0: `ANNOUNCEMENT`, `DISCUSSION`, `STANCE_CHANGE`, ditambah meta `LLM_FALLBACK` (tanpa visual) | Cukup untuk alur pengumuman, diskusi, perubahan sikap, penjelasan | 9 jenis event sekaligus |
| T-07 | Demo dijalankan **live**, dengan **fixture rekaman** sebagai cadangan | Aman jika internet atau AI bermasalah | |

## 3. Asumsi

- Profil skenario dari AI adalah **asumsi model**, bukan fakta. Ditampilkan di layar konfirmasi dan laporan.
- Prompt yang sama bisa menghasilkan profil berbeda di run berbeda. Setiap run menyimpan profilnya sendiri; replay selalu memakai profil yang tersimpan.
- Semua persona fiktif. Tidak ada data pribadi nyata.
- Hasil adalah eksplorasi masyarakat sintetis, **bukan prediksi** perilaku nyata.

## 4. Aturan topik sensitif

**Prompt ditolak dengan pesan ramah jika:**
- menyasar individu nyata yang bisa dikenali (nama tokoh, tetangga, dosen tertentu)
- meminta instruksi membuat senjata, bahan peledak, atau narkotika
- berisi eksploitasi seksual, terutama yang melibatkan anak
- bertujuan menghasut kebencian berdasarkan suku, agama, ras, atau golongan

**Prompt boleh dijalankan** untuk topik kebijakan yang sensitif tetapi sah (misalnya aturan obat resep, larangan merokok, jam malam). Dialog wajib:
- tidak memuat instruksi berbahaya
- tidak memuat hinaan berbasis SARA
- tetap dirender sebagai teks aman (bukan HTML)

**Jika AI menolak atau gagal membuat profil:** tampilkan pesan ramah dan minta user mengubah prompt. Simulasi tidak dijalankan dengan profil kosong.

## 5. Pembagian kerja (4 orang)

| Peran | Tanggung jawab |
|---|---|
| **3D / Visual** | Map generik, komponen karakter, animasi, cincin sikap, gelembung, kamera, performa 50 agent |
| **Sutradara + UI** | Antrean event, penerjemah event ke perintah, inspector, Reason Explorer, timeline, laporan, layar input dan konfirmasi |
| **Engine** | Pembuatan populasi dari profil, graf sosial, scheduler, rumus sikap, event log, snapshot, invarian |
| **AI + API** | Profil skenario, dialog, aturan topik sensitif, endpoint REST, SSE, database, fixture |

## 6. Pertanyaan terbuka

| ID | Pertanyaan | Kapan diputuskan |
|---|---|---|
| Q-01 | Template map kedua yang dibuat setelah MVP | Setelah demo MVP |
| Q-02 | Kapan kontrol kecepatan (0.5x/2x) ditambahkan | Setelah demo MVP |
| Q-03 | Apakah user nanti boleh mengubah profil skenario | Setelah uji pengguna |
| Q-04 | Tanggal demo pasti | Secepatnya oleh tim |
