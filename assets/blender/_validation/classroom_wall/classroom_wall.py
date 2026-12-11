"""Validasi Mission 01: dinding kelas modular (jendela + pintu + signage) dari bkit.arch.

Bukti bahwa bkit/arch.py menghasilkan geometri arsitektur proporsional dan bermaterial,
bukan kotak primitif polos. Jalankan via run_asset.py (lihat README skill blender-world-builder).
"""
import sys
from pathlib import Path

for p in Path(__file__).resolve().parents:
    cand = p / ".claude" / "skills" / "blender-3d-artist" / "scripts"
    if cand.exists():
        sys.path.insert(0, str(cand))
        break

from bkit import arch, core, mats, shapes  # noqa: E402

META = {
    "name": "ClassroomWall",
    "category": "school_module",
    "size": [6.64, 2.2, 3.0],
    "tris_budget": 40000,
    "texture": 1024,
}

WALL_LEN, WALL_H, WALL_T = 6.0, 3.0, 0.2


def build():
    name = META["name"]
    coll = core.collection(name)
    root = core.empty(name, coll)

    wall_mat = mats.preset("paint_wall", f"{name}_WallPaint", color="#e7e2d4")
    glass_mat = mats.preset("glass", f"{name}_Glass")
    frame_mat = mats.preset("painted_metal", f"{name}_FrameMetal", color="#39506b")
    door_mat = mats.preset("wood_walnut", f"{name}_DoorWood")
    floor_mat = mats.preset("concrete", f"{name}_Floor", color="#b7b2a4")
    sign_mat = mats.preset("plastic_matte", f"{name}_SignPanel", color="#1d3a2a")
    sign_text_mat = mats.preset("steel_satin", f"{name}_SignText", color="#f2f2f0")

    wall = arch.wall(
        f"{name}_Wall", WALL_LEN, WALL_H, WALL_T, coll, wall_mat, loc=(0, 0, 0),
        openings=[
            {"x": 1.6, "width": 1.6, "height": 1.4, "sill": 1.0, "frame_mat": frame_mat},
            {"x": 4.6, "width": 1.0, "height": 2.2, "sill": 0.0, "frame_mat": frame_mat},
        ],
    )
    core.parent(wall, root)

    glass = arch.glass_pane(f"{name}_WindowGlass", 1.6, 1.4, coll, glass_mat,
                            loc=(1.6 - WALL_LEN / 2, 0, 1.0 + 1.4 / 2))
    core.parent(glass, root)

    door = arch.door_leaf(f"{name}_Door", 1.0, 2.2, coll, door_mat,
                          loc=(4.6 - WALL_LEN / 2, 0, 1.1))
    core.parent(door, root)

    floor = arch.floor_slab(f"{name}_Floor", WALL_LEN + 1.0, 2.0, coll, floor_mat,
                            loc=(0, 1.1, 0))
    core.parent(floor, root)

    sign = arch.sign_panel(f"{name}_Sign", "RUANG 101", 0.6, 0.18, coll, sign_mat, sign_text_mat,
                           loc=(4.6 - WALL_LEN / 2, -WALL_T / 2 - 0.01, 2.3))  # rot lama (90,0,0) merebahkan papan
    core.parent(sign, root)

    col_a = arch.column(f"{name}_Col_L", 0.12, WALL_H, coll, frame_mat,
                        loc=(-WALL_LEN / 2 - 0.2, 0, 0))
    col_b = arch.column(f"{name}_Col_R", 0.12, WALL_H, coll, frame_mat,
                        loc=(WALL_LEN / 2 + 0.2, 0, 0))
    core.parent(col_a, root)
    core.parent(col_b, root)

    return root


VIEWS = ["front", "three_quarter"]
