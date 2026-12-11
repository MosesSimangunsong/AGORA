# Memasang pipeline map AGORA

Ekstrak ZIP **di root AGORA**, sejajar dengan frontend dan backend. Gabungkan folder .claude yang sudah ada. Jika menyalin manual, tampilkan folder tersembunyi. Pastikan .claude/commands/map.md langsung berada di root proyek melalui jalur tersebut. Hindari .claude/.claude. Cadangkan file bernama sama sebelum menggantinya.

Siapkan Claude Code, Python 3.10+, Blender 4.3 dengan Cycles dan glTF, serta dependensi frontend AGORA. Gunakan Node 24 untuk pemeriksaan NavGrid. Pastikan python, blender dan node bisa dipanggil di terminal. Di Windows gunakan path lengkap blender.exe bila perlu. Buka sesi Claude Code dari root AGORA.

1. Ketik `/map rumah sakit`. Claude membuat assets/maps/rumah-sakit/ berisi blueprint.md, blueprint.svg, manifest.json, planned.json, meshy.md dan raw/.
2. Tinjau blueprint. Jalur utama: minta Claude membangun aset dari modeling.md dengan skill blender-3d-artist (skrip src/<id>.py, hasil otomatis ke raw/<id>.glb lewat --publish). Fallback hanya atas permintaan: salin satu prompt dari meshy.md per aset ke Meshy. Gunakan gaya, referensi visual dan pengaturan tekstur yang sama. Unduh GLB bertekstur, ubah nama sesuai manifest dan letakkan langsung di raw/. Satu file bisa dipakai berulang. Hindari ekstensi ganda.
3. Ketik `/build-map rumah sakit`. Lengkapi kekurangan yang dilaporkan lalu jalankan ulang. Jika menyetujui placeholder untuk prototipe, sebutkan asetnya. Ganti dengan GLB asli sebelum persetujuan final.
4. Periksa run terbaru yang berhasil melalui path OUTPUT dan QA.md. Tinjau top.png, entry.png, reverse.png, scene.blend, map.glb, map.json, inventory.json dan report.json. Periksa juga tema di aplikasi. Simpan pasangan model dan metadata dari run yang sama.
5. Untuk revisi, jelaskan perubahan pada Claude. Minta sinkronisasi blueprint, manifest dan prompt. Jalankan build ulang. Setiap run memiliki folder sendiri.

Command mengarahkan Claude melakukan kurasi, inspeksi dan perubahan frontend pada repo aktif. Skrip membantu perakitan dan pemeriksaan terukur. Unduhan Meshy, keputusan artistik serta pengujian gerak di browser memerlukan tahapan tersendiri. Tidak memerlukan API key Meshy untuk menjalankan helper.
