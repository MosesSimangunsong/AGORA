# Katalog komponen modular per kategori (20 environment)

Dua kategori pertama (**School**, **City**) punya katalog penuh sebagai pola rujukan. Kategori
sisanya punya kerangka (landmark + material + komponen inti) yang harus dilengkapi dengan cara yang
sama saat kategori itu dikerjakan (di luar cakupan Mission 01). Semua komponen "wajib" di bawah berarti
tanpanya environment tidak terbaca sebagai kategorinya; "opsional" menambah kedalaman tapi boleh dilewati
kalau anggaran tris ketat (catat dampaknya, sesuai contract.md/quality.md).

Setiap entri komponen: gunakan `bkit.arch` untuk struktur (dinding/lantai/atap/kolom/tangga/signage),
`bkit.shapes`+`bkit.mats` untuk furnitur/props kecil, Meshy hanya untuk item organik/dekoratif kompleks
yang ditandai eksplisit "(kandidat Meshy)".

## School (contoh lengkap)

- **Landmark**: gerbang/plang nama sekolah dengan signage (`arch.sign_panel`), lapangan upacara terbuka.
- **Wajib**: ruang kelas (dinding `arch.wall` dgn 2-3 jendela + 1 pintu, meja guru, baris meja+kursi
  siswa — pola grid lewat `shapes.grid_copies`), koridor terbuka/lorong beratap (`arch.pitched_roof` atau
  `arch.flat_roof`), tangga antar lantai (`arch.stair_straight`) bila >1 lantai, papan tulis (panel datar
  + `mats.preset("paint_wall")` warna gelap atau hijau), signage ruang per kelas.
  Palet: dinding krem/putih tulang, trim biru/hijau tua, lantai keramik/semen terang.
- **Opsional**: perpustakaan (rak buku — array `shapes.array_linear` pada unit rak), kantin (meja panjang
  + bangku), lapangan olahraga (garis lapangan sebagai tekstur/decal, tiang gawang/ring basket), pohon
  peneduh (kandidat Meshy jika ingin variasi organik, atau primitif sphere+cylinder bkit untuk versi stilasi).

## City (contoh lengkap)

- **Landmark**: 1 gedung tertinggi/paling mencolok per distrik (menara, gedung pemerintah, tugu).
- **Wajib**: blok bangunan bertingkat (`arch.wall` berulang per lantai + `arch.flat_roof`, jendela berpola
  grid lewat loop, bukan satu jendela besar), jalan + trotoar (bidang datar dengan material aspal/beton
  beda tekstur, marka jalan via `mats.canvas()` decal atau garis boolean tipis), lampu jalan (tiang
  `shapes.cylinder` + kap + `mats.preset("emissive")`), rambu/papan nama jalan (`arch.sign_panel`).
  Palet: variasikan warna fasad per blok (`mats.pbr(color_var=...)`) supaya tidak monoton, material kaca
  untuk gedung modern, beton/bata untuk gedung tua.
- **Opsional**: kendaraan statis parkir (kandidat Meshy untuk variasi model, atau kotak stilasi bkit untuk
  versi low-detail), halte, taman kecil/pocket park, pedestrian crossing, tiang listrik/kabel (`shapes.sweep`).

## Kerangka kategori lain (lengkapi saat dikerjakan)

- **Hospital** — wajib: lobi resepsionis, koridor lebar (clearance 4 m per contract.md) dengan pintu
  kamar berpola, ruang perawatan (tempat tidur + tirai), signage wayfinding warna-kode per departemen,
  tanda palang merah/plus sebagai landmark. Palet: putih/hijau pastel, lantai vinil bersih, aksen biru.
- **Residential (kompleks perumahan)** — wajib: unit rumah berulang dengan variasi fasad terkendali
  (atap pelana `arch.pitched_roof`, warna cat bervariasi), jalan lingkungan, pagar/gerbang depan tiap unit.
- **University Campus** — wajib: gedung fakultas (lebih besar/megah dari sekolah dasar), plaza pusat,
  signage fakultas, bangku taman, pepohonan (kandidat Meshy untuk variasi).
- **Shopping Mall** — wajib: atrium besar dengan skylight (butuh `arch.flat_roof` custom bukaan atap),
  deretan etalase toko (unit modular berulang beda signage per toko), eskalator/tangga.
- **Industrial Area** — wajib: gudang/pabrik (bentang lebar, rangka baja terlihat), tangki/silo
  (`shapes.cylinder` besar), truk bongkar muat (kandidat Meshy), pagar keliling + gerbang keamanan.
- **Airport** — wajib: terminal (bentang sangat lebar, kaca dominan), signage gate bernomor, bangku
  tunggu berbaris, pesawat/garbarata di latar (kandidat Meshy untuk pesawat).
- **Train Station** — wajib: peron dengan garis batas aman, atap kanopi peron (`arch.pitched_roof`
  memanjang), papan jadwal, bangku tunggu, rel (pola stilasi lewat array).
- **Police Station** — wajib: fasad formal/tegas, signage lambang, area tahan sementara (opsional detail
  interior), mobil patroli parkir (kandidat Meshy).
- **Fire Station** — wajib: bay garasi besar (pintu lebar untuk truk), menara latihan (silinder tinggi),
  signage nomor stasiun.
- **Park (taman kota)** — wajib: jalur pejalan berliku, bangku, lampu taman, area rumput vs paving
  jelas, pohon/vegetasi (kandidat Meshy atau stilasi bola+silinder bkit), gazebo/pavilion kecil.
- **Beach** — wajib: transisi pasir-laut (shading/material gradasi), payung pantai (`shapes.lathe` tiang
  + kerucut kain `mats.preset("fabric")`), kursi pantai, dermaga kayu (`arch` papan berjajar).
- **Forest** — wajib: kepadatan pohon tinggi dengan variasi tinggi/skala (kandidat Meshy untuk model
  pohon dasar, lalu `shapes.radial_copies`/instancing untuk kepadatan — jangan model tiap pohon manual),
  jalur setapak sempit, elemen air (sungai kecil) opsional.
- **Mountain** — wajib: medan berkontur (lebih baik dibangun dengan displacement/geometry nodes daripada
  mesh manual — lihat `bkit/gn.py`), jalur pendakian, batu besar berulang (instancing).
- **Construction Site** — wajib: rangka bangunan belum selesai (dinding sebagian, kolom ekspos), pagar
  proyek, alat berat (kandidat Meshy), tumpukan material (bata/pasir — stilasi bkit cukup).
- **Office Building** — wajib: lobi, lantai kerja open-plan (meja berpola grid + partisi rendah), ruang
  rapat berkaca (`mats.preset("glass")`), signage nama perusahaan di lobi.
- **Hotel** — wajib: lobi mewah dengan material lebih premium (marmer/kuningan `mats.preset("brass")`),
  koridor kamar berpola nomor pintu, signage lobi besar sebagai landmark.
- **Restaurant** — wajib: area makan dengan meja+kursi berpola, dapur terbuka/tertutup, signage nama
  restoran sebagai landmark, pencahayaan hangat (bukan studio putih datar).
- **Sports Stadium** — wajib: tribun melingkar/bertingkat (profil lathe/extrude bertahap), lapangan
  tengah, lampu sorot tinggi (tiang + kepala lampu besar) sebagai landmark yang terlihat dari jauh.

## Pola umum untuk semua kategori

1. Tentukan 1 landmark dominan dulu (quality.md: "satu landmark dominan per zona") — baru turunkan
   komponen wajib di sekitarnya.
2. Pisahkan wajib vs opsional secara eksplisit di manifest (kolom `required` sudah ada di contract.md).
3. Signage/identitas tertulis selalu wajib minimal satu per environment (nama tempat) — ini pembeda
   termurah antar kategori yang bentuknya mirip (mis. Office vs University sama-sama gedung kotak).
4. Variasi material terkendali (2-4 varian warna per jenis permukaan) mencegah map terasa seperti
   satu aset dicopy-paste tanpa kehidupan, tanpa membengkakkan jumlah material secara liar.
