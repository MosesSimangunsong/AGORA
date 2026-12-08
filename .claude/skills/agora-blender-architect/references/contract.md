# Kontrak map v1

Root data assets/maps/<slug>/. Contoh rumah sakit menjadi rumah-sakit. plan.py membuat manifest.json bila belum ada dan memperbarui meshy.md. check_plan.py menghasilkan planned.json dari dimensi rancangan. build.py menulis folder run unik. Simpan raw/<id>.glb untuk tiap jenis. Satu file berisi satu objek logis statis, boleh beberapa mesh terkait. Gunakan GLB 2.0 mandiri dengan gambar tertanam. Hindari rig, animasi, kamera, lampu dan ekstensi yang memerlukan decoder tambahan.

Satu unit satu meter. size = [panjang lokal X, lebar/kedalaman lokal Z, tinggi Y] sebelum yaw. glTF/Three Y ke atas, depan +Z. Blender Z ke atas, depan −Y. Posisi Blender (x,−z,0) menjadi Three (x,0,z). Utara −Z. frontCorrection memutar sumber tegak terhadap sumbu atas sebelum penyesuaian dimensi. yaw memutar instans sesudah normalisasi, derajat positif menurut tangan kanan. Periksa arah secara visual. Bake transform sumber ke mesh lokal, gunakan pivot bersama dasar-tengah dan pertahankan pose penempatan instans. Jika rasio koreksi antar sumbu melebihi 1,15, sesuaikan model atau target. Periksa distorsi kecil juga.

Contoh entri assets dalam manifest yang dibuat plan.py:

```json
{"id":"bench","category":"furniture","brief":"two-seat teal waiting bench with oak legs","size":[2,0.7,0.9],"triangles":3500,"required":true,"file":"raw/bench.glb","frontCorrection":0,"placements":[{"zone":"east","x":20,"z":7,"yaw":180}]}
```

ID huruf kecil ASCII lalu angka, huruf, tanda hubung atau garis bawah. Setiap placement memakai koordinat absolut. zone menyatakan fungsi terdekat. Pastikan objek benar-benar mendukung zona itu. Periksa label dan angka positif terbatas. walk memakai setengah lebar/kedalaman. Lima ID tetap center di asal, north/south pada sumbu Z dan east/west pada X. Radius disk minimal menampung grid 5×2. Nama manusia ada di label. Default 60×48 m, 10 titik per zona, jarak 1,5 m, radius agen 0,55 m, celah objek 0,25 m, koridor bersih 4 m. Ini asumsi desain simulasi. Ukur radius karakter aktual dan tambah bila perlu. Rute radial menghubungkan semua zona melalui center. Jaga pintu dan garis pandang tetap terbuka.

Helper mendukung lantai datar tunggal pada tinggi nol. Gunakan potongan dinding terpisah di sisi pintu. Gabungkan dekorasi meja dengan prop induk setelah memeriksa kontak. Untuk tangga, tingkat, gantungan atau jalan berbelok, perluas model support, rute dan validasinya sebelum menerima desain. Jangan menumpuk lantai lain. AABB konservatif dapat menolak bentuk cekung atau miring. Pecah menjadi bagian terverifikasi atau tambahkan OBB dan uji ulang, tanpa menghapus penghalang dari navigasi.

map.json memakai walk, zones.{id}.{center:[x,z],radius,label}, plaza, obstacles berupa poly. NavGrid melakukan ekspansi radius sendiri. bounds memakai min/max XYZ Three. spawns berisi zone dan position XYZ. waypoints berisi garis [x,z] dan lebar per cabang. planned.json adalah estimasi. Pakai map.json hasil build untuk runtime.
