# 3D Visualization & Interaction Design Specification

**Versi:** v1.1 (final MVP) · Prototipe acuan: `prototypes/world-demo/`

## 1. Art direction

**Konsep:** *A Living Society Diorama*. Low-poly, isometrik, mudah dibaca. Mengutamakan **keterbacaan** di atas grafis mewah. 50 karakter harus bisa dikenali sebagai individu.

### Prinsip
1. **Gerak bermakna:** aksi sosial punya event ID.
2. **Sikap sekilas terbaca:** cincin warna + ikon teks.
3. **Komponen reusable:** map dan badan karakter tidak tahu skenario; mereka hanya menjalankan perintah.
4. **Bisa diselidiki:** klik karakter atau event untuk menelusuri ceritanya.
5. **Performa dulu:** geometri dan material dipakai bersama, tanpa fisika.

## 2. Map generik (MVP)

Satu map untuk semua prompt: **lapangan tanah/rumput kosong dengan jalan bersilang**. Pohon dan lampu hanya di luar area jalan kaki.

| Zone ID | Label | Posisi | Kegunaan |
|---|---|---|---|
| `center` | Pusat | Persimpangan tengah | Pengumuman, diskusi publik |
| `north` | Area Utara | Atas | Diskusi |
| `south` | Area Selatan | Bawah | Diskusi |
| `east` | Area Timur | Kanan | Diskusi |
| `west` | Area Barat | Kiri | Diskusi |

- Backend hanya mengirim `zone_id`; **koordinat ditentukan map**.
- Template map lain (kampus, permukiman, pasar) adalah **Later** dan memakai kosakata zona yang sama atau pemetaan zona.

## 3. Komponen dan perintahnya

### Map
| Perintah | Arti |
|---|---|
| `getZonePoint(zoneId)` | Titik acak di dalam zona |
| `randomPoint()` / `randomPointNear(pos, r)` | Titik untuk gerak ambient |
| `clamp(pos)` | Menahan posisi di dalam area |
| `highlightZone(zoneId, ms)` | Menyorot zona (pengumuman) |

### Karakter (badan generik)
| Perintah | Arti |
|---|---|
| `walkTo(point)` | Jalan ke titik, selesai saat sampai |
| `faceTo(position)` | Menghadap posisi |
| `say(text, ms)` | Gelembung kalimat (teks aman) |
| `listen(ms)` | Pose mendengarkan |
| `react(type, ms)` | Animasi singkat |
| `setStance(label)` | Ganti cincin sikap |

Tampilan badan dipilih dari `appearance` persona: `casual`, `formal`, `uniform`, `worker`, `student`. Variasi (kulit, rambut, warna baju) ditentukan dari `agent_id` agar konsisten.

## 4. Kamera

- Ortografis isometrik (elevasi sekitar 35 sampai 45 derajat).
- Orbit/pan/zoom, dibatasi area map; tombol reset.
- Klik event feed → fokus kamera ke agent terkait.
- Tanpa transisi kamera agresif; hormati reduced motion.
- UI teks di luar kanvas WebGL.

## 5. Render states

| State | Visual | Butuh event? |
|---|---|---|
| `IDLE` | Berdiri, bernapas | Tidak |
| `WALK` | Jalan ke titik | Tidak (ambient); Ya jika menuju pertemuan |
| `TALK` | Menghadap lawan, gelembung | **Ya**: DISCUSSION |
| `LISTEN` | Kepala miring | **Ya**: DISCUSSION |
| `REACT` | Lompatan kecil | **Ya**: ANNOUNCEMENT / STANCE_CHANGE |

Idle dan jalan ambient adalah dekorasi. Gelembung, perubahan cincin, dan reaksi **tidak boleh** dibuat browser tanpa event.

## 6. Visual sikap

| Label | Warna | Ikon |
|---|---|---|
| Setuju | Biru | `+` |
| Netral | Abu | `=` |
| Menolak | Merah | `-` |

Warna baju tidak berubah karena sikap. Saat label berubah, cincin beranimasi sekali dan event feed menampilkan `sebelum → sesudah`. Skor angka tampil saat hover atau dipilih.

## 7. Event → visual (P0)

| Event | Perintah sutradara | Penjelasan di UI |
|---|---|---|
| `ANNOUNCEMENT` | `highlightZone("center")`, penerima `react("notice")` | Isi pengumuman + jumlah penerima |
| `DISCUSSION` | Keduanya `walkTo` titik di zona, `faceTo`, pembicara `say(dialog)`, pendengar `listen` | Siapa bicara ke siapa |
| `STANCE_CHANGE` | Target `react("think")` lalu `setStance(label_after)` | Skor dan label lama → baru |
| `LLM_FALLBACK` | Tidak ada animasi | Catatan kecil di log |

### Aturan sutradara
- Event dimainkan berurutan sesuai `sequence_no`; duplikat dilewati.
- Beberapa diskusi boleh bersamaan jika pelakunya berbeda.
- Karakter yang sedang dipakai sutradara tidak digerakkan ambient.
- Durasi klip dibatasi agar antrean tidak macet.
- **Kecepatan 1x saja.** Antrean menumpuk ditandai dengan indikator; tidak ada event yang dibuang.
- Lompat ronde (replay): batalkan animasi berjalan, bangun ulang state dari snapshot.

## 8. Arsitektur frontend

```text
App
├── World (selalu terpasang)
│   ├── GenericMap
│   ├── CharacterActors (50)
│   ├── CameraController
│   └── SelectionHighlight
├── Overlay
│   ├── PromptInput / ProfileConfirm
│   ├── AgentInspector + ReasonExplorer
│   ├── EventFeed / OpinionTimeline / PlaybackBar
│   └── ReportSummary
└── Store (Zustand) + Director + AmbientWander
```

Logika `Character`, `AmbientWander`, `Director`, dan kosakata dari prototipe dipakai ulang; scene, kamera, dan label diganti dengan R3F + Drei (`OrthographicCamera`, `OrbitControls`, `Html`).

## 9. Performance budget

- 50 avatar terlihat bersamaan, target ≥30 FPS di perangkat uji yang dicatat.
- Low-poly, tanpa fisika, bayangan dan cahaya dibatasi.
- Interpolasi posisi di frame loop, bukan re-render React per frame.
- Ukur dulu sebelum menambah instancing atau LOD.

## 10. Visual acceptance tests

- [ ] 50 agent bisa dipilih di satu map.
- [ ] Agent terpilih menampilkan ID dan sikap dari API.
- [ ] DISCUSSION hanya menggerakkan peserta event.
- [ ] STANCE_CHANGE mengubah cincin sesuai state tersimpan.
- [ ] Lompat ronde mereset animasi dan menampilkan state historis yang benar.
- [ ] Agent idle tidak menampilkan dialog palsu.
- [ ] Tanpa WebGL, event feed dan timeline tetap terbaca.
