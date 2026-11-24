# Handoff pengembangan engine Python AGORA

Diperbarui 24 November 2026, waktu Asia/Jakarta.

AGORA sudah memiliki engine awal yang menghitung 50 agen selama lima ronde dari profil skenario JSON, menghasilkan percakapan dan perubahan sikap yang dapat ditelusuri, lalu mengekspor rekaman untuk prototipe 3D. Tahap engine sudah di-commit. Arah berikutnya adalah simulasi live: user mengetik prompt lalu langsung melihat agen berinteraksi dan berubah sikap sampai laporan keluar, bukan layar loading. Lihat bagian **Posisi tahap saat ini**, **Arah berikutnya** dan **Panduan presentasi** di bawah.

**Status penting saat diserahterimakan**

| Hal | Kondisi terverifikasi |
| --- | --- |
| Lokasi kode baru | `/Users/tristanto/Documents/ChatGPT/AGORA` |
| Branch kode baru | `feat/python-simulation-engine` |
| Commit engine | `772558f`, engine simulasi Python tahap awal dan replay presentasi. Perapian panel dan replay paralel menyusul pada commit berikutnya di branch yang sama |
| Status pekerjaan baru | Sudah di-commit di branch fitur. Belum di-push ke `origin` |
| Remote salinan kerja | `origin` menunjuk ke `/Users/tristanto/AGORA` |
| Repo yang disebut pengguna | `/Users/tristanto/AGORA`, masih pada branch `dokumen-prd-final` dan commit `9ae662d` |
| Remote repo tersebut | `git@github.com:MosesSimangunsong/AGORA.git` |
| Pengujian backend terbaru | 29 pengujian lulus |

Memindahkan konteks ke chat lain perlu menyertakan dokumen ini dan akses ke salinan kerja di atas. File baru masih perlu ikut disertakan jika pekerjaan dipindahkan melalui arsip atau patch. Patch dari `git diff` saja mencakup file tracked yang berubah dan perlu dilengkapi dengan file untracked.

**Tujuan awal dan acuan produk**

Pengguna meminta pembacaan repo dan PRD pada `main` serta `dokumen-prd-final`, implementasi tahap awal engine simulasi Python untuk kebutuhan presentasi hari itu, kemudian commit. Kedua branch lokal sudah diperiksa. Backend dan frontend starter pada kedua branch sama. Branch PRD final menambahkan spesifikasi dan prototipe visual.

Paket desain berada di `docs/AGORA-3D-MVP/AGORA-3D-MVP/`. Urutan baca untuk melanjutkan adalah `docs/14-DECISIONS-ASSUMPTIONS.md`, `docs/05-SIMULATION-RULESET.md`, `docs/06-AGENTS-PERSONA-MEMORY.md`, `docs/09-API-EVENT-CONTRACTS.md`, dan `docs/12-ROADMAP.md` di dalam paket tersebut. `docs/Konteks.md` merangkum konteks tim. Tautan PRD Claude lama dari starter tidak berhasil diakses dalam sesi sebelumnya. Implementasi memakai paket PRD final lokal.

Target akhir produk mencakup prompt bebas, profil skenario oleh AI, 50 agen, lima ronde, event log, SSE, inspector, Reason Explorer, dan laporan. Tahap yang tersedia saat handoff adalah perhitungan engine dari profil serta pemutaran hasilnya melalui prototipe.

**Yang sudah tersedia**

| Bagian | Perilaku saat ini |
| --- | --- |
| Validasi profil | Memeriksa peran, kepentingan, argumen, referensi dan batas numerik. Mengoreksi jumlah peran menjadi total 50 serta mencatat koreksi |
| Populasi | Membuat 50 ID agen unik, nama fiktif lokal, peran, tampilan, sifat numerik, zona dan pengetahuan awal dari profil serta seed |
| Graf sosial | NetworkX membentuk graf berarah yang terhubung kuat, dengan 3–6 edge keluar per agen |
| Scheduler | Memilih diskusi yang memiliki argumen valid, mengutamakan eksposur baru dan pemerataan giliran, serta membatasi satu percakapan per agen per slot |
| Rumus sikap | Menggunakan ruleset `0.2.0` dengan `K = 40`, pembulatan skor dan batas −100 sampai 100 |
| Bukti perubahan | Setiap `STANCE_CHANGE` menunjuk `DISCUSSION` penyebab dan menyimpan faktor numerik serta skor sebelum dan sesudah |
| Pengetahuan | Argumen tersedia dari profil sesuai ronde rilis dan peran pemegang awal, lalu menyebar lewat diskusi valid |
| Memori | Menyimpan maksimal lima referensi event per agen |
| Rekaman | Menghasilkan event berurutan dengan schema `1.1` dan snapshot lengkap pada ronde 0–5 |
| Replay Python | Memulihkan state dari checkpoint ke ronde tujuan, termasuk skor, zona, pengetahuan dan memori |
| Laporan | Menghitung distribusi, perubahan sejak awal, pengaruh teratribusi dan hingga tiga sorotan perubahan berdasarkan event |
| CLI | Menjalankan profil pilihan dan seed, menampilkan laporan, serta menyimpan JSON secara atomik. `--dialog` menampilkan seluruh percakapan, `--agent <nama atau id>` menampilkan riwayat satu agen beserta alasan setiap perubahan |
| Engine live | `iter_simulate(profile, seed, write_dialogue=None)` menghasilkan event satu per satu begitu dicatat dan mengembalikan rekaman lengkap di akhir. `simulate` memakainya dan hasilnya identik. Siap dipakai task latar dan SSE |
| Hook dialog AI | `write_dialogue(context) -> str \| None` menulis kalimat diskusi. Konteks berisi salinan pembicara, pendengar, argumen, dan hanya argumen yang sudah diketahui pembicara. Hook tidak memengaruhi jadwal maupun skor. Gagal, kosong, atau lebih dari 280 karakter memakai kalimat cadangan dengan `LLM_FALLBACK` beralasan `WRITER_ERROR`, `WRITER_SKIPPED` atau `WRITER_INVALID` |
| Demo satu perintah | `npm run demo` menyalakan server di port 8765 dan membuka browser. Halaman awal berisi pilihan skenario (semua JSON di `backend/examples/`). User tidak memilih seed: setiap run memakai seed acak yang ditulis ke alamat halaman agar Putar ulang mengulang run yang sama, sesuai PRD yang menyimpan seed per run tanpa menampilkannya di layar input. `?seed=` tetap bisa dipakai untuk demo dan pengujian. Port yang sudah dipakai menghasilkan pesan jelas |
| Stream live | `GET /api/demo/stream?profile=&seed=` mengirim `run` (profil + 50 agen dari `casting`), satu `sim` per event dengan `id` = `sequence_no`, lalu `done` (laporan). Sambung ulang memakai `Last-Event-ID`. Viewer memutar per ronde begitu event ronde itu tiba, dengan label Live |
| Penjelasan | `explain(recording, event_id)` untuk Reason Explorer dan `agent_history(recording, agent_id)` untuk inspector, di `backend/app/explain.py` |
| Viewer presentasi | Memasangkan 50 persona ke prototipe 3D dan memainkan rekaman lengkap atau cuplikan titik balik. Diskusi satu ronde diputar paralel di 6 jalur. Kartu AGORA berisi pertanyaan, strip 5 ronde, bar distribusi sikap yang bergeser saat ada perpindahan kategori, feed 4 percakapan terbaru dengan kutipan dan chip perubahan skor (kuning jika pindah kategori), serta hasil akhir setelah replay selesai |

Tanpa penulis dialog, kalimat dibuat dari ringkasan argumen dengan empat variasi pembuka per gaya bicara (formal atau informal), termasuk pembuka yang menyebut peran pembicara. Variasi dipilih dengan hash stabil, bukan PRNG engine, sehingga jadwal dan skor tidak berubah. Rekaman seed 42 kini memuat 25 kalimat unik dari 66 diskusi. Rekaman mencatat `dialogue_source = fallback` dan event `LLM_FALLBACK` dengan alasan `OFFLINE_MODE`. Penulis dialog AI sungguhan (OpenAI) belum dibuat; hook-nya sudah tersedia.

Profil contoh larangan motor dipilih dari PRD untuk presentasi. Distribusi nama, sifat agen, bobot zona, pembentukan graf dan kebijakan pemilihan diskusi merupakan pilihan implementasi awal. Detailnya tersedia di kode dan pengujian untuk ditinjau oleh tim.

**Hasil demo yang dapat direproduksi**

Profil masukan berada di `backend/examples/campus-motor.json`. Rekaman hasilnya berada di `examples/campus-motor-run.json` dengan seed `42`.

| Ronde | Setuju | Netral | Menolak | Diskusi | Skor berubah | Pindah kategori |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 4 | 19 | 27 | 0 | 0 | 0 |
| 1 | 4 | 18 | 28 | 16 | 11 | 1 |
| 2 | 4 | 18 | 28 | 15 | 12 | 0 |
| 3 | 4 | 18 | 28 | 13 | 8 | 0 |
| 4 | 4 | 18 | 28 | 11 | 9 | 0 |
| 5 | 4 | 18 | 28 | 11 | 8 | 0 |

Totalnya 66 diskusi dan 48 perubahan skor. Satu perubahan melewati ambang kategori. Pada ronde 1, Nanda berbicara kepada Bayu tentang ongkos perjalanan. Skor Bayu berubah dari −20, netral, ke −21, menolak. Percakapan tercatat sebagai `evt_0040` dan perubahan sebagai `evt_0041`.

Laporan memuat tiga sorotan. Dua sorotan lain menunjukkan perubahan skor dalam kategori yang sama. Jumlah sorotan perlu dibaca bersama `stance_switch_count`.

Label berasal dari skor dengan ambang support mulai 21, neutral dari −20 sampai 20, dan oppose sampai −21. Profil dan seed yang sama menghasilkan state serta interaksi yang sama. ID run dan waktu pencatatan dibuat per eksekusi.

**Cara menjalankan dari salinan kerja**

Masuk ke root yang berisi kode baru.

```sh
cd /Users/tristanto/Documents/ChatGPT/AGORA
```

Di mesin baru, siapkan dependensi melalui `npm run setup`. Mesin pengembangan saat ini sudah memiliki `backend/.venv` dan `frontend/node_modules`. Backend memakai Python 3.12 dan NetworkX yang telah ditambahkan ke `backend/pyproject.toml` serta `backend/uv.lock`.

Hitung ulang di terminal.

```sh
npm run demo:engine -- --seed 42
```

Lihat seluruh percakapan atau riwayat satu agen.

```sh
npm run demo:engine -- --seed 42 --dialog
npm run demo:engine -- --seed 42 --agent Bayu
```

Simpan rekaman untuk viewer.

```sh
npm run demo:engine -- --seed 42 --output ../examples/campus-motor-run.json
```

Perintah npm menjalankan Python dari direktori `backend`, sehingga path relatif untuk `--profile` dan `--output` dihitung dari sana. Profil lain dapat diberikan dengan `--profile`.

Jalankan server presentasi.

```sh
npm run demo:replay
```

Buka [cuplikan titik balik](http://127.0.0.1:8765/demo) atau [replay lengkap](http://127.0.0.1:8765/prototypes/world-demo/?replay=1). Server masih terdeteksi mendengarkan port 8765 saat handoff dibuat. Periksa kembali prosesnya pada sesi berikutnya sebelum menyalakan server tambahan.

Viewer mengambil JSON rekaman. Mengubah parameter CLI tanpa mengekspor ulang file mempertahankan rekaman yang sebelumnya dimuat viewer. Tampilan 3D membutuhkan CDN Three.js dan WebGL. Viewer juga menyediakan tampilan teks jika renderer gagal dimuat.

**Peta kode untuk ChatGPT berikutnya**

Semua path pada tabel berikut relatif terhadap root salinan kerja.

| File | Tanggung jawab |
| --- | --- |
| `backend/app/population.py` | `validate_profile`, `generate_population`, `stance_label` dan kosakata populasi |
| `backend/app/engine.py` | `simulate` dan `iter_simulate`, hook `write_dialogue`, dialog cadangan, graf, scheduler, rumus dan pencatatan run |
| `backend/app/replay.py` | Penerapan event, rilis argumen, memori dan `replay(recording, from_round=0, through_round=5)` |
| `backend/app/report.py` | Metrik dari snapshot dan event serta laporan akhir |
| `backend/app/demo.py` | CLI, laporan terminal, `--dialog`, `--agent` dan penulisan JSON atomik |
| `backend/app/explain.py` | `explain` dan `agent_history` dari rekaman tersimpan |
| `backend/app/live.py` | Daftar profil contoh dan generator SSE `stream_run` |
| `backend/app/serve.py` | Peluncur `npm run demo` |
| `backend/examples/campus-medicine.json` | Profil contoh 2 dari PRD: obat resep di kampus |
| `backend/app/main.py` | FastAPI, endpoint penyajian demo dan endpoint starter |
| `backend/app/simulation.py` | Engine hello world yang masih digunakan WebSocket starter |
| `backend/tests/` | Pengujian populasi, engine dan laporan |
| `prototypes/world-demo/src/start.js` | Memuat rekaman, menyusun casting dan mengatur replay |
| `prototypes/world-demo/src/main.js` | Memulai scene 3D dari daftar persona |
| `prototypes/world-demo/src/director/Director.js` | Menerjemahkan event menjadi animasi dan menunggu tiap klip selesai |
| `frontend/src/` | Frontend React starter yang masih memakai transport WebSocket lama |

Keluaran `simulate` berupa dictionary dengan `profile`, `agents`, `edges`, `events`, `snapshots`, `metrics`, `report`, seed, versi dan metadata run. Casting memakai `agent_id`, `display_name`, `role_label`, `appearance`, `zone_id`, `stance_score` dan `stance_label`. Peta menentukan koordinat dari zona.

Untuk graf, edge `listener → speaker` menyimpan kepercayaan pendengar terhadap pembicara. Rumus memakai trust tersebut bersama kekuatan argumen, pengaruh pembicara, persuadability dan confidence pendengar, serta relevansi kepentingan.

Replay perlu memakai profil tersimpan untuk menjalankan rilis argumen di batas ronde, termasuk ronde tanpa diskusi. Terapkan event berurutan setelah snapshot yang dipilih. Faktor perhitungan tersedia di `payload.influence_factors`, dan `state_patch` menyimpan perubahan skor pada `STANCE_CHANGE`.

**Bukti pengujian dan batas verifikasi**

Jalankan pengujian dari root.

```sh
uv run --directory backend python -m unittest discover -s tests -v
npm run build
git diff --check
```

Kedua puluh sembilan pengujian backend lulus. Pengujian mencakup stream SSE demo (header, seluruh event, laporan, sambung ulang), casting live yang sama dengan rekaman, semua profil contoh bisa dijalankan, aliran event `iter_simulate`, hook dialog yang tidak mengubah skor atau state, fallback jujur saat penulis gagal, variasi dialog cadangan, `explain`, `agent_history`, validasi profil, populasi, determinisme, graf, pembagian slot, pembatasan pengaruh berulang, eksposur argumen, perhitungan delta, bukti perubahan, replay dari seluruh 21 kombinasi checkpoint, kecocokan fixture dengan engine, dan deteksi rekaman terpotong.

Build frontend berhasil pada sesi implementasi sebelumnya dan mengeluarkan peringatan bundle lebih besar dari 500 kB. Browser juga sudah memperlihatkan cuplikan Nanda–Bayu selesai, perubahan kategori Bayu, dan distribusi akhir. Replay penuh selama seluruh durasi, target FPS dengan 50 agen, serta eksekusi Windows masih memerlukan verifikasi.

Di sandbox sebelumnya, akses cache uv default dibatasi. CLI berhasil dijalankan dengan `UV_CACHE_DIR=/private/tmp/agora-engine-uv-cache`. Tes juga dapat dijalankan langsung dengan interpreter `backend/.venv/bin/python` pada mesin Mac ini. Sesuaikan dengan izin lingkungan yang aktif.

**Pekerjaan yang masih terbuka**

| Pekerjaan | Kondisi saat handoff |
| --- | --- |
| Commit tahap engine | Selesai di branch `feat/python-simulation-engine` bersama dokumen ini |
| Penyampaian ke repo utama | Kode berada di salinan workspace. Branch fitur belum tersedia di `/Users/tristanto/AGORA` |
| Penyempurnaan cuplikan | Selesai. `STANCE_CHANGE` ditampilkan bersama kutipan diskusi penyebab, dan status akhir memuat kedua ID event |
| Status fallback pada replay penuh | Selesai di kode. `LLM_FALLBACK` tampil di baris terpisah `#dialogue-source`. Replay penuh di browser yang terlihat masih perlu ditonton sampai akhir |
| Prompt bebas dan profil AI | Engine menerima profil JSON. Pipeline prompt, penanganan topik sensitif dan builder AI masih perlu dibuat |
| Kontrak runtime | Validasi memakai fungsi Python. Model Pydantic untuk profil, event dan respons API masih perlu disusun |
| Penyimpanan | State run dihitung dalam memori dan diekspor ke JSON. SQLite, SQLAlchemy, Alembic dan transaksi event bersama state masih perlu dibuat |
| API run dan SSE | REST `/api/v1`, task latar, stream dan reconnect masih perlu dibuat |
| Integrasi React | `npm run dev` membuka pengalaman starter melalui `/ws/simulation`. Pengalaman engine baru tersedia pada viewer demo terpisah |
| Investigasi pada UI | Inspector lengkap, Reason Explorer interaktif, timeline dan kontrol playback sesuai PRD masih perlu dibuat |
| LLM selektif | Profil, nama/bio, dialog terpilih dan laporan AI masih perlu diintegrasikan dengan budget panggilan |

**Urutan kelanjutan yang diusulkan**

Langkah 1–4 selesai pada 24 November 2026. Lanjutkan dari langkah 5.

1. Baca dokumen ini, lalu periksa `pwd`, branch, `git status`, remote dan diff di salinan kerja. Cocokkan dengan kondisi terkini karena catatan ini adalah snapshot handoff.
2. Rapikan dua hal pada panel replay yang tercatat di atas. Uji cuplikan sampai selesai dan periksa bahwa dialog, event penyebab serta perubahan skor tetap bisa dibaca.
3. Jalankan pengujian backend, build frontend dan pemeriksaan diff. Sertakan file untracked engine, tes, profil, fixture, viewer dan handoff ketika menyiapkan commit. Pengujian fixture membandingkan hasil semantik dengan engine.
4. Selesaikan commit pada branch fitur sesuai permintaan awal. Periksa tujuan remote sebelum memindahkan branch karena `origin` salinan kerja menunjuk ke repo lokal. Akses tulis di luar workspace mengikuti izin lingkungan yang tersedia.
5. Lanjutkan integrasi produk dengan kontrak Pydantic dan penyimpanan run, kemudian endpoint run dan SSE. Frontend React dapat memakai kontrak yang sama dengan fixture saat integrasi berjalan.
6. Tambahkan alur prompt dan profil AI, lalu inspector, Reason Explorer dan timeline. Pertahankan perhitungan skor di engine serta jejak penyebab pada setiap perubahan.

Untuk presentasi dari kondisi sekarang, cuplikan pada `/demo` dan laporan CLI sudah menunjukkan rantai profil, diskusi, perubahan skor dan laporan. Pengembangan MVP lengkap mengikuti pekerjaan terbuka di atas.

**Posisi tahap saat ini**

| Tahap | Isi | Status |
| --- | --- | --- |
| 0. PRD final v1.1 | Spesifikasi, keputusan tim, roadmap, prototipe dunia | Selesai, commit `9ae662d` |
| **1. Engine offline** | Profil JSON → 50 agen → 5 ronde → event, snapshot, laporan. Rekaman diputar di prototipe 3D | **Selesai, posisi sekarang** |
| 2. Engine live | Engine mengirim event per ronde lewat SSE, frontend memutarnya langsung | Belum dimulai |
| 3. Prompt ke profil AI | Prompt bebas, aturan topik sensitif, profil oleh AI, layar konfirmasi | Belum dimulai |
| 4. Investigasi | Inspector, Reason Explorer, opinion timeline, event feed, laporan | Belum dimulai |
| 5. LLM selektif | Nama/bio, dialog terpilih, laporan AI dengan budget sekitar 30 panggilan per run | Belum dimulai |

Durasi yang perlu dibedakan saat menjelaskan:

| Bagian | Durasi |
| --- | --- |
| Engine menghitung 50 agen × 5 ronde | sekitar 0,1 detik |
| Replay penuh di 3D, 66 diskusi diputar 6 jalur paralel per ronde | sekitar 3,5–4 menit (terukur 29 diskusi pada detik ke-91 sebelum gelembung dialog diperpanjang menjadi 3–6,5 detik), sesuai target PRD 3–5 menit |
| Cuplikan titik balik Nanda → Bayu | sekitar 20 detik |

Sebelum perubahan paralel, replay penuh memutar diskusi satu per satu dan memakan sekitar 10–12 menit. Dengan 4 jalur terukur sekitar 5,5–6 menit, sehingga dipakai 6 jalur. Paralel aman karena scheduler engine menjamin satu percakapan per agen per slot, dan rekaman campus-motor memakai satu slot per ronde. Jumlah jalur diatur oleh `PARALLEL_LANES` di `prototypes/world-demo/src/start.js`.

**Arah berikutnya: simulasi live yang terlihat**

Target tim adalah pengalaman seperti acuan "microfish AI" yang disebut pengguna: user mengetik prompt, lalu langsung menonton agen bertemu, berbicara, saling memengaruhi dan berubah sikap secara real-time sampai laporan keluar. Proses menunggu ikut divisualisasikan, tidak berupa teks "loading simulation". Arah ini sejalan dengan PRD (FR live via SSE, kecepatan 1x) dan menjadi tahap 2–3 di atas.

Rancangan yang disarankan, memakai yang sudah ada:

1. **Engine sebagai generator.** Ubah loop ronde di `backend/app/engine.py` agar menghasilkan event per slot (`yield`) selain mengembalikan rekaman utuh. Rumus, seed dan bukti event tidak berubah, sehingga pengujian determinisme tetap berlaku. Rekaman akhir tetap sama dengan hasil `simulate`.
2. **SSE.** Endpoint `GET /api/v1/simulations/{id}/stream` mengirim event yang sudah tersimpan, dengan reconnect berdasarkan `sequence_no` atau `Last-Event-ID` (09-API-EVENT-CONTRACTS).
3. **Player yang sama untuk live dan replay.** `start.js` sudah menyusun event menjadi rantai diskusi → perubahan sikap dan memutarnya per ronde. Untuk live, sumber event diganti dari `fetch` JSON menjadi `EventSource`, lalu rantai diputar saat event penyebab dan akibatnya sudah tiba. Director tetap satu-satunya penerjemah event ke animasi.
4. **Fase tunggu yang hidup.** Saat AI menyusun profil dan persona, dunia sudah tampil: agen muncul satu per satu sesuai peran yang diumumkan, zona menyala, dan pengumuman keputusan diperagakan sebagai event `ANNOUNCEMENT`. Setiap visual yang menyatakan isi simulasi wajib berasal dari event asli. Gerak ambient boleh dekoratif.
5. **Tempo.** Engine jauh lebih cepat dari animasi. Latensi utama berasal dari panggilan AI untuk dialog. Antrekan event, putar di 1x, dan jangan buang event (04-SYSTEM-ARCHITECTURE, Live vs tontonan).

Catatan lingkup: model AGORA adalah sikap terhadap satu pertanyaan keputusan. Prompt berupa kejadian, misalnya "bagaimana jika ada korban meninggal di mal", perlu diubah AI menjadi pertanyaan yang bisa disikapi, misalnya "Perlukah pemeriksaan keamanan wajib di pintu masuk mal?". Simulasi kepanikan, evakuasi atau rumor (`RUMOR`, `REACTION`) berada di P1 dan memperluas PRD. Catat sebagai keputusan tim di `14-DECISIONS-ASSUMPTIONS.md` sebelum dikerjakan. Map tetap generik sesuai D-02.

**Panduan presentasi tahap engine**

Bingkai sebagai "tahap 1: engine", bukan produk jadi. Alur sekitar 5 menit:

1. **Masalah dan ide** (30 detik). Sulit membayangkan dinamika sosial dari suatu keputusan. AGORA menguji keputusan pada masyarakat sintetis 50 agen.
2. **Profil skenario** (30 detik). Tunjukkan `backend/examples/campus-motor.json`: pertanyaan utama, peran dan dampak, argumen yang beredar. Di tahap 3 profil ini dibuat AI dari prompt bebas.
3. **Engine berjalan** (1 menit). Jalankan `npm run demo:engine -- --seed 42`. Tabel per ronde keluar dalam sekejap. Jalankan ulang untuk menunjukkan hasil yang sama persis.
4. **Titik balik di 3D** (1 menit). Buka `http://127.0.0.1:8765/demo`. Nanda berbicara kepada Bayu tentang ongkos (`evt_0040`), skor Bayu −20 → −21, Netral → Menolak (`evt_0041`). Di kartu, chip kuning muncul di bawah kutipan dan bar distribusi bergeser. Tekankan bahwa angka berasal dari engine, sedangkan 3D hanya memperagakan.
5. **Suasana keseluruhan** (opsional, 30–60 detik). Klik "Putar ulang" untuk memperlihatkan beberapa percakapan paralel. Feed di kartu memastikan dialog yang terlewat di 3D tetap terbaca. Replay penuh sekitar 3,5–4 menit.
6. **Rencana berikutnya** (1 menit). Tabel tahap 2–5 di atas, dengan target pengalaman live dari prompt sampai laporan.

Kalimat kunci: "Engine menghitung simulasi dalam sekitar 0,1 detik dan setiap perubahan sikap tercatat bersama percakapan penyebabnya. Yang kalian lihat di 3D adalah tontonan dari catatan itu. Tahap berikutnya membuat tontonan ini berjalan live begitu user mengetik prompt."

Persiapan sebelum presentasi: jalankan `npm run demo:replay`, buka kedua URL sekali agar Three.js dari CDN sudah termuat, dan siapkan terminal di root repo. Tampilan 3D membutuhkan internet untuk CDN Three.js. Jika gagal, viewer menampilkan rekaman dalam bentuk teks.

**Prompt siap tempel untuk sesi lanjutan**

```text
Lanjutkan pekerjaan AGORA dari handoff yang ada.

Gunakan workspace /Users/tristanto/Documents/ChatGPT/AGORA.
Baca docs/HANDOFF-ENGINE.md, lalu verifikasi branch, git status, remote dan diff.
Tahap engine offline sudah di-commit di feat/python-simulation-engine.

Lanjutkan ke tahap 2: engine live. Ubah engine agar menghasilkan event per slot,
siapkan kontrak Pydantic, penyimpanan run dan endpoint SSE, lalu sambungkan
player di prototipe ke EventSource dengan player yang sama untuk live dan replay.
Ikuti bagian "Arah berikutnya" di handoff.

Pakai PRD final v1.1 sebagai acuan produk. Pertahankan aturan skor, determinisme
dan bukti event. Laporkan hasil aktual, hash commit dan sisa integrasi MVP.
```

Jika sesi berikutnya bekerja di lingkungan berbeda, berikan dokumen ini bersama isi salinan repo yang mencakup file baru. Penerus dapat mengubah path workspace dalam prompt sesuai lokasi yang benar.
