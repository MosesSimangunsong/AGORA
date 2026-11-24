# Handoff pengembangan engine Python AGORA

Diperbarui 24 November 2026, waktu Asia/Jakarta.

AGORA sudah memiliki engine awal yang menghitung 50 agen selama lima ronde dari profil skenario JSON, menghasilkan percakapan dan perubahan sikap yang dapat ditelusuri, lalu mengekspor rekaman untuk prototipe 3D. Pengembangan berikutnya perlu merapikan demo dan menyelesaikan commit, kemudian menghubungkan engine ke alur aplikasi sesuai PRD final.

**Status penting saat diserahterimakan**

| Hal | Kondisi terverifikasi |
| --- | --- |
| Lokasi kode baru | `/Users/tristanto/Documents/ChatGPT/AGORA` |
| Branch kode baru | `feat/python-simulation-engine` |
| Commit HEAD | `9ae662d`, dokumen PRD final dan prototipe dunia |
| Status pekerjaan baru | File di working tree, termasuk sejumlah file untracked. Commit engine masih tertunda |
| Remote salinan kerja | `origin` menunjuk ke `/Users/tristanto/AGORA` |
| Repo yang disebut pengguna | `/Users/tristanto/AGORA`, masih pada branch `dokumen-prd-final` dan commit `9ae662d` |
| Remote repo tersebut | `git@github.com:MosesSimangunsong/AGORA.git` |
| Pengujian backend terbaru | 15 pengujian lulus saat handoff dibuat |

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
| CLI | Menjalankan profil pilihan dan seed, menampilkan laporan, serta menyimpan JSON secara atomik |
| Viewer presentasi | Memasangkan 50 persona ke prototipe 3D dan memainkan rekaman lengkap atau cuplikan titik balik |

Dialog memakai template dari argumen dengan gaya formal atau informal. Rekaman mencatat `dialogue_source = fallback` dan event `LLM_FALLBACK` dengan alasan `OFFLINE_MODE`. Engine baru menjalankan nol panggilan AI.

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
| `backend/app/engine.py` | `simulate(profile, seed=42)`, graf, scheduler, rumus dan pencatatan run |
| `backend/app/replay.py` | Penerapan event, rilis argumen, memori dan `replay(recording, from_round=0, through_round=5)` |
| `backend/app/report.py` | Metrik dari snapshot dan event serta laporan akhir |
| `backend/app/demo.py` | CLI, laporan terminal dan penulisan JSON atomik |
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

Kelima belas pengujian backend lulus saat dokumen ini dibuat. Pengujian mencakup validasi profil, populasi, determinisme, graf, pembagian slot, pembatasan pengaruh berulang, eksposur argumen, perhitungan delta, bukti perubahan, replay dari seluruh 21 kombinasi checkpoint, kecocokan fixture dengan engine, dan deteksi rekaman terpotong.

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

1. Baca dokumen ini, lalu periksa `pwd`, branch, `git status`, remote dan diff di salinan kerja. Cocokkan dengan kondisi terkini karena catatan ini adalah snapshot handoff.
2. Rapikan dua hal pada panel replay yang tercatat di atas. Uji cuplikan sampai selesai dan periksa bahwa dialog, event penyebab serta perubahan skor tetap bisa dibaca.
3. Jalankan pengujian backend, build frontend dan pemeriksaan diff. Sertakan file untracked engine, tes, profil, fixture, viewer dan handoff ketika menyiapkan commit. Pengujian fixture membandingkan hasil semantik dengan engine.
4. Selesaikan commit pada branch fitur sesuai permintaan awal. Periksa tujuan remote sebelum memindahkan branch karena `origin` salinan kerja menunjuk ke repo lokal. Akses tulis di luar workspace mengikuti izin lingkungan yang tersedia.
5. Lanjutkan integrasi produk dengan kontrak Pydantic dan penyimpanan run, kemudian endpoint run dan SSE. Frontend React dapat memakai kontrak yang sama dengan fixture saat integrasi berjalan.
6. Tambahkan alur prompt dan profil AI, lalu inspector, Reason Explorer dan timeline. Pertahankan perhitungan skor di engine serta jejak penyebab pada setiap perubahan.

Untuk presentasi dari kondisi sekarang, cuplikan pada `/demo` dan laporan CLI sudah menunjukkan rantai profil, diskusi, perubahan skor dan laporan. Pengembangan MVP lengkap mengikuti pekerjaan terbuka di atas.

**Prompt siap tempel untuk sesi lanjutan**

```text
Lanjutkan pekerjaan AGORA dari handoff yang ada.

Gunakan workspace /Users/tristanto/Documents/ChatGPT/AGORA.
Baca docs/HANDOFF-ENGINE.md, lalu verifikasi branch, git status, remote dan diff.
Branch yang dicatat adalah feat/python-simulation-engine dengan perubahan engine
yang masih belum di-commit pada saat handoff dibuat.

Tujuan awal saya adalah engine simulasi Python tahap awal yang siap presentasi
dan langsung di-commit. Engine, fixture dan viewer awal sudah tersedia.
Mulai dengan merapikan panel replay yang tercatat di handoff, jalankan tes serta
build, kemudian selesaikan commit tahap ini pada branch fitur.
Periksa lokasi repo dan remote sebelum memindahkan branch ke repo utama.

Pakai PRD final v1.1 sebagai acuan produk. Pertahankan aturan skor, determinisme
dan bukti event. Laporkan hasil aktual, hash commit dan sisa integrasi MVP.
```

Jika sesi berikutnya bekerja di lingkungan berbeda, berikan dokumen ini bersama isi salinan repo yang mencakup file baru. Penerus dapat mengubah path workspace dalam prompt sesuai lokasi yang benar.
