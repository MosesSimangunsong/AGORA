# Prototipe Dunia AGORA (1 peta, 50 agent)

Tanpa parameter URL, lima persona contoh berjalan santai. Mode **Replay** memasangkan persona dari rekaman engine Python dan memainkan event melalui sutradara yang sama.

## Demo rekaman engine

Dari root repo, jalankan `python -m http.server 8080 --bind 127.0.0.1`, lalu buka:

- [Replay lengkap](http://127.0.0.1:8080/prototypes/world-demo/?replay=1) memutar event sesuai nomor urut dengan 50 persona hasil casting.
- [Langsung ke titik balik](http://127.0.0.1:8080/prototypes/world-demo/?replay=1&focus=turning-point) membuka percakapan dari laporan beserta perubahan skor yang disebabkannya. Panel menampilkan ID event, kutipan dialog, skor, dan hasil akhir.

Kedua mode membaca `/examples/campus-motor-run.json` dari server lokal. Untuk mode 3D perlu koneksi ke CDN Three.js dan dukungan WebGL. Panel teks dan laporan tetap bisa diputar saat 3D tidak tersedia.

## Cara membuka

1. Di VS Code, klik kanan `prototypes/world-demo/index.html`, lalu pilih **Open with Live Server**.
2. Butuh koneksi internet, karena Three.js dimuat dari CDN.

Jangan buka dengan klik dua kali (`file://`). Browser memblokir ES module dari `file://`.

## Struktur

| File | Peran di MVP |
|---|---|
| `src/vocab.js` | Kosakata tetap: zona, peran, label sikap. Dipakai bersama backend |
| `src/world/CampusMap.js` | Komponen peta + perintah `getZonePoint`, `highlightZone`, `clamp`. Menerima template opsional |
| `src/world/MapTemplates.js` | 10 template bertema (label zona, warna, bangunan) |
| `src/world/MapKit.js` | Perkakas bangunan: gedung, rumah, parkir, mobil, pohon, dsb |
| `src/world/createMap.js` | `createMap(mapId)`: ID dari `vocab.js` menjadi objek map |
| `src/agents/Character.js` | Komponen badan karakter + perintah `walkTo`, `faceTo`, `say`, `listen`, `react`, `setStance` |
| `src/agents/AgentRegistry.js` | Casting: memasangkan persona ke badan lewat `agent_id` |
| `src/agents/AmbientWander.js` | Gerak santai dekoratif, tanpa dialog dan tanpa perubahan sikap |
| `src/director/Director.js` | Sutradara: antrean event lalu menerjemahkannya menjadi perintah |
| `src/data/personas.js` | Contoh 50 persona (nanti dikirim backend) |

Komponen tidak menyimpan persona. Persona adalah data yang dipasangkan saat casting.

## Template map

Pilih lewat dropdown **Map** di HUD, lewat URL (`index.html?map=rumah_sakit`), atau dari console: `agora.switchMap('klinik')`.

| ID | Tema |
|---|---|
| `generic` | Tanah kosong (bawaan MVP) |
| `sekolah` | Sekolah |
| `kampus` | Kampus |
| `perkantoran` | Perkantoran |
| `gedung_tinggi` | Gedung tinggi |
| `pusat_belanja` | Pusat perbelanjaan |
| `perumahan` | Kawasan perumahan |
| `permukiman` | Permukiman |
| `rumah_sakit` | Rumah sakit |
| `klinik` | Klinik |
| `pemerintahan` | Pusat pemerintahan |

Semua template memakai 5 zona yang sama (`center`, `north`, `south`, `east`, `west`) dan batas lapangan yang sama, jadi backend tetap hanya mengirim `zone_id` dan agent tidak berpindah saat map diganti. Template hanya mengganti label zona, warna tanah/jalan, dan bangunan di luar lapangan. Untuk menambah template, tambahkan ID di `vocab.js` (`MAP_IDS`) dan definisinya di `MapTemplates.js`.

## Area jalan agent

Agent berjalan di seluruh map (`WALK` di `vocab.js`, 80 x 60), bukan hanya di lapangan 44 x 32 (`WORLD`). Bangunan dan pohon di luar lapangan menjadi rintangan (`map.obstacles`): tujuan jalan dipilih di luar rintangan dan agent didorong keluar jika terdesak. `AmbientWander` memilih tujuan merata di seluruh area.

## Mencoba sutradara dari console browser

Buka DevTools (F12), tab Console, lalu tempel:

```js
agora.director.enqueue({
  sequence_no: 1,
  type: 'ANNOUNCEMENT',
  target_ids: ['agent_01', 'agent_02', 'agent_03'],
  zone_id: 'center',
});
agora.director.enqueue({
  sequence_no: 2,
  type: 'DISCUSSION',
  actor_ids: ['agent_04'],
  target_ids: ['agent_01'],
  zone_id: 'east',
  payload: { dialogue: 'Kampus nyediain shuttle gratis loh.' },
});
agora.director.enqueue({
  sequence_no: 3,
  type: 'STANCE_CHANGE',
  target_ids: ['agent_01'],
  state_patch: { agent_01: { label_before: 'oppose', label_after: 'neutral' } },
});
```

Event dengan `sequence_no` yang sama atau lebih kecil dari sebelumnya akan dilewati (anti duplikat).

## Saat dipindahkan ke frontend MVP

- `vocab.js`, `random.js`, logika `Character.update`, `AmbientWander`, dan `Director` bisa dipakai hampir apa adanya.
- Pembuatan scene, kamera, dan label diganti dengan React Three Fiber + Drei (`OrthographicCamera`, `OrbitControls`, `Html`).
- Untuk 50 agent: geometri dan material sudah dipakai bersama. Ukur FPS dulu sebelum menambah instancing.
