"""Bangun aset hospital prosedural -> assets/maps/hospital/raw/<id>.glb + render QC per aset.

blender -b --factory-startup --python-exit-code 1 -P assets/maps/hospital/src/export_raw.py -- \
    --qc E:/tmp/hospital-work/qc [--only id1,id2] [--no-render]

Menulis raw/<id>.glb dan src/raw_summary.json (dimensi Three [X, Z, Y], tris, primitive) yang
dipakai untuk menyinkronkan manifest.json (size & batas tris per jenis).
"""
import json
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bpy  # noqa: E402

import kit  # noqa: E402
from assets import BUILDERS  # noqa: E402
from bkit import core  # noqa: E402

BASE = HERE.parent
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
qc = Path(argv[argv.index("--qc") + 1]) if "--qc" in argv else None
only = argv[argv.index("--only") + 1].split(",") if "--only" in argv else list(BUILDERS)
render = "--no-render" not in argv

summary_path = HERE / "raw_summary.json"
summary = json.loads(summary_path.read_text(encoding="utf8")) if summary_path.exists() else {}


def qc_render(obj, aid):
    sc = kit.render_setup((1000, 700), 32)
    kit.sky_and_sun()
    ground = bpy.data.meshes.new("QC_Ground")
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=60)
    bm.to_mesh(ground)
    bm.free()
    g = bpy.data.objects.new("QC_Ground", ground)
    sc.collection.objects.link(g)
    gm = bpy.data.materials.new("QC_GroundMat")
    gm.use_nodes = True
    b = next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.32, 0.31, 0.29, 1)
    b.inputs["Roughness"].default_value = 0.9
    ground.materials.append(gm)
    d, lo, hi = kit.dims(obj)
    c = [(lo[i] + hi[i]) / 2 for i in range(3)]
    rad = math.sqrt(sum(x * x for x in d)) / 2
    out = []
    views = [("front", (0.55, -1.0, 0.55)), ("back", (-0.6, 1.0, 0.6))]
    if max(d[0], d[1]) > 4:
        views.append(("top", (0.0, -0.35, 1.0)))
        views.append(("low", (0.25, -1.0, 0.18)))
    for name, direction in views:
        p = qc / f"{aid}_{name}.png"
        kit.shoot(p, c, direction, rad * 2.6, lens=40)
        out.append(str(p))
    return out


def main():
    for aid in only:
        t0 = time.time()
        core.reset_scene()
        a = kit.Asset(aid.replace("-", "_"))
        BUILDERS[aid](a)
        obj = kit.finalize(a, aid)
        d, lo, hi = kit.dims(obj)
        tri = kit.tris(obj)
        path = BASE / "raw" / f"{aid}.glb"
        kit.export(obj, str(path))
        mats = [m.name for m in obj.data.materials]
        # ukuran manifest: [X, Z(depth), Y(tinggi)] Three = [x, y, z] Blender
        summary[aid] = dict(size=[round(d[0], 3), round(d[1], 3), round(d[2], 3)], triangles=tri,
                            materials=mats, bytes=path.stat().st_size, zmin=round(lo[2], 4),
                            offset=list(obj["hsp_offset"]))
        print(f"[asset] {aid}: dims={summary[aid]['size']} tris={tri} mats={len(mats)} "
              f"bytes={path.stat().st_size} {time.time() - t0:.1f}s", flush=True)
        if render and qc:
            qc.mkdir(parents=True, exist_ok=True)
            summary[aid]["qc"] = qc_render(obj, aid)
        summary_path.write_text(json.dumps(summary, indent=1) + "\n", encoding="utf8")


main()
