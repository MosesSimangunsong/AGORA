"""Polish khusus tema sekolah, dijalankan SESUDAH build.py pada folder run yang sama.

blender -b <run>/scene.blend --factory-startup --python-exit-code 1 -P assets/maps/sekolah/polish.py -- <run>

1. Menggabungkan salinan material/gambar hasil impor per aset (SCH_Plaster.001 -> SCH_Plaster): satu
   material + satu set tekstur per jenis permukaan di map.glb (byte & draw call hemat).
2. Mengganti lantai abu helper dengan SATU mesh datar (puncak z=0, tidak bertumpuk) berisi region:
   paving abu, paving merah jalur utama, selasar & area makan keramik, lapangan upacara (decal garis),
   lapangan basket setengah (decal garis), rumput taman, trotoar + aspal di luar pagar, tepi charcoal.
3. Menulis nama kelas per instans (KELAS VII-A ...) di papan hijau atas pintu (hasil raycast).
4. Ekspor ulang map.glb (JPEG 88), perbarui report.json, render top/entry/reverse + close-up siang hari.
map.json tidak berubah: lantai dan teks tidak menambah penghalang.
"""
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))
import kit  # noqa: E402

run = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
BASE = Path(__file__).resolve().parent
manifest = json.loads((BASE / "manifest.json").read_text(encoding="utf8"))
W, H = manifest["walk"]["halfWidth"], manifest["walk"]["halfDepth"]
rng = np.random.default_rng(11)


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


# ------------------------------------------------------------------ 1. dedupe material
def dedupe_materials():
    base = {}
    for m in bpy.data.materials:
        key = re.sub(r"\.\d{3}$", "", m.name)
        if key.startswith("SCH_") and (key not in base or m.name == key):
            base[key] = bpy.data.materials.get(key) or m
    swapped = 0
    for me in bpy.data.meshes:
        for i, m in enumerate(me.materials):
            if m is None:
                continue
            key = re.sub(r"\.\d{3}$", "", m.name)
            if key in base and base[key] is not m:
                me.materials[i] = base[key]
                swapped += 1
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)
    for im in list(bpy.data.images):
        if im.users == 0:
            bpy.data.images.remove(im)
    return swapped, sorted(base)


# ------------------------------------------------------------------ 2. lantai
def rgb(h):
    return kit.rgb01(h)


def img(name, arr, noncolor=False):
    return kit._image(name, arr.astype(np.float32), noncolor)


def tiled_mat(name, gen, rough, nstr=1.5):
    col, h, tile = gen()
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img(name + "_col", col)
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    if h is not None:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img(name + "_nrm", kit.normal_from_height(h.astype(np.float32), nstr), True)
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = 0.0
    return m, tile


def gen_grass():
    n = 512
    base = rgb("#5E8A3E")
    t = kit.noise(n, 6, 0.12, rng) + kit.noise(n, 1, 0.08, rng) + kit.noise(n, 0, 0.06, rng)
    col = base[None, None, :] * (1 + t[..., None])
    dry = kit.noise(n, 14, 1.0, rng) > 0.55
    col[dry] = col[dry] * 0.7 + rgb("#9A9A55") * 0.3
    return col, kit.noise(n, 0, 1.0, rng), 2.0


def gen_red_paving():
    col, h, tile = kit.gen_paving()
    return col / rgb("#9C978E") * rgb("#A35C43"), h, tile


def gen_asphalt():
    n = 512
    col = rgb("#3B3C3E")[None, None, :] * (1 + kit.noise(n, 0, 0.12, rng)[..., None] + kit.noise(n, 20, 0.05, rng)[..., None])
    return col, kit.noise(n, 0, 1.0, rng), 3.0


def draw(arr, mask, color):
    arr[mask] = color


def decal_field(x0, x1, z0, z1, n=1024):
    """Lapangan upacara: beton cat hijau, garis tepi, garis tengah, lingkaran, penanda barisan kelas."""
    xs = x0 + (np.arange(n) + 0.5) / n * (x1 - x0)
    zs = z1 - (np.arange(n) + 0.5) / n * (z1 - z0)
    X, Z = np.meshgrid(xs, zs)
    col = rgb("#4F7F5E")[None, None, :] * (1 + kit.noise(n, 8, 0.05, rng)[..., None] + kit.noise(n, 0, 0.03, rng)[..., None])
    white = rgb("#F2F0E8")
    lw = 0.08
    inner = (X > x0 + 0.35) & (X < x1 - 0.35) & (Z > z0 + 0.35) & (Z < z1 - 0.35)
    outer = (X > x0 + 0.35 - lw) & (X < x1 - 0.35 + lw) & (Z > z0 + 0.35 - lw) & (Z < z1 - 0.35 + lw)
    draw(col, outer & ~inner, white)
    r = np.hypot(X - 0, Z - 0.5)
    draw(col, (np.abs(r - 1.8) < lw / 2) & inner, white)
    draw(col, (np.abs(Z - 0.5) < lw / 2) & inner, white)
    # penanda barisan kelas (6 kolom x 4 baris tanda pendek) di setengah selatan
    for cx in np.linspace(x0 + 1.6, x1 - 1.6, 6):
        for cz in (2.6, 3.4, 4.2, 5.0):
            draw(col, (np.abs(X - cx) < 0.25) & (np.abs(Z - cz) < 0.04), rgb("#E8D27A"))
    # kotak pemimpin upacara di depan tiang bendera
    draw(col, (np.abs(X - 3.5) < 0.6) & (np.abs(Z + 3.6) < 0.6) & ~((np.abs(X - 3.5) < 0.52) & (np.abs(Z + 3.6) < 0.52)), white)
    return col


def decal_court(x0, x1, z0, z1, rim=(17.0, 21.43), n=1024):
    """Lapangan basket setengah: biru, area kunci merah bata, garis putih FIBA disederhanakan."""
    xs = x0 + (np.arange(n) + 0.5) / n * (x1 - x0)
    zs = z1 - (np.arange(n) + 0.5) / n * (z1 - z0)
    X, Z = np.meshgrid(xs, zs)
    col = rgb("#2F5D8A")[None, None, :] * (1 + kit.noise(n, 8, 0.04, rng)[..., None] + kit.noise(n, 0, 0.03, rng)[..., None])
    white = rgb("#F2F0E8")
    lw = 0.06
    cx = rim[0]
    key = (np.abs(X - cx) < 2.45) & (Z > z1 - 5.8) & (Z < z1)
    draw(col, key, rgb("#9B4434"))
    inb = (X > x0 + 0.3) & (X < x1 - 0.3) & (Z > z0 + 0.3) & (Z < z1 - 0.3)
    outb = (X > x0 + 0.3 - lw) & (X < x1 - 0.3 + lw) & (Z > z0 + 0.3 - lw) & (Z < z1 - 0.3 + lw)
    draw(col, outb & ~inb, white)
    edge = key & ~((np.abs(X - cx) < 2.45 - lw) & (Z > z1 - 5.8 + lw))
    draw(col, edge & inb, white)
    ft = np.hypot(X - cx, Z - (z1 - 5.8))
    draw(col, (np.abs(ft - 1.8) < lw / 2) & (Z < z1 - 5.8), white)
    r3 = np.hypot(X - cx, Z - rim[1])
    arc = (np.abs(r3 - 6.75) < lw / 2) & (Z < rim[1])
    side = (np.abs(np.abs(X - cx) - 6.6) < lw / 2) & (Z >= rim[1]) & (Z < z1 - 0.3)
    draw(col, (arc | side) & inb, white)
    cc = np.hypot(X - cx, Z - (z0 + 0.3))
    draw(col, (np.abs(cc - 1.8) < lw / 2) & inb, white)
    return col


def decal_patio(x0, x1, z0, z1, center=(18.0, 0.0), radius=4.6, n=1024):
    """Area makan kantin: keramik 40 cm + medalion cincin terakota menandai titik kumpul zona."""
    xs = x0 + (np.arange(n) + 0.5) / n * (x1 - x0)
    zs = z1 - (np.arange(n) + 0.5) / n * (z1 - z0)
    X, Z = np.meshgrid(xs, zs)
    col = rgb("#E4E1DA")[None, None, :] * (1 + kit.noise(n, 1, 0.02, rng)[..., None] + kit.noise(n, 10, 0.015, rng)[..., None])
    grout = (np.abs(((X + 0.2) % 0.4) - 0.2) > 0.188) | (np.abs(((Z + 0.2) % 0.4) - 0.2) > 0.188)
    col[grout] = rgb("#B9B4A9")
    r = np.hypot(X - center[0], Z - center[1])
    band = (r > radius + 0.15) & (r < radius + 0.55)
    col[band] = rgb("#A35C43") * (1 + kit.noise(n, 1, 0.04, rng)[band][..., None])
    col[(np.abs(r - (radius + 0.35)) < 0.025)] = rgb("#E8D27A")
    col[(np.abs(r - 1.2) < 0.06)] = rgb("#3F6B58")
    ang = np.arctan2(Z - center[1], X - center[0])
    spokes = (np.abs(((ang + np.pi / 8) % (np.pi / 4)) - np.pi / 8) < 0.02) & (r > 1.25) & (r < 2.2)
    col[spokes] = rgb("#3F6B58")
    return col


def decal_mat(name, arr, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img(name + "_col", arr)
    t.extension = "EXTEND"
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    return m


from floorplan import COURT, FIELD, PATIO, REGIONS  # noqa: E402


def region_at(x, z):
    hit = None
    for r in REGIONS:
        if r[1] <= x <= r[2] and r[3] <= z <= r[4]:
            hit = r
    return hit


def build_floor():
    old = bpy.data.objects.get("Floor")
    need(old is not None, "Floor helper tidak ditemukan")
    bpy.data.objects.remove(old, do_unlink=True)
    mats = {
        "paving": tiled_mat("FloorPaving", kit.gen_paving, 0.8),
        "redpave": tiled_mat("FloorRedPaving", gen_red_paving, 0.8),
        "grass": tiled_mat("FloorGrass", gen_grass, 0.95, 1.0),
        "sidewalk": tiled_mat("FloorSidewalk", lambda: kit.gen_concrete("#B8B3A8"), 0.85),
        "asphalt": tiled_mat("FloorAsphalt", gen_asphalt, 0.9),
        "tile": (kit.material("SCH_Tile"), 0.8),
        "field": (decal_mat("FloorField", decal_field(*FIELD), 0.7), None),
        "court": (decal_mat("FloorCourt", decal_court(*COURT), 0.6), None),
        "patio": (decal_mat("FloorPatio", decal_patio(*PATIO), 0.35), None),
        "border": (kit.material("SCH_Black"), 1.0),
    }
    keys = list(mats)
    xs = sorted({round(v, 4) for r in REGIONS for v in (r[1], r[2])} | {-W + 0.2, W - 0.2})
    zs = sorted({round(v, 4) for r in REGIONS for v in (r[3], r[4])} | {-H + 0.2, H - 0.2})
    me = bpy.data.meshes.new("Floor")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    for x0, x1 in zip(xs, xs[1:]):
        for z0, z1 in zip(zs, zs[1:]):
            cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
            r = region_at(cx, cz)
            key = "border" if (abs(cx) > W - 0.2 or abs(cz) > H - 0.2) else r[0]
            corners = [(x0, z1), (x1, z1), (x1, z0), (x0, z0)]  # CCW dari atas dalam Blender (x,-z)
            f = bm.faces.new([bm.verts.new((x, -z, 0.0)) for x, z in corners])
            f.material_index = keys.index(key)
            tile = mats[key][1]
            for loop, (x, z) in zip(f.loops, corners):
                if tile is None:
                    loop[uv].uv = ((x - r[1]) / (r[2] - r[1]), (r[4] - z) / (r[4] - r[3]))
                else:
                    loop[uv].uv = (x / tile, -z / tile)
    ring = [(-W, -H), (W, -H), (W, H), (-W, H)]
    for (ax, az), (bx, bz) in zip(ring, ring[1:] + ring[:1]):
        f = bm.faces.new([bm.verts.new(p) for p in ((ax, -az, 0), (ax, -az, -0.18), (bx, -bz, -0.18), (bx, -bz, 0))])
        f.material_index = keys.index("border")
        for loop in f.loops:
            loop[uv].uv = (loop.vert.co.x, loop.vert.co.z)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for k in keys:
        me.materials.append(mats[k][0])
    ob = bpy.data.objects.new("Floor", me)
    bpy.context.scene.collection.objects.link(ob)
    top = [p for p in me.polygons if p.normal.z > 0.99]
    need(top and all(abs(me.vertices[v].co.z) < 1e-6 for p in top for v in p.vertices), "Lantai harus di z=0")
    need(all(p.normal.z > 0.99 or abs(p.normal.z) < 1e-6 for p in me.polygons), "Normal lantai terbalik")
    return ob


# ------------------------------------------------------------------ 3. nama kelas
def class_labels():
    added = []
    a = next(x for x in manifest["assets"] if x["id"] == "ruang-kelas")
    summ = json.loads((SRC / "raw_summary.json").read_text(encoding="utf8"))["ruang-kelas"]
    off = summ["offset"]
    # dua papan hijau per kelas (koordinat builder): di lisplang atap emper (z pusat 3,43, terbaca dari
    # kamera atas) dan di atas pintu (z pusat 3,37, di bawah emper). Muka depan dicari dengan raycast.
    plates = (("fascia", -3.6, 3.43, -7.0, 0.17, 1.3), ("door", -3.6, 3.37, -4.0, 0.15, 0.95))
    for j, p in enumerate(a["placements"]):
        inst = bpy.data.objects.get(f"ruang-kelas_{j}_0")
        need(inst is not None, f"Instans ruang-kelas_{j}_0 tidak ada")
        for tag, bx, bz, y0, size, max_w in plates:
            px, pz = bx - off[0], bz - off[2]
            hit, loc, nrm, _ = inst.ray_cast(Vector((px, y0, pz)), Vector((0, 1, 0)))
            need(hit and nrm.y < -0.9, f"Raycast papan kelas ({tag}) gagal")
            me = kit._text_via_font("lbl", p["label"], size=size, depth=0.0, mat=kit.material("SCH_SignText")).data
            xs = [v.co.x for v in me.vertices]
            if max(xs) - min(xs) > max_w:
                me.transform(Matrix.Scale(max_w / (max(xs) - min(xs)), 4))
            me.transform(Matrix.Translation(Vector((px, loc.y - 0.002, pz))) @ Matrix.Rotation(math.pi / 2, 4, "X"))
            me.transform(inst.matrix_world)
            o = bpy.data.objects.new(f"sign-text_ruang-kelas_{j}_{tag}", me)
            bpy.context.scene.collection.objects.link(o)
            for ob in list(bpy.data.objects):
                if ob.name.startswith("lbl"):
                    bpy.data.objects.remove(ob, do_unlink=True)
            added.append(o)
    return added


# ------------------------------------------------------------------ 4. render
def lights():
    for o in list(bpy.data.objects):
        if o.type in {"LIGHT", "CAMERA"}:
            bpy.data.objects.remove(o, do_unlink=True)
    kit.sky_and_sun(1.0, sun_rot=(48, 0, 38))


def renders():
    lights()
    out = []
    kit.render_setup((1200, 1200), 96)
    radius = math.hypot(W, H)
    for name, d in (("top", (0, 0, 1)), ("entry", (1, -1, 0.95)), ("reverse", (-1, 1, 0.8))):
        if name == "top":
            kit.shoot(run / "top.png", (0, 0, 0), (0, -1e-4, 1), 3.1 * radius, ortho=max(W, H) * 2.2)
        else:
            kit.shoot(run / f"{name}.png", (0, 0, 0), d, 3.1 * radius, lens=46)
        out.append(name + ".png")
    kit.render_setup((1600, 1000), 96)
    views = [
        # nama, target Blender (x, y, z), arah kamera, jarak, lensa
        ("hero", (0, 2, 0), (60, -60, 52), 78, 35),
        ("close-north", (0, 19.5, 1.2), (0.35, -1, 0.62), 25, 35),
        ("close-classroom", (5.35, 23.2, 0.8), (0.12, -0.55, 1), 15, 35),
        ("close-south", (-2, -22.5, 2.0), (0.42, -1, 0.42), 20, 35),
        ("close-east", (20, 3.5, 1.0), (0.35, -1, 0.62), 21, 35),
        ("close-west", (-24, 1.0, 1.2), (1, -0.45, 0.6), 19, 35),
        ("close-center", (2.5, 1.5, 2.5), (0.75, -1, 0.5), 27, 35),
    ]
    for name, tgt, d, dist, lens in views:
        kit.shoot(run / f"{name}.png", tgt, d, dist, lens=lens)
        out.append(name + ".png")
    return out


def glb_doc(path):
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + n])


def main():
    need((run / "scene.blend").is_file() and (run / "report.json").is_file(), "Run tidak lengkap")
    swapped, base = dedupe_materials()
    floor = build_floor()
    signs = class_labels()
    bpy.context.view_layer.update()
    meta = json.loads((run / "map.json").read_text(encoding="utf8"))
    for s in signs:
        key = s.name.replace("sign-text_", "").rsplit("_", 1)[0]
        bb = meta["bounds"][key]
        for v in s.data.vertices:
            x, z, yy = v.co.x, -v.co.y, v.co.z
            need(bb["min"][0] - 0.003 <= x <= bb["max"][0] + 0.003 and bb["min"][2] - 0.003 <= z <= bb["max"][2] + 0.003
                 and 0 <= yy <= bb["max"][1], "Teks keluar dari AABB " + key)
    tris = 0
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)
    path = run / "map.glb"
    need("FINISHED" in bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", export_yup=True, export_cameras=False, export_lights=False,
        export_animations=False, export_image_format="JPEG", export_jpeg_quality=88), "Export gagal")
    doc = glb_doc(path)
    need(doc.get("meshes") and not doc.get("animations") and not doc.get("skins"), "GLB statis")
    need(all("uri" not in v for k in ("buffers", "images") for v in doc.get(k, [])), "Gambar harus tertanam")
    size = path.stat().st_size
    need(tris <= manifest["budgets"]["triangles"] and size <= manifest["budgets"]["bytes"], "Anggaran polish terlampaui")
    prims = sum(len(m["primitives"]) for m in doc["meshes"])
    rep = json.loads((run / "report.json").read_text(encoding="utf8"))
    rep["prePolish"] = dict(triangles=rep["triangles"], bytes=rep["bytes"], materials=len(rep["materials"]))
    rep["triangles"], rep["bytes"] = tris, size
    rep["polish"] = dict(
        script="assets/maps/sekolah/polish.py", materialSlotsMerged=swapped, sharedMaterials=base,
        glbMaterials=len(doc.get("materials", [])), glbImages=len(doc.get("images", [])),
        glbMeshes=len(doc["meshes"]), glbPrimitives=prims, glbNodes=len(doc.get("nodes", [])),
        floorFaces=len(floor.data.polygons), floorMaterials=[m.name for m in floor.data.materials],
        signObjects=[s.name for s in signs], glbSha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        note="Lantai dan teks tidak menambah penghalang; map.json tidak berubah.")
    rep["warnings"] = [w for w in rep["warnings"] if "normal/flat" not in w] + [
        "Material cat/logam/plastik konstan (trim, kaca, papan, teks, logam) tanpa normal map: disengaja, "
        "permukaan halus. Material bertekstur (plester, keramik, beton, kayu, genteng, bata, daun, kulit "
        "kayu, paving, rumput, aspal) punya normal map."]
    (run / "report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    shots = renders()
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(run / "scene.blend"))
    print("POLISH OK", tris, size, prims, len(doc.get("materials", [])), shots, flush=True)


main()
