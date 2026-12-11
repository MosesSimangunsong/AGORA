"""Kit bersama map sekolah: palet, material bertekstur tileable (numpy), UV box, rakit & ekspor GLB.

Semua aset sekolah memakai NAMA material yang sama (prefix SCH_) supaya polish.py dapat
menggabungkan salinan hasil impor (SCH_Plaster.001 -> SCH_Plaster) -> satu material + satu set
gambar per jenis permukaan di map.glb (draw call & byte hemat).

Tekstur dibuat prosedural (seamless/periodik) lalu dipetakan dengan UV box-projection berskala dunia
(texel density konsisten antar aset). Normal map dibuat dari peta tinggi yang sama (OpenGL, +Y).
Roughness/metallic konstan per bahan (faktor glTF) -- disengaja, didokumentasikan di QA.
"""
import math
import os
import sys
import zlib
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

for _p in Path(__file__).resolve().parents:
    _cand = _p / ".claude" / "skills" / "blender-3d-artist" / "scripts"
    if _cand.exists():
        sys.path.insert(0, str(_cand))
        break

from bkit import arch, core, shapes  # noqa: E402,F401

RES = 512

# --- teks hemat poligon -----------------------------------------------------------------
# shapes.text() memakai resolusi kurva font bawaan (12) -> satu slogan bisa >6000 tris.
# Untuk signage web cukup resolusi 2-3. Dibungkus di sini (tanpa mengubah bkit/shapes.py yang
# sedang dipakai sesi lain) dan dipasang ke modul shapes supaya arch.sign_panel ikut hemat.
TEXT_RES = 2


def _text_via_font(name, body, size=0.02, depth=0.001, coll=None, mat=None, loc=(0, 0, 0), rot=None,
                   align="CENTER", bevel=0.0):
    """Salinan shapes.text dengan resolution_u rendah (hasil mesh identik selain kerapatan kurva)."""
    cu = bpy.data.curves.new(name + "_txt", "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = depth / 2
    cu.bevel_depth = bevel
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.resolution_u = TEXT_RES
    ob = bpy.data.objects.new(name, cu)
    core.link(ob, coll)
    core.place(ob, loc, rot)
    ob = core.apply_modifiers(ob)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.to_mesh(ob.data)
    bm.free()
    if mat is not None:
        core.set_material(ob, mat)
    return core.flat(ob)


shapes.text = _text_via_font
RNG = np.random.default_rng(20261208)

# ------------------------------------------------------------------ palet (hex sRGB)
PAL = dict(
    cream="#EFE6CF",       # plester dinding krem/putih tulang
    dado="#3F6B58",        # cat lis bawah dinding (hijau sekolah)
    green="#2F5D4A",       # trim, kusen, lisplang
    teak="#A8743F",        # meja-kursi kayu jati
    teak_dark="#6B4428",   # daun pintu kayu
    tile="#E4E1DA",        # keramik 40x40
    concrete="#A9A59C",
    roof="#B5562F",        # genteng tanah liat
    brick="#A44B32",       # bata ekspos gerbang/pagar
    mortar="#D9D2C3",
    glass="#A9C3C8",
    board="#F3F3EF",       # whiteboard
    chalk="#28483B",       # papan hijau/papan nama
    alu="#C9CDD0",
    ironwork="#24372F",    # besi pagar cat hijau tua
    red="#C8102E",
    white="#F5F5F2",
    gold="#D8B25A",
    leaf="#4E7A35",
    bark="#5B4535",
    navy="#23395B",
)


def lin(hexstr):
    return core.hex_rgb(hexstr)


def rgb01(hexstr):
    h = hexstr.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


# ------------------------------------------------------------------ noise periodik
def blur(a, r):
    if r <= 0:
        return a
    for ax in (0, 1):
        a = sum(np.roll(a, s, axis=ax) for s in range(-r, r + 1)) / (2 * r + 1)
    return a


def noise(n, r, amp, rng=RNG):
    a = blur(rng.standard_normal((n, n)), r)
    return a / (np.abs(a).max() + 1e-9) * amp


def normal_from_height(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def _image(name, rgb, noncolor=False):
    old = bpy.data.images.get(name)
    if old is not None:
        bpy.data.images.remove(old)
    n = rgb.shape[0]
    im = bpy.data.images.new(name, rgb.shape[1], n, alpha=False)
    im.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    px = np.concatenate([np.clip(rgb, 0, 1), np.ones((n, rgb.shape[1], 1), np.float32)], axis=2)
    im.pixels.foreach_set(px.astype(np.float32).ravel())
    im.update()
    im.pack()
    return im


# ------------------------------------------------------------------ generator tekstur (rgb, height)
def gen_plaster(base):
    n = RES
    c = rgb01(base)
    t = noise(n, 40, 0.035) + noise(n, 6, 0.02) + noise(n, 1, 0.012)
    h = noise(n, 1, 1.0) * 0.6 + noise(n, 4, 1.0) * 0.4
    return c[None, None, :] * (1 + t[..., None]), h, 2.0


def gen_tile():
    n = RES  # 2x2 keramik 40 cm -> tile 0,8 m
    c = rgb01(PAL["tile"])
    rgb = np.tile(c, (n, n, 1)) + noise(n, 1, 0.025)[..., None] + noise(n, 12, 0.02)[..., None]
    h = np.ones((n, n), np.float32)
    half = n // 2
    for i in range(2):
        for j in range(2):
            rgb[i * half:(i + 1) * half, j * half:(j + 1) * half] *= 1 + RNG.uniform(-0.03, 0.03)
    yy, xx = np.mgrid[0:n, 0:n]
    g = ((yy % half) < 3) | ((xx % half) < 3)
    rgb[g] = rgb01("#B9B4A9")
    h[g] = 0.0
    h = blur(h, 1)
    return rgb, h, 0.8


def gen_concrete(base=None):
    n = RES
    c = rgb01(base or PAL["concrete"])
    t = noise(n, 30, 0.06) + noise(n, 3, 0.04) + noise(n, 0, 0.03)
    rgb = c[None, None, :] * (1 + t[..., None])
    spots = RNG.random((n, n)) > 0.997
    rgb[spots] *= 0.8
    h = noise(n, 1, 1.0) + noise(n, 6, 0.5)
    return rgb, h, 2.0


def gen_wood(base):
    n = RES  # tile 1 m, serat sepanjang X
    c = rgb01(base)
    yy, xx = np.mgrid[0:n, 0:n] / n
    warp = noise(n, 24, 1.0)
    ring = np.sin((yy * 22 + warp * 1.6) * 2 * math.pi)
    fine = noise(n, 0, 1.0)
    fine = (fine + np.roll(fine, 1, 1) + np.roll(fine, 2, 1) + np.roll(fine, 3, 1)) / 4
    tone = 1 + ring * 0.07 + fine * 0.05 + noise(n, 40, 0.06)
    rgb = c[None, None, :] * tone[..., None]
    return rgb, ring * 0.3 + fine * 0.7, 1.0


def gen_roof():
    n = RES  # tile 1,2 m: 4 baris x 4 kolom genteng 30 cm
    c = rgb01(PAL["roof"])
    yy, xx = np.mgrid[0:n, 0:n]
    rows, cols = 4, 4
    ph = n // rows
    pw = n // cols
    v = (yy % ph) / ph                       # 0 di bawah baris (bibir genteng), 1 di atas
    off = ((yy // ph) % 2) * (pw // 2)
    u = ((xx + off) % pw) / pw
    wave = np.cos(u * 2 * math.pi) * 0.5 + 0.5  # gelombang genteng
    h = v * 0.6 + wave * 0.4
    shade = 0.78 + 0.22 * v ** 0.6 + (wave - 0.5) * 0.12
    tone = np.ones((n, n), np.float32)
    for r in range(rows):
        for k in range(cols + 1):
            m = (yy // ph == r) & (((xx + off) // pw) % (cols + 1) == k)
            tone[m] = 1 + RNG.uniform(-0.07, 0.07)
    rgb = c[None, None, :] * (shade * tone)[..., None] * (1 + noise(n, 2, 0.04)[..., None])
    lip = v < 0.06
    rgb[lip] *= 0.55
    h[lip] = 0
    return rgb, h, 1.2


def gen_brick():
    n = RES  # tile 1,0 m: bata 23x7 cm + siar 1 cm
    c = rgb01(PAL["brick"])
    yy, xx = np.mgrid[0:n, 0:n]
    rows = 12
    ph = n / rows
    r = (yy / ph).astype(int)
    pw = n / 4
    off = (r % 2) * pw / 2
    col = ((xx + off) / pw).astype(int)
    tone = np.ones((n, n), np.float32)
    for rr in range(rows):
        for k in range(6):
            tone[(r == rr) & (col % 5 == k % 5)] = 1 + RNG.uniform(-0.12, 0.1)
    rgb = c[None, None, :] * tone[..., None] * (1 + noise(n, 1, 0.06)[..., None])
    mort = ((yy % ph) < 4) | (((xx + off) % pw) < 4)
    rgb[mort] = rgb01(PAL["mortar"]) * (1 + noise(n, 0, 0.05)[mort][..., None])
    h = np.where(mort, 0.0, 1.0).astype(np.float32)
    h = blur(h, 1) + noise(n, 0, 0.15)
    return rgb, h, 1.0


def gen_leaf():
    n = RES  # tile 1,5 m: gumpalan daun
    c = rgb01(PAL["leaf"])
    blobs = noise(n, 3, 1.0) + noise(n, 8, 0.6)
    tone = 0.75 + 0.45 * (blobs - blobs.min()) / (np.ptp(blobs) + 1e-9)
    rgb = c[None, None, :] * tone[..., None]
    yellow = rgb01("#8FA64A")
    m = noise(n, 2, 1.0) > 0.55
    rgb[m] = rgb[m] * 0.6 + yellow * 0.4
    return rgb, blobs, 1.5


def gen_bark():
    n = RES
    c = rgb01(PAL["bark"])
    yy, xx = np.mgrid[0:n, 0:n] / n
    grooves = np.abs(np.sin((xx * 9 + noise(n, 20, 0.4)) * math.pi))
    rgb = c[None, None, :] * (0.7 + 0.45 * grooves)[..., None] * (1 + noise(n, 1, 0.08)[..., None])
    return rgb, grooves, 1.0


def gen_paving():
    """Paving blok abu (dipakai polish untuk lantai, bukan aset)."""
    n = RES
    c = rgb01("#9C978E")
    yy, xx = np.mgrid[0:n, 0:n]
    ph = n // 4
    pw = n // 2
    off = ((yy // ph) % 2) * (pw // 2)
    rgb = np.tile(c, (n, n, 1)) * (1 + noise(n, 1, 0.05)[..., None])
    for r in range(4):
        for k in range(3):
            m = (yy // ph == r) & (((xx + off) // pw) % 3 == k)
            rgb[m] *= 1 + RNG.uniform(-0.06, 0.06)
    g = ((yy % ph) < 3) | (((xx + off) % pw) < 3)
    rgb[g] *= 0.7
    return rgb, np.where(g, 0.0, 1.0), 1.0


GENERATORS = {
    "SCH_Plaster": (lambda: gen_plaster(PAL["cream"]), 0.85, 0.0, 1.5),
    "SCH_Dado": (lambda: gen_plaster(PAL["dado"]), 0.6, 0.0, 1.5),
    "SCH_Tile": (gen_tile, 0.3, 0.0, 3.0),
    "SCH_Concrete": (gen_concrete, 0.9, 0.0, 2.0),
    "SCH_Teak": (lambda: gen_wood(PAL["teak"]), 0.5, 0.0, 1.5),
    "SCH_DoorWood": (lambda: gen_wood(PAL["teak_dark"]), 0.45, 0.0, 1.5),
    "SCH_Roof": (gen_roof, 0.7, 0.0, 6.0),
    "SCH_Brick": (gen_brick, 0.85, 0.0, 4.0),
    "SCH_Leaf": (gen_leaf, 0.8, 0.0, 3.0),
    "SCH_Bark": (gen_bark, 0.9, 0.0, 4.0),
}

# bahan konstan: (hex, roughness, metallic, extra)
CONST = {
    "SCH_Trim": (PAL["green"], 0.45, 0.0, {}),
    "SCH_Glass": (PAL["glass"], 0.05, 0.0, {"alpha": 0.38}),
    "SCH_Whiteboard": (PAL["board"], 0.12, 0.0, {}),
    "SCH_SignGreen": (PAL["chalk"], 0.5, 0.0, {}),
    "SCH_SignText": (PAL["white"], 0.4, 0.0, {}),
    "SCH_Gold": (PAL["gold"], 0.35, 0.35, {}),  # metal penuh tampak hitam di Three tanpa env map
    "SCH_Alu": (PAL["alu"], 0.4, 0.15, {}),     # aluminium cat/anodized; lihat catatan SCH_Gold
    "SCH_Iron": (PAL["ironwork"], 0.45, 0.4, {}),
    "SCH_Red": (PAL["red"], 0.5, 0.0, {}),
    "SCH_White": (PAL["white"], 0.5, 0.0, {}),
    "SCH_Navy": (PAL["navy"], 0.5, 0.0, {}),
    "SCH_Black": ("#1E1F21", 0.5, 0.0, {}),
    "SCH_Yellow": ("#E3B22B", 0.5, 0.0, {}),
    "SCH_GreenBin": ("#2E8B4E", 0.5, 0.0, {}),
    "SCH_Orange": ("#E06A2C", 0.5, 0.0, {}),
    "SCH_Lamp": ("#FFF4DA", 0.3, 0.0, {"emission": 4.0}),
    "SCH_Paper": ("#F1EBDD", 0.7, 0.0, {}),
    "SCH_Blue": ("#3D78B5", 0.5, 0.0, {}),
    "SCH_Pink": ("#E58FA6", 0.6, 0.0, {}),
    "SCH_Cork": ("#B88A57", 0.85, 0.0, {}),
    "SCH_Soil": ("#5A4030", 0.95, 0.0, {}),
    "SCH_Plant": ("#3F7A3A", 0.75, 0.0, {}),
    "SCH_Rubber": ("#202122", 0.8, 0.0, {}),
}

TILE = {}


def material(name):
    """Material bernama tetap (dibuat sekali per sesi Blender)."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    if name in GENERATORS:
        fn, rough, metal, nstr = GENERATORS[name]
        # seed per nama material -> tekstur identik apa pun urutan/subset aset yang dibangun (build reprodusibel)
        RNG.bit_generator.state = np.random.default_rng(zlib.crc32(name.encode())).bit_generator.state
        rgb, h, tile = fn()
        col = _image(name + "_col", rgb.astype(np.float32))
        nrm = _image(name + "_nrm", normal_from_height(h.astype(np.float32), nstr).astype(np.float32), True)
        uvn = nt.nodes.new("ShaderNodeUVMap")
        uvn.uv_map = "UVMap"
        tc = nt.nodes.new("ShaderNodeTexImage")
        tc.image = col
        nt.links.new(uvn.outputs["UV"], tc.inputs["Vector"])
        nt.links.new(tc.outputs["Color"], b.inputs["Base Color"])
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = nrm
        nt.links.new(uvn.outputs["UV"], tn.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.uv_map = "UVMap"
        nm.inputs["Strength"].default_value = 1.0
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        TILE[name] = tile
        m.diffuse_color = (*lin(PAL["cream"]), 1)
    else:
        hexc, rough, metal, extra = CONST[name]
        b.inputs["Base Color"].default_value = (*lin(hexc), 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if "alpha" in extra:
            b.inputs["Alpha"].default_value = extra["alpha"]
            try:
                m.surface_render_method = "BLENDED"
            except Exception:
                pass
        if "emission" in extra:
            b.inputs["Emission Color"].default_value = (*lin(hexc), 1)
            b.inputs["Emission Strength"].default_value = extra["emission"]
        m.diffuse_color = (*lin(hexc), 1)
        TILE[name] = 1.0
    return m


# ------------------------------------------------------------------ geometri helper
class Asset:
    """Pengumpul bagian satu aset. Semua koordinat lokal Blender: X kanan, -Y depan, Z atas."""

    def __init__(self, name):
        self.name = name
        self.coll = core.collection(name)
        self.parts = []

    def add(self, o):
        self.parts.append(o)
        return o

    def box(self, x0, x1, y0, y1, z0, z1, mat, bevel=0.006, rot=None):
        o = shapes.box(f"{self.name}_b{len(self.parts)}", (x1 - x0, y1 - y0, z1 - z0), self.coll,
                       material(mat), loc=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                       bevel=bevel, segments=1)
        if rot is not None:
            o.rotation_euler = [math.radians(a) for a in rot]
        return self.add(o)

    def cbox(self, cx, cy, cz, sx, sy, sz, mat, bevel=0.006):
        return self.box(cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, cz - sz / 2, cz + sz / 2,
                        mat, bevel)

    def cyl(self, x, y, z0, r, h, mat, verts=12, r_top=None, rot=None):
        o = shapes.cylinder(f"{self.name}_c{len(self.parts)}", r, h, verts, self.coll, material(mat),
                            loc=(x, y, z0), base=True, bevel=0, radius_top=r_top)
        if rot is not None:
            o.rotation_euler = [math.radians(a) for a in rot]
        return self.add(o)

    def text(self, body, x, y, z, size, mat="SCH_SignText", facing="-Y", depth=0.006, max_w=None,
             align="CENTER"):
        """Teks timbul berdiri. facing: -Y (depan), +Y, +X, -X."""
        o = shapes.text(f"{self.name}_t{len(self.parts)}", body, size=size, depth=depth, coll=self.coll,
                        mat=material(mat), align=align)
        xs = [v.co.x for v in o.data.vertices]
        if max_w and xs and max(xs) - min(xs) > max_w:
            o.data.transform(Matrix.Scale(max_w / (max(xs) - min(xs)), 4))
        m = Matrix.Rotation(math.radians(90), 4, "X")
        spin = {"-Y": 0, "+X": 90, "+Y": 180, "-X": -90}[facing]
        m = Matrix.Rotation(math.radians(spin), 4, "Z") @ m
        o.data.transform(m)
        o.location = (x, y, z)
        return self.add(o)

    def link(self, src, loc, rot_z=0.0):
        """Salinan linked (modul berulang, mis. meja siswa) -- dijoin saat finalize."""
        d = src.copy()
        self.coll.objects.link(d)
        d.location = loc
        d.rotation_euler = (0, 0, math.radians(rot_z))
        return self.add(d)


def module(name, builder):
    """Bangun modul berulang (meja/kursi) sebagai satu objek mesh tersembunyi di origin."""
    sub = Asset(name)
    builder(sub)
    obj = join_parts(sub.parts, name)
    # origin objek hasil join = origin bagian pertama; bake ke mesh supaya origin modul = (0,0,0)
    # (tanpa ini salinan link(loc=...) bergeser setinggi origin bagian pertama -> meja tenggelam)
    core.sync()
    obj.data.transform(obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)
    obj.hide_render = True
    return obj


def apply_all(objs):
    """Terapkan modifier (bevel/boolean/weighted normal) lewat operator convert: normal kustom tetap."""
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    keep = []
    # cutter boolean harus terlihat di view layer saat convert; objek yang di-hide_set() tidak
    # ikut dievaluasi depsgraph viewport -> boolean diam-diam tidak memotong (dinding tanpa lubang).
    for c in bpy.data.objects:
        if c.get("bkit_cutter") and c.name in vl.objects:
            c.hide_set(False)
            c.hide_render = True
    core.sync()
    for o in objs:
        if o.get("bkit_cutter"):
            continue
        o.hide_set(False)
        o.select_set(True)
        keep.append(o)
    if not keep:
        return []
    # kebijakan web: bevel 1 segmen (tepi tetap menangkap cahaya, ~3x lebih hemat dari 3 segmen);
    # panel kaca tipis tanpa bevel
    for o in keep:
        for md in o.modifiers:
            if md.type == "BEVEL":
                md.segments = 1
                if "_G" in o.name and o.dimensions.y < 0.03:
                    md.width = 0.0
    vl.objects.active = keep[0]
    bpy.ops.object.convert(target="MESH")
    return [o for o in bpy.context.selected_objects]


def join_parts(parts, name):
    objs = []
    for p in parts:
        objs.append(p)
        objs.extend(c for c in core.children_recursive(p))
    cutters = [o for o in objs if o.get("bkit_cutter")]
    objs = [o for o in objs if o.type in {"MESH", "FONT", "CURVE"} and not o.get("bkit_cutter")]
    # anak (kusen, gagang) -> lepas parent dengan transform dunia dipertahankan
    core.sync()
    for o in objs:
        if o.parent is not None:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
    for o in objs:
        if o.data is not None and o.data.users > 1:
            o.data = o.data.copy()  # salinan linked -> data unik sebelum convert/join
    objs = apply_all(objs)
    if os.environ.get("SCH_DEBUG_TRIS"):
        stats = []
        for o in objs:
            o.data.calc_loop_triangles()
            stats.append((len(o.data.loop_triangles), o.name))
        stats.sort(reverse=True)
        import re as _re
        groups = {}
        for t, nm in stats:
            key = _re.sub(r"[0-9.]+$", "", nm.split("_")[-1] if "_" in nm else nm)
            key = _re.sub(r"[0-9]+", "", key)
            groups[key] = groups.get(key, 0) + t
        print(f"[tris] {name}: total={sum(s[0] for s in stats)} n={len(stats)} "
              f"groups={sorted(groups.items(), key=lambda kv: -kv[1])[:14]}")
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    vl.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    out = vl.objects.active
    out.name = name
    out.data.name = name
    # buang HANYA cutter milik bagian yang baru dijoin. (Versi awal menghapus semua cutter di scene:
    # modul meja yang dirakit sesudah dinding ikut menghapus cutter dinding -> jendela tidak berlubang.)
    for o in cutters:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    return out


def clean(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges)
    bad = [f for f in bm.faces if f.calc_area() < 1e-9]
    if bad:
        bmesh.ops.delete(bm, geom=bad, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def box_uv(obj):
    """UV box-projection berskala dunia per material (tile meter dari generator)."""
    me = obj.data
    uvl = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    for l in list(me.uv_layers):
        if l.name != "UVMap":
            me.uv_layers.remove(l)
    me.uv_layers.active = me.uv_layers["UVMap"]
    uvd = me.uv_layers["UVMap"].data
    verts = me.vertices
    for p in me.polygons:
        m = me.materials[p.material_index] if p.material_index < len(me.materials) else None
        base = m.name.split(".")[0] if m else ""
        t = TILE.get(base, 1.0)
        n = p.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            co = verts[me.loops[li].vertex_index].co
            if ax == 2:
                u, v = co.x * (1 if n.z > 0 else -1), co.y
            elif ax == 1:
                u, v = co.x * (-1 if n.y > 0 else 1), co.z
            else:
                u, v = co.y * (1 if n.x > 0 else -1), co.z
            uvd[li].uv = (u / t, v / t)
    return obj


def finalize(asset, name=None):
    """Join semua bagian -> satu mesh, bersihkan, UV, origin dasar-tengah. Kembalikan objek."""
    name = name or asset.name
    obj = join_parts(asset.parts, name)
    clean(obj)
    core.sync()
    # bake transform objek ke mesh, lalu origin ke dasar-tengah bbox
    obj.data.transform(obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)
    vs = [v.co for v in obj.data.vertices]
    lo = Vector([min(v[i] for v in vs) for i in range(3)])
    hi = Vector([max(v[i] for v in vs) for i in range(3)])
    off = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    obj.data.transform(Matrix.Translation(off * -1))
    obj["sch_offset"] = [round(off.x, 5), round(off.y, 5), round(off.z, 5)]  # koordinat builder -> lokal GLB
    normalize_slots(obj)
    box_uv(obj)
    obj.data.update()
    return obj


def normalize_slots(obj):
    """Slot kosong (muka potongan boolean mewarisi cutter tanpa material) -> SCH_Plaster (kusen lubang);
    material non-SCH (gagang pintu bkit 'steel_satin') -> SCH_Alu; lalu gabungkan slot ganda."""
    me = obj.data
    target = []
    for m in me.materials:
        if m is None:
            target.append(material("SCH_Plaster"))
        elif not m.name.startswith("SCH_"):
            target.append(material("SCH_Alu"))
        else:
            target.append(m)
    uniq = []
    for m in target:
        if m not in uniq:
            uniq.append(m)
    remap = [uniq.index(m) for m in target]
    idx = [0] * len(me.polygons)
    me.polygons.foreach_get("material_index", idx)
    me.materials.clear()
    for m in uniq:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", [remap[i] if i < len(remap) else 0 for i in idx])
    me.update()


def dims(obj):
    vs = [v.co for v in obj.data.vertices]
    lo = [min(v[i] for v in vs) for i in range(3)]
    hi = [max(v[i] for v in vs) for i in range(3)]
    return [hi[i] - lo[i] for i in range(3)], lo, hi


def tris(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def export(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    obj.hide_set(False)
    obj.hide_render = False
    obj.select_set(True)
    vl.objects.active = obj
    kw = dict(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
              export_yup=True, export_texcoords=True, export_normals=True, export_materials="EXPORT",
              export_cameras=False, export_lights=False, export_animations=False,
              export_image_format="JPEG", export_jpeg_quality=85, export_extras=False)
    props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    bpy.ops.export_scene.gltf(**{k: v for k, v in kw.items() if k in props or k == "filepath"})
    return path


# ------------------------------------------------------------------ render QC
def sky_and_sun(strength=1.0, sun_rot=(52, 0, 35)):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("SCH_Sky")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    # langit gradasi sederhana (fill biru lembut, dapat dikontrol; sky Nishita terlalu terang)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.5
    ramp.color_ramp.elements[0].color = (0.62, 0.6, 0.56, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.42, 0.58, 0.85, 1)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.55 * strength
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    ld = bpy.data.lights.new("SCH_Sun", "SUN")
    ld.energy = 3.2 * strength
    ld.angle = math.radians(2.5)
    ld.color = (1.0, 0.96, 0.9)
    so = bpy.data.objects.new("SCH_Sun", ld)
    sc.collection.objects.link(so)
    so.rotation_euler = [math.radians(a) for a in sun_rot]
    return so


def render_setup(res=(1200, 800), samples=48):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    from bkit import render as brender
    brender.use_gpu()
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    try:
        sc.view_settings.view_transform = "AgX"
    except TypeError:
        sc.view_settings.view_transform = "Filmic"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look
            break
        except TypeError:
            continue
    sc.view_settings.exposure = 0.0
    return sc


def shoot(path, target, direction, dist, lens=40, ortho=None):
    sc = bpy.context.scene
    cam = sc.camera
    if cam is None:
        cd = bpy.data.cameras.new("SCH_Cam")
        cam = bpy.data.objects.new("SCH_Cam", cd)
        sc.collection.objects.link(cam)
        sc.camera = cam
    cam.data.clip_end = 2000
    cam.data.lens = lens
    if ortho:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = ortho
    else:
        cam.data.type = "PERSP"
    t = Vector(target)
    d = Vector(direction).normalized()
    cam.location = t + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    if abs(d.z) > 0.999:
        cam.rotation_euler = (0, 0, 0)  # tampak atas: utara (+Y Blender = -Z Three) di atas gambar
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return path
