# AGORA: alur dan semua fitur

Dokumen ini menjelaskan cara memakai AGORA dari awal sampai akhir, lalu daftar semua fitur yang sudah ada. Detail teknis (endpoint, tabel, file) ada di bagian akhir dan di README.

AGORA adalah simulasi "what-if": kamu menulis skenario dalam bahasa biasa, AI menyusun masyarakat sintetis (10 sampai 50 orang) di sebuah tempat, lalu mereka berdiskusi dan berubah sikap selama 5 ronde di dunia 3D. Hasilnya laporan dampak, log lengkap, dan riwayat yang bisa dibandingkan. Ini eksplorasi, bukan prediksi.

## 1. Alur utama dalam satu gambar

```mermaid
flowchart TD
    A[Buka AGORA] --> B{Proyek}
    B -->|Proyek baru| C[Tulis skenario]
    B -->|Buka proyek lama| C
    C --> D{Orang dan tempat}
    D -->|Baru| E[AI menyusun skenario, tempat, dan persona]
    D -->|Dari proyek mana pun| F[AI menyusun ulang skenario saja; orang dan tempat sama]
    E --> G[Cek persona]
    F --> G
    G -->|Ganti, unggah .md, simpan ke pustaka| G
    G --> H[Simulasi 3D: 5 ronde]
    H --> I[Laporan akhir]
    I --> J[Riwayat proyek]
    J --> K[Buka hasil]
    J --> L[Bandingkan 2-3 skenario]
    K --> M[Putar ulang 3D]
    K --> N[Log lengkap]
    J --> C
```

## 2. Alur langkah demi langkah

### Langkah 1: pilih atau buat proyek

- Sidebar kiri berisi daftar proyek, seperti daftar chat. Di bawah proyek yang dibuka tampil skenario-skenarionya.
- **Proyek baru** membuka halaman kosong. Skenario pertama yang kamu jalankan otomatis menjadi proyek, dinamai dari prompt-nya.
- Proyek bisa **diganti nama** dan **dihapus**. Menghapus proyek tidak menghapus skenarionya; semuanya pindah ke **Tanpa proyek** (tempat run lama sebelum ada proyek).
- Proyek yang terakhir dibuka diingat browser, jadi tetap terbuka setelah halaman dimuat ulang.

### Langkah 2: tulis skenario dan pilih orang serta tempat

Tulis kebijakan atau kejadian apa saja, misalnya "Kafe dekat kampus menaikkan harga kopi Rp5.000". Lalu pilih dari mana orang dan tempatnya:

| Pilihan | Yang terjadi |
| --- | --- |
| **Baru: AI menyusun dari prompt** | AI merancang tempat sendiri (luar ruangan atau ruangan), menyusun kelompok orang, dan menulis persona tiap orang. |
| **Orang dan tempat dari proyek** (proyek ini atau proyek lain) | Orang, watak, jumlah, denah, dan susunan dunianya sama dengan skenario terakhir proyek itu. AI hanya menyusun ulang pertanyaan, sikap tiap kelompok, argumen, dan hal yang dipedulikan tiap orang. Opini mulai dari awal lagi. Cocok untuk membandingkan. |

Kalau memilih **Baru**, tempatnya bisa diatur lagi:

- **Jumlah agen**: ketik 10 sampai 50, atau kosongkan agar AI memilih sesuai besar tempat.
- **Foto tempat**: AI memindai foto menjadi denah (zona, benda, warna, ukuran). Hasil scan tampil sebagai kartu yang bisa diedit dan disimpan ke pustaka tempat.
- **Tempat tersimpan**: pakai denah dari pustaka tempat; susunan bendanya sama persis bila jumlah agennya sama.
- **Skenario siap pakai** (hanya di halaman proyek baru): profil contoh yang dijalankan dengan engine aturan tanpa AI.

### Langkah 3: cek persona

Sebelum simulasi jalan, layar **Cek persona** menampilkan semua orang per kelompok:

- Watak tiap orang: umur, latar, sifat, cara bicara, hal yang dipedulikan, dan condongnya.
- **Angka engine** dari level sifat dengan rumus tetap: keteguhan (rendah 0,3, sedang 0,55, tinggi 0,8), pengaruh (x0,7, x1, x1,3), keaktifan (bobot giliran 0,5, 1, 1,5), dan opini awal.
- Orang yang disebut khusus di prompt (misalnya "satu di antaranya perfeksionis") diberi tanda **dari prompt**.
- **Simpan ke pustaka**, **Unggah .md**, **Unduh .md**, dan **Ganti dari pustaka** untuk memakai karakter yang pernah dibuat.
- Tekan **Mulai simulasi** bila sudah cocok, atau **Kembali** untuk mengubah prompt.

### Langkah 4: simulasi 3D

- Map dibangun dari denah (halaman dimuat ulang ke map itu).
- Setiap ronde sebagian agen memutuskan lewat AI: bicara, membalas, mendekati, pergi, atau diam. Ucapan muncul sebagai balon di atas kepala.
- HUD kiri atas: pertanyaan, tempat, ronde, sebaran setuju/netral/menolak, dan kecepatan (1x, 2x, 5x, 10x).
- **Simpan tempat ini** menyimpan denah dan seed dunianya ke pustaka tempat.

### Langkah 5: laporan akhir

- Tabel sebaran sikap awal dan akhir, penjelasan AI (angka yang tidak ada di data ditandai), rata-rata opini per ronde, variansi, dan jumlah tindakan.
- Orang yang pindah kelompok dan opini yang bergeser, percakapan paling berpengaruh, serta **audit kualitas run**.
- **Lihat semua percakapan** membuka log lengkap. **Kembali ke proyek** membawa ke riwayat proyek.

### Langkah 6: riwayat, hasil lama, dan putar ulang

- Halaman proyek: kotak prompt di atas, lalu **Riwayat** (terbaru di atas, dengan sebaran akhir dan waktunya).
- Klik satu skenario (di riwayat atau sidebar) untuk membuka **hasilnya**: prompt, laporan akhir lengkap, **Putar ulang 3D**, dan **Lihat log lengkap**.
- **Putar ulang 3D** memutar ulang rekaman di dunia yang sama tanpa memanggil AI lagi; hasil akhirnya sama persis dengan aslinya.

### Langkah 7: log lengkap

Halaman log (`?log=<id>`) berisi semua yang terjadi per ronde: pengumuman, setiap ucapan (sikap yang diucapkan, emosi, alasan, argumen, siapa yang ikut mendengar), tindakan, keputusan AI yang gagal atau ditolak, dan setiap perubahan opini beserta **hitungan engine**-nya. Bisa disaring per jenis kejadian dan per orang, dicari dengan kata, dan berpindah ke run lain.

## 3. Alur fitur bandingkan skenario

```mermaid
flowchart LR
    A[Riwayat proyek] --> B[Centang 2-3 skenario yang selesai]
    B --> C[Bandingkan]
    C --> D[Kartu A, B, C: sebaran awal dan akhir]
    C --> E[Sikap awal tiap kelompok]
    C --> F[Jelaskan perbedaannya: AI]
    C --> G[Sikap tiap orang]
    G --> H[Kenapa: yang dipedulikan dan siapa yang memengaruhi]
    D --> I[Buka hasil lengkap]
```

1. Buka proyek, lalu di **Riwayat** centang 2 atau 3 skenario yang sudah selesai. Skenario yang terputus tidak bisa dicentang.
2. Tekan **Bandingkan**. Skenario diberi huruf A, B, C menurut urutan waktunya.
3. **Kartu per skenario**: prompt, sebaran awal dan akhir (dengan bar warna), rata-rata opini awal ke akhir, dan jumlah yang pindah kelompok. **Buka hasil lengkap** membuka laporan skenario itu.
4. **Sikap awal tiap kelompok**: dampak skenario pada tiap kelompok menurut AI (misalnya mahasiswa menolak -0,8 di A, mendukung +0,5 di B). Ini sumber utama perbedaan hasil.
5. **Jelaskan perbedaannya (AI)**: satu paragraf penjelasan. Angka yang disebut AI dicek terhadap data; angka yang tidak ada ditandai.
6. **Sikap tiap orang**: orang yang sama di semua skenario, dengan sikap awal ke akhir di tiap skenario. Bawaannya hanya yang sikap akhirnya berbeda; centang dilepas untuk melihat semua. **Kenapa** menampilkan hal yang dipedulikan orang itu di skenario tersebut dan siapa yang paling memengaruhinya.
7. Bila orangnya tidak sama (skenario dengan pilihan **Baru**), tabel per orang hanya berisi nama yang ada di semua skenario, dan halaman memberi tahu hal itu.

Cara mendapat perbandingan yang adil: jalankan skenario pertama, lalu skenario berikutnya dengan **Orang dan tempat** dari proyek itu. Dengan begitu perbedaan hasil berasal dari skenarionya, bukan dari orangnya.

## 4. Daftar semua fitur

### Proyek dan riwayat
- Proyek seperti daftar chat: buat otomatis, ganti nama, hapus, dan "Tanpa proyek" untuk run lama.
- Skenario tampil di sidebar di bawah proyeknya.
- Riwayat proyek dengan sebaran akhir dan waktu relatif.
- Buka hasil skenario lama: laporan lengkap, log, putar ulang 3D.
- Bandingkan 2 sampai 3 skenario berdampingan, dengan penjelasan AI dan perbandingan per orang.

### Skenario dan tempat
- Prompt bebas dalam bahasa Indonesia; AI menyusun pertanyaan utama, pengumuman, kepentingan, kelompok, argumen, dan asumsi.
- Jumlah agen 10 sampai 50 (diketik, disebut di prompt, atau dipilih AI).
- Map prosedural luar ruangan (sawah, kebun, hutan, rumah, pasar, kolam, pabrik) dan ruangan (meja, kursi, sofa, rak, server, ranjang) dengan landmark dan palet warna.
- Map katalog (desa, kantor, sekolah, pusat kota) untuk skenario yang cocok.
- Foto tempat dan scan foto menjadi denah yang bisa diedit, termasuk denah bebas dari letak benda di foto.
- Pustaka tempat: simpan dari HUD, laporan, atau kartu scan; pakai lagi dengan susunan yang sama.
- Orang dan tempat dari proyek mana pun untuk skenario lanjutan.

### Persona dan karakter
- Persona per orang ditulis AI per kelompok, dengan tanda "dari prompt" untuk individu khusus.
- Angka engine dari level sifat dengan rumus tetap, dijelaskan di layar.
- Pustaka karakter: simpan, unggah .md, unduh .md, ganti persona dengan karakter dari pustaka (AI menyesuaikan latar dan hal yang dipedulikan dengan skenario baru).

### Simulasi
- Agen memutuskan lewat AI dengan structured output; Python memvalidasi setiap keputusan (target dan argumen yang sah).
- Opini berubah dengan model Friedkin-Johnsen: opini baru = keteguhan x opini awal + (1 - keteguhan) x rata-rata opini yang didengar (berbobot kepercayaan dan pengaruh pembicara).
- Orang di zona yang sama ikut mendengar dengan pengaruh setengah.
- Kegagalan AI tidak disembunyikan: tercatat sebagai kejadian gagal atau ditolak.
- Dunia 3D dengan kecepatan 1x sampai 10x.

### Hasil
- Laporan akhir dengan penjelasan AI yang angkanya dicek, perubahan opini, percakapan paling berpengaruh, dan audit kualitas run.
- Log lengkap per ronde dengan hitungan engine tiap perubahan opini.
- Putar ulang 3D dari rekaman tanpa memanggil AI.
- Rekaman mentah JSON tiap run untuk analisis.

## 5. Batasan yang perlu diketahui

- Semua data disimpan lokal di `backend/data/agora.db`; belum ada akun per pengguna, jadi proyek, pustaka, dan pilihan orang dan tempat berlaku untuk semua yang memakai komputer ini.
- Keputusan AI selalu sedikit acak. Selisih kecil antar skenario bisa saja kebetulan (rencana berikutnya: uji kestabilan dengan beberapa seed).
- Run yang dibuat sebelum fitur riwayat tidak menyimpan seed dunianya: saat diputar ulang, ruangannya sama tetapi letak benda luar ruangan bisa sedikit berbeda.
- Rencana skenario yang belum dijalankan hanya tersimpan di memori backend; bila backend dimuat ulang, buat skenario lagi.
- Opini selalu mulai dari awal di setiap skenario; belum ada mode "opini berlanjut".

## 6. Rujukan teknis singkat

| Bagian | Endpoint atau file |
| --- | --- |
| Proyek | `GET/POST /api/projects`, `GET/PATCH/DELETE /api/projects/{id}`, `backend/app/projects.py` |
| Susun skenario | `POST /api/agents/plan` (`project_id`, `carry_from`, `place_id`, `layout`, `image`, `agents`) |
| Jalankan | `GET /api/agents/stream?plan=<id>` (SSE) |
| Hasil, log, putar ulang | `GET /api/agents/runs/{id}/result`, `/log`, `/replay`; dunia `GET /api/agents/world/riwayat-<id>` |
| Bandingkan | `GET /api/agents/compare?runs=1,2`, `GET /api/agents/compare/explain?runs=1,2`, `backend/app/compare.py` |
| Pustaka | `/api/characters` (dan `/import` untuk .md), `/api/places` |
| Penyimpanan | SQLite `backend/data/agora.db`: tabel `runs`, `events`, `projects`, `characters`, `places` |
