# Prototipe Dunia AGORA (1 peta, 5 agent)

Prototipe statis untuk mencoba komponen peta dan karakter sebelum dipindahkan ke frontend MVP. Agent hanya berjalan santai (gerak ambient), belum menerima event dari backend.

## Cara membuka

1. Di VS Code, klik kanan `prototypes/world-demo/index.html`, lalu pilih **Open with Live Server**.
2. Butuh koneksi internet, karena Three.js dimuat dari CDN.

Jangan buka dengan klik dua kali (`file://`). Browser memblokir ES module dari `file://`.

## Struktur

| File | Peran di MVP |
|---|---|
| `src/vocab.js` | Kosakata tetap: zona, peran, label sikap. Dipakai bersama backend |
| `src/world/CampusMap.js` | Komponen peta + perintah `getZonePoint`, `highlightZone`, `clamp` |
| `src/agents/Character.js` | Komponen badan karakter + perintah `walkTo`, `faceTo`, `say`, `listen`, `react`, `setStance` |
| `src/agents/AgentRegistry.js` | Casting: memasangkan persona ke badan lewat `agent_id` |
| `src/agents/AmbientWander.js` | Gerak santai dekoratif, tanpa dialog dan tanpa perubahan sikap |
| `src/director/Director.js` | Sutradara: antrean event lalu menerjemahkannya menjadi perintah |
| `src/data/personas.js` | Contoh 5 persona (nanti dikirim backend) |

Komponen tidak menyimpan persona. Persona adalah data yang dipasangkan saat casting.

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
