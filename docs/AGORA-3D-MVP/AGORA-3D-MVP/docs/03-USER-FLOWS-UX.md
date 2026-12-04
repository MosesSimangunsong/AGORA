# User Flows, Information Architecture & UX Specification

**Versi:** v1.1 (final MVP) · Keputusan terkait: [Decisions](14-DECISIONS-ASSUMPTIONS.md)

## 1. UX objective

Dalam 30 sampai 60 detik pengunjung paham: **(a)** skenario apa yang diuji, **(b)** siapa yang ada di masyarakat sintetis, **(c)** kejadian apa yang berlangsung, **(d)** mengapa seorang agent berubah sikap. Angka ini target desain untuk diuji.

## 2. Information architecture

```text
AGORA (satu halaman, World 3D selalu terpasang di belakang)
├── Input Prompt (overlay)
├── Konfirmasi Profil (overlay, hanya lihat)
├── Simulation Workspace
│   ├── 3D World (kanvas utama)
│   ├── Agent Inspector + Reason Explorer (panel samping)
│   ├── Event Feed
│   ├── Opinion Timeline
│   └── Playback Bar (play/pause, lompat ronde, label Live/Replay)
└── Laporan Ringkas (overlay di akhir run)
```

## 3. Primary journey

| Langkah | Input user | Sistem | Yang terlihat |
|---|---|---|---|
| 1. Prompt | Mengetik "what-if" bebas | Cek topik sensitif | Kotak input, contoh prompt |
| 2. Konfirmasi | Membaca profil, tekan "Jalankan" | AI membuat profil, engine memvalidasi | Pertanyaan utama, peran + dampak, argumen, asumsi |
| 3. Persiapan | Menunggu | Membuat 50 persona + graf | "Menyiapkan 50 agent sintetis…", map tampil |
| 4. Observe | Kamera, klik | Event dikirim lewat SSE | Avatar bergerak, gelembung, cincin berubah, label "Live" |
| 5. Inspect | Klik agent atau event | Mengambil riwayat agent | Profil, riwayat sikap, alasan perubahan |
| 6. Laporan | Membaca | Menyusun laporan dari event | Distribusi akhir, titik balik, asumsi |
| 7. Replay | Putar ulang | Membangun ulang dari snapshot + event | Label "Replay", kecepatan 1x |

## 4. Layar konfirmasi profil (hanya lihat)

```text
┌──────────────────────────────────────────────────────────────┐
│ Pertanyaan utama:                                             │
│ "Apakah membawa obat resep ke kampus sebaiknya diizinkan?"    │
├──────────────────────────────────────────────────────────────┤
│ Peran (50 orang)          Jumlah   Dampak                     │
│ Mahasiswa butuh obat         8     sangat diuntungkan         │
│ Mahasiswa umum              22     sedikit diuntungkan        │
│ Petugas keamanan             6     dirugikan                  │
│ ...                                                           │
├──────────────────────────────────────────────────────────────┤
│ Argumen yang beredar                                          │
│ + Penderita asma butuh obat setiap hari                       │
│ - Sulit membedakan obat resep dan obat terlarang              │
├──────────────────────────────────────────────────────────────┤
│ Ini asumsi model buatan AI, bukan data nyata.                 │
│                         [Ubah prompt]   [Jalankan simulasi]   │
└──────────────────────────────────────────────────────────────┘
```

- Dampak ditampilkan dalam kata (sangat dirugikan … sangat diuntungkan), angka tersedia di tooltip.
- User **tidak bisa mengedit** profil. Jika tidak cocok, user kembali dan mengubah prompt.

## 5. Simulation workspace

```text
┌──────────────────────────────────────────────────────────────────────────┐
│ AGORA  "Bolehkah bawa obat resep?"   Ronde 3/5   [Live]   [Synthetic]    │
├─────────────────────────────────────────────────────┬────────────────────┤
│                                                     │ Agent Inspector    │
│        MAP GENERIK ISOMETRIK                        │ Rani · Mahasiswa   │
│        [50 avatar, 5 zona]                          │ Sikap: Netral (-18)│
│                                                     │ Sebelumnya: -42    │
│                                                     │ [Kenapa berubah?]  │
├─────────────────────────────────────────────────────┴────────────────────┤
│ [▶/❚❚]  Ronde: [1][2][3][4][5]   Kecepatan 1x                              │
├──────────────────────────────────┬───────────────────────────────────────┤
│ OPINION TIMELINE                 │ EVENT FEED                            │
│ Setuju / Netral / Menolak        │ #24 Kevin → Rani: diskusi             │
│ per ronde                        │ #25 Rani: Menolak → Netral            │
└──────────────────────────────────┴───────────────────────────────────────┘
```

## 6. Screen-level requirements

### Input prompt
- Satu kotak teks, batas panjang (misalnya 300 karakter), 3 contoh prompt yang bisa diklik.
- Banner singkat: semua agent sintetis.

### World
- Orbit/pan/zoom dibatasi area map, tombol reset.
- Klik avatar membuka inspector; avatar terpilih diberi cincin fokus.
- Hover menampilkan nama + label sikap.
- Klik item event feed memfokuskan kamera ke agent terkait.

### Inspector + Reason Explorer
- Nama, peran, kepentingan, skor dan label sikap.
- Riwayat sikap per ronde.
- Teman dekat dan memori terbaru.
- Reason Explorer: sebelum → event pemicu → faktor rumus → sesudah.
- Empty state: "Belum ada perubahan sikap yang tercatat".

### Playback
- Play/pause tontonan (bukan engine).
- **Kecepatan hanya 1x** di MVP.
- Lompat ke awal ronde (setelah run selesai).
- Label `Live` hanya jika benar-benar menerima SSE; `Replay` jika dari rekaman.

### Timeline
- Jumlah setuju/netral/menolak per ronde, angka selalu terbaca tanpa warna.

### Laporan ringkas
- Pertanyaan utama dan distribusi akhir.
- 2 sampai 3 titik balik, masing-masing dengan tautan ke event.
- Asumsi profil.
- Peringatan synthetic.
- Bahasa Indonesia baku yang sederhana, tanpa istilah teknis.

## 7. Empty, loading & failure states

| State | Pesan | Perilaku |
|---|---|---|
| Belum ada run | "Ketik skenario untuk memulai" | Input prompt |
| Prompt ditolak | "Skenario ini tidak bisa disimulasikan. Coba topik kebijakan lain." | Kembali ke input, contoh prompt |
| Membuat profil | "Menyusun profil skenario…" | Indikator proses |
| AI gagal membuat profil | "Profil skenario gagal dibuat. Coba ubah kalimat prompt." | Kembali ke input |
| Persiapan | "Menyiapkan 50 agent sintetis…" | Map tampil, avatar muncul |
| Menunggu event | "Simulasi berjalan. Belum ada event baru." | Gerak ambient; tidak ada dialog palsu |
| Fallback dialog | "Sebagian dialog memakai kalimat cadangan." | Info kecil, tidak menghalangi |
| Koneksi putus | "Koneksi terputus. Melanjutkan dari event terakhir." | Reconnect SSE |
| Run gagal | "Simulasi gagal. Log tersimpan sampai event terakhir." | Lihat log / mulai ulang |
| Tanpa WebGL | "3D tidak tersedia pada perangkat ini." | Event feed + timeline tetap tampil |

## 8. User stories

- **US-01:** Sebagai pengguna, saya ingin mengetik skenario bebas agar bisa menguji ide apa pun.
- **US-02:** Sebagai pengguna, saya ingin melihat profil skenario sebelum simulasi agar paham asumsinya.
- **US-03:** Sebagai pengguna, saya ingin melihat 50 persona di dunia 3D agar interaksinya mudah diamati.
- **US-04:** Sebagai pengguna, saya ingin melihat siapa berbicara dengan siapa secara real-time.
- **US-05:** Sebagai pengguna, saya ingin memilih karakter agar paham kepentingan dan sikapnya.
- **US-06:** Sebagai pengguna, saya ingin melihat alasan sikap berubah, lengkap dengan bukti event.
- **US-07:** Sebagai pengguna, saya ingin membaca laporan ringkas di akhir.
- **US-08:** Sebagai pengguna, saya ingin memutar ulang simulasi.
- **US-09 (P1):** Sebagai pengguna, saya ingin membandingkan dua kebijakan dengan baseline sama.

## 9. Accessibility

- Desktop utama; ponsel minimal bisa membaca event feed, timeline, dan laporan.
- Fokus keyboard pada panel dan kontrol, Escape menutup inspector.
- Sikap tidak dibedakan dengan warna saja (ikon + teks).
- Reduced motion mengurangi transisi kamera.

## 10. UX acceptance scenarios

1. Penguji bisa mengetik prompt dan menjalankan simulasi tanpa membaca dokumentasi.
2. Prompt sensitif menghasilkan pesan ramah, bukan error mentah.
3. Dari event `STANCE_CHANGE`, penguji bisa membuka inspector dan menemukan event pemicunya.
4. Saat lompat ke ronde sebelumnya, angka timeline dan sikap agent sesuai snapshot.
5. Saat koneksi hilang, sistem memberi sinyal jujur dan tidak menampilkan event palsu.
