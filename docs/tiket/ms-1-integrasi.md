# MS-1: integrasi ekspresi wajah dan gestur karakter

Dokumen ini menjelaskan cara memakai sistem ekspresi dan gestur di aplikasi, dan cara map baru otomatis ikut
standar yang sama. Pembuatan aset di Blender dijelaskan di `assets/blender/character-rig/README.md` (bagian MS-1).

Semua ekspresi dimainkan oleh model 3D itu sendiri: wajah lewat morph target, badan lewat klip tulang. Tidak ada
emoji, emotikon, ikon, atau teks emosi. Gelembung bicara hanya berisi kalimat.

## Gambaran alur

```
pemicu bermakna  --->  react(agentId, {...})  --->  antrean per agen  --->  CharacterModel (tiap frame)
(engine, pertemuan,      expressions.ts              (prioritas)            - mainkan klip G_* sekali
 pilihan pengguna)                                                          - wajah ikut fase gestur
                                                                            - kembali ke klip diam
```

| File | Peran |
|---|---|
| `frontend/src/lib/expressions.ts` | API `react()`, daftar ekspresi dan gestur, prioritas, pemetaan kata emosi ke ekspresi, reaksi perubahan sikap |
| `frontend/src/components/CharacterModel.tsx` | Memainkan gestur (fade masuk 0,3 dtk, keluar 0,45 dtk), lapisan wajah, kedip, rahang saat bicara |
| `frontend/src/components/Persona.tsx` | Pemicu percakapan (pembicara, pendengar, sapaan), pemicu klik pengguna, badan berputar ke sasaran reaksi |
| `frontend/src/lib/director.ts` | Pemicu dari event engine: `AGENT_ACTION`, `STANCE_CHANGE`, `ANNOUNCEMENT` |

## API `react()`

```ts
import { react, PRIORITY } from '../lib/expressions'

// gestur + wajah (wajah mengikuti waktu gestur)
react('p7', { gesture: 'thumbs_up', expression: 'approval', priority: PRIORITY.reaction, source: 'stance:support' })

// wajah saja, ditahan 3 detik lalu kembali
react('p7', { expression: 'sad', hold: 3, source: 'action:mengeluh' })

// menunjuk ke titik dunia [x, z]: badan berputar menghadap titik itu selama gestur
react('p7', { gesture: 'point', target: [12, -4], priority: PRIORITY.user, source: 'ui:tunjuk' })
```

| Field | Arti |
|---|---|
| `gesture` | `surprised`, `thumbs_up`, `wave`, `nod`, `point`, `think`, `confused`, `scratch`, `clap`, `fist_pump`, `sad`, `explain` |
| `expression` | `neutral`, `surprised`, `happy`, `sad`, `confused`, `approval`, `thinking`, `engaged`, `neutral_focus`. Tanpa ini, wajah memakai ekspresi bawaan gestur |
| `hold` | Lama ekspresi ditahan (detik simulasi), dipakai bila tanpa gestur atau ingin lebih lama dari gestur |
| `intensity` | Kekuatan ekspresi 0..1 (bawaan 1) |
| `priority` | `ambient` 1, `conversation` 2, `reaction` 3, `user` 4 |
| `source` | Asal pemicu, wajib, untuk audit (`window.__agora.reactionLog` di mode dev) |
| `target` | Titik `[x, z]` yang dihadapi selama 4 detik |

### Aturan menyela dan kembali ke diam

- Gestur baru menyela gestur yang sedang main bila prioritasnya sama atau lebih tinggi. Peralihan memakai crossfade,
  jadi tidak ada lompatan pose.
- Permintaan yang belum diambil hanya diganti oleh permintaan yang prioritasnya tidak lebih rendah.
- Gestur tidak dimulai saat karakter berjalan. Gestur yang sedang main dibatalkan dengan halus bila karakter mulai
  berjalan.
- Klip gestur dimainkan sekali. Sebelum klip habis, model sudah memudar kembali ke klip diam atau bicara yang sesuai.
  Wajah turun ke suasana dasar dengan pegas (kekakuan 12/dtk), jadi tidak ada wajah yang tertinggal.
- Klip gestur selalu diakhiri pose diam yang sama dengan pose awal.

### Lapisan wajah

Nilai morph dihitung tiap frame dari tiga lapisan. Lapisan di atas menimpa yang di bawah sebesar bobotnya (campuran
linear, bukan dijumlah, jadi senyum dan cemberut tidak menumpuk):

1. Suasana dasar menurut keadaan: bicara = `engaged`, mendengar = `neutral_focus`, berpikir = `thinking`.
2. Ekspresi yang ditahan (`hold`).
3. Ekspresi gestur, dikali selubung waktu dari metadata klip (`attack`, `full`, `release`, `end`) sehingga wajah
   naik, tahan, dan turun bersama badan.

Di atasnya ada kedip alami (tiap 2 sampai 6 detik, 0,16 detik) dan rahang yang bergerak saat bicara.

**LOD wajah**: karakter yang lebih dari 14 m dari kamera mendapat bobot morph tepat 0 (wajahnya tidak terbaca di
layar). Shader three.js melewati morph berbobot 0, jadi 50 wajah tidak membebani GPU. Gestur badan tetap dimainkan.
Hasil ukur (RTX 3060 Laptop, Chromium Playwright, 50 orang, map desa): 27 sampai 32 FPS tanpa atau dengan gestur,
sama dengan model sebelum MS-1 (28 sampai 29 FPS). Tanpa LOD sekitar 24 FPS.

## Pemicu yang sudah terpasang

Tidak ada gestur acak. Setiap reaksi berasal dari salah satu pemicu ini:

| Pemicu | Reaksi |
|---|---|
| Event `DISCUSSION` (pembicara) | Ekspresi dari kata emosi engine (`antusias` = `happy`, `ragu` = `confused`, dst.), gestur dari ekspresi dan sikap: `surprised`, `sad`, `confused`, `fist_pump`/`explain` (senang), `point` (marah atau menolak), selain itu `explain` |
| Event `DISCUSSION` (pendengar) | Pertemuan pertama pasangan itu: `wave` + `happy`. Selanjutnya: `nod` 1,2 detik setelah pembicara mulai, untuk sekitar 65% pendengar (tetap per pasangan, bukan acak tiap putaran) |
| Event `STANCE_CHANGE` | Pindah ke setuju: `thumbs_up` + `approval`. Ke menolak: `confused`. Ke netral: `think`. Label sama tetapi bergeser 0,12 atau lebih: `nod`. Perubahan kecil: tanpa gestur |
| Event `ANNOUNCEMENT` | Agen yang sedang berdiri bebas (tidak bicara, tidak berjalan) bereaksi `surprised`, `think`, atau `nod`, dengan jeda bertahap sampai 0,9 detik agar tidak serempak |
| Event `AGENT_ACTION` | Ekspresi wajah saja dari emosinya, 3 detik |
| Pengguna memilih karakter | `wave` + `happy` (atau wajah `happy` saja bila sedang sibuk) |

Variasi antar karakter: setiap karakter punya tempo, amplitudo, tangan dominan (sekitar 14% kidal), jumlah anggukan,
dan laju lambaian sendiri yang dipanggang di klipnya, jadi dua karakter yang memakai gestur sama tidak tampak kembar.

## Map baru

Tidak ada kode per map. Semua map (desa, `?map=kantor`, `?map=sekolah`, `?map=city`) memakai komponen `Persona` dan
`CharacterModel` yang sama, dan semua karakter `person1..50.glb` membawa klip `G_*` dan morph wajah. Map baru
otomatis mendapat ekspresi dan gestur selama:

- karakternya dirender lewat `Persona`/`CharacterModel` (bukan model statis terpisah), dan
- modelnya dibangun dengan `assets/blender/character-rig/build_characters.py`.

Model yang tidak punya klip `G_*` atau morph wajah tetap tampil: gestur dilewati, wajah tidak berubah, tanpa error.

## Menambah gestur atau ekspresi

1. Ekspresi baru: tambahkan campuran shape key di `EXPRESSIONS` (`expressive.py`) dan nama di tipe `Expression`
   (`expressions.ts`).
2. Gestur baru: tulis fungsi `g_*` di `gestures.py`, daftarkan di `GESTURES`, tambahkan ke `GESTURE_CLIP`.
3. Periksa dengan `gesture_lab.py` (lembar kontak dan close-up tangan), lalu bangun ulang karakter.
4. Jalankan `tests/e2e/expressions.spec.ts`.

## Pengujian

```
cd frontend
node node_modules/@playwright/test/cli.js test tests/e2e/expressions.spec.ts --project=desktop
node node_modules/@playwright/test/cli.js test tests/e2e/expressions-video.spec.ts --project=desktop
```

Hasil gambar dan video tersimpan di `docs/tiket/ms-1-bukti/app/`. Di mode dev, `window.__agora.react(...)` dan
`window.__agora.reactionLog` bisa dipakai dari konsol browser.
