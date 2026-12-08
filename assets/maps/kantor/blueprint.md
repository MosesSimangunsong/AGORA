# Blueprint map: Kantor

![Blueprint berskala](blueprint.svg)

Sumber koordinat: `planned.json` (hasil `check_plan.py`, exit 0). Satuan meter, koordinat Three (X timur, Z selatan, utara = -Z). Area jalan 64 × 52 m (`walk` ±32 × ±26). Status: rancangan, belum ada aset yang dibuat.

## Identitas visual

Lantai kantor terbuka modern Indonesia: terang dan hangat, kayu jati muda, terrazzo abu, kain hijau sage, charcoal, aksen terakota. Gaya **realistis** dengan proporsi dunia nyata agar satu bahasa dengan karakter MPFB (gaya kartun sudah ditolak tim). Motif kawung hanya muncul sebagai strip tipis di dinding logo.

| Peran | Warna | Bahan (roughness) |
|---|---|---|
| Dasar dinding/meja | Warm white `#F2EEE6` | laminasi matte (0,6) |
| Kayu | Jati muda `#B98A5A` | kayu diminyaki, serat lurus (0,45) |
| Batu | Terrazzo `#C9C4BB` | serpih putih dan charcoal (0,5) |
| Kain | Sage `#8A9A7B` | tenun (0,85) |
| Logam | Charcoal `#3A3D40` | aluminium powder coat / brushed (0,35) |
| Aksen | Terakota `#C2683F` | dipakai hemat: garis, bantal, strip |
| Tanaman | `#3F6B3A` | daun mengilap |
| Kaca | `#DDE7E6`, alpha 0,35 | kaca buram |

**Lantai** dibuat prosedural tunggal di Blender pada y = 0: beton poles hangat `#D8D2C7`; inlay terrazzo selebar 4 m mengikuti empat rute; karpet tile sage di zona utara dan timur; papan jati di zona barat; strip charcoal 0,2 m di tepi area jalan. Tidak ada lantai bertumpuk.

**Hierarki detail:** L1 landmark per zona → L2 perabot fungsi → L3 detail dekat titik aktivitas → L4 signage. Semua perabot di bawah 2,6 m; hanya pohon atrium (3,8 m) yang menjulang sebagai landmark tunggal.

## Kamera dan garis pandang

- Kamera default aplikasi: posisi `[60, 52, 60]`, menatap asal, artinya dari **tenggara**, elevasi kira-kira 37°.
- Titik fokus pertama: pohon atrium di kuadran tenggara pusat. Mata lalu mengikuti jalur terrazzo ke layar video di ujung utara.
- Bukaan ruang rapat selebar 6 m (X −3…3) tepat di sumbu rute utara, sehingga agen di dalam kotak kaca tetap terlihat dari atrium.
- Muka depan hero dihadapkan ke +Z atau +X bila fungsinya mengizinkan (layar video, lemari pantri, pulau pantri). Dinding logo dan resepsionis menghadap utara karena fungsinya, maka dinding logo dibuat dua sisi identik agar dari tenggara tetap terlihat muka berlogo.

## Zona dan pengalaman berjalan

| ID | Label | Pusat | Radius | Landmark |
|---|---|---|---|---|
| center | Atrium Kolaborasi | (0, 0) | 5,0 | pohon atrium + tribun kayu |
| north | Ruang Rapat Kaca | (0, −16) | 4,6 | layar video + meja direksi |
| south | Lobi & Resepsionis | (0, 16) | 4,6 | dinding logo + meja resepsionis |
| east | Area Kerja Terbuka | (20, 0) | 4,6 | papan tulis huddle di antara 6 pod |
| west | Pantri & Lounge Kopi | (−20, 0) | 4,6 | pulau pantri terrazzo |

- **Lobi & Resepsionis (selatan).** Agen datang dari arah dinding logo. Meja resepsionis berdiri 1,2 m di belakang tepi disk sehingga antrean berdiri di disk, bukan di depan meja. Dua sofa tunggu mengapit disk di X ±7,2 menghadap ke dalam, dengan meja kopi rendah di depannya. Totem "Lobi" di sisi rute menunjuk ke atrium.
- **Atrium Kolaborasi (tengah).** Persimpangan empat rute. Semua perabot ada di kuadran diagonal sehingga persimpangan tetap lapang untuk 10 agen plus orang yang lewat. Tribun tiga anak tangga di barat laut diputar 45° menghadap pusat (rasa town hall). Pohon besar berbangku melingkar di tenggara menjadi tempat duduk alternatif dan penanda dari kamera.
- **Ruang Rapat Kaca (utara).** Agen masuk lewat bukaan 6 m, berdiri melingkar di disk (rapat berdiri), dengan meja direksi, tujuh kursi dan layar video di belakangnya. Partisi kaca buram 2,2 m dengan strip bening setinggi mata: memberi rasa ruang tertutup tetapi agen tetap terlihat.
- **Area Kerja Terbuka (timur).** Disk huddle diapit empat pod di utara/selatan dan dua pod di timur, total 24 kursi kerja. Papan tulis mobile berdiri di ujung timur disk sebagai fokus diskusi. Printer berdiri di dekat jalur masuk.
- **Pantri & Lounge Kopi (barat).** Tiga stool menghadap pulau pantri di tepi barat disk; lemari dapur di belakang pulau dengan lorong barista 3,2 m. Utara dan selatan disk diisi deret meja kafe dan sofa lounge yang menghadap ke disk: tempat obrolan santai.

### Alasan jarak

- Lima pusat zona memakai sumbu kardinal kontrak (center di asal, north/south di Z, east/west di X). Rute radial 16 m (utara/selatan) dan 20 m (timur/barat) cukup panjang untuk animasi jalan terbaca, tetapi masih satu layar.
- Disk 4,6 m menampung grid spawn 5 × 2 berjarak 1,5 m (minimum 3,64 m) dengan sisa ruang untuk melingkar saat berbicara. Center 5,0 m karena juga dilalui agen yang berpindah zona.
- Semua penghalang berjarak ≥ radius + 0,55 + 0,25 dari pusat zona dan ≥ 2,8 m dari garis rute (setengah koridor 2 + radius agen 0,55 + celah 0,25).
- Bagian selatan dan utara dibuat lebih dalam (±26 m) dari bawaan agar meja resepsionis, dinding logo, meja direksi dan layar muat di belakang disk tanpa menyentuh area kumpul.

## Aset, kuantitas dan biaya

| # | ID | Kategori | Wajib | Qty | Ukuran X×Z×Y (m) | Tris/unit | Tris total |
|---|---|---|---|---|---|---|---|
| 1 | glass-partition | structure | ya | 14 | 2,0 × 0,12 × 2,2 | 600 | 8.400 |
| 2 | office-column | structure | ya | 4 | 0,6 × 0,6 × 3,2 | 300 | 1.200 |
| 3 | atrium-tree | hero | ya | 1 | 3,0 × 3,0 × 3,8 | 12.000 | 12.000 |
| 4 | atrium-tribune | hero | ya | 1 | 4,0 × 2,4 × 1,2 | 6.000 | 6.000 |
| 5 | boardroom-table | hero | ya | 1 | 4,8 × 1,4 × 0,75 | 4.000 | 4.000 |
| 6 | video-wall | hero | ya | 1 | 3,2 × 0,4 × 2,0 | 2.500 | 2.500 |
| 7 | reception-desk | hero | ya | 1 | 4,2 × 1,2 × 1,1 | 6.000 | 6.000 |
| 8 | logo-wall | sign | ya | 1 | 5,0 × 0,3 × 2,6 | 1.500 | 1.500 |
| 9 | workstation-pod | furniture | ya | 6 | 3,2 × 2,4 × 1,25 | 7.000 | 42.000 |
| 10 | huddle-whiteboard | furniture | ya | 1 | 2,0 × 0,6 × 1,9 | 1.500 | 1.500 |
| 11 | pantry-island | hero | ya | 1 | 3,2 × 1,2 × 1,05 | 5.000 | 5.000 |
| 12 | pantry-counter | furniture | ya | 1 | 4,0 × 0,65 × 2,2 | 6.000 | 6.000 |
| 13 | bar-stool | detail | ya | 3 | 0,45 × 0,45 × 0,75 | 1.000 | 3.000 |
| 14 | cafe-set | furniture | ya | 4 | 1,6 × 1,6 × 0,8 | 3.500 | 14.000 |
| 15 | lounge-sofa | furniture | ya | 4 | 2,2 × 0,9 × 0,85 | 4.000 | 16.000 |
| 16 | meeting-chair | detail | ya | 7 | 0,6 × 0,6 × 1,0 | 1.800 | 12.600 |
| 17 | wayfinding-totem | sign | ya | 5 | 0,6 × 0,4 × 1,9 | 800 | 4.000 |
| 18 | floor-planter | detail | opsional | 6 | 0,7 × 0,7 × 1,4 | 1.500 | 9.000 |
| 19 | coffee-table | detail | opsional | 2 | 1,0 × 0,6 × 0,4 | 800 | 1.600 |
| 20 | printer-station | detail | opsional | 1 | 0,7 × 0,6 × 1,1 | 1.500 | 1.500 |
| | **Total** | | | **69** | | | **157.800** |

Anggaran map 200.000 tris (plafon rencana 157.812 termasuk lantai). Sisa sekitar 42 ribu untuk teks signage dan lantai prosedural. Batas tris per jenis disetel menurut jumlah instans: aset yang diulang banyak (partisi ×14, kursi ×7, pod ×6) dibuat ringan per unit; landmark tunggal (pohon) boleh paling detail. Tekstur ≤ 2048 px untuk hero, 512 sampai 1024 px untuk detail kecil; GLB total ≤ 16 MB.

Aset yang dipakai ulang lintas zona: `lounge-sofa` (lobi dan lounge), `floor-planter` (atrium, ruang rapat, lobi), `wayfinding-totem` (lima zona).

## Aturan clearance

- Radius agen 0,55 m, celah antarobjek 0,25 m, koridor rute bersih 4 m, jarak spawn 1,5 m (kontrak; karakter MPFB setinggi 1,8 m masih masuk radius ini, ukur ulang setelah build).
- Celah tersempit terencana: pulau pantri ke stool 0,27 m (stool sengaja menempel ke overhang meja), antarpanel partisi 0,30 m (dibaca sebagai sambungan mullion, bukan celah lewat).
- Margin tepi objek ke tepi disk (minimum 0,80): center 0,88 (tribun), north 1,30 (meja direksi), south 1,10 (meja kopi), east 0,90 (papan tulis), west 0,87 (stool).
- Rute radial dan bukaan ruang rapat tidak boleh diisi dekorasi apa pun, termasuk planter tambahan.
- 50 spawn: 10 per zona dalam grid 5 × 2, semua di dalam disk, tidak ada yang tumpang tindih.

## Catatan perakitan Blender

- Teks signage (nama zona di totem, logo di dinding logo, nomor ruang) ditambahkan presisi di Blender, bukan dari Meshy. Totem: "Atrium", "Lobi", "Ruang Rapat", "Area Kerja", "Pantri".
- Partisi kaca: periksa material alpha setelah impor; jika Meshy mengekspor kaca opak, set Alpha Blend dan alpha 0,35 pada slot kaca saja.
- Pod kerja dan set kafe adalah satu objek logis (kursi ikut di dalamnya). Periksa setiap kaki kursi menyentuh lantai.
- Stool menghadap pulau (yaw 270); sisi depan pulau (+Z lokal, overhang) menghadap stool dan kamera.
- Tribun adalah perabot duduk statis setinggi 1,2 m, bukan tangga antartingkat; navigasi memperlakukannya sebagai penghalang penuh.
