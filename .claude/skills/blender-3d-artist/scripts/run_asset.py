"""Jalankan pipeline aset lengkap secara headless dan tulis bukti ke satu folder run.

    blender -b --factory-startup --python-exit-code 1 -P run_asset.py -- ASSET.py --out DIR
        [--quality preview|final] [--bake 2048] [--lod] [--no-render] [--views front,three_quarter]
        [--publish path/raw/<id>.glb]   salin GLB LOD0 ke path (mis. raw map) bila inspeksi lulus

Skrip aset (lihat templates/asset_template.py) wajib punya:
    META = {"name": "Espresso", "size": [x, y, z] meter (target), "tris_budget": 60000, "texture": 2048}
    def build() -> bpy.types.Object  # root Empty
Opsional: def lights(objs) untuk lighting khusus, VIEWS = [...].

Keluaran DIR/:
    <name>.blend               sumber (editable, modifier hidup) + versi ter-bake
    inspect.json               laporan kesehatan mesh sumber
    renders/*.png              beauty/clay/wire per sudut + sheet.png (contact sheet)
    textures/*.png             atlas bake (bila --bake)
    <name>.glb, <name>_LOD*.glb
    report.json                ringkasan + glb_summary + status
Exit code 1 bila inspeksi menemukan error atau tris melebihi anggaran.
"""
import importlib.util
import json
import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from bkit import bake, core, export, inspect, lod, render  # noqa: E402


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    o = {"asset": None, "out": None, "quality": "preview", "bake": 0, "lod": False, "render": True,
         "views": None, "publish": None}
    it = iter(argv)
    for a in it:
        if a == "--out":
            o["out"] = next(it)
        elif a == "--quality":
            o["quality"] = next(it)
        elif a == "--bake":
            o["bake"] = int(next(it))
        elif a == "--lod":
            o["lod"] = True
        elif a == "--no-render":
            o["render"] = False
        elif a == "--publish":
            o["publish"] = next(it)
        elif a == "--views":
            o["views"] = next(it).split(",")
        else:
            o["asset"] = a
    if not o["asset"]:
        raise SystemExit("pakai: ... run_asset.py -- ASSET.py --out DIR")
    return o


def load(path):
    spec = importlib.util.spec_from_file_location("asset_mod", path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    spec.loader.exec_module(mod)
    return mod


def main():
    t0 = time.time()
    a = args()
    mod = load(a["asset"])
    meta = dict(getattr(mod, "META", {}))
    name = meta.get("name", "Asset")
    out = os.path.abspath(a["out"] or os.path.join(os.path.dirname(a["asset"]), "out", name))
    os.makedirs(out, exist_ok=True)
    final = a["quality"] == "final"

    core.reset_scene()
    root = mod.build()
    print(f"[build] {time.time() - t0:.1f}s")
    objs = core.asset_meshes(root)
    rep = inspect.report(objs, meta.get("tris_budget"), meta.get("size"))
    inspect.save(rep, os.path.join(out, "inspect.json"))
    print("[inspect]\n" + inspect.summary_text(rep))

    res = (1600, 1200) if final else (960, 720)
    samples = 256 if final else 64
    render.setup(samples=samples, res=res)
    shots = []
    if a["render"]:
        if hasattr(mod, "lights"):
            mod.lights(objs)
        else:
            render.studio(objs, hdri=meta.get("hdri"))
        views = a["views"] or getattr(mod, "VIEWS", None)
        shots += render.render_views(objs, os.path.join(out, "renders"), "src",
                                     views, passes=("beauty",))
        shots += render.render_views(objs, os.path.join(out, "renders"), "src",
                                     ["three_quarter", "side"], passes=("clay", "wire"))

    if a["render"]:
        for label, keys, view in meta.get("closeups", []):
            sel = [o for o in objs if any(k in o.name for k in keys) and not o.hide_render]
            if sel:
                shots += render.render_views(sel, os.path.join(out, "renders"), f"close_{label}", [view],
                                             passes=("beauty",), lens=85.0, margin=1.25)
        print(f"[render] {time.time() - t0:.1f}s sejak mulai")
    glbs = []
    baked_root = None
    if a["bake"]:
        tb = time.time()
        baked_root = bake.bake_asset(root, name, a["bake"], os.path.join(out, "textures"))
        print(f"[bake] {time.time() - tb:.1f}s")
        path = export.export_glb(baked_root, os.path.join(out, f"{name}.glb"))
        glbs.append(export.glb_summary(path))
        if a["lod"]:
            for i, lr in enumerate(lod.make_lods(baked_root)):
                # tekstur LOD diperkecil: 2048 -> 1024 (LOD1) -> 512 (LOD2)
                with export.downscaled_textures(lr, max(256, a["bake"] >> (i + 1))):
                    p = export.export_glb(lr, os.path.join(out, f"{lr.name}.glb"))
                glbs.append(export.glb_summary(p))
                for o in [lr, *core.children_recursive(lr)]:
                    o.hide_render = True
        if a["render"]:
            bobjs = core.asset_meshes(baked_root)
            shots += render.render_views(bobjs, os.path.join(out, "renders"), "baked",
                                         ["three_quarter", "back_three_quarter"], passes=("beauty",))
    if shots:
        render.contact_sheet(shots, os.path.join(out, "renders", "sheet.png"), cols=4, thumb=480)

    if a["publish"] and glbs and not rep["errors"]:
        import shutil
        os.makedirs(os.path.dirname(os.path.abspath(a["publish"])), exist_ok=True)
        shutil.copyfile(glbs[0]["file"], a["publish"])
        print(f"[publish] {a['publish']}")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, f"{name}.blend"), compress=True)
    status = "FAIL" if rep["errors"] else "CHECK_VISUAL"
    summary = {"name": name, "meta": meta, "status": status, "seconds": round(time.time() - t0, 1),
               "blender": bpy.app.version_string, "inspect": {k: rep[k] for k in
                                                              ("objects", "tris_total", "dims", "errors",
                                                               "asset_issues")},
               "renders": shots, "glb": glbs}
    with open(os.path.join(out, "report.json"), "w", encoding="utf8") as f:
        json.dump(summary, f, indent=1, default=str)
    print(f"[done] {status} -> {out}")
    for gsum in glbs:
        print(f"[glb] {os.path.basename(gsum['file'])}: {gsum['bytes'] / 1e6:.2f} MB, {gsum['tris']} tris, "
              f"{gsum['primitives']} prim, materials={gsum['materials']}")
    if rep["errors"]:
        sys.exit(1)


main()
