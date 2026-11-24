# ============ v1_core: material PBR, pembuat geometri, pulau, tebing, alun-alun, jalan ============
import bpy, bmesh, math, random, os, json
from mathutils import Vector, Matrix, Euler

# Folder kerja: berisi folder "ph" (aset Poly Haven hasil fetch_assets.py) dan menjadi tempat keluaran sementara.
# build_all.py mengisi WORKDIR; nilai cadangan di bawah hanya untuk sesi interaktif.
SP = globals().get("WORKDIR") or os.environ.get("AGORA_WORKDIR") or os.path.join(os.path.expanduser("~"), "agora_work")
PH = os.path.join(SP, "ph")


def P(x, z, h=0.0):
    """Koordinat Three.js (x, z) -> Blender (x, -z, tinggi)."""
    return (x, -z, h)


def lin(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def hexrgb(h):
    return (((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255)


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ material
_IMGS = {}


def load_img(name, noncolor=False):
    if name in _IMGS:
        return _IMGS[name]
    for ext in ("jpg", "png"):
        p = os.path.join(PH, "textures", f"{name}.{ext}")
        if os.path.exists(p):
            im = bpy.data.images.load(p, check_existing=True)
            im.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
            _IMGS[name] = im
            return im
    raise FileNotFoundError(name)


def _rgba_inputs(node):
    return [s for s in node.inputs if s.type == "RGBA"]


def make_mat(key, tex=None, tile=2.0, tint=None, color=None, rough=0.9, metal=0.0,
             emissive=None, estr=1.0, alpha=None, vcol=False):
    old = bpy.data.materials.get("M_" + key)
    if old:
        bpy.data.materials.remove(old)
    m = bpy.data.materials.new("M_" + key)
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    b = nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if tex:
        tx = nodes.new("ShaderNodeTexImage")
        tx.image = load_img(tex + "_Diffuse")
        tx.extension = "REPEAT"
        base = tx.outputs["Color"]
        if tint is not None or vcol:
            mix = nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs[0].default_value = 1.0
            a, bb = _rgba_inputs(mix)
            links.new(base, a)
            if vcol:
                vc = nodes.new("ShaderNodeVertexColor")
                vc.layer_name = "Col"
                links.new(vc.outputs["Color"], bb)
            else:
                bb.default_value = (lin(tint[0]), lin(tint[1]), lin(tint[2]), 1.0)
            base = mix.outputs[2]
        links.new(base, b.inputs["Base Color"])
        try:
            nrm = nodes.new("ShaderNodeTexImage")
            nrm.image = load_img(tex + "_nor_gl", True)
            nm = nodes.new("ShaderNodeNormalMap")
            links.new(nrm.outputs["Color"], nm.inputs["Color"])
            links.new(nm.outputs["Normal"], b.inputs["Normal"])
        except FileNotFoundError:
            pass
        try:
            arm = nodes.new("ShaderNodeTexImage")
            arm.image = load_img(tex + "_arm", True)
            sep = nodes.new("ShaderNodeSeparateColor")
            links.new(arm.outputs["Color"], sep.inputs["Color"])
            links.new(sep.outputs["Green"], b.inputs["Roughness"])
        except FileNotFoundError:
            pass
    else:
        c = color or (0.5, 0.5, 0.5)
        b.inputs["Base Color"].default_value = (lin(c[0]), lin(c[1]), lin(c[2]), 1.0)
    if emissive:
        b.inputs["Emission Color"].default_value = (lin(emissive[0]), lin(emissive[1]), lin(emissive[2]), 1.0)
        b.inputs["Emission Strength"].default_value = estr
    if alpha is not None:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
        try:
            m.blend_method = "BLEND"
        except Exception:
            pass
    return m


C = hexrgb
SPEC = {
    "grass": dict(tex="leafy_grass", tile=3.2, vcol=True),
    "cobble": dict(tex="cobblestone_floor_04", tile=2.0),
    "cobble_in": dict(tex="cobblestone_floor_04", tile=1.6, tint=(1.0, 0.93, 0.85)),
    "zone_n": dict(tex="cobblestone_floor_04", tile=1.8, tint=(0.82, 0.90, 1.0)),
    "zone_e": dict(tex="cobblestone_floor_04", tile=1.8, tint=(1.0, 0.88, 0.74)),
    "zone_s": dict(tex="cobblestone_floor_04", tile=1.8, tint=(0.84, 1.0, 0.82)),
    "zone_w": dict(tex="cobblestone_floor_04", tile=1.8, tint=(0.95, 0.84, 1.0)),
    "zone_center": dict(tex="cobblestone_floor_04", tile=1.6, tint=(1.0, 0.93, 0.85)),
    "path": dict(tex="gravel_floor", tile=2.4, tint=(1.0, 0.93, 0.80)),
    "cliff": dict(tex="excavated_soil_wall", tile=3.0),
    "stone": dict(tex="stone_wall", tile=1.8),
    "plaster": dict(tex="white_stucco", tile=2.4, tint=(1.0, 0.93, 0.78)),
    "plaster2": dict(tex="white_stucco_02", tile=2.4, tint=(0.97, 0.88, 0.70)),
    "timber": dict(tex="dark_wood", tile=1.4, tint=(0.42, 0.32, 0.26)),
    "plank": dict(tex="weathered_brown_planks", tile=1.6),
    "door": dict(tex="medieval_wood", tile=1.4, tint=(0.75, 0.58, 0.45)),
    "roof_red": dict(tex="clay_roof_tiles_02", tile=1.5),
    "roof_slate": dict(tex="roof_slates_03", tile=1.3, tint=(0.55, 0.65, 0.98)),
    "roof_thatch": dict(tex="reed_roof_03", tile=2.0, tint=(1.0, 0.90, 0.66)),
    "soil": dict(tex="farm_soil", tile=1.5),
    "hay": dict(tex="reed_roof_03", tile=1.0, tint=(1.0, 0.86, 0.36)),
    "water": dict(color=C(0x3A8FA6), rough=0.04, alpha=0.82),
    "bark": dict(tex="dark_wood", tile=1.2, tint=(0.62, 0.52, 0.44)),
    "canopy_a": dict(tex="leafy_grass", tile=0.8, tint=(0.34, 0.74, 0.20)),
    "canopy_b": dict(tex="leafy_grass", tile=0.8, tint=(0.42, 0.82, 0.26)),
    "canopy_c": dict(tex="leafy_grass", tile=0.8, tint=(0.27, 0.62, 0.18)),
    "glass": dict(color=C(0x4A2E12), emissive=C(0xFFA83F), estr=0.85, rough=0.15),
    "shutter_blue": dict(color=C(0x4A78B5), rough=0.75),
    "shutter_green": dict(color=C(0x5E8F5A), rough=0.75),
    "shutter_red": dict(color=C(0xB04A38), rough=0.75),
    "cloth_red": dict(color=C(0xB5322B), rough=0.9),
    "cloth_cream": dict(color=C(0xE9DFC7), rough=0.9),
    "cloth_n": dict(color=C(0x4A78C2), rough=0.9),
    "cloth_e": dict(color=C(0xE08A2E), rough=0.9),
    "cloth_s": dict(color=C(0x4FA860), rough=0.9),
    "cloth_w": dict(color=C(0x8A5CC2), rough=0.9),
    "leaf": dict(color=C(0x4C8B3A), rough=0.8),
    "cabbage": dict(color=C(0x7DB04A), rough=0.7),
    "cabbage2": dict(color=C(0x8B5E83), rough=0.7),
    "carrot": dict(color=C(0xE07A24), rough=0.7),
    "flower_y": dict(color=C(0xF2C94C), rough=0.7),
    "flower_p": dict(color=C(0xD96B9A), rough=0.7),
    "flower_w": dict(color=C(0xF3F0E6), rough=0.7),
    "iron": dict(color=C(0x30343A), rough=0.5, metal=0.6),
    "wellwater": dict(color=C(0x1B3F52), rough=0.05),
}
_MATS = {}


def mat(key):
    if key not in _MATS or _MATS[key].name not in bpy.data.materials:
        _MATS[key] = make_mat(key, **SPEC[key])
    return _MATS[key]


# ------------------------------------------------------------------ geometri
class Geo:
    """Kumpulan mesh per material. UV dihitung dalam meter / ukuran ubin, jadi tekstur selalu berskala nyata."""

    def __init__(self):
        self.g = {}
        self.stack = [Matrix.Identity(4)]

    def push(self, m):
        self.stack.append(self.stack[-1] @ m)

    def pop(self):
        self.stack.pop()

    def _bm(self, key):
        if key not in self.g:
            bm = bmesh.new()
            bm.loops.layers.uv.verify()
            self.g[key] = bm
        return self.g[key]

    def face(self, key, pts, ref=None, up=False, uvs=None, colors=None):
        m = self.stack[-1]
        Pw = [m @ Vector(p) for p in pts]
        n = (Pw[1] - Pw[0]).cross(Pw[2] - Pw[0])
        if n.length < 1e-10:
            return None
        n.normalize()
        if up and n.z < 0:
            Pw.reverse()
            n = -n
            if uvs:
                uvs = uvs[::-1]
            if colors:
                colors = colors[::-1]
        elif ref is not None:
            c = sum(Pw, Vector()) / len(Pw)
            if n.dot(c - m @ Vector(ref)) < 0:
                Pw.reverse()
                n = -n
                if uvs:
                    uvs = uvs[::-1]
                if colors:
                    colors = colors[::-1]
        bm = self._bm(key)
        tile = SPEC[key].get("tile", 2.0)
        if uvs is None:
            if abs(n.z) > 0.85:
                u = Vector((1, 0, 0))
            else:
                u = Vector((0, 0, 1)).cross(n).normalized()
            v = n.cross(u)
            uvs = [(p.dot(u) / tile, p.dot(v) / tile) for p in Pw]
        try:
            f = bm.faces.new([bm.verts.new(p) for p in Pw])
        except ValueError:
            return None
        uvl = bm.loops.layers.uv.active
        for lp, uv in zip(f.loops, uvs):
            lp[uvl].uv = uv
        if colors is not None:
            cl = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")
            for lp, c in zip(f.loops, colors):
                lp[cl] = c
        return f

    # --- primitif -----------------------------------------------------------
    def box(self, key, c, s, key_top=None, key_bot=None):
        cx, cy, cz = c
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2

        def v(a, b, d):
            return (cx + a * hx, cy + b * hy, cz + d * hz)

        self.face(key, [v(1, -1, -1), v(1, 1, -1), v(1, 1, 1), v(1, -1, 1)], ref=c)
        self.face(key, [v(-1, -1, -1), v(-1, 1, -1), v(-1, 1, 1), v(-1, -1, 1)], ref=c)
        self.face(key, [v(-1, 1, -1), v(1, 1, -1), v(1, 1, 1), v(-1, 1, 1)], ref=c)
        self.face(key, [v(-1, -1, -1), v(1, -1, -1), v(1, -1, 1), v(-1, -1, 1)], ref=c)
        self.face(key_top or key, [v(-1, -1, 1), v(1, -1, 1), v(1, 1, 1), v(-1, 1, 1)], ref=c)
        self.face(key_bot or key, [v(-1, -1, -1), v(1, -1, -1), v(1, 1, -1), v(-1, 1, -1)], ref=c)

    def beam(self, key, p0, p1, w=0.16, d=0.16, up=(0, 0, 1)):
        """Balok dari p0 ke p1 dengan penampang w x d."""
        p0, p1 = Vector(p0), Vector(p1)
        ax = p1 - p0
        L = ax.length
        if L < 1e-6:
            return
        x = ax.normalized()
        upv = Vector(up)
        if abs(x.dot(upv)) > 0.99:
            upv = Vector((0, 1, 0))
        y = upv.cross(x).normalized()
        z = x.cross(y).normalized()
        m = Matrix(((x.x, y.x, z.x, p0.x), (x.y, y.y, z.y, p0.y), (x.z, y.z, z.z, p0.z), (0, 0, 0, 1)))
        self.push(m)
        self.box(key, (L / 2, 0, 0), (L, w, d))
        self.pop()

    def poly(self, key, pts, ref=None, **kw):
        return self.face(key, pts, ref=ref, **kw)

    def cyl(self, key, c, r1, r2, h, seg=12, cap_bot=False, cap_top=True, key_cap=None, rot=0.0):
        cx, cy, cz = c
        bot = [(cx + r1 * math.cos(rot + 2 * math.pi * j / seg), cy + r1 * math.sin(rot + 2 * math.pi * j / seg), cz) for j in range(seg)]
        top = [(cx + r2 * math.cos(rot + 2 * math.pi * j / seg), cy + r2 * math.sin(rot + 2 * math.pi * j / seg), cz + h) for j in range(seg)]
        tile = SPEC[key].get("tile", 2.0)
        slant = math.hypot(h, r1 - r2)
        for j in range(seg):
            k = (j + 1) % seg
            ua, ub = 2 * math.pi * r1 * j / seg / tile, 2 * math.pi * r1 * (j + 1) / seg / tile
            self.face(key, [bot[j], bot[k], top[k], top[j]], ref=(cx, cy, cz + h / 2),
                      uvs=[(ua, 0), (ub, 0), (ub, slant / tile), (ua, slant / tile)])
        kc = key_cap or key
        if cap_top and r2 > 1e-4:
            self.face(kc, top, ref=(cx, cy, cz))
        if cap_bot and r1 > 1e-4:
            self.face(kc, bot, ref=(cx, cy, cz + h))

    def jsphere(self, key, c, r, seg=10, rings=6, jitter=0.15, rng=None, sz=None):
        """Bola bergelombang (tajuk pohon, semak): titik bersama, jadi permukaan tetap rapat."""
        rng = rng or random
        sz = sz if sz is not None else r
        cx, cy, cz = c
        grid = []
        for i in range(rings + 1):
            a = math.pi * i / rings
            row = []
            for j in range(seg):
                f = 1.0 + rng.uniform(-jitter, jitter)
                if i in (0, rings):
                    f = 1.0
                rr = math.sin(a) * r * f
                row.append((cx + rr * math.cos(2 * math.pi * j / seg), cy + rr * math.sin(2 * math.pi * j / seg),
                            cz + math.cos(a) * sz * (f if 0 < i < rings else 1.0)))
            grid.append(row)
        for i in range(rings):
            for j in range(seg):
                k = (j + 1) % seg
                if i == 0:
                    pts = [grid[0][0], grid[1][k], grid[1][j]]
                elif i == rings - 1:
                    pts = [grid[i][j], grid[i][k], grid[rings][0]]
                else:
                    pts = [grid[i][j], grid[i][k], grid[i + 1][k], grid[i + 1][j]]
                self.face(key, pts, ref=c)

    def sphere(self, key, c, r, seg=8, rings=5, sy=1.0, sz=None):
        sz = sz if sz is not None else r
        cx, cy, cz = c
        rows = []
        for i in range(rings + 1):
            a = math.pi * i / rings
            rr = math.sin(a) * r
            rows.append([(cx + rr * math.cos(2 * math.pi * j / seg), cy + rr * math.sin(2 * math.pi * j / seg) * sy, cz + math.cos(a) * sz) for j in range(seg)])
        for i in range(rings):
            for j in range(seg):
                k = (j + 1) % seg
                pts = [rows[i][j], rows[i][k], rows[i + 1][k], rows[i + 1][j]]
                pts = [p for n, p in enumerate(pts) if p not in pts[:n]]
                if len(pts) >= 3:
                    self.face(key, pts, ref=c, uvs=[(p[0] / 2, p[1] / 2) for p in pts])

    # --- keluaran -----------------------------------------------------------
    def build(self, coll, prefix="", smooth_keys=()):
        out = []
        for key, bm in self.g.items():
            if not bm.faces:
                bm.free()
                continue
            name = prefix + key
            me = bpy.data.meshes.new(name)
            if key in smooth_keys:
                bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
                for f in bm.faces:
                    f.smooth = True
            bm.to_mesh(me)
            bm.free()
            me.materials.append(mat(key))
            ob = bpy.data.objects.new(name, me)
            coll.objects.link(ob)
            out.append(ob)
        self.g = {}
        return out


def Rz(a):
    return Matrix.Rotation(a, 4, "Z")


def T(x, y, z):
    return Matrix.Translation((x, y, z))


# ------------------------------------------------------------------ bentuk pulau
WALK_HW, WALK_HD = 40.0, 30.0  # area jalan agent (sama dengan prototipe)
ISL_A, ISL_B, ISL_P = 49.0, 39.0, 4.5


def outline_r(th):
    c, s = abs(math.cos(th)), abs(math.sin(th))
    r = ((c / ISL_A) ** ISL_P + (s / ISL_B) ** ISL_P) ** (-1.0 / ISL_P)
    r += 1.2 * math.sin(3 * th + 0.7) + 0.8 * math.sin(5 * th + 2.1) + 0.5 * math.sin(9 * th + 4.0)
    return r


def inside(x, z, margin=0.0):
    th = math.atan2(z, x)
    return math.hypot(x, z) < outline_r(th) - margin


HILL = (36.0, -24.0, 11.0, 3.6)  # x, z, radius, tinggi


def stream_z(x):
    return 31.0 + 1.6 * math.sin(x / 8.0)


def height(x, z):
    h = 0.0
    hx, hz, hr, hh = HILL
    d = math.hypot(x - hx, z - hz)
    if d < hr:
        h += hh * smooth(1 - d / hr) ** 0.9
    dz = abs(z - stream_z(x))
    if dz < 5.2:
        h += -0.5 * smooth(1 - max(0.0, dz - 1.8) / 3.4)
    # tepi pulau (di luar area jalan agent) bergelombang pelan seperti di referensi
    ex = max(0.0, (abs(x) - 38.0) / 7.0)
    ez = max(0.0, (-z - 28.0) / 7.0)  # hanya sisi utara; sisi selatan memuat sungai
    e = smooth(max(ex, ez))
    if e > 0:
        h += e * (0.55 + 0.9 * (0.5 + 0.5 * math.sin(x * 0.45 + z * 0.31) * math.cos(z * 0.37 - x * 0.18)))
    return h


def noise(x, z):
    return (math.sin(x * 0.21 + 1.3) * math.sin(z * 0.17 + 0.4) + math.sin(x * 0.07 - z * 0.11 + 2.0)
            + 0.5 * math.sin(x * 0.53 + z * 0.41)) / 2.5


# ------------------------------------------------------------------ pulau + tebing
def build_island(g_unused, coll):
    NR, NA = 64, 220
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    col = bm.loops.layers.color.new("Col")
    grid = []
    for i in range(NR + 1):
        row = []
        t = i / NR
        for j in range(NA):
            th = 2 * math.pi * j / NA
            r = outline_r(th) * t
            x, z = r * math.cos(th), r * math.sin(th)
            row.append(bm.verts.new(P(x, z, height(x, z))))
        grid.append(row)
    top = grid[0][0]

    def vcolor(v):
        x, z = v.co.x, -v.co.y
        n = noise(x, z)
        n2 = math.sin(x * 0.9 + 1.7) * math.sin(z * 0.8 - 0.6)  # bercak halus
        # pengali warna rumput (linear): campuran hijau tua, hijau segar, dan kekuningan
        k = 0.5 + 0.5 * n
        return (0.40 + 0.30 * k + 0.05 * n2, 0.80 + 0.14 * (1 - k) + 0.04 * n2, 0.22 + 0.10 * k, 1.0)

    def addf(vs):
        f = bm.faces.new(vs)
        n = f.normal
        if n.z < 0:
            f.normal_flip()
        for lp in f.loops:
            lp[uvl].uv = (lp.vert.co.x / 3.2, lp.vert.co.y / 3.2)
            lp[col] = vcolor(lp.vert)
        f.smooth = True

    for j in range(NA):
        k = (j + 1) % NA
        addf([grid[0][0], grid[1][j], grid[1][k]]) if False else None
    for i in range(NR):
        for j in range(NA):
            k = (j + 1) % NA
            if i == 0:
                addf([grid[0][0], grid[1][j], grid[1][k]])
            else:
                addf([grid[i][j], grid[i][k], grid[i + 1][k], grid[i + 1][j]])
    me = bpy.data.meshes.new("ground")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat("grass"))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    coll.objects.link(bpy.data.objects.new("ground", me))

    # tebing: dinding tanah yang menyempit ke bawah
    K = 6
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    rows = []
    arcs = [0.0]
    pts0 = []
    for j in range(NA):
        th = 2 * math.pi * j / NA
        r = outline_r(th)
        pts0.append((r * math.cos(th), r * math.sin(th)))
    for j in range(1, NA + 1):
        a, b = pts0[j - 1], pts0[j % NA]
        arcs.append(arcs[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    for k in range(K + 1):
        depth = k * 1.9
        shrink = 1.0 - 0.028 * k
        row = []
        for j in range(NA):
            th = 2 * math.pi * j / NA
            r = outline_r(th) * shrink
            if k > 0:
                r += 0.9 * math.sin(th * 11 + k * 1.7) * min(k, 3) * 0.35 + 0.5 * math.sin(th * 23 + k * 0.9)
            x, z = r * math.cos(th), r * math.sin(th)
            h = height(x, z) if k == 0 else 0.0
            row.append(bm.verts.new(P(x, z, h - depth)))
        rows.append(row)
    for k in range(K):
        for j in range(NA):
            n = (j + 1) % NA
            f = bm.faces.new([rows[k][j], rows[k][n], rows[k + 1][n], rows[k + 1][j]])
            ctr = Vector((0, 0, f.calc_center_median().z))
            if f.normal.dot(f.calc_center_median() - ctr) < 0:
                f.normal_flip()
            ua, ub = arcs[j] / 3.0, arcs[j + 1] / 3.0
            va, vb = k * 1.9 / 3.0, (k + 1) * 1.9 / 3.0
            uvs = {id(None): None}
            vs = [f.loops[i].vert for i in range(4)]
            for lp in f.loops:
                vi = lp.vert
                jj = [rows[k][j], rows[k][n], rows[k + 1][n], rows[k + 1][j]].index(vi)
                lp[uvl].uv = [(ua, va), (ub, va), (ub, vb), (ua, vb)][jj]
            f.smooth = True
    bottom = bm.verts.new(P(0, 0, -K * 1.9 - 0.3))
    for j in range(NA):
        n = (j + 1) % NA
        f = bm.faces.new([rows[K][j], rows[K][n], bottom])
        if f.normal.z > 0:
            f.normal_flip()
        for lp in f.loops:
            lp[uvl].uv = (lp.vert.co.x / 3.0, lp.vert.co.y / 3.0)
    me = bpy.data.meshes.new("cliff")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat("cliff"))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    coll.objects.link(bpy.data.objects.new("cliff", me))


# ------------------------------------------------------------------ cakram (alun-alun, zona)
def disc(g, key, cx, cz, r, y, seg=48, rings=3):
    """Cakram datar berpusat di (cx, cz) pada tinggi y."""
    rowsv = []
    for i in range(rings + 1):
        rr = r * i / rings
        rowsv.append([P(cx + rr * math.cos(2 * math.pi * j / seg), cz + rr * math.sin(2 * math.pi * j / seg), y) for j in range(seg)])
    for i in range(rings):
        for j in range(seg):
            k = (j + 1) % seg
            if i == 0:
                g.face(key, [rowsv[0][0], rowsv[1][j], rowsv[1][k]], up=True)
            else:
                g.face(key, [rowsv[i][j], rowsv[i][k], rowsv[i + 1][k], rowsv[i + 1][j]], up=True)


def ring_wall(g, key, cx, cz, r0, r1, y0, y1, seg=48):
    """Cincin (tepi batu) dari r0 ke r1 dengan tinggi y0..y1; sisi luar dan atas."""
    for j in range(seg):
        k = (j + 1) % seg
        a0, a1 = 2 * math.pi * j / seg, 2 * math.pi * k / seg
        pt = lambda r, a, y: P(cx + r * math.cos(a), cz + r * math.sin(a), y)
        g.face(key, [pt(r0, a0, y1), pt(r0, a1, y1), pt(r1, a1, y1), pt(r1, a0, y1)], up=True)
        g.face(key, [pt(r1, a0, y0), pt(r1, a1, y0), pt(r1, a1, y1), pt(r1, a0, y1)], ref=P(cx, cz, (y0 + y1) / 2))
        g.face(key, [pt(r0, a0, y0), pt(r0, a1, y0), pt(r0, a1, y1), pt(r0, a0, y1)], ref=P(cx + 100 * math.cos(a0), cz + 100 * math.sin(a0), (y0 + y1) / 2))


# ------------------------------------------------------------------ jalan setapak
def catmull(pts, step=0.6):
    out = []
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(i - 1, 0)]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[min(i + 2, n - 1)]
        seg = max(2, int(math.hypot(p2[0] - p1[0], p2[1] - p1[1]) / step))
        for s in range(seg):
            t = s / seg
            f = lambda a, b, c, d: 0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3)
            out.append((f(p0[0], p1[0], p2[0], p3[0]), f(p0[1], p1[1], p2[1], p3[1])))
    out.append(pts[-1])
    return out


def ribbon(g, key, pts, width, dy=0.02, seed=1, jitter=0.25):
    path = catmull(pts)
    rng = random.Random(seed)
    L, R = [], []
    for i, (x, z) in enumerate(path):
        a = path[max(i - 1, 0)]
        b = path[min(i + 1, len(path) - 1)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(tx, tz) or 1
        nx, nz = -tz / ln, tx / ln
        w = width / 2 + jitter * math.sin(i * 0.37 + seed) + 0.1 * math.sin(i * 0.91)
        L.append((x + nx * w, z + nz * w))
        R.append((x - nx * w, z - nz * w))
    for i in range(len(path) - 1):
        q = [L[i], L[i + 1], R[i + 1], R[i]]
        g.face(key, [P(x, z, height(x, z) + dy) for x, z in q], up=True)
    return path
