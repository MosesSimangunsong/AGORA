"""Validasi visual arch.flat_roof / arch.stair_straight / arch.sign_panel sebelum dipakai di map sekolah.

blender -b --factory-startup --python-exit-code 1 -P assets/maps/sekolah/src/arch_check.py -- OUT_DIR
"""
import sys
from pathlib import Path

for p in Path(__file__).resolve().parents:
    cand = p / ".claude" / "skills" / "blender-3d-artist" / "scripts"
    if cand.exists():
        sys.path.insert(0, str(cand))
        break

import bpy  # noqa: E402
from bkit import arch, core, mats, render  # noqa: E402

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=True)
core.reset_scene()
coll = core.collection("Check")
conc = mats.preset("concrete", "Conc", color="#b9b4a8")
paint = mats.preset("paint_wall", "Paint", color="#e9e1cc")
green = mats.preset("plastic_matte", "Green", color="#2f5d4a")
white = mats.preset("paint_wall", "White", color="#f4f1e8")

roof = arch.flat_roof("Roof", 3.0, 2.0, coll, paint, loc=(-3.0, 0, 0), parapet=0.5)
stair = arch.stair_straight("Stair", 1.2, 0.85, coll=coll, mat=conc, loc=(0.5, -0.8, 0))
sign = arch.sign_panel("Sign", "KELAS 7A", 1.2, 0.35, coll, green, white, loc=(3.5, 0, 1.2))
objs = [o for o in bpy.data.objects if o.type == "MESH" and not o.get("bkit_cutter")]
for o in objs:
    core.sync()
    print("OBJ", o.name, [round(v, 3) for v in o.dimensions], "z0", round(min((o.matrix_world @ v.co).z for v in o.data.vertices), 4))
render.setup(samples=48, res=(1100, 700))
render.studio(objs)
render.render_views(objs, str(out), "arch", ["front", "three_quarter", "top"], passes=("beauty", "wire"))
