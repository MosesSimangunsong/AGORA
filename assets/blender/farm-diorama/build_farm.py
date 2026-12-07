"""Diorama kebun sayur stylized (meniru examples/image_6d6a2f9b-....webp).

Semua geometri dibuat prosedural (tanpa tekstur, hanya warna material) supaya GLB ringan untuk web.

Jalankan di Blender (Scripting > Text Editor > Run, atau Python console):
    exec(open(r"<repo>/assets/blender/farm-diorama/build_farm.py", encoding="utf-8").read())

Atau headless sekaligus ekspor GLB:
    blender -b --factory-startup --python assets/blender/farm-diorama/build_farm.py -- --export OUT.glb
"""
import math
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

TAU = math.tau
RNG = random.Random(7)

# ---------------------------------------------------------------- tata letak (meter)
X0, X1, Y0, Y1 = -13.0, 13.0, -11.0, 11.0      # alas diorama
FX, FY = 8.0, 6.0                              # pagar kebun: x in [-FX, FX], y in [-FY, FY]
GATE = (3.0, 4.8)                              # celah gerbang di pagar depan (x)
SC, SR, SW = (-13.0, -11.0), 6.0, 1.1          # sungai: busur pusat SC, jari-jari SR, setengah lebar SW
ZT = 0.18                                      # tinggi permukaan bedeng

BED_W, BED_D = 3.3, 3.4
BED_X = (-5.85, -1.95, 1.95, 5.85)
BED_Y = (4.0, 0.0, -4.0)
CROPS = (
    ("cabbage", "tomato", "corn", "carrot"),
    ("lettuce", "pumpkin", "eggplant", "pepper"),
    ("strawberry", "radish", "blueberry", "onion"),
)

HOUSE = (-10.6, 8.7)
TREE = (9.9, 8.3)

# Mode "garden": hanya pagar + 12 bedeng, dipasang di map desa menggantikan kebun lama
# (map-generator/village.py, pagar x -36..-25, z -9..5 dalam koordinat Three.js; Blender y = -z).
# Diputar 90 derajat supaya gerbang menghadap timur, diskalakan agar pas 11 x 14 m.
GARDEN = dict(loc=(-30.5, 2.0, 0.0), rotz=math.pi / 2, scale=0.875,
              fx=8.0, fy=6.2857, gate=(-3.9, -2.1))
MODE = "diorama"
LOD_SUB, LOD_SEG = 2, 1.0      # mode garden menurunkan detail (icosphere sub 1, segmen bola x0.7)


# ---------------------------------------------------------------- utilitas
def lin(hexcol):
    h = hexcol.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def mat(name, hexcol, rough=0.85, metal=0.0, emit=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    c = lin(hexcol)
    bsdf.inputs["Base Color"].default_value = (*c, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emit > 0:
        bsdf.inputs["Emission Color"].default_value = (*c, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*c, 1.0)
    return m


def stream_d(x, y):
    return abs(math.hypot(x - SC[0], y - SC[1]) - SR)


def ground_h(x, y):
    if MODE == "garden":
        return 0.0
    h = 0.05 * math.sin(x * 0.7) * math.cos(y * 0.6) + 0.03 * math.sin(x * 1.9 + y * 1.3)
    d = stream_d(x, y)
    edge = SW + 0.7
    if d < edge:
        t = max(0.0, min(1.0, (d - SW * 0.35) / (edge - SW * 0.35)))
        t = t * t * (3 - 2 * t)
        h = h * t + (-0.45) * (1 - t)
    return h


def rand_dir(zmin=-1.0, zmax=1.0):
    z = RNG.uniform(zmin, zmax)
    a = RNG.uniform(0, TAU)
    r = math.sqrt(max(0.0, 1 - z * z))
    return Vector((math.cos(a) * r, math.sin(a) * r, z))


def grid(cx, cy, w, d, nx, ny, margin=0.4, jit=0.06):
    for i in range(nx):
        for j in range(ny):
            fx = i / (nx - 1) if nx > 1 else 0.5
            fy = j / (ny - 1) if ny > 1 else 0.5
            x = cx - w / 2 + margin + (w - 2 * margin) * fx
            y = cy - d / 2 + margin + (d - 2 * margin) * fy
            yield x + RNG.uniform(-jit, jit), y + RNG.uniform(-jit, jit)


class Builder:
    """Menggabungkan banyak primitif jadi satu mesh (satu objek per properti)."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.mats = []
        self.base = Matrix.Identity(4)

    def at(self, loc=(0, 0, 0), rotz=0.0, scale=1.0):
        self.base = Matrix.LocRotScale(Vector(loc), Euler((0, 0, rotz)), Vector((scale,) * 3))
        return self

    def _M(self, loc, rot, scale):
        return self.base @ Matrix.LocRotScale(Vector(loc), Euler(rot), Vector(scale))

    def _mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def _tag(self, verts, m, smooth):
        mi = self._mi(m)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = mi
            f.smooth = smooth

    def box(self, loc, size, m, rot=(0, 0, 0), smooth=False):
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=self._M(loc, rot, size))
        self._tag(r["verts"], m, smooth)

    def ball(self, loc, r, m, scale=(1, 1, 1), rot=(0, 0, 0), seg=12, rings=8, smooth=True):
        s = (scale[0] * r, scale[1] * r, scale[2] * r)
        seg, rings = max(6, round(seg * LOD_SEG)), max(4, round(rings * LOD_SEG))
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=rings, radius=1.0,
                                        matrix=self._M(loc, rot, s))
        self._tag(res["verts"], m, smooth)

    def ico(self, loc, r, m, scale=(1, 1, 1), rot=(0, 0, 0), sub=1, smooth=True):
        s = (scale[0] * r, scale[1] * r, scale[2] * r)
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=min(sub, LOD_SUB), radius=1.0, matrix=self._M(loc, rot, s))
        self._tag(res["verts"], m, smooth)

    def cyl(self, loc, r1, r2, h, m, rot=(0, 0, 0), seg=12, smooth=False, scale=(1, 1, 1)):
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r1,
                                    radius2=r2, depth=h, matrix=self._M(loc, rot, scale))
        self._tag(res["verts"], m, smooth)

    def seg(self, p0, p1, r1, r2, m, seg=8, smooth=False):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        q = Vector((0, 0, 1)).rotation_difference(d.normalized())
        M = self.base @ Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r1,
                                    radius2=r2, depth=d.length, matrix=M)
        self._tag(res["verts"], m, smooth)

    def poly(self, pts, m, smooth=False):
        vs = [self.bm.verts.new(self.base @ Vector(p)) for p in pts]
        f = self.bm.faces.new(vs)
        f.material_index = self._mi(m)
        f.smooth = smooth

    def finish(self, parent, recalc=True):
        me = bpy.data.meshes.new(self.name)
        if recalc:
            bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(self.name, me)
        COLL.objects.link(ob)
        ob.parent = parent
        return ob


# ---------------------------------------------------------------- material
def make_materials():
    return {
        "grass": mat("Grass", "#7fbf2e"),
        "grass2": mat("GrassLight", "#98cf3a"),
        "tuft": mat("GrassTuft", "#5fa526"),
        "tuft2": mat("GrassTuftLight", "#a4d846"),
        "dirt_side": mat("DirtSide", "#7a5232"),
        "sand": mat("Sand", "#c9b48a"),
        "water": mat("Water", "#43bde3", rough=0.08, emit=0.25),
        "foam": mat("Foam", "#d8f3fb", rough=0.3),
        "rock": mat("Rock", "#9a9a94"),
        "rock2": mat("RockLight", "#b9b6ad"),
        "soil": mat("Soil", "#5a3920"),
        "soil_top": mat("SoilTop", "#4a2e19"),
        "wood": mat("Wood", "#b8814a"),
        "wood_dark": mat("WoodDark", "#8a5a30"),
        "wood_light": mat("WoodLight", "#d39f63"),
        "stake": mat("Stake", "#a0784c"),
        "leaf": mat("Leaf", "#4f9a3a"),
        "leaf_dark": mat("LeafDark", "#3d7d2f"),
        "leaf_light": mat("LeafLight", "#78b84a"),
        "cabbage": mat("Cabbage", "#b5dc78"),
        "cabbage2": mat("CabbageMid", "#8dc25b"),
        "lettuce": mat("Lettuce", "#9fd35e"),
        "lettuce2": mat("LettuceDark", "#6fb342"),
        "tomato": mat("Tomato", "#e8352b", rough=0.4),
        "corn": mat("Corn", "#f6c933", rough=0.6),
        "corn_stalk": mat("CornStalk", "#79ad3e"),
        "corn_leaf": mat("CornLeaf", "#8cc04a"),
        "tassel": mat("Tassel", "#d8b55a"),
        "pumpkin": mat("Pumpkin", "#f2861e", rough=0.5),
        "stem": mat("Stem", "#6b5a2c"),
        "carrot": mat("Carrot", "#f58a1f", rough=0.6),
        "carrot_leaf": mat("CarrotLeaf", "#58b13f"),
        "eggplant": mat("Eggplant", "#4b2a6e", rough=0.3),
        "purple": mat("FlowerPurple", "#a77bd6"),
        "pepper_r": mat("PepperRed", "#e02a2a", rough=0.3),
        "pepper_y": mat("PepperYellow", "#f7d12e", rough=0.3),
        "pepper_o": mat("PepperOrange", "#f6891f", rough=0.3),
        "radish": mat("Radish", "#d2245e", rough=0.4),
        "berry": mat("Strawberry", "#e02f3a", rough=0.4),
        "blueberry": mat("Blueberry", "#3d4fb0", rough=0.4),
        "blueberry2": mat("BlueberryLight", "#6a78d0", rough=0.4),
        "onion": mat("Onion", "#efe4c8", rough=0.5),
        "white": mat("White", "#f6f3ea"),
        "yellow": mat("Yellow", "#f8cf2a"),
        "orange": mat("Orange", "#f39b25"),
        "pink": mat("Pink", "#f19ac0"),
        "red": mat("Red", "#d9302c"),
        "apple": mat("Apple", "#d9282a", rough=0.35),
        "trunk": mat("Trunk", "#7a5131"),
        "tree": mat("TreeLeaf", "#4c9a36"),
        "tree2": mat("TreeLeafLight", "#66b244"),
        "stone": mat("Stone", "#a39c90"),
        "wall": mat("Wall", "#d6a466"),
        "wall_dark": mat("WallLine", "#b9864d"),
        "roof": mat("Roof", "#d8492f"),
        "roof2": mat("RoofDark", "#bc3a26"),
        "door": mat("Door", "#3f7a58"),
        "glass": mat("Glass", "#a9dcf2", rough=0.15, emit=0.15),
        "lamp": mat("LampGlow", "#ffd27a", emit=3.0),
        "metal": mat("Metal", "#8f9aa3", rough=0.35, metal=0.6),
        "metal_dark": mat("MetalDark", "#3a3a3a", rough=0.5),
        "straw": mat("Straw", "#e8bc4c"),
        "burlap": mat("Burlap", "#e6c28a"),
        "shirt": mat("Shirt", "#9b3b5a"),
        "denim": mat("Denim", "#3e6fb8"),
        "black": mat("Black", "#1d1b1a"),
        "sack": mat("Sack", "#d9c39a"),
        "melon": mat("Melon", "#3f8a3a", rough=0.4),
        "bird": mat("Bird", "#5b9be6", rough=0.5),
        "beak": mat("Beak", "#f1a52b"),
        "sunflower_c": mat("SunflowerCenter", "#5d3b1f"),
        "mailbox": mat("Mailbox", "#8a5a30"),
    }


# ---------------------------------------------------------------- tanah, sungai, batu
def build_ground(root):
    b = Builder("Ground")
    bm = b.bm
    nx, ny = 78, 66
    vs = [[None] * (ny + 1) for _ in range(nx + 1)]
    for i in range(nx + 1):
        for j in range(ny + 1):
            x = X0 + (X1 - X0) * i / nx
            y = Y0 + (Y1 - Y0) * j / ny
            vs[i][j] = bm.verts.new((x, y, ground_h(x, y)))
    g1, g2, sand = b._mi(M["grass"]), b._mi(M["grass2"]), b._mi(M["sand"])
    for i in range(nx):
        for j in range(ny):
            f = bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
            c = f.calc_center_median()
            if stream_d(c.x, c.y) < SW * 1.05:
                f.material_index = sand
            else:
                n = math.sin(c.x * 0.45 + math.sin(c.y * 0.35) * 2) * math.cos(c.y * 0.5 + c.x * 0.1)
                f.material_index = g2 if n > 0.25 else g1
            f.smooth = True
    # sisi alas (tebing tanah)
    edges = [e for e in bm.edges if e.is_boundary]
    ret = bmesh.ops.extrude_edge_only(bm, edges=edges)
    side = b._mi(M["dirt_side"])
    for el in ret["geom"]:
        if isinstance(el, bmesh.types.BMVert):
            el.co.z = -1.2
        elif isinstance(el, bmesh.types.BMFace):
            el.material_index = side
            el.smooth = False
    b.finish(root)

    # air sungai
    w = Builder("Stream")
    segs = 56
    zr = -0.2
    for k in range(segs):
        a0, a1 = (math.pi / 2) * k / segs, (math.pi / 2) * (k + 1) / segs
        for r_in, r_out, m, z in ((SR - SW * 0.92, SR + SW * 0.92, M["water"], zr),
                                  (SR - SW * 0.98, SR - SW * 0.86, M["foam"], zr + 0.01),
                                  (SR + SW * 0.86, SR + SW * 0.98, M["foam"], zr + 0.01)):
            p = [(SC[0] + math.cos(a) * r, SC[1] + math.sin(a) * r, z)
                 for a, r in ((a0, r_in), (a0, r_out), (a1, r_out), (a1, r_in))]
            w.poly(p, m)
    # muka depan air di tepi alas
    for a in (0.0, math.pi / 2):
        ri, ro = SR - SW * 0.92, SR + SW * 0.92
        pi_ = (SC[0] + math.cos(a) * ri, SC[1] + math.sin(a) * ri)
        po_ = (SC[0] + math.cos(a) * ro, SC[1] + math.sin(a) * ro)
        w.poly([(*pi_, zr), (*po_, zr), (*po_, -1.2), (*pi_, -1.2)], M["water"])
    w.finish(root, recalc=False)

    # batu tepi sungai + batu lepas
    r = Builder("Rocks")
    for k in range(34):
        a = (math.pi / 2) * (k + RNG.uniform(0.1, 0.9)) / 34
        for side_sign in (-1, 1):
            if RNG.random() < 0.25:
                continue
            rr = SR + side_sign * (SW + RNG.uniform(-0.05, 0.25))
            x, y = SC[0] + math.cos(a) * rr, SC[1] + math.sin(a) * rr
            s = RNG.uniform(0.22, 0.45)
            r.ico((x, y, ground_h(x, y) + s * 0.25), s, RNG.choice((M["rock"], M["rock2"])),
                  scale=(1.2, 1.0, 0.7), rot=(0, 0, RNG.uniform(0, TAU)), sub=1, smooth=False)
    for x, y, s in ((8.6, 5.6, 0.55), (-12.3, -2.2, 0.4), (12.2, -6.5, 0.45), (-6.6, 10.2, 0.4), (3.2, 10.3, 0.35)):
        r.ico((x, y, ground_h(x, y) + s * 0.3), s, M["rock"], scale=(1.3, 1.0, 0.75),
              rot=(0, 0, RNG.uniform(0, TAU)), sub=1, smooth=False)
    r.finish(root)

    # batu pijakan
    p = Builder("PathStones")
    pts = []
    for k in range(9):          # dari gerbang ke tepi depan
        t = k / 8
        pts.append((3.9 + 4.4 * t + 0.6 * math.sin(t * 3), -6.7 - 4.0 * t))
    for k in range(6):          # dari pintu rumah ke kebun
        t = k / 5
        pts.append((HOUSE[0] + 0.9 + 1.3 * t, HOUSE[1] - 2.3 - 3.3 * t))
    for x, y in pts:
        s = RNG.uniform(0.32, 0.42)
        p.cyl((x, y, ground_h(x, y) + 0.03), s, s * 0.95, 0.08, M["stone"], seg=10,
              scale=(1.0, RNG.uniform(0.8, 1.0), 1.0), rot=(0, 0, RNG.uniform(0, TAU)))
    p.finish(root)


# ---------------------------------------------------------------- pagar
def fence_line(b, p0, p1):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    n = max(1, round(d.length / 1.5))
    yaw = math.atan2(d.y, d.x)
    posts = [p0 + d * (k / n) for k in range(n + 1)]
    for p in posts:
        b.box((p.x, p.y, 0.5), (0.2, 0.2, 1.05), M["wood_dark"])
        b.box((p.x, p.y, 1.04), (0.24, 0.24, 0.06), M["wood"])
    for a, c in zip(posts, posts[1:]):
        mid = (a + c) / 2
        L = (c - a).length
        for z in (0.42, 0.82):
            b.box((mid.x, mid.y, z), (L, 0.08, 0.13), M["wood"], rot=(0, 0, yaw))


def build_fence(root):
    b = Builder("Fence")
    fence_line(b, (-FX, -FY), (GATE[0], -FY))
    fence_line(b, (GATE[1], -FY), (FX, -FY))
    fence_line(b, (FX, -FY), (FX, FY))
    fence_line(b, (FX, FY), (-FX, FY))
    fence_line(b, (-FX, FY), (-FX, -FY))
    b.finish(root)

    g = Builder("Gate")
    w = GATE[1] - GATE[0] - 0.25
    g.at(((GATE[0] + GATE[1]) / 2, -FY, 0))
    for sx in (-1, 1):
        g.box((sx * (w / 2 - 0.05), 0, 0.5), (0.1, 0.08, 0.9), M["wood_light"])
    for z in (0.15, 0.85):
        g.box((0, 0, z), (w, 0.08, 0.1), M["wood_light"])
    for k in range(5):
        g.box((-w / 2 + 0.2 + k * (w - 0.4) / 4, 0.02, 0.5), (0.12, 0.05, 0.75), M["wood"])
    ang = math.atan2(0.7, w - 0.2)
    g.box((0, -0.05, 0.5), (math.hypot(0.7, w - 0.2), 0.06, 0.1), M["wood_light"], rot=(0, -ang, 0))
    g.finish(root)


# ---------------------------------------------------------------- tanaman
def cabbage(b, cx, cy):
    for x, y in grid(cx, cy, BED_W, BED_D, 3, 3, margin=0.6):
        for k in range(7):
            a = k / 7 * TAU + RNG.uniform(-0.2, 0.2)
            b.ball((x + math.cos(a) * 0.28, y + math.sin(a) * 0.28, ZT + 0.1), 0.3, M["leaf_dark"],
                   scale=(1.0, 0.75, 0.25), rot=(0, -0.4, a), seg=10, rings=6)
        b.ball((x, y, ZT + 0.28), 0.3, M["cabbage"], scale=(1, 1, 0.9), seg=14, rings=10)
        for k in range(3):
            a = k / 3 * TAU + RNG.uniform(0, 1)
            b.ball((x + math.cos(a) * 0.13, y + math.sin(a) * 0.13, ZT + 0.25), 0.26, M["cabbage2"],
                   scale=(0.8, 0.95, 0.85), rot=(0, 0, a), seg=12, rings=8)


def foliage(b, x, y, n, h0, h1, rmin, rmax, spread=0.12, mats=("leaf", "leaf_dark")):
    clumps = []
    for k in range(n):
        h = h0 + (h1 - h0) * k / max(1, n - 1)
        c = Vector((x + RNG.uniform(-spread, spread), y + RNG.uniform(-spread, spread), ZT + h))
        r = RNG.uniform(rmin, rmax)
        b.ico(c, r, M[RNG.choice(mats)], sub=2)
        clumps.append((c, r))
    return clumps


def on_surface(clumps, zmin=-0.6, zmax=0.5, k=0.95):
    c, r = RNG.choice(clumps)
    return c + rand_dir(zmin, zmax) * r * k


def tomato(b, cx, cy):
    for x, y in grid(cx, cy, BED_W, BED_D, 4, 3, margin=0.45):
        b.cyl((x, y, ZT + 0.7), 0.03, 0.025, 1.4, M["stake"], seg=6)
        cl = foliage(b, x, y, 6, 0.3, 1.2, 0.24, 0.31, spread=0.14)
        for _ in range(9):
            b.ball(on_surface(cl, -0.7, 0.4), RNG.uniform(0.07, 0.1), M["tomato"], seg=10, rings=7)


def corn(b, cx, cy):
    for x, y in grid(cx, cy, BED_W, BED_D, 4, 3, margin=0.45):
        H = RNG.uniform(1.8, 2.25)
        b.cyl((x, y, ZT + H / 2), 0.055, 0.03, H, M["corn_stalk"], seg=6)
        for k in range(5):
            a = RNG.uniform(0, TAU)
            h = ZT + 0.35 + k * H * 0.15
            b.ball((x + math.cos(a) * 0.3, y + math.sin(a) * 0.3, h + 0.1), 0.34, M["corn_leaf"],
                   scale=(1, 0.14, 0.035), rot=(0, -0.45, a), seg=8, rings=4)
        for _ in range(RNG.choice((1, 2))):
            a = RNG.uniform(0, TAU)
            p = (x + math.cos(a) * 0.1, y + math.sin(a) * 0.1, ZT + H * RNG.uniform(0.5, 0.62))
            b.ball(p, 0.08, M["corn"], scale=(1, 1, 2.5), rot=(0, 0.35, a), seg=10, rings=8)
            b.ball((p[0] - math.cos(a) * 0.01, p[1] - math.sin(a) * 0.01, p[2] - 0.07), 0.09, M["corn_leaf"],
                   scale=(1.05, 1.05, 1.9), rot=(0, 0.35, a), seg=8, rings=6)
        top = (x, y, ZT + H)
        for k in range(4):
            a = k / 4 * TAU + RNG.uniform(0, 1)
            b.seg(top, (x + math.cos(a) * 0.18, y + math.sin(a) * 0.18, ZT + H + 0.25), 0.018, 0.005,
                  M["tassel"], seg=4)


def carrot(b, cx, cy):
    for x, y in grid(cx, cy, BED_W, BED_D, 6, 4, margin=0.35, jit=0.04):
        b.cyl((x, y, ZT + 0.04), 0.075, 0.05, 0.1, M["carrot"], seg=8)
        for k in range(4):
            a = k / 4 * TAU + RNG.uniform(0, 0.8)
            tip = (x + math.cos(a) * 0.13, y + math.sin(a) * 0.13, ZT + RNG.uniform(0.36, 0.46))
            b.seg((x, y, ZT + 0.08), tip, 0.022, 0.008, M["carrot_leaf"], seg=4)
            b.ico(tip, 0.1, M["carrot_leaf"], scale=(1, 1, 0.7), sub=1)


def lettuce(b, cx, cy):
    for x, y in grid(cx, cy, BED_W, BED_D, 4, 4, margin=0.42):
        for k in range(8):
            a = k / 8 * TAU
            r = 0.16 if k else 0.0
            b.ico((x + math.cos(a) * r, y + math.sin(a) * r, ZT + 0.14 + (0.08 if k == 0 else 0)),
                  RNG.uniform(0.17, 0.22), M[RNG.choice(("lettuce", "lettuce2"))], scale=(1, 1, 0.8), sub=2)


def pumpkin(b, p, R, m=None):
    m = m or M["pumpkin"]
    x, y, z = p
    for k in range(8):
        a = k / 8 * TAU
        b.ball((x + math.cos(a) * R * 0.35, y + math.sin(a) * R * 0.35, z + R * 0.68), R * 0.68, m,
               scale=(1, 0.62, 0.95), rot=(0, 0, a), seg=12, rings=8)
    b.cyl((x, y, z + R * 1.38), 0.05 * R / 0.4, 0.035 * R / 0.4, 0.22 * R / 0.4, M["stem"],
          rot=(0.25, 0.1, 0), seg=6)


def pumpkin_bed(b, cx, cy):
    for _ in range(26):
        x = cx + RNG.uniform(-1.35, 1.35)
        y = cy + RNG.uniform(-1.35, 1.35)
        b.ball((x, y, ZT + 0.06), 0.34, M[RNG.choice(("leaf", "leaf_dark"))], scale=(1, 0.9, 0.22),
               rot=(RNG.uniform(-0.3, 0.3), RNG.uniform(-0.3, 0.3), RNG.uniform(0, TAU)), seg=10, rings=6)
    for ox, oy in ((-0.85, 0.75), (0.8, 0.85), (0.0, -0.05), (-0.85, -0.85), (0.9, -0.75)):
        pumpkin(b, (cx + ox, cy + oy, ZT - 0.02), RNG.uniform(0.33, 0.43))


def eggplant(b, cx, cy):
    for x, y in grid(cx, cy, BED_W, BED_D, 3, 3, margin=0.55):
        cl = foliage(b, x, y, 5, 0.3, 0.8, 0.27, 0.34, spread=0.16, mats=("leaf", "leaf_dark", "leaf_dark"))
        for _ in range(2):
            b.ball(on_surface(cl, 0.2, 0.8), 0.05, M["purple"], seg=8, rings=5)
        for k in range(4):
            c, r = cl[k % 3]
            a = k / 4 * TAU + RNG.uniform(-0.4, 0.4)
            p = (c.x + math.cos(a) * r * 1.1, c.y + math.sin(a) * r * 1.1, c.z - r * 0.3)
            b.ball(p, 0.1, M["eggplant"], scale=(1, 1, 2.2), rot=(0, 0.3, a), seg=10, rings=8)
            b.ball((p[0], p[1], p[2] + 0.2), 0.06, M["leaf_dark"], scale=(1, 1, 0.6), seg=8, rings=5)


def pepper(b, cx, cy):
    cols = ("pepper_r", "pepper_y", "pepper_r", "pepper_o", "pepper_y")
    for x, y in grid(cx, cy, BED_W, BED_D, 3, 3, margin=0.55):
        b.cyl((x, y, ZT + 0.55), 0.03, 0.025, 1.1, M["stake"], seg=6)
        cl = foliage(b, x, y, 5, 0.3, 0.9, 0.25, 0.32, spread=0.16)
        for k in range(6):
            p = on_surface(cl, -0.5, 0.5, 1.08)
            b.ball(p, 0.09, M[cols[k % 5]], scale=(1, 1, 1.45), seg=10, rings=7)
            b.ball((p.x, p.y, p.z + 0.11), 0.03, M["leaf_dark"], seg=6, rings=4)


def strawberry(b, cx, cy):
    for x, y in grid(cx, cy, BED_W, BED_D, 4, 4, margin=0.4):
        for k in range(5):
            a = k / 5 * TAU + RNG.uniform(0, 0.5)
            b.ball((x + math.cos(a) * 0.16, y + math.sin(a) * 0.16, ZT + 0.12), 0.2, M["leaf"],
                   scale=(1, 0.8, 0.28), rot=(0, -0.35, a), seg=8, rings=5)
        for k in range(3):
            a = RNG.uniform(0, TAU)
            b.cyl((x + math.cos(a) * 0.22, y + math.sin(a) * 0.22, ZT + 0.1), 0.065, 0.0, 0.13, M["berry"],
                  rot=(math.pi, 0, 0), seg=8, smooth=True)
        if RNG.random() < 0.6:
            fx, fy, fz = x + RNG.uniform(-0.1, 0.1), y + RNG.uniform(-0.1, 0.1), ZT + 0.24
            for k in range(5):
                a = k / 5 * TAU
                b.ball((fx + math.cos(a) * 0.04, fy + math.sin(a) * 0.04, fz), 0.035, M["white"],
                       scale=(1, 1, 0.4), seg=6, rings=4)
            b.ball((fx, fy, fz + 0.01), 0.022, M["yellow"], seg=6, rings=4)


def radish(b, cx, cy):
    for x, y in grid(cx, cy, BED_W, BED_D, 5, 4, margin=0.4, jit=0.05):
        b.ball((x, y, ZT + 0.05), 0.11, M["radish"], scale=(1, 1, 0.95), seg=10, rings=7)
        for k in range(3):
            a = k / 3 * TAU + RNG.uniform(0, 0.6)
            b.ball((x + math.cos(a) * 0.12, y + math.sin(a) * 0.12, ZT + 0.28), 0.19, M["leaf_light"],
                   scale=(0.6, 0.35, 1.0), rot=(0, 0.45, a), seg=8, rings=5)


def blueberry(b, cx, cy):
    for ox, oy in ((-0.8, 0.75), (0.8, 0.7), (0.0, -0.2), (-0.8, -0.9), (0.8, -0.85)):
        x, y = cx + ox, cy + oy
        cl = []
        for k in range(6):
            a = k / 6 * TAU
            c = Vector((x + math.cos(a) * 0.22, y + math.sin(a) * 0.22, ZT + 0.32 + RNG.uniform(0, 0.25)))
            r = RNG.uniform(0.26, 0.34)
            b.ico(c, r, M[RNG.choice(("leaf_dark", "leaf"))], sub=2)
            cl.append((c, r))
        for _ in range(30):
            b.ball(on_surface(cl, -0.3, 0.9, 1.0), 0.045, M[RNG.choice(("blueberry", "blueberry2"))],
                   seg=6, rings=4)


def onion(b, cx, cy):
    for x, y in grid(cx, cy, BED_W, BED_D, 5, 4, margin=0.4, jit=0.05):
        b.ball((x, y, ZT + 0.07), 0.11, M["onion"], scale=(1, 1, 0.85), seg=10, rings=7)
        for k in range(4):
            a = k / 4 * TAU + RNG.uniform(0, 0.5)
            b.seg((x, y, ZT + 0.12), (x + math.cos(a) * 0.08, y + math.sin(a) * 0.08, ZT + RNG.uniform(0.45, 0.6)),
                  0.022, 0.006, M["carrot_leaf"], seg=5)


CROP_FN = {
    "cabbage": cabbage, "tomato": tomato, "corn": corn, "carrot": carrot,
    "lettuce": lettuce, "pumpkin": pumpkin_bed, "eggplant": eggplant, "pepper": pepper,
    "strawberry": strawberry, "radish": radish, "blueberry": blueberry, "onion": onion,
}


def build_beds(root):
    soil = Builder("Beds")
    for row, ycen in zip(CROPS, BED_Y):
        for crop, xcen in zip(row, BED_X):
            soil.box((xcen, ycen, 0.03), (BED_W, BED_D, 0.3), M["soil"])
            soil.box((xcen, ycen, ZT - 0.005), (BED_W - 0.12, BED_D - 0.12, 0.02), M["soil_top"])
            b = Builder(f"Crop_{crop}")
            CROP_FN[crop](b, xcen, ycen)
            b.finish(root)
    soil.finish(root)


# ---------------------------------------------------------------- bangunan dan properti
def build_house(root):
    b = Builder("House")
    gz = ground_h(*HOUSE)
    b.at((HOUSE[0], HOUSE[1], gz))
    W, D, H = 4.2, 3.4, 2.4
    a = math.radians(34)
    b.box((0, 0, 0.15), (W + 0.25, D + 0.25, 0.3), M["stone"])
    b.box((0, 0, 0.3 + H / 2), (W, D, H), M["wall"])
    for k in range(8):
        z = 0.45 + k * 0.3
        b.box((0, -D / 2 - 0.015, z), (W, 0.04, 0.05), M["wall_dark"])
        b.box((W / 2 + 0.015, 0, z), (0.04, D, 0.05), M["wall_dark"])
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box((sx * W / 2, sy * D / 2, 0.3 + H / 2), (0.24, 0.24, H), M["wood_dark"])
    b.box((0, -D / 2, 0.3 + H), (W + 0.1, 0.24, 0.2), M["wood_dark"])
    Hr = 0.3 + H + (D / 2) * math.tan(a)
    for sx in (-1, 1):
        x = sx * W / 2
        b.poly([(x, -D / 2, 0.3 + H), (x, D / 2, 0.3 + H), (x, 0, Hr)], M["wall"])
    ov = 0.4
    d2 = D / 2 + ov
    Ls = d2 / math.cos(a)
    rows = 5
    for side in (-1, 1):
        for k in range(rows):
            tm = (k + 0.5) / rows
            yy = side * d2 * tm
            zz = Hr - d2 * tm * math.tan(a) + 0.12 - 0.025 * k
            b.box((0, yy, zz), (W + 0.7, Ls / rows * 1.2, 0.12), M["roof" if k % 2 == 0 else "roof2"],
                  rot=(-side * a, 0, 0))
    b.cyl((0, 0, Hr + 0.14), 0.15, 0.15, W + 0.8, M["roof2"], rot=(0, math.pi / 2, 0), seg=10)
    # pintu
    dx = 0.9
    b.box((dx, -D / 2 - 0.05, 0.3 + 0.95), (1.0, 0.1, 1.9), M["door"])
    for sx in (-1, 1):
        b.box((dx + sx * 0.55, -D / 2 - 0.08, 0.3 + 1.0), (0.12, 0.08, 2.0), M["white"])
    b.box((dx, -D / 2 - 0.08, 0.3 + 2.0), (1.22, 0.08, 0.12), M["white"])
    ang = math.atan2(1.7, 0.85)
    for s in (-1, 1):
        b.box((dx, -D / 2 - 0.11, 0.3 + 0.95), (1.85, 0.05, 0.1), M["white"], rot=(0, s * ang, 0))
    b.box((dx, -D / 2 - 0.45, 0.06), (1.3, 0.6, 0.14), M["stone"])
    # jendela + kotak bunga
    wx, wz = -1.0, 1.55
    b.box((wx, -D / 2 - 0.04, wz), (1.05, 0.1, 0.95), M["white"])
    b.box((wx, -D / 2 - 0.06, wz), (0.85, 0.1, 0.75), M["glass"])
    b.box((wx, -D / 2 - 0.1, wz), (0.07, 0.05, 0.75), M["white"])
    b.box((wx, -D / 2 - 0.1, wz), (0.85, 0.05, 0.07), M["white"])
    b.box((wx, -D / 2 - 0.2, wz - 0.6), (1.15, 0.3, 0.22), M["wood"])
    for k in range(7):
        fx = wx - 0.48 + k * 0.16
        b.ico((fx, -D / 2 - 0.2, wz - 0.42), 0.1, M["leaf"], sub=1)
        b.ball((fx + 0.03, -D / 2 - 0.28, wz - 0.36), 0.06, M[("red", "yellow", "pink", "white")[k % 4]],
               seg=8, rings=5)
    # lentera
    lx = dx + 0.85
    b.box((lx, -D / 2 - 0.12, 2.05), (0.06, 0.22, 0.06), M["metal_dark"])
    b.box((lx, -D / 2 - 0.25, 1.85), (0.2, 0.2, 0.3), M["metal_dark"])
    b.box((lx, -D / 2 - 0.25, 1.85), (0.22, 0.14, 0.22), M["lamp"])
    b.cyl((lx, -D / 2 - 0.25, 2.05), 0.16, 0.02, 0.14, M["metal_dark"], seg=4, rot=(0, 0, math.pi / 4))
    b.finish(root)

    c = Builder("HouseProps")
    x, y = HOUSE[0] + 2.7, HOUSE[1] - 1.9
    c.at((x, y, ground_h(x, y)), 0.3)
    for (ox, oy, oz) in ((0, 0, 0.3), (0.7, 0.05, 0.3), (0.3, 0.0, 0.9)):
        c.box((ox, oy, oz), (0.62, 0.62, 0.6), M["wood"])
        for k in (-1, 1):
            c.box((ox, oy - 0.32, oz + k * 0.15), (0.64, 0.03, 0.1), M["wood_dark"])
    x, y = HOUSE[0] - 1.7, HOUSE[1] - 2.3
    barrel(c, x, y)
    c.finish(root)


def barrel(b, x, y, r=0.38, h=0.85):
    b.at((x, y, ground_h(x, y)))
    b.cyl((0, 0, h / 2), r, r, h, M["wood"], seg=14, smooth=True, scale=(1, 1, 1))
    b.cyl((0, 0, h / 2), r * 1.12, r * 1.12, h * 0.4, M["wood"], seg=14, smooth=True)
    for z in (0.15, h - 0.15):
        b.cyl((0, 0, z), r * 1.06, r * 1.06, 0.06, M["metal_dark"], seg=14)
    b.cyl((0, 0, h + 0.005), r * 0.95, r * 0.95, 0.02, M["wood_dark"], seg=14)


def build_tree(root):
    b = Builder("AppleTree")
    x, y = TREE
    gz = ground_h(x, y)
    b.at((x, y, gz))
    b.cyl((0, 0, 1.1), 0.38, 0.24, 2.2, M["trunk"], seg=10, smooth=True)
    for k in range(4):
        a = k / 4 * TAU + 0.4
        b.seg((0, 0, 0.25), (math.cos(a) * 0.6, math.sin(a) * 0.6, -0.05), 0.16, 0.05, M["trunk"], seg=6)
    for k in range(3):
        a = k / 3 * TAU + 0.2
        b.seg((0, 0, 1.9), (math.cos(a) * 1.0, math.sin(a) * 1.0, 2.9), 0.14, 0.07, M["trunk"], seg=6)
    clumps = []
    for k in range(11):
        a = k / 11 * TAU * 2.3
        rr = 1.25 if k < 8 else 0.4
        c = Vector((math.cos(a) * rr + RNG.uniform(-0.2, 0.2), math.sin(a) * rr + RNG.uniform(-0.2, 0.2),
                    3.3 + (0.7 if k >= 8 else RNG.uniform(-0.3, 0.3))))
        r = RNG.uniform(1.05, 1.4)
        b.ico(c, r, M["tree" if k % 3 else "tree2"], sub=2)
        clumps.append((c, r))
    for _ in range(50):
        b.ball(on_surface(clumps, -0.4, 0.8, 0.97), RNG.uniform(0.12, 0.15), M["apple"], seg=10, rings=7)
    # rumah burung di batang
    b.box((0, -0.38, 1.6), (0.35, 0.3, 0.42), M["wood_light"])
    b.box((0, -0.38, 1.88), (0.46, 0.4, 0.06), M["roof"], rot=(0, 0.5, 0))
    b.box((0, -0.38, 1.88), (0.46, 0.4, 0.06), M["roof2"], rot=(0, -0.5, 0))
    b.cyl((0, -0.54, 1.62), 0.07, 0.07, 0.02, M["black"], rot=(math.pi / 2, 0, 0), seg=10)
    b.finish(root)

    f = Builder("FallenApples")
    for ox, oy in ((1.6, -1.2), (2.1, -0.5), (-1.4, -1.6), (0.6, -2.0), (-2.0, 0.3)):
        px, py = x + ox, y + oy
        f.ball((px, py, ground_h(px, py) + 0.12), 0.13, M["apple"], seg=10, rings=7)
    f.finish(root)


def build_scarecrow(root):
    b = Builder("Scarecrow")
    x, y = 1.4, 8.2
    b.at((x, y, ground_h(x, y)), -0.15)
    b.cyl((0, 0, 1.1), 0.05, 0.05, 2.2, M["wood_dark"], seg=8)
    b.cyl((0, 0, 1.55), 0.04, 0.04, 1.6, M["wood_dark"], rot=(0, math.pi / 2, 0), seg=8)
    b.box((0, 0, 1.35), (0.62, 0.32, 0.55), M["shirt"], smooth=False)
    for sx in (-1, 1):
        b.cyl((sx * 0.5, 0, 1.55), 0.13, 0.11, 0.55, M["shirt"], rot=(0, math.pi / 2, 0), seg=8)
        for k in range(4):
            a = k / 4 * TAU
            b.seg((sx * 0.75, 0, 1.55), (sx * 0.95, math.cos(a) * 0.08, 1.55 + math.sin(a) * 0.08 - 0.05),
                  0.04, 0.01, M["straw"], seg=4)
    b.box((0, 0, 0.95), (0.6, 0.34, 0.45), M["denim"])
    for sx in (-1, 1):
        b.box((sx * 0.15, -0.02, 0.55), (0.24, 0.26, 0.5), M["denim"])
        b.box((sx * 0.18, -0.17, 1.35), (0.08, 0.02, 0.5), M["denim"])
    b.ball((0, 0, 1.92), 0.25, M["burlap"], seg=14, rings=10)
    for sx in (-1, 1):
        b.ball((sx * 0.09, -0.22, 1.96), 0.035, M["black"], seg=8, rings=5)
    b.ball((0, -0.24, 1.88), 0.03, M["orange"], seg=8, rings=5)
    b.cyl((0, 0, 2.1), 0.48, 0.46, 0.05, M["straw"], seg=18, smooth=True)
    b.cyl((0, 0, 2.25), 0.24, 0.19, 0.28, M["straw"], seg=14, smooth=True)
    b.cyl((0, 0, 2.15), 0.245, 0.24, 0.06, M["red"], seg=14)
    b.finish(root)


def build_cart(root):
    b = Builder("Cart")
    x, y = -4.4, 8.9
    b.at((x, y, ground_h(x, y)), 0.12)
    b.box((0, 0, 0.75), (2.0, 1.2, 0.1), M["wood"])
    for sy in (-1, 1):
        b.box((0, sy * 0.6, 0.95), (2.0, 0.08, 0.4), M["wood_light"])
    for sx in (-1, 1):
        b.box((sx * 1.0, 0, 0.95), (0.08, 1.2, 0.4), M["wood_light"])
    for sy in (-1, 1):
        b.cyl((0.2, sy * 0.72, 0.5), 0.5, 0.5, 0.1, M["wood_dark"], rot=(math.pi / 2, 0, 0), seg=18)
        b.cyl((0.2, sy * 0.78, 0.5), 0.1, 0.1, 0.06, M["metal_dark"], rot=(math.pi / 2, 0, 0), seg=10)
        for k in range(6):
            a = k / 6 * math.pi
            b.box((0.2, sy * 0.77, 0.5), (0.85, 0.04, 0.06), M["wood"], rot=(0, a, 0))
    for sy in (-1, 1):
        b.box((-1.55, sy * 0.4, 0.62), (1.3, 0.08, 0.08), M["wood_dark"], rot=(0, -0.2, 0))
    b.cyl((-0.95, 0, 0.35), 0.05, 0.05, 0.6, M["wood_dark"], seg=6)
    pumpkin(b, (-0.45, 0.2, 0.8), 0.3)
    pumpkin(b, (0.35, -0.25, 0.8), 0.27)
    b.ball((0.5, 0.3, 1.0), 0.26, M["melon"], scale=(1.3, 1, 0.9), seg=14, rings=10)
    b.ball((-0.2, -0.3, 1.02), 0.22, M["melon"], scale=(1.3, 1, 0.9), rot=(0, 0, 0.8), seg=14, rings=10)
    b.ball((1.4, 0.4, 0.35), 0.35, M["sack"], scale=(1, 1, 1.2), seg=12, rings=8)
    b.cyl((1.4, 0.4, 0.8), 0.1, 0.15, 0.12, M["sack"], seg=10)
    b.finish(root)

    w = Builder("WateringCan")
    x, y = -2.3, 8.4
    w.at((x, y, ground_h(x, y)), 0.6)
    w.cyl((0, 0, 0.2), 0.2, 0.2, 0.4, M["metal"], seg=16, smooth=True)
    w.cyl((0, 0, 0.405), 0.1, 0.1, 0.02, M["metal_dark"], seg=12)
    w.seg((0.15, 0, 0.12), (0.5, 0, 0.5), 0.04, 0.025, M["metal"], seg=8)
    w.cyl((0.52, 0, 0.52), 0.06, 0.04, 0.06, M["metal"], rot=(0, -0.8, 0), seg=10)
    w.seg((-0.18, 0, 0.32), (-0.05, 0, 0.55), 0.02, 0.02, M["metal"], seg=6)
    w.seg((-0.05, 0, 0.55), (0.1, 0, 0.4), 0.02, 0.02, M["metal"], seg=6)
    w.finish(root)


def build_small_props(root):
    # papan tanda tomat
    s = Builder("Sign")
    x, y = 9.0, 3.4
    s.at((x, y, ground_h(x, y)), 0.35)
    s.box((0, 0, 0.6), (0.1, 0.1, 1.2), M["wood_dark"])
    s.box((0, -0.07, 1.15), (0.75, 0.07, 0.6), M["wood_light"])
    s.ball((0, -0.13, 1.13), 0.16, M["tomato"], scale=(1, 0.35, 0.9), seg=12, rings=8)
    s.ball((0, -0.16, 1.28), 0.06, M["leaf"], scale=(1.6, 0.4, 0.6), seg=8, rings=5)
    s.finish(root)

    c = Builder("TomatoCrate")
    x, y = 9.6, 1.3
    c.at((x, y, ground_h(x, y)), 0.25)
    c.box((0, 0, 0.05), (0.9, 0.6, 0.1), M["wood"])
    for k in range(3):
        z = 0.15 + k * 0.13
        for sy in (-1, 1):
            c.box((0, sy * 0.3, z), (0.9, 0.04, 0.1), M["wood_light"])
        for sx in (-1, 1):
            c.box((sx * 0.45, 0, z), (0.04, 0.6, 0.1), M["wood_light"])
    for k in range(10):
        c.ball((RNG.uniform(-0.32, 0.32), RNG.uniform(-0.2, 0.2), 0.45 + RNG.uniform(0, 0.06)), 0.11,
               M["tomato"], seg=10, rings=7)
    barrel(c, 10.6, 0.1)
    c.finish(root)

    bn = Builder("Bench")
    x, y = -3.6, -8.5
    bn.at((x, y, ground_h(x, y)), -0.1)
    for sy in (-0.12, 0.12):
        bn.box((0, sy, 0.48), (1.8, 0.22, 0.07), M["wood"])
    for sx in (-0.7, 0.7):
        bn.box((sx, 0, 0.23), (0.12, 0.45, 0.46), M["wood_dark"])
    # burung biru di bangku
    bx, by, bz = 0.35, 0.0, 0.62
    bn.ball((bx, by, bz), 0.11, M["bird"], scale=(1.35, 0.9, 0.9), seg=12, rings=8)
    bn.ball((bx + 0.03, by - 0.05, bz - 0.02), 0.08, M["white"], scale=(1.2, 0.7, 0.8), seg=10, rings=6)
    bn.ball((bx + 0.15, by, bz + 0.1), 0.075, M["bird"], seg=12, rings=8)
    bn.cyl((bx + 0.25, by, bz + 0.09), 0.025, 0.0, 0.07, M["beak"], rot=(0, math.pi / 2, 0), seg=6)
    bn.ball((bx + 0.19, by - 0.06, bz + 0.13), 0.015, M["black"], seg=6, rings=4)
    bn.ball((bx + 0.19, by + 0.06, bz + 0.13), 0.015, M["black"], seg=6, rings=4)
    bn.ball((bx - 0.17, by, bz + 0.04), 0.09, M["bird"], scale=(1, 0.5, 0.2), rot=(0, -0.4, 0), seg=8, rings=5)
    bn.finish(root)

    mb = Builder("Mailbox")
    x, y = 9.8, -7.4
    mb.at((x, y, ground_h(x, y)), 0.3)
    mb.box((0, 0, 0.6), (0.12, 0.12, 1.2), M["wood_dark"])
    mb.box((0, 0, 1.3), (0.35, 0.55, 0.3), M["mailbox"])
    mb.cyl((0, 0, 1.45), 0.175, 0.175, 0.55, M["mailbox"], rot=(math.pi / 2, 0, 0), seg=12)
    mb.box((0.2, 0.1, 1.5), (0.03, 0.03, 0.3), M["red"])
    mb.box((0.2, 0.17, 1.6), (0.03, 0.14, 0.1), M["red"])
    mb.finish(root)

    lp = Builder("LanternPost")
    for x, y in ((GATE[1] + 0.45, -FY - 0.45), (GATE[0] - 0.45, -FY - 0.45)):
        lp.at((x, y, ground_h(x, y)))
        lp.box((0, 0, 0.8), (0.12, 0.12, 1.6), M["wood_dark"])
        lp.box((0, 0, 1.7), (0.22, 0.22, 0.25), M["metal_dark"])
        lp.box((0, 0, 1.7), (0.24, 0.16, 0.18), M["lamp"])
        lp.box((0, 0, 1.7), (0.16, 0.24, 0.18), M["lamp"])
        lp.cyl((0, 0, 1.9), 0.18, 0.02, 0.15, M["metal_dark"], seg=4, rot=(0, 0, math.pi / 4))
    lp.finish(root)

    sf = Builder("Sunflowers")
    for k, (x, y) in enumerate(((-1.2, -7.6), (-0.3, -7.9), (0.6, -7.5), (1.5, -7.95), (-2.1, -7.9))):
        sf.at((x, y, ground_h(x, y)))
        H = 1.2 + 0.25 * ((k * 7) % 3)
        sf.cyl((0, 0, H / 2), 0.045, 0.035, H, M["corn_stalk"], seg=6)
        for z, a in ((H * 0.35, 0.5), (H * 0.6, 3.6)):
            sf.ball((math.cos(a) * 0.2, math.sin(a) * 0.2, z), 0.2, M["leaf"], scale=(1, 0.6, 0.18),
                    rot=(0, -0.3, a), seg=8, rings=5)
        tilt = 1.1
        head = Matrix.Translation((0, -0.05, H + 0.05)) @ Euler((tilt, 0, RNG.uniform(-0.3, 0.3))).to_matrix().to_4x4()
        base = sf.base
        sf.base = base @ head
        sf.cyl((0, 0, 0), 0.17, 0.17, 0.07, M["sunflower_c"], seg=14, smooth=True)
        for j in range(14):
            a = j / 14 * TAU
            sf.ball((math.cos(a) * 0.27, math.sin(a) * 0.27, -0.01), 0.11, M["yellow"],
                    scale=(1, 0.38, 0.12), rot=(0, 0, a), seg=8, rings=4)
        sf.base = base
    sf.finish(root)


# ---------------------------------------------------------------- semak, bunga, rumput
def is_free(x, y, pad=0.0, allow_fence=False):
    if stream_d(x, y) < SW + 0.1 + pad:
        return False
    if not allow_fence and abs(x) < FX + 0.4 + pad and abs(y) < FY + 0.4 + pad:
        return False
    for xc in BED_X:
        for yc in BED_Y:
            if abs(x - xc) < BED_W / 2 + 0.05 + pad and abs(y - yc) < BED_D / 2 + 0.05 + pad:
                return False
    if abs(x - HOUSE[0]) < 2.6 + pad and abs(y - HOUSE[1]) < 2.2 + pad:
        return False
    if math.hypot(x - TREE[0], y - TREE[1]) < 0.6 + pad:
        return False
    return True


def build_bushes(root):
    b = Builder("Bushes")
    spots = ((-7.0, 10.0), (-1.2, 10.2), (4.5, 10.0), (12.1, 10.1), (12.2, 4.2), (12.3, -4.2),
             (-12.2, 1.8), (-12.0, 4.6), (-1.0, -10.2), (11.8, -10.0), (-5.6, -10.3), (6.2, 10.3))
    for x, y in spots:
        gz = ground_h(x, y)
        cl = []
        n = RNG.randint(4, 6)
        for k in range(n):
            a = k / n * TAU
            c = Vector((x + math.cos(a) * 0.45, y + math.sin(a) * 0.45, gz + 0.35 + RNG.uniform(0, 0.25)))
            r = RNG.uniform(0.45, 0.65)
            b.ico(c, r, M[RNG.choice(("tree", "tree2", "leaf"))], sub=2)
            cl.append((c, r))
        if RNG.random() < 0.6:
            fm = M[RNG.choice(("pink", "white", "yellow"))]
            for _ in range(14):
                b.ball(on_surface(cl, 0.0, 1.0, 1.0), 0.06, fm, seg=6, rings=4)
    b.finish(root)


def build_flowers(root):
    b = Builder("Flowers")
    cols = ("white", "white", "yellow", "yellow", "pink", "purple", "orange")
    n = 0
    tries = 0
    while n < 420 and tries < 6000:
        tries += 1
        x, y = RNG.uniform(X0 + 0.3, X1 - 0.3), RNG.uniform(Y0 + 0.3, Y1 - 0.3)
        if not is_free(x, y, 0.1):
            continue
        z = ground_h(x, y)
        b.seg((x, y, z), (x, y, z + 0.14), 0.012, 0.012, M["tuft"], seg=3)
        b.cyl((x, y, z + 0.15), 0.07, 0.07, 0.02, M[RNG.choice(cols)], seg=6)
        b.ball((x, y, z + 0.17), 0.028, M["yellow" if RNG.random() < 0.7 else "orange"], seg=6, rings=4)
        n += 1
    b.finish(root)


def build_grass(root):
    b = Builder("GrassTufts")
    n = 0
    tries = 0
    while n < 1700 and tries < 20000:
        tries += 1
        x, y = RNG.uniform(X0 + 0.2, X1 - 0.2), RNG.uniform(Y0 + 0.2, Y1 - 0.2)
        if not is_free(x, y, 0.0, allow_fence=True):
            continue
        z = ground_h(x, y)
        m = M["tuft" if RNG.random() < 0.6 else "tuft2"]
        for k in range(3):
            a = RNG.uniform(0, TAU)
            h = RNG.uniform(0.16, 0.3)
            tip = (x + math.cos(a) * 0.07, y + math.sin(a) * 0.07, z + h)
            b.seg((x, y, z - 0.02), tip, 0.035, 0.0, m, seg=3)
        n += 1
    b.finish(root)


# ---------------------------------------------------------------- kamera, cahaya, render
def setup_scene():
    sc = bpy.context.scene
    world = sc.world or bpy.data.worlds.new("World")
    sc.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs[0].default_value = (*lin("#bfe0f2"), 1.0)
        bg.inputs[1].default_value = 0.65

    sun_d = bpy.data.lights.new("Sun", "SUN")
    sun_d.energy = 5.5
    sun_d.color = (1.0, 0.87, 0.7)
    sun_d.angle = math.radians(6)
    sun = bpy.data.objects.new("Sun", sun_d)
    COLL.objects.link(sun)
    d = Vector((-0.9, 0.55, 1.25)).normalized()
    sun.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Camera")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 30.0
    cam_d.clip_end = 200
    cam = bpy.data.objects.new("Camera", cam_d)
    COLL.objects.link(cam)
    target = Vector((0.0, 0.3, 0.6))
    dirv = Vector((0.42, -1.0, 1.05)).normalized()
    cam.location = target + dirv * 60
    cam.rotation_euler = (-dirv).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1200

    try:
        sc.view_settings.view_transform = "AgX"
        looks = [i.identifier for i in sc.view_settings.bl_rna.properties["look"].enum_items]
        for want in ("AgX - Punchy", "AgX - Medium High Contrast"):
            if want in looks:
                sc.view_settings.look = want
                break
    except Exception:
        pass


# ---------------------------------------------------------------- utama
def reset_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for item in list(coll):
            coll.remove(item)
    for c in list(bpy.data.collections):
        if c.name.startswith("FarmDiorama"):
            bpy.data.collections.remove(c)


def build_garden():
    """Hanya kebun berpagar, di koordinat map desa (untuk frontend/public/models/garden.glb)."""
    global M, COLL, MODE, FX, FY, GATE, LOD_SUB, LOD_SEG, RNG
    MODE, LOD_SUB, LOD_SEG = "garden", 1, 0.7
    FX, FY, GATE = GARDEN["fx"], GARDEN["fy"], GARDEN["gate"]
    RNG = random.Random(7)
    reset_scene()
    COLL = bpy.data.collections.new("FarmDiorama")
    bpy.context.scene.collection.children.link(COLL)
    M = make_materials()
    root = bpy.data.objects.new("FarmDiorama", None)
    COLL.objects.link(root)
    root.location = GARDEN["loc"]
    root.rotation_euler = (0, 0, GARDEN["rotz"])
    root.scale = (GARDEN["scale"],) * 3
    build_fence(root)
    build_beds(root)
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in COLL.objects if o.type == "MESH")
    print(f"garden objects={len(COLL.objects)} triangles={tris}")
    return root


def build():
    global M, COLL
    reset_scene()
    COLL = bpy.data.collections.new("FarmDiorama")
    bpy.context.scene.collection.children.link(COLL)
    M = make_materials()
    root = bpy.data.objects.new("FarmDiorama", None)
    COLL.objects.link(root)
    build_ground(root)
    build_fence(root)
    build_beds(root)
    build_house(root)
    build_tree(root)
    build_scarecrow(root)
    build_cart(root)
    build_small_props(root)
    build_bushes(root)
    build_flowers(root)
    build_grass(root)
    setup_scene()
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in COLL.objects if o.type == "MESH")
    print(f"objects={len(COLL.objects)} materials={len(bpy.data.materials)} triangles={tris}")
    return root


def export_glb(path):
    root = bpy.data.objects["FarmDiorama"]
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [root, *root.children_recursive]:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_cameras=False, export_lights=False, export_apply=True,
                              export_yup=True)
    print("exported", path)


M = {}
COLL = None

if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    build_garden() if "--garden" in argv else build()
    if "--export" in argv:
        export_glb(argv[argv.index("--export") + 1])
