# Scenario Design, Examples & Experiment Protocol

**Versi:** v1.1 (final MVP)

## 1. Prinsip skenario

- User mengetik **prompt bebas**. AI mengubahnya menjadi profil skenario yang divalidasi dan dikunci.
- Semua skenario berjalan di **map generik** yang sama; peran persona menyesuaikan prompt.
- Hasil (misalnya lebih banyak yang setuju) adalah **output model**, tidak boleh di-hardcode.

## 2. Prompt yang diterima dan ditolak

| Diterima | Ditolak |
|---|---|
| Kebijakan kampus, perumahan, kota, kantor, sekolah | Menyasar individu nyata |
| Aturan sensitif tapi sah (obat resep, rokok, jam malam) | Instruksi senjata, peledak, narkotika |
| Perubahan harga, layanan, fasilitas | Eksploitasi seksual, terutama anak |
| | Hasutan kebencian SARA |

## 3. Contoh skenario untuk demo dan fixture

### Contoh 1: larangan motor di kampus
- **Prompt:** "Bagaimana jika kampus melarang motor?"
- **Pertanyaan utama:** "Apakah larangan motor di area kampus sebaiknya diterapkan?"
- **Peran:**
  - Mahasiswa 30 (impact -0.5)
  - Dosen 8 (+0.2)
  - Staf 6 (-0.2)
  - Ketua organisasi 3 (-0.3)
  - Vendor 3 (-0.4)
- **Argumen:**
  - "Kampus jadi lebih aman dan tidak bising" (+, 0.6)
  - "Ongkos ke kampus naik" (-, 0.7)
  - "Tidak ada transportasi pengganti" (-, 0.6)
  - "Parkir bisa dipindah ke luar" (+, 0.4)

### Contoh 2: obat keras di kampus
- **Prompt:** "Bagaimana jika diperbolehkan membawa obat keras ke kampus?"
- **Pertanyaan utama:** "Apakah membawa obat resep ke kampus sebaiknya diizinkan?"
- **Peran:**
  - Mahasiswa butuh obat 8 (+0.8)
  - Mahasiswa umum 22 (+0.1)
  - Dosen 8 (-0.1)
  - Petugas keamanan 6 (-0.6)
  - Ketua organisasi 3 (0.0)
  - Petugas klinik 3 (+0.3)
- **Argumen:**
  - "Penderita asma butuh obat setiap hari" (+, 0.8)
  - "Sulit membedakan obat resep dan terlarang" (-, 0.7)
  - "Bisa diwajibkan surat dokter" (+, 0.6)
- **Asumsi wajib:** obat keras = obat resep dokter, bukan narkotika ilegal.

### Contoh 3: di luar kampus
- **Prompt:** "Bagaimana jika perumahan memberlakukan jam malam pukul 22.00?"
- **Peran:**
  - Warga 30
  - Satpam 6
  - Ketua RT/RW 4
  - Pedagang 6
  - Pelajar 4
- **Map:** tetap map generik (D-02).

Angka di atas adalah contoh profil, bukan hasil simulasi.

## 4. Alur cerita per ronde (staging demo, bukan analisis)

1. **Ronde 0:** persiapan, 50 agent muncul dengan sikap awal.
2. **Ronde 1:** pengumuman di zona Pusat; sebagian agent mengetahui kebijakan.
3. **Ronde 2:** diskusi awal antar teman; argumen rilis awal mulai menyebar.
4. **Ronde 3:** argumen baru dirilis; beberapa perubahan sikap.
5. **Ronde 4:** diskusi lebih luas.
6. **Ronde 5:** distribusi akhir dan laporan.

Tidak setiap run wajib berisi perubahan sikap. Jangan menambah event demi drama. Untuk presentasi, gunakan fixture rekaman yang diberi label.

## 5. Laporan ringkas (P0)

- Pertanyaan utama.
- Distribusi akhir: setuju / netral / menolak (jumlah dan persen dari 50).
- Perubahan dibanding awal.
- 2 sampai 3 titik balik, masing-masing dengan tautan event.
- Asumsi profil.
- Peringatan:
  > Hasil berasal dari agen sintetis dan aturan eksperimental. Ini bukan survei, bukan data perilaku nyata, dan tidak dapat dipakai sendiri untuk memprediksi respons populasi sungguhan.

**Boleh:** "Dalam model ini, sebagian besar agent bergeser ke netral setelah argumen surat dokter beredar."
**Tidak boleh:** "70% mahasiswa pasti setuju" atau "AGORA membuktikan kebijakan ini berhasil".

## 6. Metrik

- `support_count_t`, `neutral_count_t`, `oppose_count_t` per ronde (jumlah 50).
- `average_stance_t`.
- `stance_update_count` (skor berubah) dan `stance_switch_count` (label berubah).
- `interaction_count` (jumlah DISCUSSION).
- `attributed_influence(agent)`: jumlah delta absolut yang disebabkan agent tersebut.

## 7. Perbandingan A/B (P1)

1. Satu baseline (profil + populasi + graf) dengan seed `S`, simpan `baseline_hash`.
2. Klon ke run A dan B tanpa berbagi state.
3. Ubah hanya parameter kebijakan yang diuji.
4. Ruleset, jumlah agent, dan ronde sama.
5. Laporkan selisih sebagai **perbedaan eksploratif sintetis**.

## 8. Uji sensitivitas (setelah MVP)

- Jalankan seed 42, 43, 44 untuk profil yang sama.
- Ubah koefisien `K`, trust, dan persuadability dalam rentang yang didokumentasikan.
- Jika hasil berubah besar, laporkan sensitivitasnya.

## 9. Acceptance criteria

- [ ] Ketiga contoh prompt menghasilkan profil valid.
- [ ] Prompt yang dilarang ditolak dengan pesan ramah.
- [ ] Laporan memuat asumsi, seed, versi ruleset, dan peringatan.
- [ ] Metrik dihitung ulang dari snapshot, bukan cache UI.
