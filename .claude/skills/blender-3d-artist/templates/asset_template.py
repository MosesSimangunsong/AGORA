"""Template aset bkit. Salin ke assets/blender/<kategori>/<nama>/<nama>.py lalu isi.

Jalankan:
    blender -b --factory-startup --python-exit-code 1 \
      -P .claude/skills/blender-3d-artist/scripts/run_asset.py -- path/ke/aset.py --out path/out [--bake 1024]

Isi template ini juga smoke test pustaka: bangku bulat (lathe), dudukan (box ber-bevel + boolean alur),
pijakan (torus), label (teks), kabel (sweep).
"""
import sys
from pathlib import Path

# izinkan import bkit saat dijalankan dari mana saja
for p in Path(__file__).resolve().parents:
    cand = p / ".claude" / "skills" / "blender-3d-artist" / "scripts"
    if cand.exists():
        sys.path.insert(0, str(cand))
        break
    if (p / "scripts" / "bkit").exists():
        sys.path.insert(0, str(p / "scripts"))
        break

from bkit import core, mats, shapes  # noqa: E402

META = {
    "name": "Stool",
    "category": "furniture",
    "size": [0.38, 0.38, 0.66],   # target X, Y, Z (meter) - dicek inspect
    "tris_budget": 12000,
    "texture": 1024,
}

# ---- 1. Parameter desain (semua ukuran di satu tempat -> variasi mudah)
SEAT_R, SEAT_H, HEIGHT = 0.19, 0.045, 0.66
LEG_R = 0.014


def build():
    name = META["name"]
    coll = core.collection(name)
    root = core.empty(name, coll)

    # ---- 2. Material (preset bahan nyata, bukan warna polos)
    wood = mats.preset("wood_oak", f"{name}_Wood")
    steel = mats.preset("steel_satin", f"{name}_Steel", color="#2b2b2b", edge_wear=0.4,
                        wear_color="#8d8d8a")

    # ---- 3. Blockout -> detail: setiap komponen objek sendiri, nama konsisten
    seat = shapes.lathe(f"{name}_Seat", [(0, HEIGHT - SEAT_H), (SEAT_R - 0.01, HEIGHT - SEAT_H),
                                          (SEAT_R, HEIGHT - SEAT_H + 0.008), (SEAT_R, HEIGHT - 0.008),
                                          (SEAT_R - 0.008, HEIGHT), (0, HEIGHT)], 64, coll, wood)
    groove = shapes.slot_cutter(f"{name}_Seat_GrooveCut", (0.5, 0.006, 0.006), (0, 0, HEIGHT), coll=coll)
    shapes.boolean(seat, groove)
    core.parent(seat, root)

    leg = shapes.cylinder(f"{name}_Leg_01", LEG_R, HEIGHT - SEAT_H, 16, coll, steel,
                          loc=(0.13, 0, 0), base=True, bevel=0.002)
    core.parent(leg, root)
    for d in shapes.radial_copies(leg, 3, base_name=f"{name}_Leg")[1:]:
        core.parent(d, root)

    ring = shapes.torus(f"{name}_FootRing", 0.13, 0.008, coll, steel, loc=(0, 0, 0.22))
    core.parent(ring, root)
    label = shapes.text(f"{name}_Label", "AGORA", 0.02, 0.001, coll, steel,
                        loc=(0, 0, HEIGHT + 0.0005))
    core.parent(label, root)
    return root
