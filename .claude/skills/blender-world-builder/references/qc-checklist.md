# Checklist QC visual wajib

`agora-blender-architect/references/quality.md` sudah mendefinisikan gerbang kualitas resmi (geometri,
material, komposisi, anggaran, integrasi). Checklist ini adalah versi operasional-cepat yang dibaca
SETIAP kali sebuah render PNG dihasilkan (aset tunggal lewat `run_asset.py` ATAU map lewat `build.py`),
sebelum menyatakan tahap manapun selesai.

## Aturan dasar

Exit code 0 dan file PNG ada **bukan bukti kualitas**. Buka gambarnya (tool baca gambar), lihat dengan
mata, lalu jawab tiap pertanyaan di bawah secara eksplisit di laporan — bukan diam-diam diasumsikan lolos.

## Pertanyaan wajib per render

1. **Identitas dalam 3 detik** — kalau screenshot ini ditunjukkan tanpa label, apakah kategorinya
   tertebak (sekolah vs kantor vs rumah sakit)? Kalau tidak, siluet/material/signage kurang khas.
2. **Kosong atau hidup?** — ada area yang terasa hampa (dinding polos luas tanpa jendela/detail/prop)?
   Tambahkan detail sekunder (lihat `modular-catalog.md`) sebelum lanjut, jangan biarkan "nanti saja".
3. **Proporsi** — bandingkan tinggi pintu (~2-2.2 m), tinggi langit-langit (~2.8-4 m tergantung kategori),
   lebar koridor terhadap ukuran manusia/agen (radius 0.55 m per contract.md). Sesuatu yang terlihat
   seperti maket mainan (semua terlalu kecil/besar rata) gagal di sini.
4. **Material plastik/flat?** — permukaan matte seragam tanpa variasi micro (lihat `mats.pbr()` param
   `rough_var`/`bump`/`dirt`/`edge_wear`) biasanya terlihat seperti render default engine, bukan bahan
   nyata. Preset (`mats.preset()`) sudah menyertakan variasi — kalau override manual ke warna polos tanpa
   alasan, itu regresi kualitas.
4. **Pencahayaan masuk akal?** — ada sisi yang benar-benar hitam (no fill light) atau over-expose? Untuk
   aset tunggal, `render.studio()` sudah menangani ini secara default — kalau dioverride custom `lights()`,
   cek tetap ada fill + shadow kontak (quality.md: "cahaya utama lembut, fill netral, bayangan kontak").
5. **Geometri bersih** — buka render `wire` dan `clay`: cari n-gon aneh, muka terbalik (gunakan Face
   Orientation di sesi interaktif bila meragukan), vertex ganda, potongan boolean yang tidak rapi
   (tepi zig-zag, lubang tidak simetris pada objek yang seharusnya simetris).
6. **Kontak lantai** — kaki furnitur/kolom benar-benar menyentuh z=0 (atau lantai modul), bukan melayang
   atau menembus. Untuk komponen majemuk, periksa tiap kaki/komponen terpisah (quality.md menegaskan ini).
7. **Detail sekunder ada** — signage/label terbaca, variasi warna/material terkendali antar instans
   sejenis, bukan satu warna polos untuk 50 kursi yang identik persis.

## Saat ragu

Perbaiki lalu render ulang. Mengulang satu render (hitungan detik-menit untuk aset tunggal lewat
`run_asset.py`) jauh lebih murah daripada melanjutkan map dengan modul cacat yang baru ketahuan di
tahap integrasi. Catat di laporan: apa yang diperiksa, apa yang ditemukan, apa yang diperbaiki, hasil
setelah iterasi — bukan sekadar "sudah bagus".

## Untuk level map penuh (bukan aset tunggal)

Tambahan dari `quality.md` tahap integrasi: buka `top.png`, `entry.png`, `reverse.png` — tulis temuan
PER SUDUT (bukan satu kesimpulan umum untuk ketiganya), verifikasi GLB hasil impor ulang, dan jangan
klaim VERIFIED tanpa pemeriksaan browser nyata sesuai `quality.md` bagian "Integrasi repo".
