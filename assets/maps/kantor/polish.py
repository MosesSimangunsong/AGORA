"""Polish khusus tema kantor, dijalankan SESUDAH build.py pada folder run yang sama.

blender -b <run>/scene.blend --factory-startup --python-exit-code 1 -P assets/maps/kantor/polish.py -- <run>

1. Mengganti lantai abu helper dengan satu mesh datar (puncak tetap z=0, tidak bertumpuk) berisi
   region material: beton, inlay terrazzo rute/atrium/lobi, karpet sage (ruang rapat, area kerja),
   papan jati (pantri), strip charcoal di tepi. Tekstur tile dibuat prosedural lalu di-bake ke gambar.
2. Menambah teks signage (5 totem dua sisi, logo AGORA dua sisi) tepat di permukaan model hasil raycast.
3. Mengekspor ulang map.glb, memperbarui report.json dan merender ulang top/entry/reverse.
"""

import bpy, bmesh, sys, json, math, hashlib, struct
import numpy as np
from pathlib import Path
from mathutils import Vector, Matrix

run = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
rng = np.random.default_rng(7)
W, H = 32.0, 26.0


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def hexrgb(h):
    return np.array([int(h[i : i + 2], 16) / 255 for i in (1, 3, 5)])


def blur(a, r):  # box blur periodik, hasil tetap seamless
    for ax in (0, 1):
        a = sum(np.roll(a, s, axis=ax) for s in range(-r, r + 1)) / (2 * r + 1)
    return a


def noise(n, r, amp):
    a = blur(rng.standard_normal((n, n)), r)
    return a / (np.abs(a).max() + 1e-9) * amp


def image(name, rgb):
    n = rgb.shape[0]
    im = bpy.data.images.new(name, n, n, alpha=False)
    px = np.concatenate([np.clip(rgb, 0, 1), np.ones((n, n, 1))], axis=2)
    im.pixels.foreach_set(px.astype(np.float32).ravel())
    im.file_format = "JPEG"
    im.pack()
    return im


def tex_concrete():
    n = 512
    base = hexrgb("#D8D2C7")
    t = noise(n, 24, 0.035) + noise(n, 3, 0.015)
    return image("FloorConcrete", base + t[..., None])


def tex_terrazzo():
    n = 512
    rgb = np.tile(hexrgb("#C9C4BB"), (n, n, 1)) + noise(n, 2, 0.02)[..., None]
    yy, xx = np.mgrid[0:n, 0:n]
    for color, count, rmax in (("#F4F1EA", 900, 4), ("#3A3D40", 650, 3), ("#C2683F", 90, 3), ("#8C877E", 500, 3)):
        c = hexrgb(color)
        for cx, cy, r in zip(rng.integers(0, n, count), rng.integers(0, n, count), rng.integers(1, rmax + 1, count)):
            ys = np.arange(cy - r, cy + r + 1) % n
            xs = np.arange(cx - r, cx + r + 1) % n
            m = ((ys[:, None] - cy + n // 2) % n - n // 2) ** 2 + ((xs[None, :] - cx + n // 2) % n - n // 2) ** 2 <= r * r
            sub = rgb[np.ix_(ys, xs)]
            sub[m] = c
            rgb[np.ix_(ys, xs)] = sub
    return image("FloorTerrazzo", rgb)


def tex_carpet():
    n = 256  # satu tile karpet 0,5 m
    rgb = np.tile(hexrgb("#8A9A7B"), (n, n, 1)) + noise(n, 1, 0.05)[..., None]
    rgb += (np.sin(np.arange(n) * 2 * math.pi * 24 / n) * 0.015)[None, :, None]
    edge = np.zeros((n, n), bool)
    edge[:2, :] = edge[-2:, :] = edge[:, :2] = edge[:, -2:] = True
    rgb[edge] *= 0.82
    return image("FloorCarpet", rgb)


def tex_wood():
    n = 512  # tile 2 m, 10 papan 0,2 m
    rgb = np.zeros((n, n, 3))
    base = hexrgb("#B98A5A")
    plank = n // 10
    yy, xx = np.mgrid[0:n, 0:n]
    grain = noise(n, 1, 0.04)
    grain = blur(grain, 0) + np.sin((xx / n) * 2 * math.pi * 3 + noise(n, 30, 6)) * 0.02
    for i in range(10):
        tone = 1 + rng.uniform(-0.08, 0.08)
        rows = slice(i * plank, (i + 1) * plank)
        rgb[rows] = base * tone
    rgb += grain[..., None]
    rgb[(yy % plank) < 2] *= 0.7  # sambungan memanjang
    for i in range(10):
        j = int((i * 0.37 % 1) * n)
        rows = slice(i * plank, (i + 1) * plank)
        rgb[rows, j : j + 2] *= 0.7  # sambungan ujung berselang
    return image("FloorWood", rgb)


def mat(name, im, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = 0
    if im is None:
        bsdf.inputs["Base Color"].default_value = (*hexrgb("#3A3D40") ** 2.2, 1)
    else:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = im
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def region(x, z):  # koordinat Three
    if abs(x) > W - 0.2 or abs(z) > H - 0.2:
        return "border"
    if -7.6 <= x <= 7.6 and -25.8 <= z <= -10.4:
        return "carpet"
    if x >= 14 and -10 <= z <= 10:
        return "carpet"
    if x <= -14 and -10 <= z <= 10:
        return "wood"
    if -9 <= x <= 9 and z >= 11:
        return "terrazzo"
    if abs(x) <= 5 and abs(z) <= 5:
        return "terrazzo"
    if abs(x) <= 2 and -10.4 <= z <= 11:
        return "terrazzo"
    if abs(z) <= 2 and -14 <= x <= 14:
        return "terrazzo"
    return "concrete"


def build_floor():
    old = bpy.data.objects.get("Floor")
    need(old is not None, "Floor helper tidak ditemukan")
    bpy.data.objects.remove(old, do_unlink=True)
    mats = dict(
        concrete=(mat("FloorConcrete", tex_concrete(), 0.55), 4.0),
        terrazzo=(mat("FloorTerrazzo", tex_terrazzo(), 0.35), 1.0),
        carpet=(mat("FloorCarpet", tex_carpet(), 0.95), 0.5),
        wood=(mat("FloorWood", tex_wood(), 0.45), 2.0),
        border=(mat("FloorBorder", None, 0.6), 1.0),
    )
    keys = list(mats)
    xs = [-32, -31.8, -14, -9, -7.6, -5, -2, 2, 5, 7.6, 9, 14, 31.8, 32]
    zs = [-26, -25.8, -10.4, -10, -5, -2, 2, 5, 10, 11, 25.8, 26]
    me = bpy.data.meshes.new("Floor")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    for x0, x1 in zip(xs, xs[1:]):
        for z0, z1 in zip(zs, zs[1:]):
            key = region((x0 + x1) / 2, (z0 + z1) / 2)
            tile = mats[key][1]
            # Blender (x, -z); urutan CCW dilihat dari atas
            corners = [(x0, z1), (x1, z1), (x1, z0), (x0, z0)]
            vs = [bm.verts.new((x, -z, 0)) for x, z in corners]
            f = bm.faces.new(vs)
            f.material_index = keys.index(key)
            for loop, (x, z) in zip(f.loops, corners):
                loop[uv].uv = (x / tile, -z / tile)
    # sisi slab charcoal setebal 0,18 m agar tepi map tidak tipis
    ring = [(-W, -H), (W, -H), (W, H), (-W, H)]
    for (ax, az), (bx, bz) in zip(ring, ring[1:] + ring[:1]):
        vs = [bm.verts.new(p) for p in ((ax, -az, 0), (ax, -az, -0.18), (bx, -bz, -0.18), (bx, -bz, 0))]
        f = bm.faces.new(vs)
        f.material_index = keys.index("border")
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for k in keys:
        me.materials.append(mats[k][0])
    ob = bpy.data.objects.new("Floor", me)
    bpy.context.scene.collection.objects.link(ob)
    top = [p for p in me.polygons if p.normal.z > 0.99]
    need(all(abs(me.vertices[v].co.z) < 1e-6 for p in top for v in p.vertices), "Lantai harus di z=0")
    return ob


def text_mesh(body, size, depth, color_mat):
    cu = bpy.data.curves.new("SignText", "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = depth / 2
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.space_line = 0.95
    ob = bpy.data.objects.new("SignText", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.curves.remove(cu)
    me.materials.append(color_mat)
    return me


def fit(me, width, height):
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    s = min(width / w, height / h)
    me.transform(Matrix.Scale(s, 4))
    return s


def surface(ob, x, z_up, side):
    """Jarak permukaan depan (side=-1, lokal -Y) atau belakang (+1) dari raycast lokal."""
    origin = Vector((x, side * 2.0, z_up))
    hit, loc, *_ = ob.ray_cast(origin, Vector((0, -side, 0)))
    return loc.y if hit else None


def flat_span(ob, z_up, side, half):
    """Permukaan terluar di tengah panel dan rentang datar yang bersambung di sekitarnya.

    Model Meshy bisa punya permukaan internal, jadi acuan diambil dari hit pertama dari luar di x=0,
    bukan dari permukaan terdekat ke pusat.
    """
    ref = surface(ob, 0.0, z_up, side)
    need(ref is not None, "Raycast panel gagal: " + ob.name)
    xs = np.linspace(-half, half, 121)
    ok = [(y is not None and abs(y - ref) < 0.006) for y in (surface(ob, x, z_up, side) for x in xs)]
    mid = len(xs) // 2
    lo = hi = mid
    while lo > 0 and ok[lo - 1]:
        lo -= 1
    while hi < len(xs) - 1 and ok[hi + 1]:
        hi += 1
    need(xs[hi] - xs[lo] > 0.1, "Panel datar terlalu sempit: " + ob.name)
    return ref, xs[lo], xs[hi]


def add_signs():
    charcoal = bpy.data.materials.new("SignCharcoal")
    charcoal.use_nodes = True
    b = next(n for n in charcoal.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*hexrgb("#3A3D40") ** 2.2, 1)
    b.inputs["Roughness"].default_value = 0.5
    labels = ["ATRIUM", "LOBI", "RUANG\nRAPAT", "AREA\nKERJA", "PANTRI"]
    jobs = [("wayfinding-totem_%d_0" % i, labels[i], 1.15, 0.3, 0.6) for i in range(5)]
    jobs.append(("logo-wall_0_0", "AGORA", 1.62, 2.5, 0.42))
    added = []
    for name, body, z_up, half, max_h in jobs:
        inst = bpy.data.objects.get(name)
        need(inst is not None, "Instans tidak ada: " + name)
        for side in (-1, 1):
            y, x0, x1 = flat_span(inst, z_up, side, half)
            me = text_mesh(body, 1.0, 0.003, charcoal)
            width = min(1.5, (x1 - x0) * 0.6) if name.startswith("logo") else (x1 - x0) * 0.8
            fit(me, width, max_h)
            # teks berdiri: bidang XY -> XZ, menghadap -Y (depan); sisi belakang diputar 180
            rot = Matrix.Rotation(math.pi / 2, 4, "X")
            if side == 1:
                rot = Matrix.Rotation(math.pi, 4, "Z") @ rot
            local = Matrix.Translation(Vector(((x0 + x1) / 2, y + side * 0.0015, z_up))) @ rot
            me.transform(inst.matrix_world @ local)
            ob = bpy.data.objects.new("sign-text_%s_%s" % (name, "front" if side < 0 else "back"), me)
            bpy.context.scene.collection.objects.link(ob)
            added.append(ob)
    return added


def glb_doc(path):
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20 : 20 + n])


def main():
    need((run / "scene.blend").is_file() and (run / "report.json").is_file(), "Run tidak lengkap")
    floor = build_floor()
    signs = add_signs()
    bpy.context.view_layer.update()
    # teks tidak boleh keluar dari AABB instans induk lebih dari 3 mm
    meta = json.loads((run / "map.json").read_text(encoding="utf8"))
    for s in signs:
        key = s.name[len("sign-text_") :].rsplit("_", 2)[0]
        bb = meta["bounds"][key]
        for v in s.data.vertices:
            x, z, yy = v.co.x, -v.co.y, v.co.z
            need(
                bb["min"][0] - 0.003 <= x <= bb["max"][0] + 0.003
                and bb["min"][2] - 0.003 <= z <= bb["max"][2] + 0.003
                and 0 <= yy <= bb["max"][1],
                "Teks keluar dari AABB " + key,
            )
    tris = 0
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)
    path = run / "map.glb"
    need(
        "FINISHED"
        in bpy.ops.export_scene.gltf(
            filepath=str(path), export_format="GLB", export_yup=True, export_cameras=False,
            export_lights=False, export_animations=False, export_image_format="JPEG", export_jpeg_quality=88,
        ),
        "Export gagal",
    )
    doc = glb_doc(path)
    need(doc.get("meshes") and not doc.get("animations") and not doc.get("skins"), "GLB statis")
    need(all("uri" not in v for k in ("buffers", "images") for v in doc.get(k, [])), "Gambar harus tertanam")
    size = path.stat().st_size
    rep = json.loads((run / "report.json").read_text(encoding="utf8"))
    need(tris <= 200000 and size <= 16000000, "Anggaran polish terlampaui")
    rep["prePolish"] = dict(triangles=rep["triangles"], bytes=rep["bytes"])
    rep["triangles"], rep["bytes"] = tris, size
    rep["polish"] = dict(
        script="assets/maps/kantor/polish.py",
        floorFaces=len(floor.data.polygons),
        floorMaterials=[m.name for m in floor.data.materials],
        signObjects=[s.name for s in signs],
        signTriangles=sum(len(s.data.loop_triangles) for s in signs),
        glbSha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        note="Lantai dan teks tidak menambah penghalang; map.json tidak berubah.",
    )
    rep["warnings"] = [w for w in rep["warnings"] if "normal/flat" not in w] + [
        "Lantai dan teks memakai normal datar (permukaan rata), tanpa normal map: disengaja."
    ]
    (run / "report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(run / "scene.blend"))
    # render ulang preview dengan kamera dan cahaya yang disimpan build.py
    sc = bpy.context.scene
    cam = sc.camera
    radius = math.hypot(W, H)
    for name, direction in [("top", (0, 0, 1)), ("entry", (1, -1, 0.95)), ("reverse", (-1, 1, 0.8))]:
        cam.location = Vector(direction).normalized() * 3.1 * radius
        cam.rotation_euler = (0, 0, 0) if name == "top" else (-cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.type = "ORTHO" if name == "top" else "PERSP"
        cam.data.ortho_scale = max(W, H) * 2.2
        cam.data.lens = 46
        sc.render.filepath = str(run / (name + ".png"))
        bpy.ops.render.render(write_still=True)
    print("POLISH OK", tris, size, flush=True)


main()
