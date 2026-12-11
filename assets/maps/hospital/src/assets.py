"""Builder aset modular map hospital (RSUD AGORA; Blender bpy, prosedural, tanpa Meshy).

Konvensi lokal Blender: X kanan, depan aset menghadap -Y (= glTF/Three +Z), Z atas, dasar z=0.
Tiap builder menerima Asset (kit.Asset) dan mengisi parts; export_raw.py melakukan finalize+ekspor.
Struktur memakai bkit.arch (wall, glass_pane, column, sign_panel); gedung bertingkat memakai tekstur
fasad tileable (jendela pita per lantai 3,6 m) + geometri sirip/kanopi; ruang perawatan, poli, lab,
pendaftaran, farmasi dan ruang jaga perawat dibuat cutaway (tanpa plafon) agar interior terbaca dari
kamera atas aplikasi, seperti kelas di map sekolah.
"""
import math
import random

import bmesh
from mathutils import Matrix, Vector

from kit import Asset, arch, core, material, module, shapes

FL = 0.03          # tebal pelat lantai vinil ruang (rata dengan lantai map, tidak ada anak tangga)
WH = 3.0           # tinggi dinding cutaway dari lantai
WT = 0.18          # tebal dinding


# =================================================================== helper umum
def plate(a, text, x, y, z, w, h, facing="-Y", panel="HSP_Teal", ink="HSP_SignText", th=0.5, depth=0.03,
          both=False):
    """Papan nama + teks timbul (arch.sign_panel). facing = arah muka teks."""
    rot = {"-Y": 0, "+X": 90, "+Y": 180, "-X": -90}[facing]
    s = arch.sign_panel(f"{a.name}_Sign{len(a.parts)}", text, w, h, a.coll, material(panel),
                        material(ink), loc=(x, y, z), rot=(0, 0, rot), depth=depth, text_height=th,
                        both_sides=both)
    a.add(s)
    return s


def blob(a, x, y, z, r, scale=(1, 1, 1), seed=0, mat="HSP_Leaf", subdiv=2, rough=0.18):
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r)
    for v in bm.verts:
        k = 1 + rng.uniform(-rough, rough)
        v.co = Vector((v.co.x * scale[0] * k, v.co.y * scale[1] * k, v.co.z * scale[2] * k))
    o = core.mesh_object(f"{a.name}_blob{len(a.parts)}", bm, a.coll, material(mat))
    for p in o.data.polygons:
        p.use_smooth = True
    o.location = (x, y, z)
    return a.add(o)


def bush(a, x, y, z, r, n=4, seed=1, mat="HSP_Plant"):
    rng = random.Random(seed)
    for i in range(n):
        ang = i / n * math.tau + rng.uniform(-0.3, 0.3)
        rr = r * (0.35 if i else 0)
        blob(a, x + math.cos(ang) * rr, y + math.sin(ang) * rr, z + rng.uniform(0, r * 0.3),
             r * rng.uniform(0.55, 0.75), (1, 1, 0.85), seed + i, mat, 1)


def tube(a, p0, p1, r, mat, verts=6):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    o = a.cyl(p0.x, p0.y, p0.z, r, d.length, mat, verts)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    return o


def rbox(a, ox, oy, ang, x0, x1, y0, y1, z0, z1, mat, bevel=0.004, tilt=0.0):
    """Kotak berkoordinat lokal (x0..z1) diputar ang derajat di sumbu Z terhadap titik (ox, oy).
    (Kotak shapes.box berorigin di pusatnya: mengganti .location langsung menjatuhkan bagian ke z=0.)"""
    o = a.box(x0, x1, y0, y1, z0, z1, mat, bevel)
    r = math.radians(ang)
    c = Matrix.Rotation(r, 4, "Z") @ Vector(o.location)
    o.location = Vector((ox + c.x, oy + c.y, c.z))
    o.rotation_euler = (math.radians(tilt), 0, r)
    return o


def tilt_box(a, hinge_y, hinge_z, length, ang, x0, x1, t, mat, bevel=0.02):
    """Bidang miring (sandaran ranjang/kursi): mulai di engsel (hinge_y, hinge_z), panjang `length`
    ke arah +Y naik `ang` derajat, tebal t (ke bawah bidang)."""
    o = a.box(x0, x1, -length / 2, length / 2, -t, 0, mat, bevel)
    r = math.radians(ang)
    o.location = (o.location.x, hinge_y + math.cos(r) * length / 2 + math.sin(r) * t / 2,
                  hinge_z + math.sin(r) * length / 2 - math.cos(r) * t / 2 + t / 2)
    o.rotation_euler = (r, 0, 0)
    return o


def prism(a, pts, x0, x1, mat, bevel=0.0):
    """Ekstrusi profil (y, z) sepanjang X dari x0 ke x1."""
    o = shapes.extrude_profile(f"{a.name}_P{len(a.parts)}", pts, x1 - x0, plane="YZ", coll=a.coll,
                               mat=material(mat), loc=((x0 + x1) / 2, 0, 0), bevel=bevel)
    return a.add(o)


def pyramid(a, cx, cy, z0, w, d, h, mat, top_w=0.0, top_d=0.0):
    bm = bmesh.new()
    b = [bm.verts.new((cx + sx * w / 2, cy + sy * d / 2, z0)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    if top_w > 0:
        t = [bm.verts.new((cx + sx * top_w / 2, cy + sy * top_d / 2, z0 + h))
             for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            bm.faces.new((b[i], b[(i + 1) % 4], t[(i + 1) % 4], t[i]))
        bm.faces.new(t)
    else:
        apex = bm.verts.new((cx, cy, z0 + h))
        for i in range(4):
            bm.faces.new((b[i], b[(i + 1) % 4], apex))
    bm.faces.new(list(reversed(b)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = core.mesh_object(f"{a.name}_pyr{len(a.parts)}", bm, a.coll, material(mat))
    return a.add(o)


def curtain(a, p0, p1, z0, z1, pleats, amp, mat="HSP_Curtain"):
    """Tirai privasi berlipat (zigzag) dari p0 ke p1 (x, y lokal), z0..z1. Satu muka (glTF doubleSided)."""
    p0, p1 = Vector((*p0, 0)), Vector((*p1, 0))
    d = p1 - p0
    nrm = Vector((-d.y, d.x, 0)).normalized()
    bm = bmesh.new()
    cols = []
    n = pleats * 2
    for i in range(n + 1):
        t = i / n
        off = nrm * (amp if i % 2 else -amp) * (0 if i in (0, n) else 1)
        p = p0 + d * t + off
        cols.append((bm.verts.new((p.x, p.y, z0)), bm.verts.new((p.x, p.y, z1))))
    for (a0, a1), (b0, b1) in zip(cols, cols[1:]):
        bm.faces.new((a0, b0, b1, a1))
    o = core.mesh_object(f"{a.name}_cur{len(a.parts)}", bm, a.coll, material(mat))
    return a.add(o)


def red_cross(a, x, y, z, s, facing="-Y", mat="HSP_Red", t=0.02):
    """Tanda palang/plus (lengan s, tebal s/3) menempel pada bidang. facing: -Y, +Y, +X, -X, up."""
    w = s / 3
    if facing in ("-Y", "+Y"):
        sg = -1 if facing == "-Y" else 1
        ys = sorted((y, y + sg * t))
        a.box(x - s / 2, x + s / 2, ys[0], ys[1], z - w / 2, z + w / 2, mat, 0.002)
        a.box(x - w / 2, x + w / 2, ys[0], ys[1], z - s / 2, z + s / 2, mat, 0.002)
    elif facing in ("+X", "-X"):
        sg = -1 if facing == "-X" else 1
        xs = sorted((x, x + sg * t))
        a.box(xs[0], xs[1], y - s / 2, y + s / 2, z - w / 2, z + w / 2, mat, 0.002)
        a.box(xs[0], xs[1], y - w / 2, y + w / 2, z - s / 2, z + s / 2, mat, 0.002)
    else:
        a.box(x - s / 2, x + s / 2, y - w / 2, y + w / 2, z, z + t, mat, 0.002)
        a.box(x - w / 2, x + w / 2, y - s / 2, y + s / 2, z, z + t, mat, 0.002)


def ac_unit(a, x, y, z, facing=-1):
    ys = sorted((y, y + facing * 0.3))
    a.box(x - 0.4, x + 0.4, ys[0], ys[1], z, z + 0.58, "HSP_White", 0.01)
    a.cyl(x + 0.1, y + facing * 0.305, z + 0.29, 0.2, 0.01, "HSP_Charcoal", 14, rot=(90, 0, 0))


# =================================================================== dinding RS
def wall_run(a, p0, p1, height=WH, openings=(), mat="HSP_PaintWhite", dado="HSP_PaintSage", rail=False,
             door_open=70, z0=FL):
    """Dinding lurus p0 -> p1 (x, y lokal aset). Muka luar = kanan arah jalan (-Y lokal dinding).
    openings: dict x (dari p0), width, height, sill, kind: window|frost|door|glass (pintu kaca) ."""
    x0, y0 = p0
    x1, y1 = p1
    L = math.hypot(x1 - x0, y1 - y0)
    ang = math.atan2(y1 - y0, x1 - x0)
    trim = material("HSP_Alu")
    ops = [dict(x=o["x"], width=o["width"], height=o["height"], sill=o.get("sill", 0.0), frame_mat=trim)
           for o in openings]
    start = len(a.parts)
    base = arch.wall(f"{a.name}_W{start}", L, height, WT, a.coll, material(mat), loc=(0, 0, z0), openings=ops)
    built = []
    if dado:
        dops = [dict(x=o["x"], width=o["width"] + 0.08, height=1.3, sill=0.0, frame_mat=trim)
                for o in openings if o.get("kind") in ("door", "glass")]
        d = arch.wall(f"{a.name}_D{start}", L, 1.0, WT + 0.02, a.coll, material(dado), loc=(0, 0, z0),
                      openings=dops, cap_trim=True)
        for ch in list(d.children):
            if not ch.get("bkit_cutter"):
                import bpy
                bpy.data.objects.remove(ch, do_unlink=True)
        built.append(d)
    # balok cap atas dinding (menegaskan potongan cutaway dari atas)
    built.append(a.box(-L / 2, L / 2, -WT / 2 - 0.015, WT / 2 + 0.015, z0 + height, z0 + height + 0.08,
                       "HSP_Trim", bevel=0.008))
    if rail:
        # handrail/bumper koridor di muka luar (-Y), terputus di pintu
        cuts = sorted((o["x"] - o["width"] / 2 - 0.15, o["x"] + o["width"] / 2 + 0.15) for o in openings
                      if o.get("kind") in ("door", "glass"))
        segs, s = [], 0.1
        for c0, c1 in cuts:
            if c0 - s > 0.3:
                segs.append((s, c0))
            s = c1
        if L - 0.1 - s > 0.3:
            segs.append((s, L - 0.1))
        for s0, s1 in segs:
            built.append(a.box(s0 - L / 2, s1 - L / 2, -WT / 2 - 0.085, -WT / 2 - 0.035, z0 + 0.86, z0 + 0.94,
                               "HSP_WoodDark", 0.012))
            for bx in [s0 + 0.15 + i * 1.2 for i in range(int((s1 - s0 - 0.3) / 1.2) + 1)]:
                built.append(a.box(bx - L / 2 - 0.02, bx - L / 2 + 0.02, -WT / 2 - 0.06, -WT / 2 - 0.01,
                                   z0 + 0.84, z0 + 0.88, "HSP_Alu", 0))
    for o in openings:
        cx = o["x"] - L / 2
        w, h, sill = o["width"], o["height"], o.get("sill", 0.0)
        kind = o.get("kind", "window")
        if kind in ("window", "frost"):
            g = arch.glass_pane(f"{a.name}_G{len(a.parts)}", w, h, a.coll,
                                material("HSP_Glass" if kind == "window" else "HSP_GlassFrost"),
                                loc=(cx, 0, z0 + sill + h / 2))
            built.append(a.add(g))
            built.append(a.cbox(cx, 0, z0 + sill + h / 2, 0.035, 0.07, h, "HSP_Alu", 0))
            if h > 1.2:
                built.append(a.cbox(cx, 0, z0 + sill + h * 0.7, w, 0.07, 0.035, "HSP_Alu", 0))
        elif kind == "door":
            leaves = o.get("leaves", 1)
            for li in range(leaves):
                side = -1 if li == 0 else 1
                lw = w * (0.68 if (leaves == 2 and li == 0) else (0.32 if leaves == 2 else 1.0))
                hinge = Vector((cx + side * w / 2, 0.0, z0))
                lcx = hinge.x - side * lw / 2
                leaf = a.box(lcx - lw / 2 + 0.01, lcx + lw / 2 - 0.01, -0.022, 0.022, z0 + 0.01, z0 + h - 0.01,
                             "HSP_Wood", 0.004)
                parts = [leaf]
                if lw > 0.6:   # panel kaca intip (vision panel) + pelat tendang baja
                    parts.append(a.box(lcx - 0.08, lcx + 0.08, -0.03, 0.03, z0 + 1.2, z0 + 1.85, "HSP_GlassDark", 0))
                    parts.append(a.box(lcx - lw / 2 + 0.05, lcx + lw / 2 - 0.05, -0.028, 0.028, z0 + 0.03,
                                       z0 + 0.28, "HSP_Stainless", 0))
                    parts.append(a.box(lcx + side * (lw / 2 - 0.12) - 0.08, lcx + side * (lw / 2 - 0.12) + 0.08,
                                       -0.05, 0.05, z0 + 1.0, z0 + 1.04, "HSP_Stainless", 0.004))
                ang_open = math.radians(door_open if li == 0 else door_open * 0.3) * (-side)
                core.sync()
                R = (Matrix.Translation(hinge) @ Matrix.Rotation(ang_open, 4, "Z") @ Matrix.Translation(-hinge))
                for ob in parts:
                    ob.matrix_world = R @ ob.matrix_world
                    built.append(ob)
    news = a.parts[start:]
    for ob in news + built:
        if ob is not base and ob.parent is None:
            core.parent(ob, base)
    a.parts[start:] = []
    a.add(base)
    base.location = ((x0 + x1) / 2, (y0 + y1) / 2, 0)
    base.rotation_euler = (0, 0, ang)
    core.sync()
    return base


def win(x, w=1.4, h=1.4, sill=0.95, kind="window"):
    return [dict(x=x, width=w, height=h, sill=sill, kind=kind)]


def door(x, w=1.0, h=2.15, leaves=1):
    return [dict(x=x, width=w, height=h, sill=0.0, kind="door", leaves=leaves)]


def slab(a, x0, x1, y0, y1, mat="HSP_Vinyl"):
    a.box(x0, x1, y0, y1, 0, FL, mat, 0.004)


def fascia(a, text, x0, x1, y, z0, z1, facing="-Y", panel="HSP_Teal", ink="HSP_SignText", th=0.55):
    """Papan pita (fascia) di muka dinding dengan teks; y = bidang muka dinding."""
    s = -1 if facing in ("-Y", "-X") else 1
    if facing in ("-Y", "+Y"):
        plate(a, text, (x0 + x1) / 2, y + s * 0.02, (z0 + z1) / 2, x1 - x0, z1 - z0, facing, panel, ink, th)
    else:
        plate(a, text, y + s * 0.02, (x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0, facing, panel, ink, th)


def apar(a, x, y, facing=-1):
    """Alat pemadam api ringan merah + papan 'APAR' (wajib K3 RS)."""
    a.cyl(x, y + facing * 0.1, FL + 0.6, 0.075, 0.5, "HSP_Red", 10)
    a.cyl(x, y + facing * 0.1, FL + 1.1, 0.03, 0.08, "HSP_Black", 6)
    ys = sorted((y, y + facing * 0.02))
    a.box(x - 0.16, x + 0.16, ys[0], ys[1], FL + 1.35, FL + 1.6, "HSP_Red", 0.002)
    a.text("APAR", x, y + facing * 0.022, FL + 1.475, 0.1, "HSP_SignText", "-Y" if facing < 0 else "+Y", 0.0)


def evac_sign(a, x, y, z, facing=-1, arrow="->"):
    """Rambu 'JALUR EVAKUASI' hijau berpendar dengan panah (K3)."""
    ys = sorted((y, y + facing * 0.02))
    a.box(x - 0.42, x + 0.42, ys[0], ys[1], z - 0.12, z + 0.12, "HSP_SignGreen", 0.003)
    a.text(f"JALUR EVAKUASI {arrow}", x, y + facing * 0.022, z, 0.08, "HSP_SignText",
           "-Y" if facing < 0 else "+Y", 0.0, max_w=0.76)


def sanitizer(a, x, y, z, facing=-1):
    ys = sorted((y, y + facing * 0.09))
    a.box(x - 0.06, x + 0.06, ys[0], ys[1], z, z + 0.22, "HSP_PlasticWhite", 0.01)
    a.box(x - 0.035, x + 0.035, ys[0] - 0.005 * facing, ys[1] + 0.005 * facing, z + 0.03, z + 0.09,
          "HSP_Teal", 0)


def clock(a, x, y, z, facing="-Y"):
    rot = {"-Y": (90, 0, 0), "+Y": (90, 0, 0), "+X": (0, 90, 0), "-X": (0, 90, 0)}[facing]
    a.cyl(x, y, z, 0.16, 0.03, "HSP_White", 16, rot=rot)


# =================================================================== modul furnitur RS
def build_bed(m, blanket="HSP_Blanket"):
    """Ranjang pasien elektrik (kepala +Y): rangka, roda kastor, kasur, sandaran naik 30 derajat,
    selimut bergaris dengan lipatan sprei, bantal, papan kepala/kaki hijau, rel sisi, papan rekam medis."""
    for sx in (-0.4, 0.4):
        for sy in (-0.85, 0.85):
            m.cyl(sx, sy, 0.0, 0.055, 0.1, "HSP_Charcoal", 8)
            m.cyl(sx, sy, 0.1, 0.02, 0.16, "HSP_Stainless", 6)
    m.box(-0.45, 0.45, -1.0, 1.0, 0.26, 0.36, "HSP_BedFrame", 0.01)
    m.box(-0.44, 0.44, -0.98, 0.2, 0.36, 0.52, "HSP_Mattress", 0.03)
    tilt_box(m, 0.2, 0.52, 0.78, 32, -0.44, 0.44, 0.16, "HSP_Mattress", 0.03)
    tilt_box(m, 0.25, 0.53 + 0.14, 0.5, 32, -0.3, 0.3, 0.11, "HSP_Sheet", 0.04)       # bantal
    m.box(-0.47, 0.47, -0.99, 0.12, 0.5, 0.58, blanket, 0.025)                         # selimut
    m.box(-0.47, 0.47, 0.02, 0.18, 0.55, 0.61, "HSP_Sheet", 0.02)                       # lipatan sprei
    m.box(-0.5, 0.5, 0.99, 1.04, 0.3, 1.05, "HSP_BedPanel", 0.025)                      # papan kepala
    m.box(-0.5, 0.5, -1.04, -0.99, 0.3, 0.88, "HSP_BedPanel", 0.025)                    # papan kaki
    m.box(-0.18, 0.18, -1.06, -1.04, 0.55, 0.8, "HSP_PlasticWhite", 0.003)              # rekam medis
    for sx in (-1, 1):                                                                 # rel sisi
        m.box(sx * 0.47 - 0.015, sx * 0.47 + 0.015, 0.05, 0.75, 0.62, 0.66, "HSP_Stainless", 0.004)
        m.box(sx * 0.47 - 0.015, sx * 0.47 + 0.015, 0.05, 0.75, 0.78, 0.82, "HSP_Stainless", 0.004)
        for yy in (0.1, 0.7):
            m.box(sx * 0.47 - 0.015, sx * 0.47 + 0.015, yy - 0.02, yy + 0.02, 0.36, 0.82, "HSP_Stainless", 0)


def build_iv(m):
    """Tiang infus beroda dengan kantong cairan."""
    for k in range(5):
        ang = k / 5 * math.tau
        rbox(m, 0, 0, math.degrees(ang), -0.012, 0.012, 0, 0.26, 0.05, 0.075, "HSP_Stainless", 0)
        m.cyl(math.cos(ang + math.pi / 2) * -0.25, math.sin(ang + math.pi / 2) * -0.25, 0, 0.025, 0.05,
              "HSP_Charcoal", 6)
    m.cyl(0, 0, 0.05, 0.014, 1.85, "HSP_Stainless", 6)
    m.box(-0.14, 0.14, -0.008, 0.008, 1.86, 1.88, "HSP_Stainless", 0)
    m.box(-0.13, -0.03, -0.025, 0.025, 1.62, 1.84, "HSP_IVBag", 0.01)
    m.cyl(-0.08, 0, 1.0, 0.004, 0.62, "HSP_IVBag", 4)
    m.box(0.04, 0.12, -0.04, 0.04, 1.05, 1.17, "HSP_PlasticGrey", 0.008)  # pompa infus


def build_chair(m, seat="HSP_Vinyl_Teal"):
    """Kursi tamu/pasien: rangka baja, dudukan & sandaran jok vinil (depan -Y)."""
    for sx in (-0.21, 0.21):
        for sy in (-0.2, 0.2):
            m.box(sx - 0.012, sx + 0.012, sy - 0.012, sy + 0.012, 0, 0.44, "HSP_Steel", 0)
    m.box(-0.24, 0.24, -0.24, 0.22, 0.42, 0.48, seat, 0.02)
    m.box(-0.23, 0.23, 0.2, 0.25, 0.55, 0.88, seat, 0.02)
    for sx in (-0.21, 0.21):
        m.box(sx - 0.012, sx + 0.012, 0.21, 0.235, 0.44, 0.7, "HSP_Steel", 0)


def build_office_chair(m):
    for k in range(5):
        rbox(m, 0, 0, k * 72, -0.02, 0.02, 0, 0.3, 0.04, 0.08, "HSP_Charcoal", 0)
    m.cyl(0, 0, 0.08, 0.03, 0.36, "HSP_Steel", 8)
    m.box(-0.25, 0.25, -0.24, 0.22, 0.44, 0.52, "HSP_Navy", 0.03)
    m.box(-0.23, 0.23, 0.2, 0.27, 0.6, 1.02, "HSP_Navy", 0.03)
    m.box(-0.02, 0.02, 0.22, 0.26, 0.48, 0.62, "HSP_Charcoal", 0)


def build_desk(m, monitor=True, w=1.2):
    """Meja kerja HPL + monitor, keyboard (depan -Y = sisi pengguna)."""
    hw = w / 2
    m.box(-hw, hw, -0.3, 0.3, 0.72, 0.76, "HSP_Wood", 0.006)
    for sx in (-1, 1):
        m.box(sx * hw - (0.03 if sx > 0 else 0), sx * hw + (0.03 if sx < 0 else 0), -0.28, 0.28, 0, 0.72,
              "HSP_PlasticWhite", 0.004)
    m.box(-hw + 0.03, hw - 0.03, 0.22, 0.25, 0.25, 0.72, "HSP_PlasticWhite", 0.003)
    if monitor:
        m.box(-0.05, 0.05, 0.08, 0.16, 0.76, 0.86, "HSP_Charcoal", 0.004)
        m.box(-0.27, 0.27, 0.1, 0.14, 0.86, 1.2, "HSP_Charcoal", 0.006)
        m.box(-0.25, 0.25, 0.095, 0.1, 0.88, 1.18, "HSP_Screen", 0)
        m.box(-0.22, 0.22, -0.18, -0.04, 0.76, 0.78, "HSP_Charcoal", 0.003)
        m.box(0.28, 0.36, -0.16, -0.06, 0.76, 0.785, "HSP_Charcoal", 0.006)


def build_couch(m, top="HSP_Vinyl_Teal"):
    """Bed periksa poli: rangka, matras vinil berkepala naik, gulungan kertas, tangga injak."""
    for sx in (-0.28, 0.28):
        for sy in (-0.85, 0.85):
            m.box(sx - 0.02, sx + 0.02, sy - 0.02, sy + 0.02, 0, 0.62, "HSP_Stainless", 0)
    m.box(-0.32, 0.32, -0.95, 0.95, 0.56, 0.62, "HSP_Stainless", 0.004)
    m.box(-0.32, 0.32, -0.95, 0.35, 0.62, 0.72, top, 0.03)
    tilt_box(m, 0.35, 0.72, 0.6, 25, -0.32, 0.32, 0.1, top, 0.03)
    m.box(-0.28, 0.28, -0.9, 0.3, 0.72, 0.725, "HSP_Paper", 0)
    m.cyl(-0.3, 0.92, 0.66, 0.05, 0.6, "HSP_Paper", 10, rot=(0, 90, 0))
    m.box(-0.22, 0.22, -1.28, -0.98, 0, 0.2, "HSP_Stainless", 0.006)
    m.box(-0.2, 0.2, -1.26, -1.0, 0.2, 0.22, "HSP_Rubber", 0.004)


def build_locker(m):
    """Lemari samping ranjang (nakas) + teko & gelas."""
    m.box(-0.22, 0.22, -0.22, 0.22, 0.04, 0.8, "HSP_Wood", 0.01)
    m.box(-0.2, 0.2, -0.225, -0.22, 0.55, 0.75, "HSP_PlasticWhite", 0)
    m.box(-0.05, 0.05, -0.24, -0.225, 0.64, 0.66, "HSP_Stainless", 0)
    m.box(-0.2, 0.2, -0.2, 0.2, 0, 0.04, "HSP_Charcoal", 0)
    m.cyl(-0.08, 0.02, 0.8, 0.05, 0.18, "HSP_IVBag", 10)
    m.cyl(0.08, 0.05, 0.8, 0.035, 0.09, "HSP_White", 8)


def build_toilet(m):
    m.box(-0.18, 0.18, 0.12, 0.3, 0.4, 0.8, "HSP_White", 0.02)
    m.cyl(0, -0.05, 0, 0.16, 0.38, "HSP_White", 12, r_top=0.2)
    m.cyl(0, -0.05, 0.38, 0.2, 0.04, "HSP_PlasticWhite", 12)


def build_sink(m):
    """Wastafel dinding (depan -Y) + cermin + kran + sabun."""
    m.box(-0.28, 0.28, -0.25, 0.08, 0.78, 0.88, "HSP_White", 0.03)
    m.box(-0.22, 0.22, -0.2, 0.03, 0.86, 0.885, "HSP_Stainless", 0)
    m.cyl(0, 0.03, 0.88, 0.015, 0.16, "HSP_Chrome", 6)
    m.box(-0.015, 0.015, -0.1, 0.04, 1.02, 1.04, "HSP_Chrome", 0)
    m.box(-0.3, 0.3, 0.07, 0.09, 1.15, 1.75, "HSP_GlassDark", 0.004)
    m.box(0.32, 0.42, 0.0, 0.09, 1.0, 1.22, "HSP_PlasticWhite", 0.01)


# =================================================================== bangsal rawat inap (cutaway)
def bangsal(a, wing="MELATI", blanket="HSP_Blanket", cur="HSP_Curtain", wall="HSP_PaintMint"):
    """Sayap rawat inap 16,3 x 6,4 m: dua ruang kelas III, masing-masing 3 ranjang pasien elektrik dengan
    selimut bergaris, panel gas medis di kepala ranjang, tirai privasi berlipat di rel L, tiang infus,
    nakas, kursi penunggu, kamar mandi dalam, wastafel + hand sanitizer di pintu. Muka depan (-Y) =
    koridor: pintu lebar (lewat ranjang) berkaca intip, jendela observasi, handrail, papan nama ruang,
    APAR, rambu evakuasi. Dinding belakang berjendela di antara ranjang."""
    X0, X1, YF, YB = -8.15, 8.15, -3.2, 3.2
    slab(a, X0, X1, YF, YB)
    fy, by = YF + WT / 2, YB - WT / 2
    front = (win(4.2, 1.4, 1.1, 1.0) + door(6.6, 1.3, 2.2, 2) + door(9.7, 1.3, 2.2, 2) + win(12.1, 1.4, 1.1, 1.0))
    wall_run(a, (X0, fy), (X1, fy), WH, front, wall, rail=True)
    back = []
    for wx in (2.83, 5.23):
        back += win(X1 - wx, 1.1, 1.45, 0.95) + win(X1 + wx, 1.1, 1.45, 0.95)
    wall_run(a, (X1, by), (X0, by), WH, back, wall)
    wall_run(a, (X0 + WT / 2, YB - WT), (X0 + WT / 2, YF + WT), WH, win(3.2, 1.2, 1.3, 1.0), wall)
    wall_run(a, (X1 - WT / 2, YF + WT), (X1 - WT / 2, YB - WT), WH, win(3.2, 1.2, 1.3, 1.0), wall)
    wall_run(a, (0, YF + WT), (0, YB - WT), WH, (), wall)
    bed = module(a.name + "_Bed", lambda m: build_bed(m, blanket))
    iv = module(a.name + "_IV", build_iv)
    chair = module(a.name + "_Chair", build_chair)
    locker = module(a.name + "_Locker", build_locker)
    toilet = module(a.name + "_Toilet", build_toilet)
    sink = module(a.name + "_Sink", build_sink)
    iy = YB - WT                                          # muka dalam dinding belakang
    for ri, cx in enumerate((-4.03, 4.03)):
        sgn = -1 if cx < 0 else 1
        for k, dx in enumerate((-2.4, 0.0, 2.4)):
            bx = cx + dx
            a.link(bed, (bx, iy - 1.05, FL))
            a.link(locker, (bx + 0.78, iy - 0.25, FL))
            a.link(iv, (bx - 0.72, iy - 0.55, FL), 20 * k)
            # panel gas medis (O2 hijau, vakum kuning, panggil perawat merah) + lampu baca
            a.box(bx - 0.8, bx + 0.8, iy - 0.07, iy, FL + 1.3, FL + 1.52, "HSP_PlasticWhite", 0.008)
            for ox, mt in ((-0.55, "HSP_Green"), (-0.4, "HSP_Yellow"), (0.45, "HSP_Red")):
                a.box(bx + ox - 0.04, bx + ox + 0.04, iy - 0.1, iy - 0.07, FL + 1.36, FL + 1.46, mt, 0.004)
            a.cyl(bx - 0.55, iy - 0.13, FL + 1.12, 0.035, 0.2, "HSP_IVBag", 8)   # botol humidifier O2
            a.box(bx - 0.5, bx + 0.5, iy - 0.06, iy, FL + 1.85, FL + 1.92, "HSP_Lamp", 0.004)
            # rel tirai L + tirai berlipat
            for rx in (bx - 1.2, bx + 1.2):
                a.box(rx - 0.015, rx + 0.015, iy - 2.55, iy, FL + 2.38, FL + 2.42, "HSP_Alu", 0)
                a.box(rx - 0.008, rx + 0.008, iy - 2.55 - 0.008, iy - 2.55 + 0.008, FL + 2.42, FL + WH,
                      "HSP_Alu", 0)
            a.box(bx - 1.2, bx + 1.2, iy - 2.57, iy - 2.53, FL + 2.38, FL + 2.42, "HSP_Alu", 0)
            if dx < 2.0:
                curtain(a, (bx + 1.2, iy - 0.05), (bx + 1.2, iy - 0.9), FL + 0.3, FL + 2.36, 5, 0.06, cur)
            if dx > -2.0:
                curtain(a, (bx - 1.2, iy - 0.05), (bx - 1.2, iy - 0.55), FL + 0.3, FL + 2.36, 3, 0.06, cur)
            if ri == 1 and k == 1:   # satu tirai depan setengah tertutup
                curtain(a, (bx - 1.15, iy - 2.55), (bx - 0.05, iy - 2.55), FL + 0.3, FL + 2.36, 6, 0.06, cur)
            if k != 1 or ri == 0:
                a.link(chair, (bx - 0.86, iy - 1.9, FL), -90)
            if k == 2 - ri:         # meja makan pasien (overbed table)
                a.box(bx + 0.55, bx + 0.62, iy - 1.85, iy - 1.45, FL, FL + 0.04, "HSP_Charcoal", 0)
                a.box(bx + 0.565, bx + 0.6, iy - 1.67, iy - 1.63, FL, FL + 0.88, "HSP_Stainless", 0)
                a.box(bx - 0.38, bx + 0.62, iy - 1.85, iy - 1.45, FL + 0.88, FL + 0.91, "HSP_Wood", 0.006)
                a.cyl(bx + 0.1, iy - 1.65, FL + 0.91, 0.09, 0.025, "HSP_White", 12)
        # kamar mandi dalam di sudut depan luar (lantai keramik, kloset, wastafel)
        if sgn < 0:
            bx0, bx1 = X0 + WT, X0 + WT + 1.8
            wall_run(a, (bx1 + WT / 2, YF + WT), (bx1 + WT / 2, -1.0 + WT), WH, door(1.0, 0.8, 2.1), wall, dado=None)
            wall_run(a, (bx0, -1.0 + WT / 2), (bx1 + WT, -1.0 + WT / 2), WH, (), wall, dado=None)
        else:
            bx0, bx1 = X1 - WT - 1.8, X1 - WT
            wall_run(a, (bx0 - WT / 2, -1.0 + WT), (bx0 - WT / 2, YF + WT), WH, door(1.0, 0.8, 2.1), wall, dado=None)
            wall_run(a, (bx0 - WT, -1.0 + WT / 2), (bx1, -1.0 + WT / 2), WH, (), wall, dado=None)
        a.box(bx0, bx1, YF + WT, -1.0, FL, FL + 0.006, "HSP_Tile", 0)
        a.link(toilet, ((bx0 + bx1) / 2 + sgn * 0.35, YF + WT + 0.3, FL), 180)
        a.link(sink, ((bx0 + bx1) / 2 - sgn * 0.45, YF + WT + 0.02, FL), 180)
        # wastafel dekat pintu, TV di partisi, jam, tempat sampah medis (kuning) & domestik (hitam)
        a.link(sink, (sgn * 0.55, YF + WT + 0.02, FL), 180)
        px = sgn * WT / 2
        tx = sorted((px, px + sgn * 0.05))
        a.box(tx[0], tx[1], -0.2, 0.8, FL + 1.75, FL + 2.3, "HSP_Charcoal", 0.006)
        sx_ = sorted((px + sgn * 0.05, px + sgn * 0.056))
        a.box(sx_[0], sx_[1], -0.17, 0.77, FL + 1.78, FL + 2.27, "HSP_Screen", 0)
        a.cyl(cx, YF + WT, FL + 2.55, 0.16, 0.03, "HSP_White", 16, rot=(-90, 0, 0))
        a.cyl(cx + 1.2, YF + WT + 0.3, FL, 0.17, 0.5, "HSP_Yellow", 12)
        a.cyl(cx + 1.6, YF + WT + 0.3, FL, 0.17, 0.5, "HSP_Charcoal", 12)
        # papan nama ruang di fascia koridor + plakat kecil di samping pintu
        fascia(a, f"RUANG {wing} {ri + 1}  -  KELAS III", cx - 3.2, cx + 3.2, YF, FL + 2.5, FL + 2.92, th=0.55)
        door_x = -1.55 if ri == 0 else 1.55
        plate(a, f"{wing} {ri + 1}", door_x + (1.0 if ri == 1 else -1.0), YF - 0.02, FL + 1.75,
              0.5, 0.2, panel="HSP_PlasticWhite", ink="HSP_TealDark", th=0.55)
        sanitizer(a, door_x + (0.85 if ri == 0 else -0.85), YF, FL + 1.25, -1)
    apar(a, X1 - 0.6, YF, -1)
    evac_sign(a, X0 + 1.2, YF, FL + 2.2, -1, "<")


def bangsal_melati(a):
    bangsal(a, "MELATI", "HSP_BlanketGreen", "HSP_Curtain", "HSP_PaintMint")


def bangsal_mawar(a):
    bangsal(a, "MAWAR", "HSP_Blanket", "HSP_CurtainGreen", "HSP_PaintSky")


# =================================================================== ruang jaga perawat (nurse station)
def nurse_station(a):
    """Ruang jaga perawat 10,6 x 5,7 m menghadap selatan: meja konter panjang berpanel hijau-toska
    'NURSE STATION' + palang merah, meja kerja dengan 2 monitor, rak rekam medis berwarna, troli
    emergensi merah dengan defibrilator, troli obat, ruang obat berdinding kaca (rak obat, kulkas
    vaksin), papan jadwal dinas, jam, pita nama 'RUANG JAGA PERAWAT' di dinding belakang."""
    X0, X1, YF, YB = -5.3, 5.3, -2.85, 2.85
    slab(a, X0, X1, YF, YB, "HSP_VinylBlue")
    by = YB - WT / 2
    wall_run(a, (X1, by), (X0, by), WH, win(2.0, 1.4, 1.0, 1.4) + win(8.6, 1.4, 1.0, 1.4))
    wall_run(a, (X0 + WT / 2, YB - WT), (X0 + WT / 2, YF), WH, ())
    wall_run(a, (X1 - WT / 2, YF), (X1 - WT / 2, YB - WT), WH, ())
    iy = YB - WT
    # konter
    a.box(-3.8, 3.8, YF + 0.1, YF + 0.6, 0, 1.06, "HSP_Teal", 0.01)
    a.box(-3.9, 3.9, YF + 0.02, YF + 0.72, 1.06, 1.11, "HSP_Wood", 0.006)
    a.box(-3.8, 3.8, YF + 0.06, YF + 0.1, 0.12, 0.16, "HSP_Lamp", 0)
    for (w0, w1), (l0, l1) in (((-3.8, -3.3), (-3.9, -3.25)), ((3.3, 3.8), (3.25, 3.9))):
        a.box(w0, w1, YF + 0.6, YF + 2.0, 0, 1.06, "HSP_Teal", 0.01)
        a.box(l0, l1, YF + 0.55, YF + 2.05, 1.06, 1.11, "HSP_Wood", 0.006)
    a.box(-3.3, 3.3, YF + 0.6, YF + 1.25, 0.72, 0.76, "HSP_Wood", 0.006)
    a.text("NURSE STATION", 0.5, YF + 0.095, 0.62, 0.28, "HSP_SignText", "-Y", 0.01)
    red_cross(a, -2.6, YF + 0.1, 0.62, 0.42, "-Y", "HSP_White")
    red_cross(a, -2.6, YF + 0.08, 0.62, 0.3, "-Y", "HSP_Red")
    desk = module(a.name + "_Mon", lambda m: build_desk(m, True, 0.7))
    for x in (-1.6, 0.4, 2.2):
        a.link(desk, (x, YF + 0.95, FL), 180)
    # tumpukan map + telepon di konter
    a.box(1.2, 1.5, YF + 0.75, YF + 1.05, 0.76, 0.86, "HSP_Blue", 0.004)
    a.box(-0.7, -0.45, YF + 0.75, YF + 0.95, 0.76, 0.82, "HSP_Charcoal", 0.01)
    oc = module(a.name + "_OC", build_office_chair)
    for x in (-1.6, 0.4, 2.2):
        a.link(oc, (x, YF + 1.75, FL), 180)
    # rak rekam medis
    a.box(-4.9, -2.7, iy - 0.45, iy, FL, FL + 1.9, "HSP_Steel", 0.006)
    a.box(-4.85, -2.75, iy - 0.46, iy - 0.44, FL + 0.08, FL + 1.85, "HSP_Files", 0)
    # papan jadwal dinas di dinding kiri dalam + papan pengumuman
    ix = X0 + WT
    a.box(ix, ix + 0.03, -1.2, 0.9, FL + 1.1, FL + 2.0, "HSP_Alu", 0.004)
    a.box(ix + 0.03, ix + 0.035, -1.15, 0.85, FL + 1.15, FL + 1.95, "HSP_Whiteboard", 0)
    for k in range(5):
        a.box(ix + 0.036, ix + 0.04, -1.0 + k * 0.35, -0.75 + k * 0.35, FL + 1.7, FL + 1.85,
              ("HSP_Teal", "HSP_Blue", "HSP_Red", "HSP_Teal", "HSP_Yellow")[k], 0)
    a.text("JADWAL DINAS", ix + 0.04, -0.15, FL + 1.55, 0.12, "HSP_Navy", "+X", 0.0)
    # troli emergensi merah + defibrilator + tabung O2, troli obat
    a.box(-4.95, -4.3, 0.3, 0.8, FL + 0.12, FL + 1.0, "HSP_Red", 0.015)
    for k in range(4):
        a.box(-4.93, -4.32, 0.29, 0.3, FL + 0.25 + k * 0.19, FL + 0.27 + k * 0.19, "HSP_Charcoal", 0)
    for sx in (-4.9, -4.35):
        for sy in (0.35, 0.75):
            a.cyl(sx, sy, FL, 0.04, 0.12, "HSP_Charcoal", 6)
    a.box(-4.85, -4.45, 0.35, 0.75, FL + 1.0, FL + 1.2, "HSP_Yellow", 0.01)
    a.box(-4.8, -4.5, 0.34, 0.36, FL + 1.06, FL + 1.16, "HSP_ScreenGreen", 0)
    a.cyl(-4.2, 0.55, FL, 0.08, 0.9, "HSP_Green", 10)
    a.box(-4.95, -4.4, -1.3, -0.75, FL + 0.12, FL + 0.95, "HSP_Blue", 0.015)
    for sx in (-4.9, -4.45):
        for sy in (-1.25, -0.8):
            a.cyl(sx, sy, FL, 0.04, 0.12, "HSP_Charcoal", 6)
    # ruang obat berdinding kaca (pojok kanan belakang)
    gx0, gy0 = 1.9, 0.45
    a.box(gx0, X1 - WT, gy0 - 0.02, gy0 + 0.02, FL, FL + 2.4, "HSP_Glass", 0)
    a.box(gx0 - 0.02, gx0 + 0.02, gy0, iy, FL, FL + 2.4, "HSP_Glass", 0)
    for px in (gx0, 3.3, X1 - WT):
        a.box(px - 0.03, px + 0.03, gy0 - 0.03, gy0 + 0.03, FL, FL + 2.45, "HSP_Alu", 0)
    a.box(gx0, X1 - WT, gy0 - 0.03, gy0 + 0.03, FL + 2.4, FL + 2.45, "HSP_Alu", 0)
    a.box(gx0 - 0.03, gx0 + 0.03, gy0, iy, FL + 2.4, FL + 2.45, "HSP_Alu", 0)
    a.box(gx0 + 0.2, X1 - WT - 0.1, iy - 0.4, iy, FL, FL + 2.0, "HSP_PlasticWhite", 0.006)
    a.box(gx0 + 0.25, X1 - WT - 0.15, iy - 0.41, iy - 0.39, FL + 0.1, FL + 1.95, "HSP_MedShelf", 0)
    a.box(X1 - WT - 0.65, X1 - WT - 0.02, gy0 + 0.15, gy0 + 0.8, FL, FL + 1.6, "HSP_White", 0.01)
    a.box(X1 - WT - 0.66, X1 - WT - 0.64, gy0 + 0.2, gy0 + 0.75, FL + 0.1, FL + 1.5, "HSP_GlassDark", 0)
    plate(a, "RUANG OBAT", 2.6, gy0 - 0.04, FL + 2.15, 1.1, 0.22, panel="HSP_PlasticWhite", ink="HSP_TealDark",
          th=0.6)
    # lemari kaca alat medis di dinding belakang tengah
    a.box(-2.4, 1.5, iy - 0.42, iy, FL, FL + 0.85, "HSP_Wood", 0.006)
    a.box(-2.4, 1.5, iy - 0.35, iy, FL + 1.25, FL + 2.0, "HSP_PlasticWhite", 0.006)
    a.box(-2.35, 1.45, iy - 0.36, iy - 0.34, FL + 1.3, FL + 1.95, "HSP_MedShelf", 0)
    a.box(-1.0, -0.4, iy - 0.4, iy - 0.1, FL + 0.85, FL + 1.1, "HSP_PlasticWhite", 0.01)   # dispenser air
    # pita nama + jam + logo di dinding belakang dalam (terlihat dari koridor & kamera)
    fascia(a, "RUANG JAGA PERAWAT", -3.6, 1.6, iy, FL + 2.3, FL + 2.85, "-Y", "HSP_Teal", th=0.55)
    clock(a, 2.6, iy - 0.02, FL + 2.55, "-Y")
    sanitizer(a, -3.95, YF + 0.1, 1.11, -1)


# =================================================================== poliklinik (cutaway)
def poli_room(a, cx, sgn, sky=False):
    """Ruang periksa 3,7 x 5,4 m: meja dokter + monitor, kursi pasien, bed periksa bertirai L,
    wastafel, lemari, tensimeter dinding, negatoskop menyala, timbangan."""
    iy_b = 2.9 - WT
    iy_f = -2.9 + WT
    wx = cx + sgn * 1.75                          # dinding luar dalam
    couch = module(a.name + f"_Couch{sgn}", build_couch)
    a.link(couch, (wx - sgn * 0.5, 0.9, FL))
    a.box(min(wx, wx - sgn * 1.3), max(wx, wx - sgn * 1.3), -0.48, -0.45, FL + 2.38, FL + 2.42, "HSP_Alu", 0)
    a.box(wx - sgn * 1.3 - 0.015, wx - sgn * 1.3 + 0.015, -0.48, iy_b, FL + 2.38, FL + 2.42, "HSP_Alu", 0)
    curtain(a, (wx - sgn * 1.3, iy_b - 0.05), (wx - sgn * 1.3, 1.5), FL + 0.3, FL + 2.36, 4, 0.06,
            "HSP_CurtainGreen" if sky else "HSP_Curtain")
    curtain(a, (wx - sgn * 0.05, -0.47), (wx - sgn * 0.75, -0.47), FL + 0.3, FL + 2.36, 4, 0.06,
            "HSP_CurtainGreen" if sky else "HSP_Curtain")
    desk = module(a.name + f"_Desk{sgn}", lambda m: build_desk(m, True, 1.2))
    a.link(desk, (cx - sgn * 0.45, 1.55, FL), 180)
    oc = module(a.name + f"_OC{sgn}", build_office_chair)
    a.link(oc, (cx - sgn * 0.45, 2.2, FL), 180)
    ch = module(a.name + f"_Ch{sgn}", build_chair)
    for dx in (-0.35, 0.35):
        a.link(ch, (cx - sgn * 0.45 + dx, 0.85, FL), 0)
    sink = module(a.name + f"_Sink{sgn}", build_sink)
    a.link(sink, (wx - sgn * 0.45, iy_f + 0.02, FL), 180)
    a.box(cx - sgn * 1.65 - 0.25, cx - sgn * 1.65 + 0.25, -0.6, 0.0, FL, FL + 1.9, "HSP_PlasticWhite", 0.008)
    # tensimeter dinding + negatoskop (lightbox rontgen) di dinding belakang
    a.box(cx + sgn * 0.6 - 0.12, cx + sgn * 0.6 + 0.12, iy_b - 0.08, iy_b, FL + 1.3, FL + 1.65, "HSP_PlasticGrey", 0.01)
    a.box(cx + sgn * 0.6 - 0.08, cx + sgn * 0.6 + 0.08, iy_b - 0.09, iy_b - 0.08, FL + 1.42, FL + 1.58, "HSP_White", 0)
    a.box(cx - sgn * 0.45 - 0.45, cx - sgn * 0.45 + 0.45, iy_b - 0.06, iy_b, FL + 1.45, FL + 2.05, "HSP_Lightbox", 0.006)
    a.box(cx - sgn * 0.45 - 0.3, cx - sgn * 0.45 - 0.05, iy_b - 0.07, iy_b - 0.06, FL + 1.55, FL + 1.95, "HSP_Charcoal", 0)
    # timbangan badan dekat pintu
    a.box(cx + sgn * 0.9 - 0.18, cx + sgn * 0.9 + 0.18, iy_f + 0.4, iy_f + 0.75, FL, FL + 0.06, "HSP_PlasticWhite", 0.01)
    a.box(cx + sgn * 0.9 - 0.08, cx + sgn * 0.9 + 0.08, iy_f + 0.55, iy_f + 0.7, FL + 0.061, FL + 0.065, "HSP_Screen", 0)
    a.cyl(cx + sgn * 1.25, iy_f + 0.3, FL, 0.16, 0.45, "HSP_Yellow", 12)
    if sky:
        # poli anak: hiasan dinding lingkaran warna, tabel tinggi badan, kotak mainan, timbangan bayi
        for k, (dx, dz, r, mt) in enumerate(((-0.9, 2.3, 0.22, "HSP_Yellow"), (-0.4, 2.55, 0.15, "HSP_Pink"),
                                             (0.1, 2.25, 0.18, "HSP_Green"), (0.6, 2.5, 0.13, "HSP_Orange"))):
            a.cyl(cx + dx, iy_b - 0.005, FL + dz, r, 0.01, mt, 14, rot=(-90, 0, 0))
        a.box(wx - sgn * 0.02 - 0.01, wx - sgn * 0.02 + 0.01, -1.6, -1.3, FL + 0.2, FL + 1.6, "HSP_White", 0)
        for k in range(7):
            a.box(wx - sgn * 0.035 - 0.01, wx - sgn * 0.035 + 0.01, -1.6, -1.3, FL + 0.2 + k * 0.2,
                  FL + 0.3 + k * 0.2, ("HSP_Red", "HSP_Orange", "HSP_Yellow", "HSP_Green", "HSP_Blue",
                                       "HSP_Purple", "HSP_Pink")[k], 0)
        a.box(cx - sgn * 1.65 - 0.25, cx - sgn * 1.65 + 0.25, -0.55, 0.05, FL + 1.9, FL + 2.0, "HSP_PlasticWhite", 0)
        a.box(cx - sgn * 1.3 - 0.3, cx - sgn * 1.3 + 0.2, -1.7, -1.3, FL, FL + 0.35, "HSP_Blue", 0.02)
        for k, mt in enumerate(("HSP_Red", "HSP_Yellow", "HSP_Green")):
            a.cbox(cx - sgn * 1.3 - 0.18 + k * 0.13, -1.5, FL + 0.42, 0.1, 0.1, 0.1, mt, 0.01)


def poliklinik(a):
    """Poliklinik rawat jalan 7,9 x 5,8 m: Poli Umum dan Poli Anak (cutaway), pintu berkaca intip,
    layar nomor antrian, fascia nama poli, papan 'POLIKLINIK' di sisi lobi (+X)."""
    X0, X1, YF, YB = -3.95, 3.95, -2.9, 2.9
    slab(a, X0, 0, YF, YB)
    slab(a, 0, X1, YF, YB, "HSP_VinylBlue")
    fy, by = YF + WT / 2, YB - WT / 2
    front = win(1.35, 1.2, 1.1, 1.0, "frost") + door(3.1, 1.0, 2.15) + door(4.8, 1.0, 2.15) + win(6.55, 1.2, 1.1, 1.0, "frost")
    wall_run(a, (X0, fy), (X1, fy), WH, front, rail=True)
    wall_run(a, (X1, by), (X0, by), WH, win(1.95, 1.3, 1.3, 1.0) + win(5.95, 1.3, 1.3, 1.0))
    wall_run(a, (X0 + WT / 2, YB - WT), (X0 + WT / 2, YF + WT), WH, win(2.7, 1.3, 1.3, 1.0))
    wall_run(a, (X1 - WT / 2, YF + WT), (X1 - WT / 2, YB - WT), WH, win(1.6, 1.0, 1.2, 1.1), "HSP_PaintSky")
    wall_run(a, (0, YF + WT), (0, YB - WT), WH, ())
    poli_room(a, -1.94, -1, False)
    poli_room(a, 1.94, 1, True)
    fascia(a, "POLI UMUM", X0 + 0.3, -0.2, YF, FL + 2.45, FL + 2.92, th=0.6)
    fascia(a, "POLI ANAK", 0.2, X1 - 0.3, YF, FL + 2.45, FL + 2.92, panel="HSP_Blue", th=0.6)
    for dxn, txt in ((-0.85, "A-07"), (0.85, "B-03")):
        a.box(dxn - 0.25, dxn + 0.25, YF - 0.06, YF, FL + 2.18, FL + 2.38, "HSP_Charcoal", 0.006)
        a.text(txt, dxn, YF - 0.062, FL + 2.28, 0.13, "HSP_LedRed", "-Y", 0.0)
    sanitizer(a, -1.6, YF, FL + 1.25, -1)
    sanitizer(a, 1.6, YF, FL + 1.25, -1)
    # papan besar 'POLIKLINIK' di sisi lobi (+X) dan sisi taman (-X)
    plate(a, "POLIKLINIK", X1 + 0.02, 0.6, FL + 2.45, 3.4, 0.6, "+X", "HSP_Teal", th=0.58)
    plate(a, "RAWAT JALAN", X1 + 0.02, -1.6, FL + 2.45, 1.4, 0.4, "+X", "HSP_PlasticWhite", "HSP_TealDark", 0.45)
    plate(a, "POLIKLINIK", X0 - 0.02, 0.0, FL + 2.45, 3.0, 0.5, "-X", "HSP_Teal", th=0.58)
    apar(a, 2.9, YF, -1)


# =================================================================== laboratorium (cutaway)
def laboratorium(a):
    """Laboratorium klinik 7,9 x 5,8 m: dua loket sampel berkaca di koridor, bilik sampling darah
    (kursi flebotomi), meja lab berkabinet dengan mikroskop, sentrifus, 2 analyzer berlayar, rak tabung,
    kulkas reagen berpintu kaca, wastafel, sampah biohazard kuning. Papan 'LABORATORIUM' di sisi lobi (-X)."""
    X0, X1, YF, YB = -3.95, 3.95, -2.9, 2.9
    slab(a, X0, X1, YF, YB)
    fy, by = YF + WT / 2, YB - WT / 2
    front = win(1.75, 1.3, 1.25, 0.95) + win(3.65, 1.3, 1.25, 0.95) + door(5.55, 1.0, 2.15)
    wall_run(a, (X0, fy), (X1, fy), WH, front, rail=False)
    for wx in (-2.2, -0.3):     # ambang loket sampel
        a.box(wx - 0.7, wx + 0.7, YF - 0.25, YF + WT + 0.25, FL + 0.93, FL + 0.97, "HSP_Wood", 0.006)
        a.box(wx - 0.3, wx + 0.3, YF - 0.04, YF - 0.01, FL + 2.3, FL + 2.45, "HSP_PlasticWhite", 0.004)
    a.text("LOKET 1", -2.2, YF - 0.042, FL + 2.375, 0.1, "HSP_TealDark", "-Y", 0.0)
    a.text("LOKET 2", -0.3, YF - 0.042, FL + 2.375, 0.1, "HSP_TealDark", "-Y", 0.0)
    wall_run(a, (X1, by), (X0, by), WH, win(2.0, 1.4, 1.0, 1.5) + win(5.9, 1.4, 1.0, 1.5))
    wall_run(a, (X0 + WT / 2, YB - WT), (X0 + WT / 2, YF + WT), WH, win(3.4, 1.3, 1.2, 1.0))
    wall_run(a, (X1 - WT / 2, YF + WT), (X1 - WT / 2, YB - WT), WH, ())
    iy, ix = YB - WT, X1 - WT
    # meja lab belakang + samping
    a.box(-3.6, 3.6, iy - 0.7, iy, FL, FL + 0.86, "HSP_Wood", 0.008)
    a.box(-3.65, 3.65, iy - 0.72, iy, FL + 0.86, FL + 0.9, "HSP_PlasticWhite", 0.006)
    a.box(ix - 0.7, ix, -0.6, iy - 0.72, FL, FL + 0.86, "HSP_Wood", 0.008)
    a.box(ix - 0.72, ix, -0.62, iy - 0.7, FL + 0.86, FL + 0.9, "HSP_PlasticWhite", 0.006)
    for k in range(6):
        x = -3.3 + k * 1.15
        a.box(x - 0.02, x + 0.02, iy - 0.71, iy - 0.7, FL + 0.1, FL + 0.8, "HSP_Charcoal", 0)
    z = FL + 0.9
    # mikroskop
    a.box(-3.2, -2.9, iy - 0.5, iy - 0.25, z, z + 0.04, "HSP_White", 0.006)
    a.box(-3.1, -3.0, iy - 0.3, iy - 0.22, z, z + 0.35, "HSP_White", 0.01)
    tube(a, (-3.05, iy - 0.3, z + 0.32), (-3.05, iy - 0.45, z + 0.45), 0.025, "HSP_Charcoal", 6)
    # sentrifus
    a.cyl(-2.1, iy - 0.38, z, 0.22, 0.28, "HSP_White", 16)
    a.cyl(-2.1, iy - 0.38, z + 0.28, 0.2, 0.02, "HSP_Blue", 16)
    # 2 analyzer berlayar
    for k, x in enumerate((-0.6, 0.9)):
        a.box(x - 0.45, x + 0.45, iy - 0.62, iy - 0.05, z, z + 0.55, "HSP_PlasticWhite", 0.02)
        a.box(x + 0.05, x + 0.4, iy - 0.63, iy - 0.6, z + 0.25, z + 0.48, "HSP_Screen", 0)
        a.box(x - 0.38, x - 0.05, iy - 0.63, iy - 0.6, z + 0.1, z + 0.2, ("HSP_Teal", "HSP_Blue")[k], 0)
    # rak tabung sampel berwarna
    for k in range(8):
        a.cyl(2.2 + k * 0.07, iy - 0.4, z, 0.012, 0.1, ("HSP_Purple", "HSP_Red", "HSP_Yellow", "HSP_Blue")[k % 4], 6)
    a.box(2.15, 2.75, iy - 0.45, iy - 0.35, z, z + 0.03, "HSP_White", 0)
    # komputer di meja samping + wastafel lab
    a.box(ix - 0.5, ix - 0.1, 0.2, 0.25, z, z + 0.35, "HSP_Charcoal", 0.004)
    a.box(ix - 0.49, ix - 0.11, 0.195, 0.2, z + 0.03, z + 0.33, "HSP_Screen", 0)
    a.box(ix - 0.6, ix - 0.15, 1.0, 1.5, z - 0.01, z + 0.005, "HSP_Stainless", 0)
    a.cyl(ix - 0.12, 1.25, z, 0.015, 0.25, "HSP_Chrome", 6)
    # kulkas reagen berpintu kaca
    a.box(ix - 0.7, ix, YF + WT + 0.1, YF + WT + 0.8, FL, FL + 1.9, "HSP_White", 0.012)
    a.box(ix - 0.72, ix - 0.7, YF + WT + 0.15, YF + WT + 0.75, FL + 0.1, FL + 1.8, "HSP_GlassDark", 0)
    for k in range(4):
        a.box(ix - 0.69, ix - 0.1, YF + WT + 0.16, YF + WT + 0.74, FL + 0.4 + k * 0.38, FL + 0.43 + k * 0.38,
              ("HSP_Red", "HSP_Purple", "HSP_Yellow", "HSP_Blue")[k], 0)
    # bilik sampling darah: partisi kaca + kursi flebotomi + bangku + meja kecil
    a.box(-3.77, -0.8, -0.92, -0.88, FL, FL + 2.0, "HSP_GlassFrost", 0)
    a.box(-0.82, -0.78, -0.92, YF + WT, FL, FL + 2.0, "HSP_GlassFrost", 0)
    a.box(-3.0, -2.3, -2.2, -1.5, FL, FL + 0.45, "HSP_Charcoal", 0.02)
    a.box(-3.0, -2.3, -2.2, -1.5, FL + 0.45, FL + 0.58, "HSP_Vinyl_Teal", 0.03)
    tilt_box(a, -1.5, FL + 0.58, 0.7, 70, -3.0, -2.3, 0.1, "HSP_Vinyl_Teal", 0.03)
    a.box(-2.35, -2.25, -2.1, -1.55, FL + 0.6, FL + 0.75, "HSP_Vinyl_Teal", 0.02)
    a.box(-2.25, -1.75, -2.05, -1.65, FL + 0.7, FL + 0.74, "HSP_Vinyl_Teal", 0.02)
    a.cyl(-1.5, -1.9, FL, 0.18, 0.5, "HSP_Navy", 10)
    a.box(-1.3, -0.95, -2.3, -1.6, FL, FL + 0.8, "HSP_White", 0.01)
    a.cyl(-1.1, -1.95, FL + 0.8, 0.09, 0.15, "HSP_Yellow", 10)           # sharps container
    a.cyl(-3.4, -2.4, FL, 0.17, 0.5, "HSP_Yellow", 12)                    # biohazard
    red_cross(a, -3.4, -2.58, FL + 0.32, 0.12, "-Y", "HSP_Black", 0.005)
    fascia(a, "LABORATORIUM KLINIK", -3.4, 3.4, iy, FL + 2.3, FL + 2.8, "-Y", "HSP_Teal", th=0.55)
    fascia(a, "LABORATORIUM", X0 + 0.3, X1 - 0.3, YF, FL + 2.5, FL + 2.92, th=0.6)
    plate(a, "LABORATORIUM", X0 - 0.02, 0.0, FL + 2.45, 3.2, 0.55, "-X", "HSP_Teal", th=0.58)
    plate(a, "LABORATORIUM", X1 + 0.02, 0.0, FL + 2.45, 3.2, 0.55, "+X", "HSP_Teal", th=0.58)
    sanitizer(a, 0.75, YF, FL + 1.25, -1)


# =================================================================== pendaftaran & farmasi (konter kaca)
def counter_front(a, X0, X1, YF, lokets, door_at_left, label, panel="HSP_Teal"):
    """Dinding depan konter: dinding rendah 1,05 m + ambang kayu, kaca pelindung bersekat per loket
    dengan lubang bicara & celah transaksi, pita fascia atas dengan judul + nomor loket + layar antrian.
    Pintu staf di salah satu ujung (dinding penuh)."""
    dw = 1.3
    cx0, cx1 = (X0 + dw, X1) if door_at_left else (X0, X1 - dw)
    a.box(cx0, cx1, YF, YF + WT, 0, 1.05, "HSP_PaintSage", 0.008)
    a.box(cx0, cx1, YF - 0.28, YF + WT + 0.12, 1.05, 1.1, "HSP_Wood", 0.006)
    a.box(cx0, cx1, YF, YF + WT, 2.3, WH + FL, "HSP_PaintWhite", 0.008)
    a.box(cx0, cx1, YF - 0.015, YF + WT + 0.015, WH + FL, WH + FL + 0.08, "HSP_Trim", 0.008)
    a.box(cx0, cx1, YF + 0.08, YF + 0.1, 1.1, 2.3, "HSP_Glass", 0)
    n = len(lokets)
    step = (cx1 - cx0) / n
    for i, (txt, led) in enumerate(lokets):
        x = cx0 + step * (i + 0.5)
        for bx in (cx0 + step * i, cx0 + step * (i + 1)):
            a.box(bx - 0.025, bx + 0.025, YF + 0.05, YF + 0.13, 1.1, 2.3, "HSP_Alu", 0)
        a.cyl(x, YF + 0.075, 1.5, 0.07, 0.03, "HSP_Alu", 12, rot=(90, 0, 0))
        a.box(x - 0.2, x + 0.2, YF + 0.06, YF + 0.12, 1.1, 1.16, "HSP_Alu", 0)
        plate(a, txt, x, YF - 0.02, 2.48, min(1.3, step - 0.15), 0.3, panel="HSP_PlasticWhite", ink="HSP_TealDark",
              th=0.55)
        a.box(x - 0.3, x + 0.3, YF - 0.07, YF - 0.01, 2.0, 2.2, "HSP_Charcoal", 0.006)
        a.text(led, x, YF - 0.072, 2.1, 0.13, "HSP_LedRed", "-Y", 0.0)
    plate(a, label, (cx0 + cx1) / 2, YF - 0.025, 2.82, cx1 - cx0 - 0.2, 0.36, panel=panel, th=0.62)
    # pintu staf + dinding ujung
    sx0, sx1 = (X0, X0 + dw) if door_at_left else (X1 - dw, X1)
    wall_run(a, (sx0, YF + WT / 2), (sx1, YF + WT / 2), WH, door(0.65, 0.9, 2.15), rail=False)


def pendaftaran(a):
    """Pendaftaran & kasir 7,9 x 5,8 m (cutaway), menghadap koridor (-Y): konter kaca 3 loket
    (LOKET 1, LOKET 2, KASIR) dengan layar antrian LED, meja staf + monitor, rak rekam medis berkode
    warna, mesin fotokopi, dispenser air. Sisi lobi (-X) berpintu + papan 'PENDAFTARAN'; muka belakang
    (+Y, menghadap pelataran masuk & kamera) berjendela + papan 'PENDAFTARAN & KASIR'."""
    X0, X1, YF, YB = -3.95, 3.95, -2.9, 2.9
    slab(a, X0, X1, YF, YB)
    counter_front(a, X0, X1, YF, (("LOKET 1", "A-012"), ("LOKET 2", "A-013"), ("KASIR", "K-005")), False,
                  "PENDAFTARAN PASIEN")
    by = YB - WT / 2
    wall_run(a, (X1, by), (X0, by), WH, win(1.5, 1.4, 1.4, 0.9) + win(3.95, 1.4, 1.4, 0.9) + win(6.4, 1.4, 1.4, 0.9))
    wall_run(a, (X0 + WT / 2, YB - WT), (X0 + WT / 2, YF + WT), WH, door(1.6, 1.0, 2.15) + win(3.9, 1.4, 1.2, 1.0),
             rail=True)
    wall_run(a, (X1 - WT / 2, YF + WT), (X1 - WT / 2, YB - WT), WH, win(2.9, 1.3, 1.2, 1.0))
    iy = YB - WT
    desk = module(a.name + "_Desk", lambda m: build_desk(m, True, 1.1))
    oc = module(a.name + "_OC", build_office_chair)
    for x in (-3.95 + 1.1, -3.95 + 3.3, -3.95 + 5.5):
        a.link(desk, (x, YF + WT + 0.45, FL), 180)
        a.link(oc, (x, YF + WT + 1.15, FL), 180)
    for x0 in (-3.6, -1.6):
        a.box(x0, x0 + 1.8, iy - 0.45, iy, FL, FL + 2.0, "HSP_Steel", 0.006)
        a.box(x0 + 0.05, x0 + 1.75, iy - 0.46, iy - 0.44, FL + 0.08, FL + 1.95, "HSP_Files", 0)
    a.box(0.6, 1.4, iy - 0.6, iy, FL, FL + 1.05, "HSP_PlasticWhite", 0.02)             # fotokopi
    a.box(0.65, 1.35, iy - 0.58, iy - 0.05, FL + 1.05, FL + 1.12, "HSP_PlasticGrey", 0.01)
    a.box(2.0, 2.4, iy - 0.4, iy, FL, FL + 1.1, "HSP_White", 0.01)                     # dispenser
    a.cyl(2.2, iy - 0.2, FL + 1.1, 0.13, 0.35, "HSP_Water", 12)
    a.box(-0.6, 0.6, 0.3, 1.0, FL + 0.72, FL + 0.76, "HSP_Wood", 0.006)                 # meja arsip tengah
    for sx in (-0.55, 0.55):
        a.box(sx - 0.03, sx + 0.03, 0.35, 0.95, FL, FL + 0.72, "HSP_PlasticWhite", 0)
    for k in range(3):
        a.box(-0.45 + k * 0.32, -0.2 + k * 0.32, 0.45, 0.8, FL + 0.76, FL + 0.82 + 0.03 * k,
              ("HSP_Red", "HSP_Yellow", "HSP_Blue")[k], 0.004)
    # sisi lobi (-X): papan besar + layar antrian TV
    plate(a, "PENDAFTARAN", X0 - 0.02, 0.4, FL + 2.5, 3.3, 0.55, "-X", "HSP_Teal", th=0.6)
    a.box(X0 - 0.08, X0, -1.6, -0.6, FL + 1.55, FL + 2.15, "HSP_Charcoal", 0.006)
    a.box(X0 - 0.085, X0 - 0.08, -1.55, -0.65, FL + 1.6, FL + 2.1, "HSP_Screen", 0)
    a.text("ANTRIAN A-012", X0 - 0.087, -1.1, FL + 1.85, 0.09, "HSP_SignText", "-X", 0.0, max_w=0.8)
    # muka belakang (+Y): papan + AC + lampu dinding
    plate(a, "PENDAFTARAN & KASIR", 0.0, YB + 0.02, FL + 2.55, 4.4, 0.5, "+Y", "HSP_Teal", th=0.6)
    for x in (-2.7, 2.7):
        ac_unit(a, x, YB, FL + 0.2, 1)
    plate(a, "PENDAFTARAN", X1 + 0.02, 0.0, FL + 2.5, 3.0, 0.5, "+X", "HSP_Teal", th=0.6)


def farmasi(a):
    """Instalasi farmasi 7,9 x 5,8 m (cutaway), menghadap koridor (-Y): konter kaca 2 loket
    (PENERIMAAN RESEP, PENGAMBILAN OBAT) + layar antrian; rak obat bertekstur kotak obat warna-warni
    (dinding belakang + 2 deret), meja racik dengan nampan, kulkas vaksin, kardus stok. Sisi lobi (+X)
    berpapan 'INSTALASI FARMASI'; muka belakang (+Y) 'APOTEK' dengan palang hijau + jendela."""
    X0, X1, YF, YB = -3.95, 3.95, -2.9, 2.9
    slab(a, X0, X1, YF, YB)
    counter_front(a, X0, X1, YF, (("PENERIMAAN RESEP", "R-021"), ("PENGAMBILAN OBAT", "R-018")), True,
                  "INSTALASI FARMASI", "HSP_SignGreen")
    by = YB - WT / 2
    wall_run(a, (X1, by), (X0, by), WH, win(1.6, 1.4, 1.3, 1.0) + win(6.3, 1.4, 1.3, 1.0), "HSP_PaintWhite")
    wall_run(a, (X0 + WT / 2, YB - WT), (X0 + WT / 2, YF + WT), WH, win(2.5, 1.2, 1.2, 1.0))
    wall_run(a, (X1 - WT / 2, YF + WT), (X1 - WT / 2, YB - WT), WH, door(4.2, 1.0, 2.15), rail=True)
    iy = YB - WT
    # meja racik di balik konter + 2 PC
    a.box(-2.5, 3.6, YF + WT + 0.1, YF + WT + 0.75, FL + 0.82, FL + 0.86, "HSP_PlasticWhite", 0.006)
    a.box(-2.5, 3.6, YF + WT + 0.12, YF + WT + 0.73, FL, FL + 0.82, "HSP_Wood", 0.008)
    for x in (-1.2, 2.0):
        a.box(x - 0.25, x + 0.25, YF + WT + 0.5, YF + WT + 0.54, FL + 0.86, FL + 1.2, "HSP_Charcoal", 0.004)
        a.box(x - 0.23, x + 0.23, YF + WT + 0.495, YF + WT + 0.5, FL + 0.88, FL + 1.18, "HSP_Screen", 0)
    for k in range(4):
        a.box(-0.4 + k * 0.32, -0.15 + k * 0.32, YF + WT + 0.25, YF + WT + 0.55, FL + 0.86, FL + 0.9,
              ("HSP_Blue", "HSP_Yellow", "HSP_Green", "HSP_Pink")[k], 0.004)
    oc = module(a.name + "_OC", build_office_chair)
    for x in (-1.2, 2.0):
        a.link(oc, (x, YF + WT + 1.25, FL), 180)
    # rak obat
    a.box(-3.6, 3.6, iy - 0.42, iy, FL, FL + 2.1, "HSP_PlasticWhite", 0.006)
    a.box(-3.55, 3.55, iy - 0.43, iy - 0.41, FL + 0.08, FL + 2.05, "HSP_MedShelf", 0)
    for yy in (0.15, 1.25):
        a.box(-2.9, 1.9, yy - 0.22, yy + 0.22, FL, FL + 1.7, "HSP_PlasticWhite", 0.006)
        a.box(-2.85, 1.85, yy - 0.23, yy - 0.21, FL + 0.06, FL + 1.66, "HSP_MedShelf", 0)
        a.box(-2.85, 1.85, yy + 0.21, yy + 0.23, FL + 0.06, FL + 1.66, "HSP_MedShelf", 0)
    # kulkas vaksin + kardus stok
    a.box(2.7, 3.6, 0.2, 0.9, FL, FL + 1.8, "HSP_White", 0.012)
    a.box(2.68, 2.7, 0.25, 0.85, FL + 0.1, FL + 1.7, "HSP_GlassDark", 0)
    for k, (x, y, s) in enumerate(((3.0, 1.5, 0.5), (3.05, 1.55, 0.4), (2.6, 1.6, 0.45))):
        a.box(x - s / 2, x + s / 2, y - s / 2, y + s / 2, FL + (0.5 if k == 1 else 0), FL + (0.9 if k == 1 else 0.5),
              "HSP_Cork", 0.01)
    # sisi lobi (+X) + muka belakang 'APOTEK' + palang hijau
    plate(a, "INSTALASI FARMASI", X1 + 0.02, 0.0, FL + 2.5, 3.6, 0.55, "+X", "HSP_SignGreen", th=0.6)
    plate(a, "APOTEK RSUD", 0.6, YB + 0.02, FL + 2.5, 3.6, 0.6, "+Y", "HSP_SignGreen", th=0.62)
    red_cross(a, -2.3, YB + 0.03, FL + 2.5, 0.7, "+Y", "HSP_SignGreen", 0.04)
    red_cross(a, -2.3, YB + 0.07, FL + 2.5, 0.5, "+Y", "HSP_White", 0.01)
    plate(a, "FARMASI", X0 - 0.02, 0.0, FL + 2.5, 2.6, 0.5, "-X", "HSP_SignGreen", th=0.6)
    for x in (-0.5, 3.0):
        ac_unit(a, x, YB, FL + 0.2, 1)


# =================================================================== IGD
def igd(a):
    """Instalasi Gawat Darurat 19 x 7 m (depan -Y = jalur ambulans): badan 1 lantai tinggi dengan pita
    merah, pintu kaca geser otomatis lebar, pintu PONEK, jendela buram, kanopi drop-off ambulans
    bertiang 4 dengan fascia 'INSTALASI GAWAT DARURAT' dan huruf besar 'IGD' + palang merah di atas
    kanopi (terbaca dari kamera atas), pylon 'IGD 24 JAM' merah dua muka, sisi belakang berjendela,
    AC, manifold oksigen."""
    X0, X1 = -9.5, 9.5
    YF, YB = -1.0, 3.5
    H = 4.8
    a.box(X0, X1, YF, YB, 0, 0.12, "HSP_Concrete", 0.01)
    a.box(X0, X1, YF + 0.02, YB, 0.12, H, "HSP_PaintWhite", 0.01)
    a.box(X0 - 0.02, X1 + 0.02, YF - 0.02, YB + 0.02, H - 0.9, H - 0.55, "HSP_Red", 0.01)
    a.box(X0 - 0.03, X1 + 0.03, YF - 0.06, YB + 0.06, H, H + 0.6, "HSP_PaintWhite", 0.01)
    a.box(X0 - 0.04, X1 + 0.04, YF - 0.08, YB + 0.08, H + 0.6, H + 0.68, "HSP_Trim", 0.01)
    a.box(X0 + 0.2, X1 - 0.2, YF + 0.2, YB - 0.2, H, H + 0.1, "HSP_ConcreteDark", 0)
    # pintu kaca geser utama
    a.box(-1.6, 1.6, YF - 0.03, YF + 0.02, 0.12, 2.7, "HSP_GlassDark", 0)
    for x in (-1.6, -0.02, 1.6):
        a.box(x - 0.04, x + 0.04, YF - 0.06, YF + 0.02, 0.12, 2.75, "HSP_Alu", 0)
    a.box(-1.65, 1.65, YF - 0.06, YF + 0.02, 2.7, 2.8, "HSP_Alu", 0)
    a.box(-1.3, 1.3, YF - 0.08, YF - 0.06, 2.85, 3.25, "HSP_RedGlow", 0.004)
    a.text("IGD", 0, YF - 0.085, 3.05, 0.32, "HSP_SignText", "-Y", 0.01)
    # pintu PONEK + jendela buram
    a.box(4.4, 5.8, YF - 0.03, YF + 0.02, 0.12, 2.5, "HSP_GlassDark", 0)
    a.box(4.35, 5.85, YF - 0.06, YF + 0.02, 2.5, 2.58, "HSP_Alu", 0)
    a.box(4.4, 5.8, YF - 0.06, YF - 0.04, 2.65, 2.95, "HSP_Pink", 0.004)
    a.text("PONEK", 5.1, YF - 0.065, 2.8, 0.18, "HSP_SignText", "-Y", 0.0)
    for x in (-7.6, -5.2, -3.1, 7.6):
        a.box(x - 0.6, x + 0.6, YF - 0.02, YF + 0.02, 1.1, 2.4, "HSP_GlassFrost", 0)
        a.box(x - 0.65, x + 0.65, YF - 0.07, YF + 0.02, 1.05, 1.1, "HSP_Alu", 0)
    # kanopi drop-off: pelat + 4 kolom + fascia bertulisan
    CY0 = -3.5
    a.box(-6.2, 6.2, CY0, YF, 3.55, 3.85, "HSP_PaintWhite", 0.01)
    a.box(-6.25, 6.25, CY0 - 0.05, CY0 + 0.15, 3.35, 3.9, "HSP_Red", 0.01)
    a.text("INSTALASI GAWAT DARURAT", 0, CY0 - 0.055, 3.62, 0.3, "HSP_SignText", "-Y", 0.01, max_w=8.5)
    for x in (-5.8, 5.8):
        a.box(x - 0.06, x + 0.06, CY0 + 0.15, YF, 3.35, 3.55, "HSP_Steel", 0)
    for x in (-5.6, -2.0, 2.0, 5.6):
        a.cyl(x, CY0 + 0.35, 0, 0.16, 3.55, "HSP_PaintWhite", 12)
        a.cyl(x, CY0 + 0.35, 0, 0.2, 0.5, "HSP_Red", 12)
    a.box(-6.15, 6.15, CY0 + 0.05, YF - 0.05, 3.85, 3.88, "HSP_ConcreteDark", 0)
    a.text("IGD", -1.6, -2.25, 3.89, 1.6, "HSP_Red", "up", 0.03)
    red_cross(a, 2.6, -2.25, 3.89, 1.5, "up", "HSP_Red", 0.03)
    # lampu kanopi + jalur ram (ram landai kursi roda: lantai IGD 12 cm)
    for x in (-3.5, 0, 3.5):
        a.box(x - 0.4, x + 0.4, -2.4, -2.2, 3.5, 3.55, "HSP_Lamp", 0)
    a.box(-6.2, 6.2, CY0 + 0.6, YF, 0, 0.12, "HSP_Concrete", 0.01)
    # pylon IGD 24 JAM (dua muka)
    PX = 8.2
    a.box(PX - 0.6, PX + 0.6, -3.4, -2.9, 0, 0.3, "HSP_Granite", 0.01)
    a.box(PX - 0.45, PX + 0.45, -3.3, -3.0, 0.3, 5.2, "HSP_Red", 0.02)
    for sgn in (-1, 1):
        yy = -3.15 + sgn * 0.152
        a.text("IGD", PX, yy, 4.25, 0.5, "HSP_SignText", "-Y" if sgn < 0 else "+Y", 0.01)
        a.text("24 JAM", PX, yy, 3.55, 0.24, "HSP_SignText", "-Y" if sgn < 0 else "+Y", 0.01)
        red_cross(a, PX, yy, 2.6, 0.55, "-Y" if sgn < 0 else "+Y", "HSP_White", 0.01)
    # muka samping +X (selatan di map) dan belakang
    plate(a, "IGD", X1 + 0.03, 0.9, 3.9, 2.2, 0.8, "+X", "HSP_Red", th=0.75)
    red_cross(a, X1 + 0.03, -0.3, 2.3, 0.8, "+X", "HSP_Red", 0.03)
    for x in (-7.0, -3.5, 0.0, 3.5, 7.0):
        a.box(x - 0.7, x + 0.7, YB - 0.02, YB + 0.02, 1.2, 2.6, "HSP_GlassFrost", 0)
        a.box(x - 0.75, x + 0.75, YB - 0.02, YB + 0.08, 1.12, 1.2, "HSP_Alu", 0)
        ac_unit(a, x + 1.3, YB, 2.9, 1)
    for x in (X0 + 0.02,):
        a.box(x - 0.04, x, 0.6, 2.2, 1.2, 2.6, "HSP_GlassFrost", 0)
    # manifold tabung oksigen di belakang (pagar)
    for k in range(5):
        a.cyl(-2.3 + k * 0.32, YB + 0.35, 0, 0.12, 1.5, "HSP_Green", 10)
        a.cyl(-2.3 + k * 0.32, YB + 0.35, 1.5, 0.05, 0.12, "HSP_Steel", 6)
    a.box(-2.6, -0.8, YB + 0.05, YB + 0.62, 0, 0.05, "HSP_Concrete", 0.004)


# =================================================================== gedung rawat inap (landmark)
def gedung_rawat_inap(a):
    """Gedung Rawat Inap 6 lantai (landmark tertinggi, barat laut): podium 2 lantai berplester
    putih dengan jendela berkusen + kanopi lobi 'GEDUNG RAWAT INAP', menara 4 lantai bertekstur fasad
    jendela pita (gorden pasien, spandrel hijau pastel), sirip vertikal hijau-toska, huruf 'RSUD AGORA'
    dan palang merah di puncak, helipad bertanda 'H' + lampu tepi + kantong angin di atap."""
    PX, PY = 8.7, 8.15                 # podium setengah lebar/kedalaman
    PH = 7.2                           # podium 2 lantai x 3,6 m
    TX, TY = 7.2, 7.2                  # menara 14,4 x 14,4 (kelipatan bay 3,6 m)
    TH = PH + 4 * 3.6
    a.box(-PX, PX, -PY, PY, 0, 0.3, "HSP_Granite", 0.01)
    a.box(-PX + 0.05, PX - 0.05, -PY + 0.05, PY - 0.05, 0.3, PH, "HSP_PaintWhite", 0.01)
    for z in (3.6, PH):
        a.box(-PX - 0.06, PX + 0.06, -PY - 0.06, PY + 0.06, z - 0.12, z + 0.1, "HSP_Trim", 0.008)
    a.box(-PX, PX, -PY, PY, PH + 0.1, PH + 0.95, "HSP_PaintWhite", 0.01)
    a.box(-PX - 0.03, PX + 0.03, -PY - 0.03, PY + 0.03, PH + 0.95, PH + 1.05, "HSP_Trim", 0.008)
    a.box(-PX + 0.2, PX - 0.2, -PY + 0.2, PY - 0.2, PH + 0.1, PH + 0.2, "HSP_ConcreteDark", 0)
    # jendela podium (geometri) di muka depan (-Y), timur (+X), barat, belakang
    def podium_windows(axis, fixed, a0, a1, facing):
        n = int((a1 - a0) / 2.4)
        for f, z0 in ((0, 1.0), (1, 4.5)):
            for i in range(n):
                c = a0 + (i + 0.5) * (a1 - a0) / n
                if axis == "x":
                    if f == 0 and abs(c) < 3.2 and facing < 0:
                        continue
                    ys = sorted((fixed, fixed + facing * 0.02))
                    a.box(c - 0.8, c + 0.8, ys[0], ys[1], z0, z0 + 1.6, "HSP_GlassDark", 0)
                    ys2 = sorted((fixed, fixed + facing * 0.07))
                    a.box(c - 0.85, c + 0.85, ys2[0], ys2[1], z0 - 0.08, z0, "HSP_Alu", 0)
                    a.box(c - 0.85, c + 0.85, ys2[0], ys2[1], z0 + 1.6, z0 + 1.68, "HSP_Alu", 0)
                    a.box(c - 0.025, c + 0.025, ys2[0], ys2[1], z0, z0 + 1.6, "HSP_Alu", 0)
                else:
                    xs = sorted((fixed, fixed + facing * 0.02))
                    a.box(xs[0], xs[1], c - 0.8, c + 0.8, z0, z0 + 1.6, "HSP_GlassDark", 0)
                    xs2 = sorted((fixed, fixed + facing * 0.07))
                    a.box(xs2[0], xs2[1], c - 0.85, c + 0.85, z0 - 0.08, z0, "HSP_Alu", 0)
                    a.box(xs2[0], xs2[1], c - 0.85, c + 0.85, z0 + 1.6, z0 + 1.68, "HSP_Alu", 0)
                    a.box(xs2[0], xs2[1], c - 0.025, c + 0.025, z0, z0 + 1.6, "HSP_Alu", 0)
    podium_windows("x", -PY + 0.05, -PX, PX, -1)
    podium_windows("x", PY - 0.05, -PX, PX, 1)
    podium_windows("y", PX - 0.05, -PY, PY, 1)
    podium_windows("y", -PX + 0.05, -PY, PY, -1)
    # lobi rawat inap: pintu kaca + kanopi beton + papan nama
    a.box(-3.0, 3.0, -PY - 0.02, -PY + 0.06, 0.3, 3.0, "HSP_GlassDark", 0)
    for x in (-3.0, -1.0, 1.0, 3.0):
        a.box(x - 0.05, x + 0.05, -PY - 0.05, -PY + 0.06, 0.3, 3.0, "HSP_Alu", 0)
    a.box(-3.6, 3.6, -PY - 1.4 + 0.25, -PY, 3.25, 3.5, "HSP_PaintWhite", 0.01)
    a.box(-3.62, 3.62, -PY - 1.17, -PY - 1.12, 3.2, 3.55, "HSP_Teal", 0.004)
    a.text("GEDUNG RAWAT INAP", 0, -PY - 1.175, 3.375, 0.24, "HSP_SignText", "-Y", 0.0, max_w=6.8)
    # menara: fasad pita jendela bertekstur (UV box sejajar bay 3,6 m) + sirip + pita lantai
    a.box(-TX, TX, -TY, TY, PH, TH, "HSP_Facade", 0)
    for sx in (-TX, TX):
        for sy in (-TY, TY):
            a.box(sx - 0.25, sx + 0.25, sy - 0.25, sy + 0.25, PH, TH + 1.0, "HSP_Teal", 0.01)
    for x in (-3.6, 0.0, 3.6):
        for sy in (-1, 1):
            ys = sorted((sy * TY, sy * (TY + 0.45)))
            a.box(x - 0.08, x + 0.08, ys[0], ys[1], PH, TH, "HSP_PaintWhite", 0.006)
    for y in (-3.6, 0.0, 3.6):
        for sx in (-1, 1):
            xs = sorted((sx * TX, sx * (TX + 0.45)))
            a.box(xs[0], xs[1], y - 0.08, y + 0.08, PH, TH, "HSP_PaintWhite", 0.006)
    a.box(-TX - 0.05, TX + 0.05, -TY - 0.05, TY + 0.05, TH, TH + 1.0, "HSP_PaintWhite", 0.01)
    a.box(-TX - 0.1, TX + 0.1, -TY - 0.1, TY + 0.1, TH + 1.0, TH + 1.1, "HSP_Trim", 0.008)
    # huruf RSUD AGORA di parapet depan (+ belakang), palang merah di sisi timur & depan
    a.text("RSUD AGORA", -1.1, -TY - 0.1, TH + 0.5, 0.8, "HSP_TealDark", "-Y", 0.08, max_w=10.0)
    red_cross(a, 5.6, -TY - 0.08, TH + 0.5, 0.85, "-Y", "HSP_Red", 0.06)
    a.box(TX + 0.05, TX + 0.12, -2.0, 2.0, TH - 4.2, TH - 0.2, "HSP_White", 0.01)
    red_cross(a, TX + 0.12, 0, TH - 2.2, 3.2, "+X", "HSP_Red", 0.05)
    a.text("RSUD AGORA", TX + 0.1, 0, TH + 0.5, 0.8, "HSP_TealDark", "+X", 0.08, max_w=10.0)
    # helipad di atap menara
    HZ = TH + 1.15
    a.box(-TX + 0.4, TX - 0.4, -TY + 0.4, TY - 0.4, TH, TH + 0.12, "HSP_ConcreteDark", 0)
    for sx in (-4.5, 4.5):
        for sy in (-4.5, 4.5):
            a.box(sx - 0.15, sx + 0.15, sy - 0.15, sy + 0.15, TH + 0.12, HZ, "HSP_Steel", 0)
    a.box(-6.2, 6.2, -6.2, 6.2, HZ, HZ + 0.2, "HSP_Concrete", 0.01)
    a.cyl(0, 0, HZ + 0.2, 5.4, 0.012, "HSP_Yellow", 40)
    a.cyl(0, 0, HZ + 0.212, 5.0, 0.012, "HSP_Charcoal", 40)
    a.text("H", 0, 0, HZ + 0.224, 6.0, "HSP_White", "up", 0.012)
    for k in range(16):
        ang = k / 16 * math.tau
        a.box(math.cos(ang) * 5.9 - 0.08, math.cos(ang) * 5.9 + 0.08, math.sin(ang) * 5.9 - 0.08,
              math.sin(ang) * 5.9 + 0.08, HZ + 0.2, HZ + 0.32, "HSP_LedRed" if k % 2 else "HSP_Lamp", 0)
    for sx in (-1, 1):   # jaring pengaman tepi
        a.box(sx * 6.2 - 0.04, sx * 6.2 + 0.04, -6.2, 6.2, HZ - 0.1, HZ + 0.2, "HSP_Steel", 0)
        a.box(-6.2, 6.2, sx * 6.2 - 0.04, sx * 6.2 + 0.04, HZ - 0.1, HZ + 0.2, "HSP_Steel", 0)
    a.cyl(6.6, 6.6, TH, 0.04, 3.2, "HSP_Steel", 6)
    tube(a, (6.6, 6.6, TH + 3.0), (6.6, 5.6, TH + 2.85), 0.14, "HSP_Orange", 8)
    # atap podium: unit AC, taman atap kecil
    for k, x in enumerate((-7.6, -7.6, 7.6, 7.6)):
        ac_unit(a, x - 0.0, (-4.0 if k % 2 else 4.0), PH + 0.2, 1 if k < 2 else -1)
    for sx in (-1, 1):
        a.box(sx * 7.6 - 0.5, sx * 7.6 + 0.5, -1.5, 1.5, PH + 0.2, PH + 0.6, "HSP_Concrete", 0.01)
        a.box(sx * 7.6 - 0.45, sx * 7.6 + 0.45, -1.45, 1.45, PH + 0.6, PH + 0.62, "HSP_Soil", 0)
        bush(a, sx * 7.6, -0.7, PH + 0.75, 0.35, 3, 11 + sx, "HSP_Plant")
        bush(a, sx * 7.6, 0.7, PH + 0.75, 0.35, 3, 15 + sx, "HSP_Plant")


# =================================================================== gedung penunjang (radiologi)
def gedung_penunjang(a):
    """Gedung penunjang 2 lantai (timur laut): Instalasi Radiologi & Hemodialisa. Fasad pita jendela
    biru pastel, kanopi masuk, papan nama di muka depan, tangki oksigen cair (LOX) berpagar di sudut
    depan kanan, chiller & menara air di atap, pipa gas medis menuju gedung."""
    T = 7.2
    H = 7.2
    a.box(-T, T, -T, T, 0, 0.25, "HSP_Granite", 0.01)
    a.box(-T, T, -T, T, 0.25, H, "HSP_FacadeBlue", 0)
    a.box(-T, T, -T, T, 0.0, 0.25, "HSP_Granite", 0.01)
    a.box(-T - 0.05, T + 0.05, -T - 0.05, T + 0.05, H, H + 0.9, "HSP_PaintWhite", 0.01)
    a.box(-T - 0.1, T + 0.1, -T - 0.1, T + 0.1, H + 0.9, H + 1.0, "HSP_Trim", 0.008)
    a.box(-T + 0.2, T - 0.2, -T + 0.2, T - 0.2, H, H + 0.1, "HSP_ConcreteDark", 0)
    for z in (3.6,):
        a.box(-T - 0.06, T + 0.06, -T - 0.06, T + 0.06, z - 0.06, z + 0.06, "HSP_Trim", 0.006)
    # pintu masuk + kanopi + papan
    a.box(-1.6, 1.6, -T - 0.03, -T + 0.02, 0.25, 2.8, "HSP_GlassDark", 0)
    for x in (-1.6, 0.0, 1.6):
        a.box(x - 0.04, x + 0.04, -T - 0.06, -T + 0.02, 0.25, 2.85, "HSP_Alu", 0)
    a.box(-2.6, 2.6, -T - 1.6, -T, 3.0, 3.25, "HSP_PaintWhite", 0.01)
    a.box(-2.62, 2.62, -T - 1.65, -T - 1.55, 2.95, 3.3, "HSP_Blue", 0.004)
    for x in (-2.4, 2.4):
        a.cyl(x, -T - 1.4, 0, 0.08, 3.0, "HSP_Steel", 10)
    plate(a, "INSTALASI RADIOLOGI", -2.6, -T - 0.08, 6.4, 7.0, 0.75, "-Y", "HSP_Blue", th=0.6)
    plate(a, "HEMODIALISA", 4.1, -T - 0.08, 6.4, 4.0, 0.75, "-Y", "HSP_Teal", th=0.6)
    a.text("RADIOLOGI", 0, -T - 1.66, 3.125, 0.22, "HSP_SignText", "-Y", 0.0)
    # simbol radiasi (trefoil sederhana) dekat pintu
    a.box(2.3, 3.1, -T - 0.05, -T - 0.02, 1.8, 2.6, "HSP_Yellow", 0.004)
    a.cyl(2.7, -T - 0.055, 2.2, 0.08, 0.01, "HSP_Black", 12, rot=(90, 0, 0))
    for k in range(3):
        ang = math.radians(90 + k * 120)
        a.cyl(2.7 + math.cos(ang) * 0.2, -T - 0.055, 2.2 + math.sin(ang) * 0.2, 0.11, 0.01, "HSP_Black", 3,
              rot=(90, 0, 0))
    # sisi timur (+X): palang, papan
    plate(a, "RADIOLOGI", T + 0.08, 0, 6.4, 5.0, 0.75, "+X", "HSP_Blue", th=0.6)
    # tangki oksigen cair (LOX) berpagar di depan kanan
    LX, LY = 8.75, -5.6
    a.box(LX - 1.35, LX + 1.35, LY - 1.6, LY + 1.6, 0, 0.15, "HSP_Concrete", 0.01)
    a.cyl(LX, LY + 0.3, 0.15, 0.75, 5.4, "HSP_White", 18)
    a.cyl(LX, LY + 0.3, 5.55, 0.75, 0.35, "HSP_White", 18, r_top=0.35)
    for k in range(4):
        ang = k / 4 * math.tau + 0.4
        a.box(LX + math.cos(ang) * 0.7 - 0.06, LX + math.cos(ang) * 0.7 + 0.06, LY + 0.3 + math.sin(ang) * 0.7 - 0.06,
              LY + 0.3 + math.sin(ang) * 0.7 + 0.06, 0.15, 0.9, "HSP_Steel", 0)
    for k in range(6):
        a.box(LX - 1.0 + k * 0.12, LX - 0.95 + k * 0.12, LY - 1.3, LY - 0.7, 0.15, 2.2, "HSP_Alu", 0)
    a.box(LX - 0.6, LX + 0.6, LY - 0.46, LY - 0.43, 2.6, 3.1, "HSP_SignGreen", 0.003)
    a.text("OKSIGEN", LX, LY - 0.462 - 0.0, 2.85, 0.16, "HSP_SignText", "-Y", 0.0)
    for side in ((-1.35, -1.33), (1.33, 1.35)):
        a.box(LX + side[0], LX + side[1], LY - 1.6, LY + 1.6, 0.15, 1.9, "HSP_Steel", 0)
    a.box(LX - 1.35, LX + 1.35, LY - 1.62, LY - 1.6, 0.15, 1.9, "HSP_Steel", 0)
    for k in range(9):
        x = LX - 1.3 + k * 0.325
        a.box(x - 0.01, x + 0.01, LY - 1.61, LY - 1.6, 0.15, 1.9, "HSP_Steel", 0)
    tube(a, (LX - 0.7, LY + 0.3, 1.0), (T + 0.05, LY + 0.3, 1.0), 0.05, "HSP_Green", 6)
    # atap: chiller + menara air + rumah lift
    for x in (-4.0, -1.0):
        a.box(x - 1.2, x + 1.2, 1.0, 3.2, H + 0.1, H + 1.4, "HSP_PlasticGrey", 0.02)
        for k in range(2):
            a.cyl(x - 0.55 + k * 1.1, 2.1, H + 1.4, 0.45, 0.05, "HSP_Charcoal", 14)
    a.box(2.5, 5.5, 1.5, 5.0, H + 0.1, H + 2.6, "HSP_PaintWhite", 0.01)
    a.cyl(4.0, -3.5, H + 0.1, 1.1, 2.0, "HSP_Blue", 16)
    a.cyl(4.0, -3.5, H + 2.1, 1.1, 0.3, "HSP_Blue", 16, r_top=0.3)
    # AC di muka belakang
    for x in (-4.5, 0.0, 4.5):
        ac_unit(a, x, T, 1.2, 1)
        ac_unit(a, x, T, 4.8, 1)


# =================================================================== papan nama, bendera
def papan_nama_rs(a):
    """Monumen nama RS di pelataran masuk: alas granit + bak bunga, panel putih komposit aluminium dengan
    blok logo hijau-toska berpalang putih, 'RSUD AGORA' besar, 'RUMAH SAKIT UMUM DAERAH', alamat; dua muka."""
    a.box(-2.3, 2.3, -0.6, 0.6, 0, 0.45, "HSP_Granite", 0.02)
    a.box(-2.2, 2.2, -0.62, -0.42, 0.45, 0.5, "HSP_Soil", 0)
    for k, x in enumerate((-1.6, -0.6, 0.4, 1.4)):
        bush(a, x, -0.52, 0.55, 0.2, 3, 70 + k)
        blob(a, x + 0.2, -0.6, 0.7, 0.05, (1, 1, 1), 90 + k, ("HSP_Pink", "HSP_Yellow", "HSP_Red", "HSP_Pink")[k], 1)
    a.box(-2.1, 2.1, -0.2, 0.2, 0.45, 2.55, "HSP_White", 0.02)
    a.box(-2.1, -1.1, -0.22, 0.22, 0.45, 2.55, "HSP_Teal", 0.02)
    for sg in (-1, 1):
        red_cross(a, -1.6, sg * 0.22, 1.85, 0.62, "-Y" if sg < 0 else "+Y", "HSP_White", 0.02)
        a.text("RSUD AGORA", 0.5, sg * 0.205, 1.75, 0.5, "HSP_TealDark", "-Y" if sg < 0 else "+Y", 0.02,
               max_w=2.9)
        a.text("RUMAH SAKIT UMUM DAERAH", 0.5, sg * 0.205, 1.32, 0.17, "HSP_Charcoal", "-Y" if sg < 0 else "+Y",
               0.0, max_w=2.9)
        a.text("Jl. Kesehatan No. 1 - Kota Agora", 0.5, sg * 0.205, 1.05, 0.11, "HSP_Charcoal",
               "-Y" if sg < 0 else "+Y", 0.0, max_w=2.9)
        a.text("IGD 24 JAM  -  119", -1.6, sg * 0.225, 0.95, 0.1, "HSP_SignText", "-Y" if sg < 0 else "+Y", 0.0,
               max_w=0.9)
    a.box(-2.15, 2.15, -0.24, 0.24, 2.55, 2.65, "HSP_Teal", 0.01)


def flag(a, x0, ztop, w, h, colors, nx=10, nz=4, sway=0.06, seed=1):
    """Bendera berkibar ringan (grid bergelombang) bermuka ganda; colors = daftar (mat, fraksi atas->bawah)."""
    z = ztop
    for mat, frac in colors:
        hh = h * frac
        bm = bmesh.new()
        grid = []
        for i in range(nx + 1):
            u = i / nx
            row = []
            for j in range(nz + 1):
                v = j / nz
                x = x0 + u * w
                yy = math.sin(u * math.pi * 1.6 + seed) * sway * u
                row.append(bm.verts.new((x, yy, z - v * hh)))
            grid.append(row)
        for i in range(nx):
            for j in range(nz):
                bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
        o = core.mesh_object(f"{a.name}_flag{len(a.parts)}", bm, a.coll, material(mat))
        a.add(o)
        z -= hh


def tiang_bendera(a):
    """Tiga tiang bendera di alas bertingkat: Merah Putih (tengah, 9 m), bendera RSUD (hijau-toska
    berpalang putih) dan bendera Pemda (hijau-kuning)."""
    a.box(-1.8, 1.8, -0.6, 0.6, 0, 0.2, "HSP_Granite", 0.01)
    a.box(-1.6, 1.6, -0.45, 0.45, 0.2, 0.4, "HSP_Concrete", 0.01)
    for x, hgt, cols in ((0.0, 9.0, (("HSP_Flag", 0.5), ("HSP_White", 0.5))),
                         (-1.2, 7.5, (("HSP_Teal", 1.0),)),
                         (1.2, 7.5, (("HSP_Green", 0.5), ("HSP_Yellow", 0.5)))):
        a.cyl(x, 0, 0.4, 0.06, hgt - 0.4, "HSP_Alu", 8, r_top=0.04)
        a.cyl(x, 0, hgt, 0.07, 0.08, "HSP_Gold", 8)
        flag(a, x + 0.05, hgt - 0.15, 1.5 if x == 0 else 1.2, 1.0 if x == 0 else 0.8, cols, seed=int(x * 3))
    red_cross(a, -1.2 + 0.65, 0.0 - 0.02, 7.5 - 0.55, 0.36, "-Y", "HSP_White", 0.004)
    red_cross(a, -1.2 + 0.65, 0.04, 7.5 - 0.55, 0.36, "+Y", "HSP_White", 0.004)


# =================================================================== kendaraan
def ambulans(a):
    """Ambulans van RS (depan -Y): kabin + boks pasien atap tinggi, bodi putih dengan pita oranye-merah dan
    pola kotak (battenburg), 'AMBULANS' terbalik di kap, 'RSUD AGORA' + '119' di sisi, palang merah di
    sisi & atap, lampu rotator merah-biru, pintu belakang berjendela, roda, spion, pelat."""
    L, Wd = 5.4, 1.95
    hw = Wd / 2
    fy, ry = -L / 2, L / 2
    low = [(fy, 0.35), (ry, 0.35), (ry, 2.45), (fy + 1.95, 2.45), (fy + 1.95, 2.05), (fy + 1.2, 1.95),
           (fy + 0.55, 1.15), (fy, 1.05)]
    prism(a, low, -hw, hw, "HSP_CarWhite", 0.04)
    # kaca depan & samping kabin
    prism(a, [(fy + 0.545, 1.16), (fy + 1.17, 1.94), (fy + 1.21, 1.91), (fy + 0.59, 1.13)], -hw + 0.1, hw - 0.1,
          "HSP_GlassDark")
    for sx in (-1, 1):
        x0, x1 = sorted((sx * hw, sx * (hw + 0.012)))
        a.box(x0, x1, fy + 1.0, fy + 1.85, 1.25, 1.8, "HSP_GlassDark", 0)
        a.box(x0, x1, fy + 2.5, ry - 0.3, 1.75, 2.1, "HSP_GlassFrost", 0)
        # pita oranye + merah, pola kotak
        a.box(x0 - sx * 0.002, x1 + sx * 0.002, fy + 0.1, ry, 0.95, 1.12, "HSP_Orange", 0)
        a.box(x0 - sx * 0.002, x1 + sx * 0.002, fy + 0.1, ry, 0.88, 0.95, "HSP_Red", 0)
        xb = sorted((sx * hw, sx * (hw + 0.016)))
        y = fy + 1.95
        k = 0
        while y + 0.3 <= ry + 1e-6:   # pola kotak battenburg biru-kuning (dua baris berselang)
            for row, (z0, z1) in enumerate(((1.12, 1.27), (1.27, 1.42))):
                a.box(xb[0], xb[1], y, y + 0.3, z0, z1, "HSP_Blue" if (k + row) % 2 == 0 else "HSP_Yellow", 0)
            y += 0.3
            k += 1
        face = "+X" if sx > 0 else "-X"
        a.text("AMBULANS", sx * (hw + 0.015), 0.95, 1.55, 0.26, "HSP_Red", face, 0.0, max_w=2.2)
        a.text("RSUD AGORA  119", sx * (hw + 0.015), 0.95, 0.65, 0.14, "HSP_Navy", face, 0.0, max_w=2.4)
        red_cross(a, sx * (hw + 0.012), ry - 0.75, 1.55, 0.45, face, "HSP_Red", 0.006)
        a.box(sx * (hw + 0.01) - 0.06, sx * (hw + 0.01) + 0.06, fy + 0.95, fy + 1.05, 1.45, 1.62, "HSP_Charcoal", 0.01)
    # kap: AMBULANS terbalik (cermin) agar terbaca di spion
    a.text("SNALUBMA", 0, fy + 0.25, 1.09, 0.2, "HSP_Red", "up", 0.0, max_w=1.5)
    # lampu rotator + palang atap
    a.box(-0.7, 0.7, fy + 1.45, fy + 1.75, 2.45, 2.6, "HSP_Charcoal", 0.02)
    a.box(-0.68, -0.05, fy + 1.47, fy + 1.73, 2.5, 2.63, "HSP_BeaconRed", 0.02)
    a.box(0.05, 0.68, fy + 1.47, fy + 1.73, 2.5, 2.63, "HSP_BeaconBlue", 0.02)
    red_cross(a, 0, 0.9, 2.45, 1.2, "up", "HSP_Red", 0.01)
    # roda
    for wy in (fy + 0.85, ry - 0.95):
        for sx in (-1, 1):
            a.cyl(hw - 0.24 if sx > 0 else -hw + 0.02, wy, 0.36, 0.36, 0.22, "HSP_Rubber", 14, rot=(0, 90, 0))
            a.cyl(hw - 0.01 if sx > 0 else -hw - 0.005, wy, 0.36, 0.22, 0.02, "HSP_Chrome", 10, rot=(0, 90, 0))
    # depan: lampu, gril, bumper, pelat; belakang: pintu ganda berjendela + lampu
    for sx in (-1, 1):
        a.box(sx * 0.68 - 0.2, sx * 0.68 + 0.2, fy - 0.01, fy + 0.04, 0.8, 0.95, "HSP_Headlight", 0.005)
        a.box(sx * 0.82 - 0.08, sx * 0.82 + 0.08, ry - 0.02, ry + 0.02, 1.6, 2.2, "HSP_Taillight", 0.004)
        a.box(sx * 0.42 - 0.38, sx * 0.42 + 0.38, ry, ry + 0.02, 1.5, 1.95, "HSP_GlassFrost", 0)
    a.box(-0.01, 0.01, ry, ry + 0.025, 0.45, 2.35, "HSP_Charcoal", 0)
    a.box(-0.45, 0.45, fy - 0.015, fy + 0.03, 0.55, 0.75, "HSP_Black", 0.004)
    a.box(-hw + 0.02, hw - 0.02, fy - 0.07, fy + 0.2, 0.32, 0.5, "HSP_Charcoal", 0.03)
    a.box(-hw + 0.02, hw - 0.02, ry - 0.15, ry + 0.08, 0.32, 0.48, "HSP_Charcoal", 0.03)
    a.box(-0.25, 0.25, fy - 0.08, fy - 0.07, 0.35, 0.46, "HSP_Black", 0)
    a.text("B 1190 AGR", 0, fy - 0.082, 0.405, 0.075, "HSP_White", "-Y", 0.0, max_w=0.46)
    a.text("AMBULANS", 0, ry + 0.03, 2.3, 0.14, "HSP_Red", "+Y", 0.0)


def car(a, kind="sedan", paint="HSP_CarWhite", plate_text="B 1745 AG"):
    """Mobil pengunjung berparkir (depan -Y) - pola builder map city."""
    if kind == "sedan":
        L, Wd = 4.5, 1.74
        low = [(-2.25, 0.32), (2.25, 0.32), (2.25, 0.72), (2.12, 0.92), (1.25, 0.98), (-1.3, 0.98), (-2.15, 0.86),
               (-2.25, 0.68)]
        cab = [(-1.25, 0.97), (1.2, 0.97), (0.65, 1.44), (-0.55, 1.46)]
    else:
        L, Wd = 4.4, 1.73
        low = [(-2.2, 0.34), (2.2, 0.34), (2.2, 0.8), (2.12, 1.0), (-1.45, 1.0), (-2.12, 0.92), (-2.2, 0.72)]
        cab = [(-1.5, 0.99), (2.08, 0.99), (2.02, 1.7), (-0.6, 1.72)]
    hw = Wd / 2
    prism(a, low, -hw, hw, paint, 0.03)
    prism(a, cab, -hw + 0.1, hw - 0.1, "HSP_GlassDark", 0.01)
    top_z = max(p[1] for p in cab)
    y0 = min(p[0] for p in cab[2:])
    y1 = max(p[0] for p in cab[2:])
    a.box(-hw + 0.12, hw - 0.12, y0 - 0.05, y1 + 0.05, top_z - 0.02, top_z + 0.05, paint, 0.02)
    for sx in (-1, 1):
        a.box(sx * (hw - 0.11) - 0.02, sx * (hw - 0.11) + 0.02, (y0 + y1) / 2 - 0.06, (y0 + y1) / 2 + 0.06,
              0.98, top_z, paint, 0)
    for wy in ((-L / 2 + 0.78), (L / 2 - 0.75)):
        for sx in (-1, 1):
            a.cyl(hw - 0.23 if sx > 0 else -hw + 0.01, wy, 0.32, 0.32, 0.22, "HSP_Rubber", 14, rot=(0, 90, 0))
            a.cyl(hw - 0.005 if sx > 0 else -hw - 0.015, wy, 0.32, 0.2, 0.02, "HSP_Chrome", 10, rot=(0, 90, 0))
    fy, ry = -L / 2, L / 2
    for sx in (-1, 1):
        a.box(sx * 0.62 - 0.2, sx * 0.62 + 0.2, fy - 0.01, fy + 0.04, 0.68, 0.8, "HSP_Headlight", 0.005)
        a.box(sx * 0.66 - 0.17, sx * 0.66 + 0.17, ry - 0.04, ry + 0.01, 0.75, 0.88, "HSP_Taillight", 0.005)
        a.box(sx * (hw + 0.01) - 0.06, sx * (hw + 0.01) + 0.06, fy + 1.2, fy + 1.3, 0.98, 1.08, paint, 0.01)
    a.box(-0.42, 0.42, fy - 0.015, fy + 0.04, 0.5, 0.66, "HSP_Black", 0.004)
    a.box(-hw + 0.02, hw - 0.02, fy - 0.06, fy + 0.2, 0.3, 0.46, "HSP_Charcoal", 0.03)
    a.box(-hw + 0.02, hw - 0.02, ry - 0.2, ry + 0.06, 0.3, 0.46, "HSP_Charcoal", 0.03)
    for yy, face in ((fy - 0.065, "-Y"), (ry + 0.065, "+Y")):
        a.box(-0.25, 0.25, min(yy, yy + (0.01 if face == "-Y" else -0.01)), max(yy, yy + (0.01 if face == "-Y" else -0.01)),
              0.33, 0.44, "HSP_Black", 0)
        a.text(plate_text, 0, yy - 0.002 if face == "-Y" else yy + 0.002, 0.385, 0.075, "HSP_White", face, 0.0,
               max_w=0.46)


def mobil_sedan(a):
    car(a, "sedan", "HSP_CarWhite", "B 1745 AG")


def mobil_mpv(a):
    car(a, "mpv", "HSP_CarSilver", "D 1290 AA")


def mobil_mpv_hitam(a):
    car(a, "mpv", "HSP_CarBlack", "B 9017 AGR")


# =================================================================== peralatan & furnitur ruang terbuka
def brankar(a):
    """Brankar (stretcher) IGD: rangka baja beroda, matras biru, bantal, rel sisi terlipat, tiang infus."""
    for sx in (-0.28, 0.28):
        for sy in (-0.82, 0.82):
            a.cyl(sx, sy, 0, 0.06, 0.1, "HSP_Charcoal", 8)
            a.cyl(sx, sy, 0.1, 0.02, 0.45, "HSP_Stainless", 6)
    a.box(-0.32, 0.32, -0.95, 0.95, 0.5, 0.58, "HSP_Stainless", 0.006)
    a.box(-0.3, 0.3, -0.92, 0.45, 0.58, 0.68, "HSP_Vinyl_Navy", 0.03)
    tilt_box(a, 0.45, 0.68, 0.48, 35, -0.3, 0.3, 0.1, "HSP_Vinyl_Navy", 0.03)
    tilt_box(a, 0.5, 0.78, 0.3, 35, -0.22, 0.22, 0.08, "HSP_Sheet", 0.03)
    a.box(-0.31, 0.31, -0.9, -0.2, 0.66, 0.71, "HSP_Sheet", 0.02)
    for sx in (-1, 1):
        a.box(sx * 0.34 - 0.012, sx * 0.34 + 0.012, -0.6, 0.5, 0.6, 0.64, "HSP_Stainless", 0)
    a.cyl(-0.3, 0.92, 0.58, 0.015, 1.25, "HSP_Stainless", 6)
    a.box(-0.42, -0.18, 0.905, 0.935, 1.8, 1.82, "HSP_Stainless", 0)
    a.box(-0.4, -0.3, 0.89, 0.95, 1.6, 1.78, "HSP_IVBag", 0.008)
    a.box(-0.2, 0.2, -0.99, -0.96, 0.55, 0.85, "HSP_Stainless", 0.004)


def kursi_roda(a):
    """Kursi roda standar RS (depan -Y): roda belakang besar berpelek, kastor depan, jok & sandaran navy,
    sandaran tangan, pijakan kaki, pegangan dorong."""
    for sx in (-1, 1):
        w = a.add(shapes.torus(f"{a.name}_W{len(a.parts)}", 0.29, 0.022, a.coll, material("HSP_Rubber"),
                               loc=(sx * 0.33, 0.12, 0.31), seg=18, ring=5))
        w.rotation_euler = (0, math.radians(90), 0)
        r = a.add(shapes.torus(f"{a.name}_R{len(a.parts)}", 0.25, 0.008, a.coll, material("HSP_Chrome"),
                               loc=(sx * 0.35, 0.12, 0.31), seg=16, ring=4))
        r.rotation_euler = (0, math.radians(90), 0)
        a.cyl(sx * 0.33, 0.12, 0.31, 0.03, 0.04, "HSP_Steel", 8, rot=(0, 90, 0))
        a.cyl(sx * 0.24, -0.36, 0, 0.065, 0.03, "HSP_Charcoal", 10)
        a.cyl(sx * 0.24, -0.36, 0.03, 0.012, 0.42, "HSP_Chrome", 6)
        a.box(sx * 0.25 - 0.012, sx * 0.25 + 0.012, -0.36, 0.18, 0.44, 0.47, "HSP_Chrome", 0)
        a.box(sx * 0.25 - 0.012, sx * 0.25 + 0.012, 0.16, 0.2, 0.44, 0.98, "HSP_Chrome", 0)
        a.box(sx * 0.25 - 0.012, sx * 0.25 + 0.012, 0.16, 0.32, 0.96, 0.99, "HSP_Rubber", 0.006)
        a.box(sx * 0.26 - 0.03, sx * 0.26 + 0.03, -0.25, 0.12, 0.68, 0.72, "HSP_Charcoal", 0.008)
        a.box(sx * 0.26 - 0.01, sx * 0.26 + 0.01, -0.22, -0.18, 0.47, 0.68, "HSP_Chrome", 0)
        tube(a, (sx * 0.2, -0.36, 0.45), (sx * 0.16, -0.5, 0.1), 0.01, "HSP_Chrome", 5)
        a.box(sx * 0.16 - 0.09, sx * 0.16 + 0.09, -0.58, -0.44, 0.08, 0.1, "HSP_Charcoal", 0.004)
    a.box(-0.23, 0.23, -0.3, 0.16, 0.45, 0.5, "HSP_Vinyl_Navy", 0.02)
    a.box(-0.23, 0.23, 0.16, 0.19, 0.52, 0.95, "HSP_Vinyl_Navy", 0.01)


def kursi_tunggu(a):
    """Kursi tunggu RS 4 dudukan pada balok baja (beam seating): cangkang jok hijau-toska, sandaran tangan."""
    a.box(-1.2, 1.2, -0.04, 0.04, 0.36, 0.42, "HSP_Steel", 0.004)
    for x in (-0.95, 0.95):
        a.box(x - 0.03, x + 0.03, -0.25, 0.25, 0, 0.03, "HSP_Steel", 0.004)
        a.box(x - 0.03, x + 0.03, -0.03, 0.03, 0.03, 0.4, "HSP_Steel", 0)
    for k in range(4):
        x = -0.87 + k * 0.58
        a.box(x - 0.25, x + 0.25, -0.26, 0.2, 0.42, 0.47, "HSP_Vinyl_Teal", 0.02)
        tilt_box(a, 0.17, 0.46, 0.42, 78, x - 0.24, x + 0.24, 0.04, "HSP_Vinyl_Teal", 0.015)
    for x in (-1.17, -0.58, 0.0, 0.58, 1.17):
        a.box(x - 0.02, x + 0.02, -0.22, 0.12, 0.62, 0.65, "HSP_Charcoal", 0.006)
        a.box(x - 0.012, x + 0.012, -0.02, 0.02, 0.42, 0.62, "HSP_Steel", 0)


def wastafel_cuci_tangan(a):
    """Wastafel cuci tangan portabel (pencegahan infeksi): kabinet baja tahan karat, bak cuci, kran leher
    angsa, dispenser sabun & tisu, panel belakang dengan poster '6 LANGKAH CUCI TANGAN' + papan judul."""
    a.box(-0.5, 0.5, -0.27, 0.27, 0, 0.82, "HSP_Stainless", 0.01)
    a.box(-0.48, 0.48, -0.275, -0.27, 0.1, 0.7, "HSP_Alu", 0)
    a.box(-0.52, 0.52, -0.29, 0.29, 0.82, 0.86, "HSP_Stainless", 0.008)
    a.box(-0.3, 0.3, -0.18, 0.12, 0.8, 0.862, "HSP_Charcoal", 0)
    tube(a, (0, 0.18, 0.86), (0, 0.18, 1.12), 0.015, "HSP_Chrome", 6)
    tube(a, (0, 0.18, 1.12), (0, 0.0, 1.05), 0.013, "HSP_Chrome", 6)
    a.box(-0.5, 0.5, 0.22, 0.27, 0.86, 1.95, "HSP_White", 0.006)
    a.box(-0.45, 0.45, 0.215, 0.22, 1.25, 1.75, "HSP_PlasticWhite", 0)
    for k in range(6):
        cx = -0.3 + (k % 3) * 0.3
        cz = 1.6 - (k // 3) * 0.22
        a.box(cx - 0.12, cx + 0.12, 0.212, 0.215, cz - 0.09, cz + 0.09, ("HSP_Teal", "HSP_Blue")[k % 2], 0)
        a.text(str(k + 1), cx - 0.07, 0.211, cz + 0.04, 0.06, "HSP_SignText", "-Y", 0.0)
    a.text("6 LANGKAH CUCI TANGAN", 0, 0.212, 1.32, 0.05, "HSP_Navy", "-Y", 0.0, max_w=0.85)
    a.box(-0.5, 0.5, 0.2, 0.27, 1.95, 2.18, "HSP_Teal", 0.006)
    a.text("CUCI TANGAN", 0, 0.198, 2.065, 0.13, "HSP_SignText", "-Y", 0.0, max_w=0.9)
    a.box(0.3, 0.42, 0.12, 0.22, 1.0, 1.22, "HSP_PlasticWhite", 0.008)
    a.box(-0.44, -0.24, 0.1, 0.22, 1.02, 1.2, "HSP_PlasticWhite", 0.008)


def papan_arah(a):
    """Totem petunjuk arah RS dua muka: rangka hijau-toska, logo palang, daftar instalasi dengan kotak
    warna yang sama dengan garis pemandu di lantai (merah IGD, hijau rawat inap, biru poli, kuning farmasi,
    ungu lab)."""
    a.box(-0.4, 0.4, -0.2, 0.2, 0, 0.12, "HSP_Granite", 0.01)
    a.box(-0.36, 0.36, -0.12, 0.12, 0.12, 2.45, "HSP_Teal", 0.02)
    rows = (("IGD", "HSP_Red"), ("RAWAT INAP", "HSP_Green"), ("POLIKLINIK", "HSP_Blue"),
            ("FARMASI", "HSP_Yellow"), ("LABORATORIUM", "HSP_Purple"), ("PENDAFTARAN", "HSP_Orange"))
    for sg in (-1, 1):
        yy = sg * 0.121
        face = "-Y" if sg < 0 else "+Y"
        ys = sorted((yy, yy + sg * 0.01))
        a.box(-0.3, 0.3, ys[0], ys[1], 0.35, 2.0, "HSP_White", 0)
        red_cross(a, 0, yy + sg * 0.01, 2.2, 0.22, face, "HSP_White", 0.005)
        for i, (txt, mt) in enumerate(rows):
            z = 1.85 - i * 0.26
            yb = sorted((yy + sg * 0.01, yy + sg * 0.016))
            a.box(-0.27, -0.19, yb[0], yb[1], z - 0.05, z + 0.05, mt, 0)
            a.text(txt, 0.03, yy + sg * 0.0115, z, 0.055, "HSP_Charcoal", face, 0.0, max_w=0.4)
        a.text("PETUNJUK ARAH", 0, yy + sg * 0.0115, 0.48, 0.045, "HSP_TealDark", face, 0.0, max_w=0.5)


def gazebo(a):
    """Gazebo taman penyembuhan: lantai kayu panggung + 2 anak tangga, 4 tiang kayu di umpak, pagar
    rendah dengan bangku di 3 sisi, atap limas genteng hijau-toska dengan mahkota."""
    S = 1.75
    a.box(-S - 0.05, S + 0.05, -S - 0.05, S + 0.05, 0, 0.3, "HSP_Concrete", 0.01)
    a.box(-S, S, -S, S, 0.3, 0.36, "HSP_Wood", 0.006)
    a.box(-0.6, 0.6, -S - 0.65, -S - 0.05, 0, 0.12, "HSP_Concrete", 0.006)
    a.box(-0.6, 0.6, -S - 0.35, -S - 0.05, 0.12, 0.24, "HSP_Concrete", 0.006)
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.box(sx * (S - 0.15) - 0.1, sx * (S - 0.15) + 0.1, sy * (S - 0.15) - 0.1, sy * (S - 0.15) + 0.1, 0.36,
                  0.5, "HSP_Concrete", 0.01)
            a.box(sx * (S - 0.15) - 0.07, sx * (S - 0.15) + 0.07, sy * (S - 0.15) - 0.07, sy * (S - 0.15) + 0.07,
                  0.5, 2.75, "HSP_WoodDark", 0.008)
    for side in ("+Y", "+X", "-X"):
        for k in range(1):
            if side == "+Y":
                a.box(-S + 0.2, S - 0.2, S - 0.5, S - 0.12, 0.76, 0.8, "HSP_Wood", 0.006)
                a.box(-S + 0.1, S - 0.1, S - 0.12, S - 0.06, 0.36, 1.0, "HSP_WoodDark", 0.006)
            else:
                sx = 1 if side == "+X" else -1
                xs = sorted((sx * (S - 0.5), sx * (S - 0.12)))
                a.box(xs[0], xs[1], -S + 0.4, S - 0.5, 0.76, 0.8, "HSP_Wood", 0.006)
                xr = sorted((sx * (S - 0.12), sx * (S - 0.06)))
                a.box(xr[0], xr[1], -S + 0.1, S - 0.1, 0.36, 1.0, "HSP_WoodDark", 0.006)
    for sx in (-1, 1):
        a.box(sx * (S - 0.12) - 0.03, sx * (S - 0.12) + 0.03, -S + 0.1, -S + 0.5, 0.36, 1.0, "HSP_WoodDark", 0)
    a.box(-S + 0.05, S - 0.05, -S + 0.05, S - 0.05, 2.75, 2.9, "HSP_WoodDark", 0.01)
    pyramid(a, 0, 0, 2.9, 2 * S + 0.9, 2 * S + 0.9, 1.5, "HSP_RoofTile", 0.35, 0.35)
    a.box(-0.2, 0.2, -0.2, 0.2, 4.4, 4.55, "HSP_TealDark", 0.01)
    a.cyl(0, 0, 4.55, 0.06, 0.4, "HSP_Gold", 8, r_top=0.01)


def bangku_taman(a):
    """Bangku taman: kaki besi cor hitam, dudukan & sandaran bilah kayu."""
    for x in (-0.78, 0.78):
        a.box(x - 0.04, x + 0.04, -0.25, 0.22, 0, 0.42, "HSP_Charcoal", 0.006)
        a.box(x - 0.04, x + 0.04, 0.16, 0.24, 0.42, 0.85, "HSP_Charcoal", 0.006)
        a.box(x - 0.05, x + 0.05, -0.26, 0.26, 0.38, 0.42, "HSP_Charcoal", 0.004)
    for k in range(4):
        y = -0.22 + k * 0.12
        a.box(-0.9, 0.9, y - 0.05, y + 0.05, 0.42, 0.46, "HSP_Wood", 0.006)
    for k in range(3):
        z = 0.56 + k * 0.12
        a.box(-0.9, 0.9, 0.2, 0.24, z - 0.045, z + 0.045, "HSP_Wood", 0.006)


def pohon_tanjung(a, seed=4):
    """Pohon tanjung (Mimusops elengi) peneduh RS: batang bercabang, tajuk bulat rimbun, kisi pohon."""
    rng = random.Random(seed)
    a.box(-0.7, 0.7, -0.7, 0.7, 0, 0.05, "HSP_Concrete", 0.006)
    a.box(-0.55, 0.55, -0.55, 0.55, 0.05, 0.055, "HSP_Soil", 0)
    a.cyl(0, 0, 0, 0.2, 2.2, "HSP_Bark", 9, r_top=0.15)
    for k in range(4):
        ang = k / 4 * math.tau + 0.5
        tube(a, (0, 0, 2.1), (math.cos(ang) * 1.1, math.sin(ang) * 1.1, 3.4), 0.08, "HSP_Bark", 6)
    for k in range(8):
        ang = k / 8 * math.tau + rng.uniform(-0.25, 0.25)
        r = rng.uniform(1.1, 1.6)
        blob(a, math.cos(ang) * r, math.sin(ang) * r, 3.7 + rng.uniform(-0.3, 0.4), 1.05, (1, 1, 0.8),
             seed * 13 + k, "HSP_Leaf", 2, 0.16)
    blob(a, 0, 0, 4.4, 1.5, (1, 1, 0.75), seed + 5, "HSP_Leaf", 2, 0.14)


def palem_raja(a, seed=9):
    """Palem raja (Roystonea) di pelataran masuk: batang abu-abu menggembung, pelepah hijau, 12 daun
    menjuntai dari tajuk."""
    rng = random.Random(seed)
    a.box(-0.5, 0.5, -0.5, 0.5, 0, 0.3, "HSP_Concrete", 0.01)
    a.box(-0.42, 0.42, -0.42, 0.42, 0.3, 0.31, "HSP_Soil", 0)
    a.cyl(0, 0, 0.3, 0.24, 1.5, "HSP_PlasticGrey", 10, r_top=0.28)
    a.cyl(0, 0, 1.8, 0.28, 3.2, "HSP_PlasticGrey", 10, r_top=0.2)
    for k in range(6):
        a.cyl(0, 0, 0.6 + k * 0.8, 0.27 - k * 0.012, 0.03, "HSP_Concrete", 10)
    a.cyl(0, 0, 5.0, 0.2, 1.3, "HSP_Plant", 10, r_top=0.15)
    for k in range(12):
        ang = k / 12 * math.tau + rng.uniform(-0.1, 0.1)
        droop = rng.uniform(25, 55)
        rbox(a, 0, 0, math.degrees(ang) - 90, -0.18, 0.18, 0.0, 2.3, 6.2, 6.25, "HSP_Leaf", 0, tilt=-droop)
    blob(a, 0, 0, 6.35, 0.3, (1, 1, 1.2), seed, "HSP_Plant", 1)


def lampu_taman(a):
    """Lampu taman 3,5 m: dasar beton, tiang hitam, kap bulat susu."""
    a.cyl(0, 0, 0, 0.18, 0.3, "HSP_Concrete", 10)
    a.cyl(0, 0, 0.3, 0.05, 3.0, "HSP_Charcoal", 8, r_top=0.04)
    a.cyl(0, 0, 3.3, 0.1, 0.06, "HSP_Charcoal", 10)
    a.cyl(0, 0, 3.36, 0.17, 0.3, "HSP_Lamp", 12, r_top=0.12)
    a.cyl(0, 0, 3.66, 0.13, 0.05, "HSP_Charcoal", 10)


def pot_tanaman(a):
    """Bak tanaman beton 1,4 x 0,6 m dengan perdu & bunga."""
    a.box(-0.7, 0.7, -0.3, 0.3, 0, 0.55, "HSP_Concrete", 0.02)
    a.box(-0.62, 0.62, -0.22, 0.22, 0.5, 0.56, "HSP_Soil", 0)
    for k, x in enumerate((-0.4, 0.0, 0.4)):
        bush(a, x, 0, 0.72, 0.28, 3, 40 + k)
    for k, x in enumerate((-0.25, 0.25, 0.52, -0.52)):
        blob(a, x, -0.12, 0.9, 0.07, (1, 1, 1), 50 + k, ("HSP_Pink", "HSP_Red", "HSP_Yellow", "HSP_Pink")[k], 1, 0.2)


def tempat_sampah_medis(a):
    """Tempat sampah terpilah RS: kuning 'MEDIS / INFEKSIUS' dan hitam 'NON MEDIS' berpedal, rangka baja."""
    a.box(-0.5, 0.5, -0.22, 0.22, 0, 0.04, "HSP_Steel", 0.003)
    for i, (mat, lab, ink) in enumerate((("HSP_Yellow", "MEDIS", "HSP_Black"), ("HSP_Charcoal", "NON MEDIS", "HSP_SignText"))):
        x = -0.25 + i * 0.5
        a.box(x - 0.2, x + 0.2, -0.18, 0.18, 0.04, 0.75, mat, 0.02)
        a.box(x - 0.21, x + 0.21, -0.19, 0.19, 0.75, 0.8, mat, 0.02)
        a.box(x - 0.08, x + 0.08, -0.24, -0.18, 0.04, 0.07, "HSP_Steel", 0.004)
        a.text(lab, x, -0.183, 0.55, 0.06, ink, "-Y", 0.0, max_w=0.34)
        if i == 0:
            a.text("INFEKSIUS", x, -0.183, 0.45, 0.045, ink, "-Y", 0.0, max_w=0.34)


def rambu_titik_kumpul(a):
    """Rambu K3 'TITIK KUMPUL' hijau (dua muka) dengan piktogram 4 orang di tiang."""
    a.cyl(0, 0, 0, 0.15, 0.1, "HSP_Concrete", 10)
    a.cyl(0, 0, 0.1, 0.035, 2.4, "HSP_Steel", 8)
    a.box(-0.45, 0.45, -0.02, 0.02, 1.6, 2.5, "HSP_SignGreen", 0.006)
    for sg in (-1, 1):
        face = "-Y" if sg < 0 else "+Y"
        y = sg * 0.021
        a.text("TITIK KUMPUL", 0, y, 1.72, 0.1, "HSP_SignText", face, 0.0, max_w=0.8)
        for k in range(4):
            ang = k / 4 * math.tau + math.pi / 4
            px, pz = math.cos(ang) * 0.18, 2.12 + math.sin(ang) * 0.18
            ys = sorted((y, y + sg * 0.006))
            a.box(px - 0.03, px + 0.03, ys[0], ys[1], pz - 0.06, pz + 0.04, "HSP_SignText", 0)
            a.box(px - 0.025, px + 0.025, ys[0], ys[1], pz + 0.06, pz + 0.11, "HSP_SignText", 0)
        ys = sorted((y, y + sg * 0.004))
        a.box(-0.045, 0.045, ys[0], ys[1], 2.08, 2.16, "HSP_SignText", 0)


BUILDERS = {
    "gedung-rawat-inap": gedung_rawat_inap,
    "gedung-penunjang": gedung_penunjang,
    "igd": igd,
    "bangsal-melati": bangsal_melati,
    "bangsal-mawar": bangsal_mawar,
    "nurse-station": nurse_station,
    "poliklinik": poliklinik,
    "laboratorium": laboratorium,
    "pendaftaran": pendaftaran,
    "farmasi": farmasi,
    "papan-nama-rs": papan_nama_rs,
    "tiang-bendera": tiang_bendera,
    "ambulans": ambulans,
    "brankar": brankar,
    "kursi-roda": kursi_roda,
    "kursi-tunggu": kursi_tunggu,
    "wastafel-cuci-tangan": wastafel_cuci_tangan,
    "papan-arah": papan_arah,
    "gazebo": gazebo,
    "bangku-taman": bangku_taman,
    "pohon-tanjung": pohon_tanjung,
    "palem-raja": palem_raja,
    "lampu-taman": lampu_taman,
    "pot-tanaman": pot_tanaman,
    "tempat-sampah-medis": tempat_sampah_medis,
    "rambu-titik-kumpul": rambu_titik_kumpul,
    "mobil-sedan": mobil_sedan,
    "mobil-mpv": mobil_mpv,
    "mobil-mpv-hitam": mobil_mpv_hitam,
}
