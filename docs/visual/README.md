# Arah visual AGORA (rencana poles visual)

Dokumen ini mencatat target visual yang disepakati, cara mengukurnya, dan hasil tiap langkah.

## Keputusan

- **27 Nov 2026 (pagi):** coba gaya stylized penuh (karakter Quaternius). Hasil uji: FPS naik, tetapi menurut
  pemilik produk **orangnya lebih jelek** dari karakter MPFB.
- **27 Nov 2026 (siang):** karakter tetap **realistis dari Blender (MPFB)**, tetapi **cara jalannya memakai animasi
  Quaternius** yang dinilai bagus. Klip `Walk` dipindahkan (retarget) ke rangka MPFB, lihat
  `assets/blender/character-rig/README.md`. Uji karakter stylized dihapus.

Aturan yang tetap berlaku:

1. **Aset dari seniman atau rekaman gerak, bukan dari rumus**, bila hasil rumus terlihat kaku.
2. **Satu gaya dalam satu layar.** Karakter realistis berarti map juga diarahkan ke realistis yang hangat, bukan kartun.
3. **Cahaya sore tetap** (`lighting.py` sumber kebenaran).

## Cara mengukur

Alat: `frontend/tests/tools/baseline.mjs <label>` (dev server harus jalan). Mengambil 3 sudut kamera tetap dengan
50 orang dan menulis ke `docs/visual/<label>/`:

| File | Sudut | Untuk menilai |
|---|---|---|
| `overview.jpg` | kamera awal aplikasi | kesan pertama |
| `plaza.jpg` | alun-alun, jarak menengah | kerumunan dan komponen map |
| `closeup-0..3.jpg` | mengikuti satu orang, tiap 0,5 dtk | wajah, baju, cara jalan |
| `fps.txt` | FPS di sudut overview | batas performa |

`frontend/tests/tools/walkcheck.mjs <keluar.png> [nomorModel]` merekam satu orang berjalan dari samping (8 bingkai).

**Skor "enak dilihat":** minimal 5 penilai memberi nilai 1–5 untuk set `before` dan set terbaru, urutan acak tanpa
label. Target **≥ 4,0** dan **≥ 50 FPS**. FPS berubah-ubah antar percobaan, jadi jalankan 2–3 kali dan catat rentangnya.

## Hasil

| Langkah | Set | FPS (50 orang, overview) | Catatan |
|---|---|---|---|
| 0 | `before` | 24–36 | MPFB dengan jalan dari rumus: kaki setengah jongkok, kaku |
| 1 | jalan retarget | (diukur setelah 50 karakter dibangun ulang) | MPFB + jalan Quaternius |

Bug yang ditemukan saat uji: mixer Three.js tidak menulis ulang tulang yang track-nya konstan, sehingga lapisan
tolehan kepala dan condong badan menumpuk dan badan terlipat. Diperbaiki di `CharacterModel.tsx` (`beginLayer`).
