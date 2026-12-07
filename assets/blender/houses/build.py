"""Bangun rumah AGORA di Blender, ekspor GLB per rumah, dan tulis daftar penempatannya untuk frontend.

Di Blender yang sedang terbuka (Scripting > Python console):
    exec(open(r"<repo>/assets/blender/houses/build.py", encoding="utf-8").read(),
         {"__file__": r"<repo>/assets/blender/houses/build.py", "__name__": "__main__", "ARGS": ["--only", "timber_house"]})

Headless (bangun + ekspor semua rumah):
    blender -b --factory-startup --python assets/blender/houses/build.py -- --export
    blender -b --factory-startup --python assets/blender/houses/build.py -- --only timber_house --export

Keluaran:
    frontend/public/models/houses/<id>.glb        satu file per rumah, titik asal di tengah denah, pintu menghadap +Z
    frontend/src/components/houses/houses.json    posisi + putaran tiap rumah di map (dibaca komponen Houses)

Hanya collection "AGORA_Houses" yang dihapus dan dibangun ulang; isi scene lain tidak disentuh.
"""
import importlib
import json
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import kit  # noqa: E402
import designs  # noqa: E402

importlib.reload(kit)
importlib.reload(designs)

OUT_DIR = os.path.join(REPO, "frontend", "public", "models", "houses")
MANIFEST = os.path.join(REPO, "frontend", "src", "components", "houses", "houses.json")
COLL = "AGORA_Houses"

# Slot rumah di map (koordinat Three.js, sama dengan map-generator/village.py). Urutan = urutan di village.py.
SLOTS = {
    "timber_house": (-27.0, -19.0),
    "cottage_thatch": (-4.0, -27.0),
    "townhouse_slate": (19.0, -22.0),
    "farmhouse_porch": (-27.0, 18.0),
    "cottage_red": (-13.2, 20.8),  # dipindah 4.7 m dari slot lama, lihat MOVED
}
# Rumah yang dipindah dari slot lamanya (posisi lama di village.py). Slot lama cottage_red (-14, 25.5) terlalu dekat
# sungai: tanah tepi sungai turun 0.5 m di bawah denah dan batu tepi sungai ada di dalam denah. map-generator memakai
# "replaces" untuk memindah rintangan navigasi rumah itu ke posisi baru.
MOVED = {"cottage_red": (-14.0, 25.5)}


def yaw_for(cx, cz):
    """Putaran (radian, sumbu Y Three.js = sumbu Z Blender) agar pintu menghadap pusat alun-alun (0, 0).
    Rumus sama dengan house() di map-generator/buildings.py: a = atan2(tx - cx, (tz - cz))."""
    return math.atan2(-cx, -cz)


def collection():
    coll = bpy.data.collections.get(COLL)
    if coll is None:
        coll = bpy.data.collections.new(COLL)
        bpy.context.scene.collection.children.link(coll)
    for ob in list(coll.objects):
        data = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if data is not None and data.users == 0:
            bpy.data.meshes.remove(data)
    return coll


def triangles(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def build(ids, spread=0.0):
    """Bangun rumah-rumah `ids` di titik asal (atau berjajar sejauh `spread` meter untuk pratinjau)."""
    kit.materials()
    coll = collection()
    infos = {}
    for i, hid in enumerate(ids):
        root = bpy.data.objects.new(f"House_{hid}", None)
        root.empty_display_type = "PLAIN_AXES"
        coll.objects.link(root)
        info = designs.DESIGNS[hid](coll, root)
        root.location = (i * spread, 0, 0)
        tris = sum(triangles(c) for c in root.children)
        info["triangles"] = tris
        infos[hid] = info
        print(f"[houses] {hid}: {tris} segitiga, {len(root.children)} mesh")
    return infos


def shrink_textures(objs):
    """Perkecil tekstur di memori sebelum ekspor (file asli tidak diubah)."""
    used = set()
    for ob in objs:
        for m in ob.data.materials:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image:
                    used.add(n.image)
    for img in used:
        nm = img.name.lower()
        big = any(k in nm for k in ("roof", "slate", "thatch")) and "nor" not in nm  # hanya atap yang 1024 px
        tgt = 512 if "nor" in nm else (1024 if big else 512)
        if max(img.size) > tgt:
            img.scale(tgt, tgt)


def export(hid):
    os.makedirs(OUT_DIR, exist_ok=True)
    root = bpy.data.objects[f"House_{hid}"]
    root.location = (0, 0, 0)
    objs = [c for c in root.children if c.type == "MESH"]
    shrink_textures(objs)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [root, *objs]:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = root
    path = os.path.join(OUT_DIR, f"{hid}.raw.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=True, export_materials="EXPORT", export_cameras=False,
                              export_lights=False, export_extras=False, export_image_format="WEBP",
                              export_image_quality=82)
    print(f"[houses] ekspor {path} ({os.path.getsize(path) / 1048576:.2f} MB)")
    return path


def write_manifest(infos):
    """Gabungkan dengan daftar lama supaya membangun satu rumah tidak menghapus rumah lain dari daftar."""
    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
    old = {}
    if os.path.exists(MANIFEST):
        with open(MANIFEST, encoding="utf-8") as fh:
            old = {h["id"]: h for h in json.load(fh)["houses"]}
    for hid, info in infos.items():
        cx, cz = SLOTS[hid]
        old[hid] = {
            "id": hid,
            "url": f"/models/houses/{hid}.glb",
            "position": [cx, 0.0, cz],
            "rotationY": round(yaw_for(cx, cz), 6),
            "size": [info["W"], info["D"]],
            # kedalaman fondasi batu di bawah tanah (m), untuk tanah yang sedikit miring; dipakai check_map.py
            "foundation": info.get("foundation", 0.0),
            # volume tempat rumah (koordinat lokal Blender: x kanan, y belakang, z atas; pintu di -y), dipakai check_map.py
            "volumes": [[v[0], *[round(x, 3) for x in v[1:]]] for v in info["volumes"]],
            "triangles": info["triangles"],
        }
        if hid in MOVED:
            old[hid]["replaces"] = list(MOVED[hid])
    houses = [old[h] for h in SLOTS if h in old]
    with open(MANIFEST, "w", encoding="utf-8") as fh:
        json.dump({"note": "Dibuat assets/blender/houses/build.py; jangan diedit manual.", "houses": houses}, fh, indent=2)
        fh.write("\n")
    print(f"[houses] daftar ditulis: {MANIFEST} ({len(houses)} rumah)")


def preview_rig():
    """Lampu pratinjau seperti di game (frontend/src/lib/lighting.json: matahari sore + langit). Tidak diekspor."""
    from mathutils import Vector

    path = os.path.join(REPO, "frontend", "src", "lib", "lighting.json")
    with open(path, encoding="utf-8") as fh:
        L = json.load(fh)
    name = "AGORA_HousesPreview"
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(coll)
    for ob in list(coll.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    d = L["sun"]["direction"]  # arah ke matahari, sumbu Three.js
    to_sun = Vector((d[0], -d[2], d[1])).normalized()
    sun = bpy.data.lights.get("PreviewSun") or bpy.data.lights.new("PreviewSun", "SUN")
    sun.color = L["sun"]["color"]
    sun.energy = L["sun"]["strength"]
    sun.angle = math.radians(2.0)
    ob = bpy.data.objects.new("PreviewSun", sun)
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(to_sun)
    coll.objects.link(ob)
    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*L["skyFill"]["color"], 1.0)
    bg.inputs["Strength"].default_value = L["skyFill"]["strength"] * 1.2
    try:
        bpy.context.scene.view_settings.view_transform = "AgX"
    except TypeError:
        pass
    bpy.context.scene.view_settings.exposure = L.get("exposure", 0.0)
    old = bpy.data.objects.get("Light")
    if old is not None:
        old.hide_render = True
        old.hide_set(True)


def main(argv):
    ids = list(designs.DESIGNS)
    if "--only" in argv:
        ids = argv[argv.index("--only") + 1].split(",")
    if "--export" in argv:
        infos = {}
        for hid in ids:
            infos.update(build([hid]))
            export(hid)
        write_manifest(infos)
    else:
        build(ids, spread=16.0 if len(ids) > 1 else 0.0)
        if not bpy.app.background:
            preview_rig()


if __name__ == "__main__":
    args = globals().get("ARGS")
    if args is None:
        args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    main(args)
