# Validasi Mission 01 — blender-world-builder

Eksperimen kecil untuk membuktikan `bkit.arch` (dipakai oleh skill `blender-world-builder`) bisa
menghasilkan geometri arsitektur nyata lewat Blender headless, bukan dokumentasi tanpa bukti jalan.

`classroom_wall/classroom_wall.py` — modul dinding kelas: dinding dengan jendela+pintu berlubang
(boolean+kusen), lantai, dua kolom berkepala, signage teks. Jalankan:

```sh
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
  --python-exit-code 1 -P ".claude/skills/blender-3d-artist/scripts/run_asset.py" -- \
  "assets/blender/_validation/classroom_wall/classroom_wall.py" \
  --out "assets/blender/_validation/classroom_wall/out"
```

Hasil ada di `classroom_wall/out/`: `ClassroomWall.blend`, `renders/sheet.png` (contact sheet beauty/
clay/wire), `inspect.json`, `report.json`. Status `report.json` adalah `CHECK_VISUAL`/`FAIL` berdasarkan
pemeriksaan otomatis `inspect.py` (dimensi vs META, mesh errors) — ini BUKAN pengganti pemeriksaan visual
manusia terhadap `renders/sheet.png`, hanya pelengkap. Baca `../../.claude/skills/blender-world-builder/
references/qc-checklist.md` untuk kriteria penilaian render.

Ini adalah folder eksperimen/validasi, bukan aset produksi map. Jangan referensikan dari manifest map
manapun.
