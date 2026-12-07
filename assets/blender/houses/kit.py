"""Kit komponen rumah AGORA: material bertekstur, pembangun mesh ber-UV, dan bagian rumah yang dipakai ulang.

Konvensi (Blender, satuan meter, Z ke atas):
- Rumah dibangun di titik asal. Pusat denah di (0, 0), tanah di z = 0.
- Pintu depan menghadap -Y. Setelah ekspor glTF (+Y up), -Y Blender menjadi +Z Three.js.
- Bingkai dinding (`wall_frame`): x menyusuri dinding (kiri ke kanan bila dilihat dari luar),
  y negatif = keluar dari dinding, z ke atas, titik asal di tengah dinding pada tanah.
- Bingkai lereng atap (`slope_frame`): x menyusuri bubungan, y naik dari tepi atap ke bubungan, z keluar dari atap.

Tekstur: PBR CC0 dari Poly Haven yang sama dengan map (map-generator/work/ph/textures, diunduh
`map-generator/fetch_assets.py`). Dua tekstur turunan dibuat saat build (tidak disimpan di git):
jerami keemasan dari reed_roof_03 dan kayu cat dari weathered_brown_planks.

UV: setiap primitif dipetakan di ruang lokalnya sendiri dalam meter, jadi serat kayu mengikuti panjang balok.
Genteng, slate, batu, dan lapisan jerami memakai jendela tekstur acak seukuran satu unsur
sehingga tiap genteng/batu punya noda dan warna sendiri.
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PH_TEX = os.path.join(REPO, "assets", "blender", "map-generator", "work", "ph", "textures")
WORK = os.path.join(HERE, "work")

# ---------------------------------------------------------------- warna


def lin(hexcol):
    h = hexcol.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


# ---------------------------------------------------------------- gambar tekstur
_IMG = {}


def load_img(name, noncolor=False):
    key = (name, noncolor)
    if key in _IMG:
        return _IMG[key]
    path = os.path.join(PH_TEX, name + ".jpg")
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path} tidak ada. Jalankan dulu: python assets/blender/map-generator/fetch_assets.py")
    im = bpy.data.images.load(path, check_existing=False)
    im.name = "House_" + name
    im.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    _IMG[key] = im
    return im


def derived_img(name, src, fn, size=1024):
    """Tekstur turunan: piksel `src` diolah `fn(array Nx4) -> array Nx4`, disimpan ke work/<name>.png (tidak di git)."""
    import numpy as np

    key = (name, False)
    if key in _IMG:
        return _IMG[key]
    os.makedirs(WORK, exist_ok=True)
    path = os.path.join(WORK, name + ".png")
    s = load_img(src)
    w, h = s.size
    px = np.empty(w * h * 4, dtype=np.float32)
    s.pixels.foreach_get(px)
    out = fn(px.reshape(-1, 4)).astype(np.float32).ravel()
    im = bpy.data.images.new("House_" + name, w, h, alpha=False)
    im.colorspace_settings.name = "sRGB"
    im.pixels.foreach_set(out)
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    if max(w, h) > size:
        im.scale(size, size)
    _IMG[key] = im
    return im


def thatch_gold(px):
    """Jerami keemasan: kecerahan asli reed_roof_03 diwarnai kuning jerami; sedikit warna asli (lumut) dipertahankan.
    Gambar JPG/PNG 8-bit di Blender menyimpan nilai sRGB apa adanya, jadi warna emas ditulis dalam sRGB."""
    import numpy as np

    lum = px[:, :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    k = np.clip((lum / lum.mean()) ** 1.3, 0.35, 1.6)[:, None]
    gold = np.array((0.94, 0.71, 0.27), dtype=np.float32)
    out = px.copy()
    out[:, :3] = np.clip(gold * k * 0.9 + px[:, :3] * 0.1, 0, 1)
    out[:, 3] = 1.0
    return out


def wood_paint(px):
    """Kayu cat: papan lapuk dijadikan abu-abu terang (serat tetap) supaya bisa diwarnai biru/hijau/merah."""
    import numpy as np

    lum = px[:, :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    v = np.clip(0.62 * (lum / lum.mean()) ** 0.9, 0.08, 1.0)
    out = px.copy()
    out[:, 0] = out[:, 1] = out[:, 2] = v
    out[:, 3] = 1.0
    return out


# ---------------------------------------------------------------- material
# key: (tekstur dasar, meter per ulangan tekstur, warna pengali, roughness, emisi, normal map, jendela-sel)
# jendela-sel (cols, rows, v0, v1): unsur kecil (genteng/batu) memakai satu sel acak dari tekstur.
SPECS = {
    "plaster": dict(tex="white_stucco_02", S=2.2, tint="#f1dfba", nor="white_stucco_02"),
    "plaster_shade": dict(tex="white_stucco_02", S=2.2, tint="#e2cba0", nor="white_stucco_02"),
    "timber": dict(tex="dark_wood", S=1.6, tint="#d2a77c", nor="dark_wood"),
    "timber_dark": dict(tex="dark_wood", S=1.6, tint="#a3805f", nor="dark_wood"),
    "timber_light": dict(tex="medieval_wood", S=1.4, tint="#d8b48c", nor="medieval_wood"),
    "plank": dict(tex="weathered_brown_planks", S=1.6, tint="#e9c9a2", nor="weathered_brown_planks"),
    "plank_dark": dict(tex="weathered_brown_planks", S=1.6, tint="#b9946e", nor="weathered_brown_planks"),
    "plank_light": dict(tex="weathered_brown_planks", S=1.6, tint="#ffe0b8", nor="weathered_brown_planks"),
    "door": dict(tex="medieval_wood", S=1.2, tint="#d39a62", nor="medieval_wood"),
    "door_dark": dict(tex="medieval_wood", S=1.2, tint="#8a5a36", nor="medieval_wood"),
    "stone": dict(tex="stone_wall", S=3.2, tint="#d9d2c6", nor="stone_wall", cell=(7, 8, 0.0, 1.0)),
    "stone_dark": dict(tex="stone_wall", S=3.2, tint="#aaa298", nor="stone_wall", cell=(7, 8, 0.0, 1.0)),
    "stone_light": dict(tex="stone_wall", S=3.2, tint="#f2ece2", nor="stone_wall", cell=(7, 8, 0.0, 1.0)),
    "stone_warm": dict(tex="stone_wall", S=3.2, tint="#e8d6bd", nor="stone_wall", cell=(7, 8, 0.0, 1.0)),
    "mortar": dict(tex="stone_wall", S=2.0, tint="#8f877c", nor="stone_wall"),
    "clay": dict(tex="clay_roof_tiles_02", S=1.4, tint="#ffffff", nor="clay_roof_tiles_02", cell=(12, 14, 0.0, 1.0)),
    "clay_dark": dict(tex="clay_roof_tiles_02", S=1.4, tint="#d9b4a4", nor="clay_roof_tiles_02", cell=(12, 14, 0.0, 1.0)),
    "clay_light": dict(tex="clay_roof_tiles_02", S=1.4, tint="#ffe8d4", nor="clay_roof_tiles_02", cell=(12, 14, 0.0, 1.0)),
    "slate": dict(tex="roof_slates_03", S=1.6, tint="#a9c0ff", nor="roof_slates_03", cell=(22, 29, 0.0, 0.93)),
    "slate_dark": dict(tex="roof_slates_03", S=1.6, tint="#8aa0dc", nor="roof_slates_03", cell=(22, 29, 0.0, 0.93)),
    "slate_light": dict(tex="roof_slates_03", S=1.6, tint="#c4d4ff", nor="roof_slates_03", cell=(22, 29, 0.0, 0.93)),
    "straw": dict(der="thatch_gold", S=1.8, tint="#ffffff", nor="reed_roof_03", cell=(1, 1, 0.02, 0.70)),
    "straw_dark": dict(der="thatch_gold", S=1.8, tint="#d9b98c", nor="reed_roof_03", cell=(1, 1, 0.02, 0.70)),
    "straw_light": dict(der="thatch_gold", S=1.8, tint="#fff3cf", nor="reed_roof_03", cell=(1, 1, 0.02, 0.70)),
    "shutter_blue": dict(der="wood_paint", S=1.0, tint="#3f74b8", nor="weathered_brown_planks", rough=0.7),
    "shutter_green": dict(der="wood_paint", S=1.0, tint="#6b8f3c", nor="weathered_brown_planks", rough=0.7),
    "shutter_red": dict(der="wood_paint", S=1.0, tint="#b23a2f", nor="weathered_brown_planks", rough=0.7),
    "soil": dict(tex="farm_soil", S=1.0, tint="#c9a98a", nor="farm_soil"),
    "mat_rug": dict(tex="farm_soil", S=0.6, tint="#e0b070"),
    "iron": dict(color="#2c2a28", rough=0.45, metal=0.5),
    "glass": dict(color="#ffa24a", rough=0.3, emit=0.55),
    "glass_dark": dict(color="#3b4a5a", rough=0.25),
    "lamp": dict(color="#ffd27a", rough=0.4, emit=4.0),
    "pot": dict(tex="clay_roof_tiles_02", S=0.8, tint="#e8a080", nor="clay_roof_tiles_02"),
    "leaf": dict(color="#4f8f32"), "leaf_dark": dict(color="#3c722a"),
    "fl_red": dict(color="#d9302c", rough=0.7), "fl_yellow": dict(color="#f2c12e", rough=0.7),
    "fl_white": dict(color="#f3eee0", rough=0.7), "fl_purple": dict(color="#9a6ad0", rough=0.7),
    "fl_orange": dict(color="#f08a24", rough=0.7), "fl_pink": dict(color="#ec8fb4", rough=0.7),
}
DERIVED = {"thatch_gold": ("reed_roof_03", thatch_gold), "wood_paint": ("weathered_brown_planks", wood_paint)}
MATS = {}


def _material(key, spec):
    name = "House_" + key
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old)
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = spec.get("rough", 0.85)
    bsdf.inputs["Metallic"].default_value = spec.get("metal", 0.0)
    img = None
    if "tex" in spec:
        img = load_img(spec["tex"] + "_Diffuse")
    elif "der" in spec:
        src, fn = DERIVED[spec["der"]]
        img = derived_img(spec["der"], src + "_Diffuse", fn)
    if img is not None:
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = img
        tint = nt.nodes.new("ShaderNodeMix")
        tint.data_type = "RGBA"
        tint.blend_type = "MULTIPLY"
        tint.inputs[0].default_value = 1.0
        a, b = [s for s in tint.inputs if s.type == "RGBA"]
        nt.links.new(tx.outputs["Color"], a)
        b.default_value = (*lin(spec.get("tint", "#ffffff")), 1.0)
        nt.links.new(tint.outputs[2], bsdf.inputs["Base Color"])
        if spec.get("nor"):
            nm_img = load_img(spec["nor"] + "_nor_gl", noncolor=True)
            nx = nt.nodes.new("ShaderNodeTexImage")
            nx.image = nm_img
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = spec.get("nstr", 1.0)
            nt.links.new(nx.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        m.diffuse_color = (*lin(spec.get("tint", "#ffffff")), 1.0)
    else:
        c = lin(spec["color"])
        bsdf.inputs["Base Color"].default_value = (*c, 1.0)
        m.diffuse_color = (*c, 1.0)
    if spec.get("emit"):
        c = lin(spec.get("color", "#ffffff"))
        bsdf.inputs["Emission Color"].default_value = (*c, 1.0)
        bsdf.inputs["Emission Strength"].default_value = spec["emit"]
    return m


def materials():
    for key, spec in SPECS.items():
        MATS[key] = _material(key, spec)
    return MATS


# ---------------------------------------------------------------- pembangun mesh


class Builder:
    """Menggabungkan banyak primitif jadi satu mesh ber-UV. Matriks bertumpuk (push/pop) untuk bingkai lokal."""

    def __init__(self, name, seed=0):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.verify()
        self.keys = []
        self.stack = [Matrix.Identity(4)]
        self.rng = random.Random(seed)

    @property
    def M(self):
        return self.stack[-1]

    def push(self, m):
        self.stack.append(self.stack[-1] @ m)

    def pop(self):
        self.stack.pop()

    def _mi(self, key):
        if key not in SPECS:
            raise KeyError(f"material tidak dikenal: {key}")
        if key not in self.keys:
            self.keys.append(key)
        return self.keys.index(key)

    # -- UV: proyeksi kotak di ruang lokal primitif (meter), opsional jendela sel acak
    def _uv(self, faces, key, win=False, smooth=False):
        spec = SPECS[key]
        S = spec.get("S", 1.0)
        cell = spec.get("cell")
        rng = self.rng
        mi = self._mi(key)
        if cell and win:
            cols, rows, v0, v1 = cell
            cu = rng.randrange(cols) / cols
            nrows = max(1, int(round((v1 - v0) * rows)))
            cv = v0 + rng.randrange(nrows) / rows
            du, dv = 1.0 / cols, 1.0 / rows
        else:
            ou, ov = rng.random(), rng.random()
        for f in faces:
            f.material_index = mi
            f.smooth = smooth
            n = f.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            a, b = [(1, 2), (0, 2), (0, 1)][ax]
            if cell and win:
                cos = [lp.vert.co for lp in f.loops]
                lo_a, hi_a = min(c[a] for c in cos), max(c[a] for c in cos)
                lo_b, hi_b = min(c[b] for c in cos), max(c[b] for c in cos)
                for lp in f.loops:
                    c = lp.vert.co
                    fa = (c[a] - lo_a) / (hi_a - lo_a) if hi_a > lo_a else 0.5
                    fb = (c[b] - lo_b) / (hi_b - lo_b) if hi_b > lo_b else 0.5
                    lp[self.uv].uv = (cu + fa * du, cv + fb * dv)
            else:
                for lp in f.loops:
                    c = lp.vert.co
                    lp[self.uv].uv = (c[a] / S + ou, c[b] / S + ov)

    def _place(self, verts, local):
        bmesh.ops.transform(self.bm, matrix=self.M @ local, verts=verts)

    def box(self, key, loc, size, rot=(0, 0, 0), win=False):
        """Kotak. UV di ruang lokal (meter): sisi terpanjang searah u, jadi serat kayu mengikuti panjang balok."""
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        verts = res["verts"]
        for v in verts:
            v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
        faces = list({f for v in verts for f in v.link_faces})
        for f in faces:
            f.normal_update()
        self._uv(faces, key, win=win)
        self._place(verts, Matrix.LocRotScale(Vector(loc), Euler(rot), Vector((1, 1, 1))))

    def cyl(self, key, loc, r1, r2, h, rot=(0, 0, 0), seg=8, scale=(1, 1, 1), smooth=False):
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r1, radius2=r2, depth=h)
        verts = res["verts"]
        for v in verts:
            v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
        faces = list({f for v in verts for f in v.link_faces})
        for f in faces:
            f.normal_update()
        self._uv(faces, key, smooth=smooth)
        self._place(verts, Matrix.LocRotScale(Vector(loc), Euler(rot), Vector((1, 1, 1))))

    def ico(self, key, loc, r, scale=(1, 1, 1), sub=1):
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=r)
        verts = res["verts"]
        for v in verts:
            v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
        faces = list({f for v in verts for f in v.link_faces})
        for f in faces:
            f.normal_update()
        self._uv(faces, key, smooth=True)
        self._place(verts, Matrix.Translation(Vector(loc)))

    def beam(self, key, p0, p1, w, t, normal=(0, -1, 0)):
        """Balok dari p0 ke p1. Lebar w sejajar permukaan, tebal t searah `normal`. Serat kayu searah balok."""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        x = d.normalized()
        n = Vector(normal)
        z = (n - x * n.dot(x)).normalized()
        y = z.cross(x)
        R = Matrix((x, y, z)).transposed().to_4x4()
        res = bmesh.ops.create_cube(self.bm, size=1.0)
        verts = res["verts"]
        for v in verts:
            v.co = Vector((v.co.x * d.length, v.co.y * w, v.co.z * t))
        faces = list({f for v in verts for f in v.link_faces})
        for f in faces:
            f.normal_update()
        self._uv(faces, key)
        self._place(verts, Matrix.Translation((p0 + p1) / 2) @ R)

    def prism(self, key, pts, y0, y1):
        """Prisma dari poligon 2D (u, z) di bidang x-z lokal, tebal dari y0 ke y1."""
        a = [self.bm.verts.new(Vector((u, y0, z))) for u, z in pts]
        b = [self.bm.verts.new(Vector((u, y1, z))) for u, z in pts]
        faces = [self.bm.faces.new(a[::-1]), self.bm.faces.new(b)]
        n = len(pts)
        for i in range(n):
            j = (i + 1) % n
            faces.append(self.bm.faces.new((a[i], a[j], b[j], b[i])))
        for f in faces:
            f.normal_update()
        self._uv(faces, key)
        self._place(a + b, Matrix.Identity(4))

    def surface(self, key, rows, win=False, closed_rows=False):
        """Permukaan grid dari baris-baris titik lokal. UV dari posisi grid (cocok untuk jerami)."""
        vs = [[self.bm.verts.new(Vector(p)) for p in row] for row in rows]
        faces = []
        for i in range(len(vs) - 1):
            for j in range(len(vs[i]) - 1):
                faces.append(self.bm.faces.new((vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j])))
        mi = self._mi(key)
        spec = SPECS[key]
        S = spec.get("S", 1.0)
        cell = spec.get("cell")
        v0, v1 = (cell[2], cell[3]) if cell else (0.0, 1.0)
        ou = self.rng.random()
        nr = len(vs)
        row_of = {v: i for i, row in enumerate(vs) for v in row}
        # u = jarak sepanjang baris (meter / S); v = urutan baris dipetakan ke [v0, v1], jadi satu lapisan jerami
        # memakai satu pita tekstur utuh (tanpa jahitan di tengah lapisan)
        for f in faces:
            f.material_index = mi
            f.smooth = True
            for lp in f.loops:
                i = row_of[lp.vert]
                lp[self.uv].uv = (lp.vert.co.x / S + ou, v1 - (v1 - v0) * i / max(1, nr - 1))
        self._place([v for row in vs for v in row], Matrix.Identity(4))
        return faces

    def finish(self, coll, parent=None):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts[:], dist=1e-5)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for key in self.keys:
            me.materials.append(MATS[key])
        ob = bpy.data.objects.new(self.name, me)
        coll.objects.link(ob)
        ob.parent = parent
        return ob


# ---------------------------------------------------------------- bingkai


def T(x, y, z):
    return Matrix.Translation((x, y, z))


def Rz(a):
    return Matrix.Rotation(a, 4, "Z")


def wall_frame(side, W, D):
    """Bingkai dinding: front (-Y), back (+Y), left (-X), right (+X). Mengembalikan (matriks, panjang dinding)."""
    if side == "front":
        x, y, o, L = (1, 0, 0), (0, 1, 0), (0, -D / 2), W
    elif side == "back":
        x, y, o, L = (-1, 0, 0), (0, -1, 0), (0, D / 2), W
    elif side == "left":
        x, y, o, L = (0, -1, 0), (1, 0, 0), (-W / 2, 0), D
    else:
        x, y, o, L = (0, 1, 0), (-1, 0, 0), (W / 2, 0), D
    m = Matrix(((x[0], y[0], 0, o[0]), (x[1], y[1], 0, o[1]), (0, 0, 1, 0), (0, 0, 0, 1)))
    return m, L


def slope_frame(s, X, Y, zb, rh):
    """Bingkai lereng atap pelana (bubungan sejajar X). s = -1 lereng depan, +1 lereng belakang.
    x menyusuri bubungan, y naik ke bubungan, z keluar dari atap. Titik asal di tepi bawah (y = s*Y, z = zb)."""
    th = math.atan2(rh, Y)
    c, sn = math.cos(th), math.sin(th)
    if s < 0:
        x, u, n = (1, 0, 0), (0, c, sn), (0, -sn, c)
    else:
        x, u, n = (-1, 0, 0), (0, -c, sn), (0, sn, c)
    m = Matrix(((x[0], u[0], n[0], 0), (x[1], u[1], n[1], s * Y), (x[2], u[2], n[2], zb), (0, 0, 0, 1)))
    return m, math.hypot(Y, rh)


# ---------------------------------------------------------------- dinding

STONES = ("stone", "stone_dark", "stone_light", "stone_warm")


def stone_plinth(b, rng, W, D, h, rows=2, out=0.12, below=0.0):
    """Alas batu: inti kotak + blok batu satu per satu di keliling dinding (tiap blok satu batu dari tekstur).
    below: fondasi batu di bawah tanah (m) untuk tanah yang sedikit miring, supaya alas tidak tampak melayang."""
    b.box("mortar", (0, 0, (h - below) / 2), (W + out, D + out, h + below))
    rh = h / rows
    extra = int(math.ceil(below / rh - 1e-6)) if below > 0 else 0
    for side in ("front", "back", "left", "right"):
        m, L = wall_frame(side, W, D)
        b.push(m)
        for r in range(-extra, rows):
            u = -L / 2 - out + (0.25 if r % 2 else 0.0)
            while u < L / 2 + out - 0.05:
                bw = min(rng.uniform(0.38, 0.62), L / 2 + out - u)
                if bw > 0.08:
                    bh = rh * rng.uniform(0.84, 0.97)
                    b.box(rng.choice(STONES), (u + bw / 2, -out * 0.5 - rng.uniform(0.0, 0.05), r * rh + rh / 2),
                          (bw - 0.05, out + 0.18, bh), win=True)
                u += bw
        b.pop()


def plaster_walls(b, W, D, z0, z1, key="plaster"):
    b.box(key, (0, 0, (z0 + z1) / 2), (W, D, z1 - z0))


def half_timber(b, L, z0, z1, posts, braces=(), rails=(), t=0.1, w=0.18):
    """Rangka kayu di bidang dinding (bingkai dinding sudah di-push).
    posts: posisi u tiang; rails: ketinggian z balok datar tambahan; braces: ((u0, z0), (u1, z1)) penopang miring."""
    for u in posts:
        b.beam("timber", (u, -t / 2, z0), (u, -t / 2, z1), w, t)
    for z in (z0 + w / 2, z1 - w / 2, *rails):
        b.box("timber", (0, -t / 2, z), (L + 0.02, t, w))
    for (u0, za), (u1, zb) in braces:
        b.beam("timber", (u0, -t / 2, za), (u1, -t / 2, zb), w * 0.8, t)


def corbels(b, L, z, n, depth=0.35):
    """Konsol kayu di bawah lantai atas yang menjorok (jetty)."""
    for i in range(n):
        u = -L / 2 + 0.3 + i * (L - 0.6) / max(1, n - 1)
        b.box("timber_dark", (u, -depth / 2, z - 0.1), (0.16, depth, 0.16))
        b.beam("timber_dark", (u, -0.02, z - 0.5), (u, -depth + 0.04, z - 0.14), 0.14, 0.12, normal=(1, 0, 0))


# ---------------------------------------------------------------- jendela, pintu, lentera

FLOWERS = ("fl_red", "fl_yellow", "fl_white", "fl_purple", "fl_orange", "fl_pink")


def flowers(b, rng, cx, cz, width, depth=0.2, n=7, trail=True):
    for i in range(n):
        u = cx - width / 2 + (i + 0.5) * width / n + rng.uniform(-0.04, 0.04)
        y = -rng.uniform(0.08, depth)
        b.ico(rng.choice(("leaf", "leaf_dark")), (u, y, cz + 0.06), 0.1, scale=(1.1, 1, 0.8))
        b.ico(rng.choice(FLOWERS), (u + rng.uniform(-0.03, 0.03), y - 0.04, cz + 0.15), 0.065)
    if trail:
        for i in range(3):
            u = cx + rng.uniform(-width / 2 + 0.1, width / 2 - 0.1)
            b.ico("leaf_dark", (u, -depth - 0.05, cz - 0.12 - 0.08 * i), 0.07, scale=(0.9, 0.7, 1.2))


def window(b, rng, u, zc, w=0.9, h=1.1, shutter=None, box=True, cross=True, glow=True, shutter_cut=False):
    """Jendela di bidang dinding: kaca, kusen, kisi, ambang, daun jendela, kotak bunga."""
    b.box("glass" if glow else "glass_dark", (u, 0.01, zc), (w, 0.04, h))
    fw = 0.09
    b.box("timber", (u, -0.05, zc + h / 2 + fw / 2), (w + 2 * fw + 0.04, 0.1, fw + 0.02))
    b.box("timber", (u, -0.08, zc - h / 2 - 0.05), (w + 2 * fw + 0.16, 0.16, 0.08))
    for s in (-1, 1):
        b.beam("timber", (u + s * (w / 2 + fw / 2), -0.05, zc - h / 2 - fw), (u + s * (w / 2 + fw / 2), -0.05, zc + h / 2 + fw), fw, 0.1)
    if cross:
        b.beam("timber_dark", (u, -0.03, zc - h / 2), (u, -0.03, zc + h / 2), 0.05, 0.05)
        b.box("timber_dark", (u, -0.03, zc + h * 0.08), (w, 0.05, 0.05))
    if shutter:
        sw = w / 2 + 0.05
        for s in (-1, 1):
            su = u + s * (w / 2 + fw + sw / 2 + 0.02)
            b.beam(shutter, (su, -0.07, zc - h / 2 - 0.06), (su, -0.07, zc + h / 2 + 0.06), sw, 0.05)
            for zz in (zc - h * 0.3, zc + h * 0.3):
                b.box("iron", (su - s * 0.02, -0.1, zz), (sw * 0.85, 0.02, 0.05))
            if shutter_cut:
                b.box("timber_dark", (su, -0.1, zc + h * 0.05), (0.09, 0.01, 0.09), rot=(0, math.pi / 4, 0))
    if box:
        bz = zc - h / 2 - 0.22
        b.box("plank_dark", (u, -0.2, bz), (w + 0.3, 0.26, 0.22))
        b.box("soil", (u, -0.2, bz + 0.1), (w + 0.22, 0.2, 0.04))
        flowers(b, rng, u, bz + 0.12, w + 0.15)


def door(b, u, z0, w=1.05, h=2.05, arched=True, surround="stone", rng=None, recess=0.0):
    """Pintu papan dengan engsel besi. arched: atas setengah lingkaran. surround: 'stone', 'timber', atau None."""
    shape = [(u - w / 2, z0), (u + w / 2, z0)]
    if arched:
        r = w / 2
        hs = h - r
        for i in range(9):
            a = math.pi * i / 8
            shape.append((u + r * math.cos(a), z0 + hs + r * math.sin(a)))
    else:
        shape += [(u + w / 2, z0 + h), (u - w / 2, z0 + h)]
    b.prism("door", shape, -0.06 + recess, 0.06)
    n = 4
    for i in range(1, n):
        x = u - w / 2 + i * w / n
        top = h if not arched else (h - w / 2) + math.sqrt(max(0.0, (w / 2) ** 2 - (x - u) ** 2))
        b.beam("door_dark", (x, -0.065 + recess, z0 + 0.03), (x, -0.065 + recess, z0 + top - 0.03), 0.025, 0.01)
    for zz in (z0 + 0.45, z0 + h - (0.75 if arched else 0.45)):
        b.box("iron", (u - 0.05, -0.08 + recess, zz), (w * 0.85, 0.02, 0.07))
    b.cyl("iron", (u + w * 0.28, -0.09 + recess, z0 + h * 0.5), 0.07, 0.07, 0.02, rot=(math.pi / 2, 0, 0), seg=8)
    if surround == "stone" and rng is not None:
        if arched:
            r = w / 2 + 0.16
            hs = h - w / 2
            for side in (-1, 1):
                zz = z0
                while zz < z0 + hs - 0.05:
                    bh = min(rng.uniform(0.32, 0.45), z0 + hs - zz)
                    b.box(rng.choice(STONES), (u + side * (w / 2 + 0.14), -0.08, zz + bh / 2), (0.26, 0.18, bh - 0.04), win=True)
                    zz += bh
            k = 7
            for i in range(k):
                a0, a1 = math.pi * i / k, math.pi * (i + 1) / k
                am = (a0 + a1) / 2
                cx, cz = u + r * math.cos(am), z0 + hs + r * math.sin(am)
                b.box(rng.choice(STONES), (cx, -0.08, cz), (0.26, 0.18, r * (a1 - a0) - 0.04), rot=(0, -am, 0), win=True)
        else:
            for side in (-1, 1):
                b.box("stone", (u + side * (w / 2 + 0.12), -0.08, z0 + h / 2), (0.22, 0.18, h), win=True)
            b.box("stone_light", (u, -0.08, z0 + h + 0.1), (w + 0.46, 0.2, 0.22), win=True)
    elif surround == "timber":
        for side in (-1, 1):
            b.beam("timber", (u + side * (w / 2 + 0.08), -0.07, z0), (u + side * (w / 2 + 0.08), -0.07, z0 + h + 0.05), 0.16, 0.14)
        b.box("timber", (u, -0.08, z0 + h + 0.1), (w + 0.5, 0.18, 0.2))


def steps(b, rng, u, z_top, w=1.6, n=2, depth=0.38):
    """Anak tangga batu di depan pintu (bingkai dinding; turun keluar ke arah -y)."""
    rise = z_top / n
    for i in range(n):
        y = -(i + 0.5) * depth - 0.05
        b.box(rng.choice(("stone_light", "stone")), (u, y, z_top - (i + 0.5) * rise), (w + 0.25 * i, depth + 0.02, rise), win=True)


def lantern(b, u, z, side=1):
    """Lentera besi dengan lengan, menempel di dinding."""
    b.box("iron", (u, -0.03, z + 0.1), (0.08, 0.06, 0.3))
    b.box("iron", (u + side * 0.12, -0.16, z + 0.22), (0.05, 0.3, 0.05))
    b.cyl("iron", (u + side * 0.12, -0.3, z + 0.12), 0.01, 0.01, 0.16, seg=4)
    b.box("lamp", (u + side * 0.12, -0.3, z - 0.1), (0.16, 0.16, 0.24))
    for dx in (-0.085, 0.085):
        for dy in (-0.085, 0.085):
            b.box("iron", (u + side * 0.12 + dx, -0.3 + dy, z - 0.1), (0.025, 0.025, 0.27))
    b.cyl("iron", (u + side * 0.12, -0.3, z + 0.07), 0.15, 0.02, 0.12, seg=4, rot=(0, 0, math.pi / 4))


# ---------------------------------------------------------------- cerobong


def chimney(b, rng, x, y, z0, z1, size=0.9, pots=2):
    """Cerobong batu bersusun (batu satu per satu) dengan tutup dan pipa tanah liat."""
    b.box("mortar", (x, y, (z0 + z1) / 2), (size - 0.06, size - 0.06, z1 - z0))
    ch = 0.3
    z, r = z0, 0
    while z < z1 - 0.05:
        hgt = min(ch, z1 - z)
        for side in range(4):
            a = side * math.pi / 2
            ca, sa = math.cos(a), math.sin(a)
            shift = 0.12 if r % 2 else -0.12
            for k in (-1, 1):
                along = k * size / 4 + (shift if k < 0 else shift * 0.5)
                lx, ly = ca * (size / 2 - 0.06) - sa * along, sa * (size / 2 - 0.06) + ca * along
                ln = size / 2 - 0.03 + (shift if k < 0 else -shift) * 0.0
                b.box(rng.choice(STONES), (x + lx, y + ly, z + hgt / 2), (ln, 0.14, hgt - 0.03), rot=(0, 0, a + math.pi / 2), win=True)
        z += hgt
        r += 1
    b.box("stone_light", (x, y, z1 + 0.08), (size + 0.16, size + 0.16, 0.16), win=True)
    for i in range(pots):
        px = x + (i - (pots - 1) / 2) * 0.32
        b.cyl("pot", (px, y, z1 + 0.33), 0.12, 0.11, 0.36, seg=10)
        b.cyl("pot", (px, y, z1 + 0.52), 0.14, 0.14, 0.06, seg=10)


# ---------------------------------------------------------------- atap


def gable_end(b, W, D, zb, rh, key="plaster", timber=True, posts=2, sides=(-1, 1)):
    """Dinding segitiga di ujung atap pelana (bubungan sejajar X), dengan rangka kayu."""
    for s in sides:
        m, _ = wall_frame("left" if s < 0 else "right", W, D)
        b.push(m)
        b.prism(key, [(-D / 2, zb), (D / 2, zb), (0, zb + rh)], -0.01, 0.3)
        if timber:
            b.box("timber", (0, -0.05, zb + 0.08), (D, 0.1, 0.16))
            for i in range(1, posts + 1):
                u = -D / 2 + i * D / (posts + 1)
                top = zb + rh * (1 - abs(u) / (D / 2)) - 0.08
                if top > zb + 0.3:
                    b.beam("timber", (u, -0.05, zb), (u, -0.05, top), 0.15, 0.1)
            b.beam("timber", (-D * 0.36, -0.05, zb + 0.12), (-D * 0.12, -0.05, zb + rh * 0.62), 0.14, 0.1)
            b.beam("timber", (D * 0.36, -0.05, zb + 0.12), (D * 0.12, -0.05, zb + rh * 0.62), 0.14, 0.1)
        b.pop()


def barge_boards(b, X, Y, zb, rh, w=0.24, t=0.12):
    """Papan lisplang miring di kedua ujung atap."""
    for s in (-1, 1):
        for e in (-1, 1):
            b.beam("timber_dark", (s * X, e * (Y + 0.05), zb - 0.04), (s * X, 0, zb + rh + 0.04), w, t, normal=(s, 0, 0))


def tile_roof(b, rng, X, Y, zb, rh, kind="clay", tile=None, deck=0.12):
    """Atap pelana dari genteng satu per satu (tiap genteng memakai sel tekstur acak).
    X, Y = setengah ukuran atap termasuk teritis; zb = tinggi tepi bawah; rh = tinggi bubungan di atas zb."""
    shades = {"clay": ("clay", "clay_dark", "clay_light", "clay"), "slate": ("slate", "slate_dark", "slate_light", "slate")}[kind]
    tw, th = tile or ((0.62, 0.52) if kind == "clay" else (0.5, 0.4))
    thick = 0.06 if kind == "clay" else 0.045
    for s in (-1, 1):
        m, Ls = slope_frame(s, X, Y, zb, rh)
        b.push(m)
        b.box("timber_dark", (0, Ls / 2, -deck / 2), (2 * X, Ls, deck))
        step = th * 0.66
        nrow = int(math.ceil((Ls - th) / step)) + 1
        for r in range(nrow):
            y0 = min(r * step, Ls - th)
            off = (tw / 2) if r % 2 else 0.0
            x = -X - off
            while x < X - 0.01:
                x0, x1 = max(x, -X), min(x + tw, X)
                if x1 - x0 > 0.08:
                    tilt = rng.uniform(0.11, 0.15)
                    b.box(rng.choice(shades), ((x0 + x1) / 2, y0 + th / 2, 0.04 + rng.uniform(0, 0.008)),
                          (x1 - x0 - 0.03, th, thick), rot=(-tilt, 0, rng.uniform(-0.025, 0.025)), win=True)
                x += tw
        b.pop()
    if kind == "clay":
        n = max(1, int(2 * X / 0.42))
        for i in range(n):
            x = -X + (i + 0.5) * 2 * X / n
            b.cyl(rng.choice(shades), (x, 0, zb + rh + 0.07), 0.17, 0.15, 2 * X / n + 0.02, rot=(0, math.pi / 2, 0), seg=8)
    else:
        b.box("slate_dark", (0, 0, zb + rh + 0.06), (2 * X + 0.05, 0.4, 0.12), win=True)


def thatch_course(b, rng, X, y0, y1, z, key, nseg, droop=0.14, edge=0.55):
    """Satu lapisan jerami di bingkai lereng: tebal di atas, tepi bawah bergerigi seperti ikatan jerami,
    dan ujung kiri-kanan melengkung turun (ciri atap jerami)."""
    xs = [-X + i * 2 * X / nseg for i in range(nseg + 1)]

    def bend(x):
        e = max(0.0, abs(x) - (X - edge)) / edge
        return e * e

    bottom = [y0 - (rng.uniform(0.0, droop) if 0 < i < nseg else droop * 0.4) for i in range(nseg + 1)]
    rows = [
        [(x, y1, z - 0.18 * bend(x)) for x in xs],
        [(x, (y0 + y1) / 2, z + 0.05 - 0.22 * bend(x)) for x in xs],
        [(x, bottom[i] + 0.06, z - 0.02 - 0.26 * bend(x)) for i, x in enumerate(xs)],
        [(x, bottom[i], z - 0.22 - 0.26 * bend(x)) for i, x in enumerate(xs)],
    ]
    b.surface(key, rows)


def thatch_roof(b, rng, X, Y, zb, rh, courses=5, thick=0.32, ridge=True):
    """Atap jerami tebal: dek, lapisan bertumpuk bergerigi, gulungan bubungan berikat."""
    keys = ("straw", "straw_light", "straw", "straw_dark", "straw_light", "straw")
    for s in (-1, 1):
        m, Ls = slope_frame(s, X, Y, zb, rh)
        b.push(m)
        b.box("straw_dark", (0, Ls / 2, thick * 0.35), (2 * X - 0.2, Ls, thick * 0.7))
        step = Ls / courses
        for c in range(courses):
            y0 = c * step
            y1 = min(Ls + 0.05, y0 + step * 1.5)
            thatch_course(b, rng, X, y0, y1, thick + 0.06 * c, keys[c % len(keys)], nseg=max(8, int(2 * X / 0.2)))
        b.pop()
    if ridge:
        ridge_z = zb + rh + thick * 0.85
        b.cyl("straw_dark", (0, 0, ridge_z), 0.36, 0.36, 2 * X - 0.1, rot=(0, math.pi / 2, 0), seg=12, scale=(1, 1.2, 1), smooth=True)
        n = max(2, int(2 * X / 1.6))
        for i in range(n):
            x = -X + 0.6 + i * (2 * X - 1.2) / max(1, n - 1)
            b.cyl("timber_dark", (x, 0, ridge_z), 0.385, 0.385, 0.08, rot=(0, math.pi / 2, 0), seg=12, scale=(1, 1.2, 1))


def gable_roof(b, rng, kind, W, D, zb, rh, ox, oy, wall_key="plaster", gable_timber=True, gable_posts=2, gable_sides=(-1, 1)):
    """Atap pelana lengkap di atas denah W x D (bubungan sejajar X). kind: clay, slate, thatch.
    rh = tinggi bubungan di atas dinding (zb). Mengembalikan (X, Y, z_tepi, tinggi_total) atap."""
    X, Y = W / 2 + ox, D / 2 + oy
    gable_end(b, W, D, zb, rh, key=wall_key, timber=gable_timber, posts=gable_posts, sides=gable_sides)
    slope = rh / (D / 2)
    drop = slope * oy  # teritis turun mengikuti kemiringan
    if kind == "thatch":
        thatch_roof(b, rng, X, Y, zb - drop, rh + drop)
    else:
        tile_roof(b, rng, X, Y, zb - drop, rh + drop, kind=kind)
        barge_boards(b, X + 0.03, Y, zb - drop, rh + drop)
    return X, Y, zb - drop, rh + drop


def dormer(b, rng, kind, x, y_front, z_floor, w, h, depth, shutter=None, rise=0.8, box=True, timber=True):
    """Jendela atap: badan kotak (dinding depan di y_front) menjorok dari lereng depan, atap pelana kecil
    dengan bubungan tegak lurus atap utama."""
    b.box("plaster", (x, y_front + depth / 2, z_floor + h / 2), (w, depth, h))
    b.push(T(x, y_front, 0))
    if timber:
        for s in (-1, 1):
            b.beam("timber", (s * (w / 2 - 0.07), -0.05, z_floor), (s * (w / 2 - 0.07), -0.05, z_floor + h), 0.14, 0.1)
        b.box("timber", (0, -0.05, z_floor + 0.07), (w, 0.1, 0.14))
    window(b, rng, 0, z_floor + h * 0.52, w=min(0.75, w - 0.6), h=min(0.85, h - 0.5), shutter=shutter, box=box)
    b.prism("plaster", [(-w / 2, z_floor + h), (w / 2, z_floor + h), (0, z_floor + h + rise)], -0.02, depth)
    if timber:
        b.beam("timber", (-w / 2 + 0.05, -0.05, z_floor + h + 0.02), (0, -0.05, z_floor + h + rise - 0.03), 0.12, 0.08)
        b.beam("timber", (w / 2 - 0.05, -0.05, z_floor + h + 0.02), (0, -0.05, z_floor + h + rise - 0.03), 0.12, 0.08)
    b.pop()
    # atap kecil: bubungan sejajar Y (diputar 90 derajat), tepi depan sedikit di depan dinding dormer
    b.push(T(x, y_front + depth / 2 - 0.12, 0) @ Rz(math.pi / 2))
    sx, sy = depth / 2 + 0.12, w / 2 + 0.2
    slope = rise / (w / 2)
    drop = slope * 0.2
    if kind == "thatch":
        thatch_roof(b, rng, sx, sy, z_floor + h - drop, rise + drop, courses=2, thick=0.2, ridge=False)
    else:
        tile_roof(b, rng, sx, sy, z_floor + h - drop, rise + drop, kind=kind,
                  tile=(0.4, 0.34) if kind == "clay" else (0.38, 0.3), deck=0.08)
        barge_boards(b, sx, sy, z_floor + h - drop, rise + drop, w=0.16, t=0.08)
    b.pop()


# ---------------------------------------------------------------- perabot kecil


def barrel_planter(b, rng, x, y, z=0.0, r=0.3, h=0.5):
    b.cyl("plank", (x, y, z + h / 2), r * 0.92, r * 0.92, h, seg=12)
    b.cyl("plank_light", (x, y, z + h / 2), r, r, h * 0.55, seg=12)
    for zz in (z + h * 0.18, z + h * 0.82):
        b.cyl("iron", (x, y, zz), r * 0.97, r * 0.97, 0.04, seg=12)
    b.cyl("soil", (x, y, z + h - 0.02), r * 0.85, r * 0.85, 0.04, seg=12)
    for i in range(6):
        a = i * math.tau / 6 + rng.uniform(0, 0.5)
        rr = rng.uniform(0.05, r * 0.6)
        b.ico(rng.choice(("leaf", "leaf_dark")), (x + rr * math.cos(a), y + rr * math.sin(a), z + h + 0.08), 0.12)
        b.ico(rng.choice(FLOWERS), (x + rr * math.cos(a), y + rr * math.sin(a), z + h + 0.18), 0.07)


def bench(b, x, y, z, length=1.4, yaw=0.0):
    b.push(T(x, y, z) @ Rz(yaw))
    b.box("plank", (0, 0, 0.45), (length, 0.42, 0.07))
    b.box("plank_dark", (0, 0.18, 0.75), (length, 0.06, 0.28))
    for s in (-1, 1):
        b.box("plank_dark", (s * (length / 2 - 0.1), 0, 0.22), (0.08, 0.38, 0.45))
        b.box("plank_dark", (s * (length / 2 - 0.1), 0.18, 0.6), (0.08, 0.06, 0.32))
    b.pop()


def firewood(b, rng, x, y, z, length=1.2, rows=3):
    for r in range(rows):
        n = rows + 1 - r
        for i in range(n):
            u = x + (i - (n - 1) / 2) * 0.2
            b.cyl(rng.choice(("plank", "plank_light", "timber_light")), (u, y, z + 0.1 + r * 0.18), 0.09, 0.09, length,
                  rot=(math.pi / 2, 0, 0), seg=7)


def flagstones(b, rng, x0, x1, y0, y1, z=0.02, size=0.55):
    """Paving batu pipih tak beraturan di persegi [x0,x1] x [y0,y1] (bingkai rumah)."""
    y = y0
    row = 0
    while y < y1 - 0.05:
        sy = min(rng.uniform(size * 0.7, size * 1.1), y1 - y)
        x = x0 - (size / 2 if row % 2 else 0)
        while x < x1 - 0.05:
            sx = rng.uniform(size * 0.7, size * 1.25)
            a, c = max(x, x0), min(x + sx, x1)
            if c - a > 0.12 and sy > 0.12:
                b.box(rng.choice(STONES), ((a + c) / 2, y + sy / 2, z), (c - a - 0.06, sy - 0.06, 0.06),
                      rot=(0, 0, rng.uniform(-0.04, 0.04)), win=True)
            x += sx
        y += sy
        row += 1
