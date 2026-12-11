# Gerbang kualitas aset

Aset belum selesai sampai rubrik ini terisi di laporan (QA.md di folder run atau di chat) dengan bukti
(path PNG, angka dari inspect.json/report.json). Pisahkan: pemeriksaan otomatis, pengamatan visual, belum diuji.

## Otomatis (`inspect.json`, exit code runner)

- [ ] 0 error: normal terbalik, skala negatif, face luas-nol, geometri lepas, slot material kosong,
      objek bertumpuk identik, dasar tidak di z=0, tris di atas anggaran.
- [ ] Peringatan dijelaskan satu per satu (disengaja atau diperbaiki).
- [ ] Dimensi dalam toleransi 5% dari `META["size"]` (target dari analisis referensi, bukan dari hasil).
- [ ] GLB: tris, jumlah material, ukuran tekstur, ekstensi sesuai rencana.

## Visual (lihat setiap PNG dengan Read)

| Aspek | Pertanyaan | Sumber |
|---|---|---|
| Siluet | Langsung terbaca sebagai objek apa dari front dan side clay? | clay_* |
| Proporsi | Rasio bagian sesuai referensi? Ada bagian terlalu tebal/tipis? | clay_*, beauty_front |
| Detail geometri | Bevel menangkap highlight? Panel line logis? Ada detail di 3 skala? | close_* |
| Topologi | Poligon terkonsentrasi di lengkung, tidak boros di bidang datar? | wire_* |
| Shading | Tidak ada artefak normal, garis gelap, faceting di permukaan halus? | beauty, close_* |
| Material | Bahan dapat dibedakan? Roughness bervariasi? Tidak plastik? | beauty, close_* |
| Kontak | Semua bagian menempel/bertumpu wajar? Tidak melayang/menembus? | close_*, side |
| Ruang fungsi | Celah fungsional masuk akal (cangkir di bawah cerat, pintu bisa buka)? | close_* |
| Tampak belakang/bawah | Tidak kosong/aneh dari sudut lain? | back_three_quarter |
| Bake | Hasil baked setara sumber (tidak ada seam, area hitam, detail hilang)? | baked_* |

Setiap jawaban "tidak": catat temuan, perbaiki skrip, ulangi run (folder `iterN` baru), bandingkan.
Hentikan iterasi hanya bila semua aspek lulus atau sisa temuan dicatat sebagai keterbatasan.

## Status akhir

- `VERIFIED`: semua otomatis lulus, semua visual lulus, GLB diuji di aplikasi.
- `REVIEW REQUIRED`: lulus Blender, belum diuji di aplikasi atau ada temuan minor tercatat.
- `DRAFT`: ada temuan mayor yang belum diperbaiki.
