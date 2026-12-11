"""Render QC tiap raw/<id>.glb (persis file yang dipakai build.py) + contact sheet.

blender -b --factory-startup --python-exit-code 1 -P assets/maps/hospital/src/qc_raw.py -- OUT_DIR
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bmesh  # noqa: E402
import bpy  # noqa: E402

import kit  # noqa: E402
from bkit import core, render  # noqa: E402

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=True)
man = HERE.parent / "manifest.json"
ids = ([a["id"] for a in json.loads(man.read_text(encoding="utf8"))["assets"]] if man.exists()
       else sorted(p.stem for p in (HERE.parent / "raw").glob("*.glb")))
shots = []
for aid in ids:
    core.reset_scene()
    bpy.ops.import_scene.gltf(filepath=str(HERE.parent / "raw" / f"{aid}.glb"))
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    kit.render_setup((900, 640), 32)
    kit.sky_and_sun()
    me = bpy.data.meshes.new("g")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=60)
    bm.to_mesh(me)
    bm.free()
    g = bpy.data.objects.new("g", me)
    bpy.context.scene.collection.objects.link(g)
    gm = bpy.data.materials.new("gm")
    gm.use_nodes = True
    next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.3, 0.3, 0.28, 1)
    me.materials.append(gm)
    lo, hi = render.bbox(objs)
    c = (lo + hi) / 2
    rad = (hi - lo).length / 2
    p = out / f"{aid}.png"
    kit.shoot(p, c, (0.55, -1.0, 0.6), rad * 2.5, lens=40)
    shots.append(str(p))
render.contact_sheet(shots, str(out / "sheet.png"), cols=5, thumb=480)
print("QC", len(shots), out)
