# Asset Viewer

Halaman statis untuk melihat map dan orang dari folder `assets/` tanpa menjalankan backend atau frontend MVP.

## Cara membuka

1. Buka folder **repo (`agora/`)** di VS Code (bukan subfolder), supaya jalur `../../assets` terbaca.
2. Klik kanan `prototypes/asset-viewer/index.html`, lalu **Open with Live Server**.
3. Butuh koneksi internet (Three.js dari CDN, sama seperti `world-demo`). Jangan buka dengan klik dua kali (`file://`).

Pertama kali memuat agak lama karena `map.glb` sekitar 17 MB.

## Isi

- Map dari `assets/map/<id>/map.glb` + `map.json`.
- Orang dari `assets/person/personN/person.glb` (sekarang `person1` Budi dan `person2` Sari).
- Mode jalan-jalan: keduanya berjalan acak dan menghindari rumah, pagar, sungai, dan pohon dari `map.json`.
  Belum ada animasi kaki (model belum punya rig), jadi tampak meluncur.
- Drag untuk memutar, klik kanan untuk menggeser, scroll untuk zoom.

## Menambah map atau orang

Tambah entri di `MAPS` atau `PEOPLE` pada bagian atas `main.js` setelah file barunya ada di `assets/`.
