"""Polish khusus tema city, dijalankan SESUDAH build.py pada folder run yang sama.

blender -b <run>/scene.blend --factory-startup --python-exit-code 1 -P assets/maps/city/polish.py -- <run>

1. Menggabungkan salinan material/gambar hasil impor per aset (CTY_Plaster.001 -> CTY_Plaster): satu
   material + satu set tekstur per jenis permukaan di map.glb (byte & draw call hemat).
2. Mengganti lantai abu helper dengan SATU objek 'Floor': permukaan datar z=0 (aspal, trotoar, alun-alun
   decal, promenade terakota, rumput, setapak, pelataran halte) + marka cat 2 cm di atasnya (garis jalan,
   zebra cross, garis henti, kotak bus, petak parkir, kansteen hitam-putih, kisi saluran air). Marka ikut objek
   Floor sehingga di aplikasi tidak melempar bayangan.
3. Ekspor ulang map.glb (JPEG 88), perbarui report.json, render top/entry/reverse/hero + close-up siang hari,
   plus render QC wireframe dan UV checker (view_layer.material_override) untuk inspeksi topologi/UV.
map.json tidak berubah: lantai dan marka tidak menambah penghalang.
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
from mathutils import Vector

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))
import kit  # noqa: E402
from floorplan import LOT, PLAZA, REGIONS, curbs, markings, ROAD_E, ROAD_W, ROAD_S  # noqa: E402

run = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
BASE = Path(__file__).resolve().parent
manifest = json.loads((BASE / "manifest.json").read_text(encoding="utf8"))
W, H = manifest["walk"]["halfWidth"], manifest["walk"]["halfDepth"]
rng = np.random.default_rng(12)
MARK_Z = 0.02


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


# ------------------------------------------------------------------ 1. dedupe material
def dedupe_materials():
    base = {}
    for m in bpy.data.materials:
        key = re.sub(r"\.\d{3}$", "", m.name)
        if key.startswith("CTY_") and (key not in base or m.name == key):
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


def const_mat(name, hexc, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*kit.lin(hexc), 1)
    b.inputs["Roughness"].default_value = rough
    m.diffuse_color = (*kit.lin(hexc), 1)
    return m


def gen_grass():
    n = 512
    base = rgb("#5E8A3E")
    t = kit.noise(n, 6, 0.12, rng) + kit.noise(n, 1, 0.08, rng) + kit.noise(n, 0, 0.06, rng)
    col = base[None, None, :] * (1 + t[..., None])
    dry = kit.noise(n, 14, 1.0, rng) > 0.55
    col[dry] = col[dry] * 0.7 + rgb("#9A9A55") * 0.3
    return col, kit.noise(n, 0, 1.0, rng), 2.0


def gen_asphalt():
    """Aspal: agregat halus + tambalan gelap + noda oli (tile 4 m)."""
    n = 512
    col = rgb("#3A3B3D")[None, None, :] * (1 + kit.noise(n, 0, 0.14, rng)[..., None]
                                           + kit.noise(n, 24, 0.06, rng)[..., None])
    patch = kit.noise(n, 30, 1.0, rng) > 0.62
    col[patch] *= 0.85
    oil = kit.noise(n, 10, 1.0, rng) > 0.8
    col[oil] *= 0.8
    speck = rng.random((n, n)) > 0.985
    col[speck] *= 1.5
    return col, kit.noise(n, 0, 1.0, rng), 4.0


def gen_sidewalk():
    """Trotoar ubin beton 30 x 30 cm bertekstur (tactile tidak dibuat; nat abu)."""
    col, h, tile = kit.gen_tile("#B9B4AA", "#8D887E", 3)
    return col, h, 0.9


def gen_terracotta():
    col, h, tile = kit.gen_tile("#B5674A", "#8A5A47", 2)
    return col, h, 0.8


def gen_parkpath():
    col, h, tile = kit.gen_paving("#A59278")
    return col, h, 1.0


def gen_transit():
    col, h, tile = kit.gen_paving("#9C978E")
    return col, h, 1.0


def decal_plaza(x0, x1, z0, z1):
    """Alun-alun: lempeng andesit 1,2 m bernat, pita granit gelap, mata angin di titik kumpul pusat dan
    cincin di pelataran balai kota. Resolusi ~3 cm/px (sisi panjang <= 2048)."""
    nx, nz = 1024, 2048
    xs = x0 + (np.arange(nx) + 0.5) / nx * (x1 - x0)
    zs = z1 - (np.arange(nz) + 0.5) / nz * (z1 - z0)      # baris 0 = bawah gambar = z1 (selatan)
    X, Z = np.meshgrid(xs, zs)
    base = rgb("#8E8B84")
    t = (rng.standard_normal((nz, nx)) * 0.03)
    col = base[None, None, :] * (1 + t[..., None])
    # variasi per lempeng
    ix = np.floor((X - x0) / 1.2).astype(int)
    iz = np.floor((Z - z0) / 1.2).astype(int)
    tone = np.sin(ix * 12.9898 + iz * 78.233) * 43758.5453
    tone = (tone - np.floor(tone)) * 0.12 - 0.06
    col *= (1 + tone)[..., None]
    grout = ((np.abs(((X - x0) % 1.2)) < 0.03) | (np.abs(((Z - z0) % 1.2)) < 0.03))
    col[grout] = rgb("#6C6964")
    dark = rgb("#4E4B47")
    light = rgb("#C9C3B6")
    # tepi alun-alun: pita granit gelap 0,6 m
    edge = (X < x0 + 0.6) | (X > x1 - 0.6) | (Z > z1 - 0.6)
    col[edge] = dark * (1 + t[edge][..., None])
    # sumbu utara-selatan: pita batu terang 1,2 m (jalur upacara ke balai kota)
    axis = (np.abs(X) < 0.6) & (Z < -5.6) & (Z > -19.0)
    col[axis] = light * (1 + t[axis][..., None])
    # mata angin di pusat (titik kumpul center)
    r = np.hypot(X, Z)
    ang = np.arctan2(X, -Z)
    ring = (np.abs(r - 5.4) < 0.25)
    col[ring] = dark
    col[(np.abs(r - 5.05) < 0.05)] = light
    star = np.zeros_like(r, bool)
    for k in range(8):
        a = k * math.pi / 4
        L = 4.6 if k % 2 == 0 else 2.8
        da = np.abs(np.angle(np.exp(1j * (ang - a))))
        w = 0.5 * (1 - np.clip(r / L, 0, 1))
        star |= (da * r < w * (1.4 if k % 2 == 0 else 1.0)) & (r < L)
    col[star] = light
    north = star & (np.abs(np.angle(np.exp(1j * ang))) < 0.2) & (r > 1.0)
    col[north] = rgb("#B23A30")
    col[(r < 0.6)] = rgb("#D4AF5A")
    # cincin pelataran balai kota
    rn = np.hypot(X, Z + 14)
    col[np.abs(rn - 5.0) < 0.2] = dark
    col[(np.abs(rn - 2.0) < 0.12)] = light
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


def region_at(x, z):
    hit = None
    for r in REGIONS:
        if r[1] <= x <= r[2] and r[3] <= z <= r[4]:
            hit = r
    return hit


def quad(bm, uv, x0, x1, z0, z1, y, mi, uvfn):
    corners = [(x0, z1), (x1, z1), (x1, z0), (x0, z0)]   # CCW dilihat dari atas (Blender x, -z)
    f = bm.faces.new([bm.verts.new((x, -z, y)) for x, z in corners])
    f.material_index = mi
    for loop, (x, z) in zip(f.loops, corners):
        loop[uv].uv = uvfn(x, z)
    return f


def build_floor():
    old = bpy.data.objects.get("Floor")
    need(old is not None, "Floor helper tidak ditemukan")
    bpy.data.objects.remove(old, do_unlink=True)
    mats = {
        "sidewalk": tiled_mat("FloorSidewalk", gen_sidewalk, 0.85),
        "plaza": (decal_mat("FloorPlaza", decal_plaza(*PLAZA), 0.8), None),
        "cafe": tiled_mat("FloorTerracotta", gen_terracotta, 0.7),
        "grass": tiled_mat("FloorGrass", gen_grass, 0.95, 1.0),
        "parkpath": tiled_mat("FloorParkPath", gen_parkpath, 0.85),
        "transit": tiled_mat("FloorTransit", gen_transit, 0.85),
        "asphalt": tiled_mat("FloorAsphalt", gen_asphalt, 0.92, 2.0),
        "border": (kit.material("CTY_Charcoal"), 1.0),
        "white": (const_mat("MarkWhite", "#EDEDE6", 0.6), 1.0),
        "yellow": (const_mat("MarkYellow", "#E3B323", 0.6), 1.0),
        "black": (const_mat("MarkBlack", "#1F2022", 0.7), 1.0),
        "grate": (kit.material("CTY_Steel"), 1.0),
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
            tile = mats[key][1]
            if tile is None:
                fn = (lambda x, z, r=r: ((x - r[1]) / (r[2] - r[1]), (r[4] - z) / (r[4] - r[3])))
            else:
                fn = (lambda x, z, t=tile: (x / t, -z / t))
            quad(bm, uv, x0, x1, z0, z1, 0.0, keys.index(key), fn)
    flat_uv = (lambda x, z: (x, -z))
    marks = markings()
    for x0, x1, z0, z1, c in marks:
        quad(bm, uv, x0, x1, z0, z1, MARK_Z, keys.index(c), flat_uv)
    # kansteen cat hitam-putih selebar 0,22 m di sisi trotoar, belang 1 m
    nc = 0
    for axis, c, a0, a1 in curbs():
        a = a0
        k = 0
        while a < a1 - 1e-6:
            b = min(a + 1.0, a1)
            col = "white" if k % 2 == 0 else "black"
            if axis == "z":
                side = -1 if c in (ROAD_E[0], ROAD_W[0]) else 1   # trotoar di luar badan jalan
                x0, x1 = sorted((c, c + side * 0.22))
                quad(bm, uv, x0, x1, a, b, MARK_Z, keys.index(col), flat_uv)
            else:
                side = -1 if c == ROAD_S[0] else 1
                z0, z1 = sorted((c, c + side * 0.22))
                quad(bm, uv, a, b, z0, z1, MARK_Z, keys.index(col), flat_uv)
            a = b
            k += 1
            nc += 1
    # kisi saluran air (grate) di tepi jalan tiap ~12 m
    for x in (ROAD_E[0] + 0.3, ROAD_W[1] - 0.3, ROAD_E[1] - 0.3, ROAD_W[0] + 0.3):
        for z in (-26.0, -14.5, 21.0, 29.0):
            quad(bm, uv, x - 0.2, x + 0.2, z - 0.45, z + 0.45, MARK_Z, keys.index("grate"), flat_uv)
    for x in (-12.0, 12.0):
        pass
    # sisi lantai (tepi tebal 0,18 m)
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
    base = [p for p in top if me.materials[p.material_index].name not in ("MarkWhite", "MarkYellow", "MarkBlack")
            and not me.materials[p.material_index].name.startswith("CTY_Steel")]
    need(base and all(abs(me.vertices[v].co.z) < 1e-6 for p in base for v in p.vertices), "Lantai harus di z=0")
    need(all(p.normal.z > 0.99 or abs(p.normal.z) < 1e-6 for p in me.polygons), "Normal lantai terbalik")
    return ob, len(marks), nc


# ------------------------------------------------------------------ 3. render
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
        # nama, target Blender (x, y=-z Three, z), arah kamera, jarak, lensa
        ("hero", (0, 0, 4), (60, -60, 52), 95, 35),
        ("close-center", (-3, 2, 2.5), (0.8, -1, 0.45), 24, 35),
        ("close-north", (0, 21, 5), (0.25, -1, 0.35), 30, 35),
        ("close-east", (25, 0, 4), (-0.9, -0.55, 0.4), 26, 35),
        ("close-west", (-27, 0, 2.5), (0.9, -0.6, 0.45), 24, 35),
        ("close-south", (3, -15, 1.5), (0.45, 1.0, 0.55), 20, 35),
        ("close-street", (12, -20, 1.5), (0.9, -0.7, 0.4), 18, 35),
        ("close-tower", (26, 24, 18), (-0.4, -1, 0.15), 70, 35),
    ]
    for name, tgt, d, dist, lens in views:
        kit.shoot(run / f"{name}.png", tgt, d, dist, lens=lens)
        out.append(name + ".png")
    return out


def qc_overrides():
    """Render QC topologi (wireframe) dan UV (checker) dengan material override seluruh scene."""
    from bkit import render as brender
    vl = bpy.context.view_layer
    out = []
    kit.render_setup((1600, 1000), 32)
    vl.material_override = brender._override_material("wire")
    for name, tgt, d, dist in (("qc-wire-hero", (0, 0, 4), (60, -60, 52), 95),
                               ("qc-wire-east", (25, 0, 4), (-0.9, -0.55, 0.4), 26)):
        kit.shoot(run / f"{name}.png", tgt, d, dist, lens=35)
        out.append(name + ".png")
    chk = bpy.data.images.new("QC_UVGrid", 1024, 1024)
    chk.generated_type = "UV_GRID"
    m = bpy.data.materials.new("QC_UVChecker")
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = chk
    nt.links.new(uvn.outputs["UV"], t.inputs["Vector"])
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    vl.material_override = m
    for name, tgt, d, dist in (("qc-uv-north", (0, 21, 5), (0.25, -1, 0.35), 30),
                               ("qc-uv-east", (25, 0, 4), (-0.9, -0.55, 0.4), 26)):
        kit.shoot(run / f"{name}.png", tgt, d, dist, lens=35)
        out.append(name + ".png")
    vl.material_override = None
    bpy.data.materials.remove(m)
    bpy.data.images.remove(chk)
    for mm in list(bpy.data.materials):
        if mm.name.startswith("bkit_"):
            bpy.data.materials.remove(mm)
    return out


def glb_doc(path):
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + n])


def main():
    need((run / "scene.blend").is_file() and (run / "report.json").is_file(), "Run tidak lengkap")
    swapped, base = dedupe_materials()
    floor, nmarks, ncurb = build_floor()
    bpy.context.view_layer.update()
    tris = 0
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)
    path = run / "map.glb"
    for o in bpy.context.scene.objects:
        o.select_set(False)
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
        script="assets/maps/city/polish.py", materialSlotsMerged=swapped, sharedMaterials=base,
        glbMaterials=len(doc.get("materials", [])), glbImages=len(doc.get("images", [])),
        glbMeshes=len(doc["meshes"]), glbPrimitives=prims, glbNodes=len(doc.get("nodes", [])),
        floorFaces=len(floor.data.polygons), floorMaterials=[m.name for m in floor.data.materials],
        markingQuads=nmarks, curbSegments=ncurb, glbSha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        note="Lantai + marka cat (2 cm) tidak menambah penghalang; map.json tidak berubah.")
    rep["warnings"] = [w for w in rep["warnings"] if "normal/flat" not in w] + [
        "Material cat/logam/kaca/plastik/teks konstan tanpa normal map: disengaja, permukaan halus. Material "
        "bertekstur (plester, beton, granit, andesit, kayu, genteng, sirap, bata, kaca tirai, fasad apartemen, "
        "rolling door, daun, kulit kayu, ubin, aspal, rumput, paving, terakota) punya normal map; decal "
        "alun-alun tanpa normal map (pola cat/batu datar)."]
    (run / "report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    shots = renders()
    shots += qc_overrides()
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(run / "scene.blend"))
    print("POLISH OK", tris, size, prims, len(doc.get("materials", [])), shots, flush=True)


main()
