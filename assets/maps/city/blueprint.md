# Blueprint map city — Kota AGORA (pusat kota)

Gambar berskala: [blueprint.svg](blueprint.svg) (pratinjau [blueprint.png](blueprint.png)); koordinat dari
[planned.json](planned.json) (hasil `check_plan.py "city"`, lulus). Manifest: [manifest.json](manifest.json).
Semua aset dibangun prosedural di Blender (src/assets.py, bkit + bkit.arch) — tidak ada aset Meshy.

## Identitas
Pusat kota Indonesia mengikuti pola alun-alun Jawa: alun-alun berpaving andesit dengan mata angin dan Tugu
Kota putih berpuncak emas; Balai Kota kolonial bermenara jam di utara; deret enam ruko 2-4 lantai berwarna
(krem, salmon, toska, biru muda, putih) berkanopi dan berpapan nama di timur; taman kota dengan pendopo joglo
dan pohon trembesi di barat; halte TransAGORA, angkot, dan Bank AGORA di selatan; Menara AGORA (kaca tirai,
36 m) di timur laut, apartemen 6 lantai di barat laut, kantor pos kolonial di barat daya, parkir di tenggara.
Detail kota: jalan aspal bermarka, zebra cross di tiap sumbu rute, garis henti, kotak kuning bus, kansteen
hitam-putih, kisi saluran air, lampu PJU, lampu lalu lintas bertimer, rambu nama jalan + rambu penyeberangan,
pohon glodokan tiang, mobil/taksi/angkot berpelat nomor, deret motor, gerobak bakso, meja kafe berpayung.

## Ukuran & sumbu
Walk 72 x 64 m (halfWidth 36, halfDepth 32), satu lantai datar y=0 (marka cat 2 cm). Utara = -Z. Jalan:
Jl. Sudirman (timur, x 8,5..15) dan Jl. Diponegoro (barat, x -15..-8,5) sepanjang map, Jl. Merdeka (z 5,5..12)
menghubungkan keduanya di selatan alun-alun. Lajur 3,25 m, lalu lintas lajur kiri (mobil parkir mengikuti).
Kamera default [60,52,60] (tenggara): bangunan rendah di depan (parkir, bank 2 lantai, halte), tinggi di belakang.

## Zona (pengalaman berjalan & alasan jarak)
| Zona | Pusat (x,z) | r | Fungsi |
|---|---|---|---|
| center | (0,0) | 5,0 | Alun-alun Kota: mata angin di titik kumpul, tugu di sudut barat laut (6,8 m dari pusat), bangku & pot di tepi. |
| north | (0,-14) | 4,6 | Pelataran Balai Kota: cincin batu di depan serambi; balai kota 5,5 m dari tepi disk agar serambi terbaca. |
| south | (0,17,5) | 4,0 | Halte & Bank: pelataran selatan Jl. Merdeka (menyeberang lewat zebra); halte di tepi disk, bank 4,9 m di belakang. Radius 4,0 (≥ minimum kontrak 3,64) agar halte muat di trotoar. |
| east | (21,0) | 4,6 | Jalan Ruko & Kafe: promenade terakota 11 m antara Jl. Sudirman dan deret ruko (6,3 m dari pusat disk). |
| west | (-21,0) | 4,6 | Taman Kota: setapak & rumput; pendopo 5,9 m di barat disk, trembesi di utara/selatan. |

Jarak pusat→zona 14–21 m (setara kantor 16–20 m yang lulus 5 ronde). Rute radial bersih 5,6 m; semua
penghalang ≥ 2,8 m dari sumbu rute, ≥ r + 0,8 m dari pusat disk, celah ≥ 0,25 m antar AABB. Lorong pejalan
utama ≥ 2,5 m (meja kafe 2,6–3,0 m, ruko–meja 2,8 m, trembesi–pendopo 2,6 m). Mobil parkir di tepi jalan
menyisakan ≥ 4 m badan jalan. 50 spawn (grid 5x2, jarak 1,5 m) di dalam disk.

## Aset (ukuran X x Z x Y m, tris per instans dari mesh terukur + cadangan 5 %)
| ID | Kategori | Status | Qty | Ukuran | Tris/inst | Tris total |
|---|---|---|---|---|---|---|
| balai-kota | hero | wajib | 1 | 16 x 12.006 x 17.45 | 10830 | 10830 |
| menara-kantor | hero | wajib | 1 | 14.4 x 17 x 37.1 | 4940 | 4940 |
| apartemen | structure | wajib | 1 | 14.33 x 11.97 x 21.8 | 3910 | 3910 |
| kantor-pos | structure | wajib | 1 | 14.3 x 10.05 x 8.5 | 4020 | 4020 |
| gedung-bank | structure | wajib | 1 | 14.12 x 9.32 x 10.4 | 3550 | 3550 |
| ruko-a | structure | wajib | 1 | 5.1 x 8.841 x 12.9 | 3760 | 3760 |
| ruko-b | structure | wajib | 1 | 5.1 x 8.841 x 9.4 | 2890 | 2890 |
| ruko-c | structure | wajib | 1 | 5.1 x 8.841 x 16.4 | 4470 | 4470 |
| ruko-d | structure | wajib | 1 | 5.1 x 8.841 x 12.9 | 3780 | 3780 |
| ruko-e | structure | wajib | 1 | 5.1 x 8.841 x 12.9 | 3850 | 3850 |
| ruko-f | structure | wajib | 1 | 5.1 x 8.841 x 9.4 | 3260 | 3260 |
| pendopo | hero | wajib | 1 | 8.5 x 8.75 x 7.9 | 3560 | 3560 |
| tugu-kota | hero | wajib | 1 | 2.2 x 2.2 x 13.039 | 2050 | 2050 |
| halte-bus | structure | wajib | 1 | 4.5 x 2.008 x 2.92 | 1770 | 1770 |
| lampu-jalan | detail | wajib | 15 | 0.4 x 1.85 x 8.02 | 250 | 3750 |
| lampu-lalulintas | detail | wajib | 4 | 0.485 x 0.64 x 3.8 | 710 | 2840 |
| rambu-jalan | sign | wajib | 3 | 1.52 x 1.34 x 3.48 | 2450 | 7350 |
| bangku-kota | furniture | wajib | 9 | 1.8 x 0.53 x 0.85 | 610 | 5490 |
| tempat-sampah | detail | opsional | 4 | 0.98 x 0.466 x 0.98 | 760 | 3040 |
| pohon-glodokan | detail | wajib | 10 | 1.993 x 2.028 x 8.083 | 700 | 7000 |
| pohon-trembesi | detail | wajib | 2 | 6.992 x 6.919 x 5.955 | 1400 | 2800 |
| pot-bunga | detail | opsional | 4 | 1.6 x 0.6 x 1.004 | 340 | 1360 |
| meja-kafe | furniture | wajib | 4 | 2.2 x 2.2 x 2.46 | 900 | 3600 |
| gerobak-bakso | detail | wajib | 2 | 2.402 x 1.41 x 2.05 | 1490 | 2980 |
| parkir-motor | detail | wajib | 2 | 3.4 x 1.9 x 1.018 | 2120 | 4240 |
| mobil-sedan-putih | detail | wajib | 4 | 1.88 x 4.634 x 1.502 | 1220 | 4880 |
| mobil-sedan-merah | detail | wajib | 3 | 1.88 x 4.634 x 1.502 | 1280 | 3840 |
| mobil-mpv-silver | detail | wajib | 4 | 1.87 x 4.534 x 1.762 | 1200 | 4800 |
| mobil-mpv-hitam | detail | wajib | 3 | 1.87 x 4.534 x 1.762 | 1270 | 3810 |
| taksi | detail | wajib | 1 | 1.88 x 4.634 x 1.672 | 1410 | 1410 |
| angkot | detail | wajib | 1 | 1.635 x 4.032 x 2.172 | 1270 | 1270 |

Plafon aset 121.100 tris. Hasil aktual setelah polish (run-edwdhvdg): 116.083 tris termasuk lantai + marka,
dari anggaran 200.000.

## Aturan clearance
Agen r 0,55 m, celah objek 0,25 m, koridor 4 m, spawn 1,5 m (contract.md). Agen tidak masuk bangunan (badan
bangunan = AABB). Jalan aspal tetap dapat dilalui; zebra cross menandai penyeberangan pada tiap sumbu rute.

## Cara membangun ulang
`BLENDER=".../blender.exe" bash assets/maps/city/src/run_pipeline.sh` (export_raw -> make_manifest ->
lint_layout -> check_plan -> plan.py -> make_blueprint -> build.py --scan -> build.py -> polish.py -> qc_raw).
Builder per ID ada di `src/assets.py` (bukan `src/<id>.py` seperti teks modeling.md), diterbitkan ke
`raw/<id>.glb` oleh `src/export_raw.py --only <id>`. `meshy.md` hanya cadangan.
