# Blueprint map sekolah — SMP Negeri 1 AGORA

Gambar berskala: [blueprint.svg](blueprint.svg) (pratinjau [blueprint.png](blueprint.png)); koordinat dari
[planned.json](planned.json) (hasil `check_plan.py "sekolah"`, lulus). Manifest: [manifest.json](manifest.json).
Semua aset dibangun prosedural di Blender (src/assets.py, bkit + bkit.arch) — tidak ada aset Meshy.

## Identitas
Sekolah negeri Indonesia era 1980-an yang terawat: deret kelas berselasar dengan atap emper genteng, kolom
putih berkaki hijau, dinding krem berlis hijau, jendela kaca bertralis + roster, lapangan upacara dengan
tiang bendera merah putih, gerbang bata ekspos berpapan nama hijau-emas, kantin tiga kios, ruang guru.
Palet: plester #EFE6CF, hijau sekolah #3F6B58/#2F5D4A, genteng #B5562F, bata #A44B32, keramik #E4E1DA,
jati #A8743F, beton #A9A59C. Bangunan cutaway (ruang tanpa atap) agar interior terbaca dari kamera atas.

## Ukuran & sumbu
Walk 66 x 56 m (halfWidth 33, halfDepth 28), satu lantai datar z=0. Utara = -Z. Kamera default [60,52,60]
(tenggara). Fasad utama menghadap selatan/timur agar terbaca dari kamera itu.

## Zona (pengalaman berjalan & alasan jarak)
| Zona | Pusat (x,z) | r | Fungsi |
|---|---|---|---|
| center | (0,0) | 5,0 | Lapangan Upacara: lapangan beton hijau 14x11 m bergaris + penanda barisan; tiang bendera 9 m di sudut timur laut. Radius 5 m memberi ruang apel 10 agen + lingkar bicara. |
| north | (0,-12) | 4,6 | Selasar Kelas: halaman keramik di depan 4 kelas (VII-A..VIII-B). Tepi disk 5,6 m dari badan kelas (minimal 5,4) supaya agen berdiri di depan pintu tanpa tertutup atap emper. |
| south | (0,17) | 4,6 | Gerbang & Lobi: jalur paving merah dari gerbang; pos satpam menghadap jalur masuk, bangku tunggu, pot pengapit. Gerbang 6,5 m dari disk agar siluet papan nama bebas. |
| east | (18,0) | 4,6 | Kantin: patio keramik dengan medalion cincin terakota menandai titik kumpul; 5 meja panjang mengelilingi disk; kios di utara (6,5 m) agar antrean tidak menabrak meja. |
| west | (-18,0) | 4,6 | Ruang Guru: teras ruang guru menghadap timur 6,5 m dari disk; mading, bangku, pot, bedeng apotek hidup di selatan. |

Rute radial 4 m (paving merah) dari pusat ke tiap zona kosong total; semua penghalang >= 2,8 m dari sumbu rute,
>= r+0,8 m dari pusat disk, dan berjarak >= 0,25 m antar AABB. 50 spawn (grid 5x2, jarak 1,5 m) di dalam disk.

## Aset (ukuran X x Z x Y m, tris per instans dari mesh terukur + cadangan 5 %)
| ID | Kategori | Status | Qty | Ukuran | Tris/inst | Tris total |
|---|---|---|---|---|---|---|
| ruang-kelas | structure | wajib | 4 | 10.4 x 10 x 4.28 | 18690 | 74760 |
| ruang-guru | hero | wajib | 1 | 12.4 x 7.8 x 4.28 | 16710 | 16710 |
| kantin | hero | wajib | 1 | 13 x 5.35 x 4.335 | 7840 | 7840 |
| meja-kantin | furniture | wajib | 5 | 2.2 x 1.52 x 0.91 | 770 | 3850 |
| wastafel | detail | wajib | 1 | 2.04 x 0.64 x 2 | 1630 | 1630 |
| tempat-sampah | detail | opsional | 3 | 1.3 x 0.437 x 1.02 | 890 | 2670 |
| gerbang | hero | wajib | 1 | 9.06 x 3 x 5.31 | 5330 | 5330 |
| pagar | structure | wajib | 8 | 6.08 x 0.938 x 2 | 2520 | 20160 |
| pos-satpam | structure | wajib | 1 | 3.1 x 2.74 x 3.4 | 3970 | 3970 |
| tiang-bendera | hero | wajib | 1 | 3.374 x 3 x 8.96 | 2480 | 2480 |
| pohon-ketapang | detail | wajib | 6 | 5.775 x 5.583 x 5.2 | 3370 | 20220 |
| lampu-taman | detail | wajib | 8 | 0.32 x 0.32 x 3.74 | 320 | 2560 |
| bangku-taman | furniture | wajib | 7 | 1.8 x 0.5 x 0.82 | 420 | 2940 |
| mading | sign | wajib | 1 | 2.7 x 0.767 x 2.379 | 1160 | 1160 |
| ring-basket | detail | opsional | 1 | 1.8 x 1.602 x 3.65 | 860 | 860 |
| pot-tanaman | detail | opsional | 6 | 0.86 x 0.916 x 1.149 | 700 | 4200 |
| parkir-sepeda | furniture | opsional | 1 | 5.4 x 2.791 x 2.524 | 3780 | 3780 |
| bedeng-tanaman | detail | opsional | 3 | 3 x 1.259 x 0.95 | 990 | 2970 |

Plafon aset 178.090 tris (check_plan 178.102 termasuk lantai helper). Hasil aktual setelah polish:
171.086 tris (termasuk lantai prosedural dan 8 teks nama kelas) dari anggaran 200.000.

## Aturan clearance
Agen r 0,55 m, celah objek 0,25 m, koridor 4 m, spawn 1,5 m (contract.md). Agen tidak masuk bangunan: badan
kelas/ruang guru/kantin/pos adalah penghalang AABB; aktivitas di selasar, lapangan, lobi, patio, teras.

## Cara membangun ulang
`BLENDER=".../blender.exe" bash assets/maps/sekolah/src/run_pipeline.sh` (export_raw -> make_manifest ->
lint_layout -> check_plan -> plan.py -> make_blueprint -> build.py --scan -> build.py -> polish.py -> qc_raw).
Catatan: `modeling.md` dibuat otomatis oleh plan.py versi terbaru (perubahan sesi lain) dan menyebut skrip
per aset `src/<id>.py`; untuk map ini builder setara ada di `src/assets.py` (fungsi per ID) dan diterbitkan ke
`raw/<id>.glb` oleh `src/export_raw.py --only <id>`. `meshy.md` hanya cadangan.
