"""Bangun map desa AGORA di Blender lalu ekspor ke frontend/public/models/ (map.glb + map.json).

Cara pakai (Blender 4.2 atau lebih baru):

    python fetch_assets.py                      # sekali saja, unduh aset CC0
    blender --background --python build_all.py  # bangun + ekspor

Variabel lingkungan opsional:
    AGORA_WORKDIR      folder kerja yang berisi ph/ (default: ./work di sebelah skrip ini)
    AGORA_EXPORT_DIR   folder keluaran (default: frontend/public/models di repo)
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
WORK = os.environ.get("AGORA_WORKDIR") or os.path.join(HERE, "work")
OUT = os.environ.get("AGORA_EXPORT_DIR") or os.path.join(REPO, "frontend", "public", "models")
os.makedirs(WORK, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

ns = {"WORKDIR": WORK, "EXPORT_OUT": os.path.join(OUT, "map.glb"), "MAPGEN_DIR": HERE}
ORDER = ["core.py", "library_import.py", "island.py", "buildings.py", "village.py", "library_prep.py", "scatter.py", "export_map.py"]
for name in ORDER:
    path = os.path.join(HERE, name)
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"), ns)

shutil.copy(os.path.join(WORK, "map.json"), os.path.join(OUT, "map.json"))
print("SELESAI: map.glb dan map.json ditulis ke", OUT)
