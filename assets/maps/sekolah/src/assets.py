"""Builder aset modular map sekolah (Blender bpy, prosedural, tanpa Meshy).

Konvensi lokal Blender: X kanan, depan aset menghadap -Y (= glTF/Three +Z), Z atas, dasar z=0.
Tiap builder menerima Asset (kit.Asset) dan mengisi parts; export_raw.py melakukan finalize+ekspor.
Struktur memakai bkit.arch (wall, glass_pane, door_leaf, column, flat_roof, pitched_roof,
stair_straight, sign_panel); furnitur/props memakai shapes + kit.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from kit import Asset, PAL, arch, core, material, module, shapes

FL = 0.45          # tinggi lantai bangunan (peil) di atas halaman
WALL_H = 3.2       # tinggi dinding dari lantai bangunan
WT = 0.2           # tebal dinding


# =================================================================== helper struktur
def wall_run(a, p0, p1, height, openings=(), z0=FL, dado=True, fills=True, door_open=75,
             roster=True):
    """Dinding lurus dari p0 ke p1 (x,y lokal aset). Muka luar = kiri arah jalan (-Y lokal dinding).

    openings: dict x (dari p0), width, height, sill, kind: window|door|vent|blank.
    """
    x0, y0 = p0
    x1, y1 = p1
    L = math.hypot(x1 - x0, y1 - y0)
    ang = math.atan2(y1 - y0, x1 - x0)
    trim = material("SCH_Trim")
    ops = [dict(x=o["x"], width=o["width"], height=o["height"], sill=o.get("sill", 0.0),
                frame_mat=trim) for o in openings if o.get("kind") != "blank"]
    start = len(a.parts)
    base = arch.wall(f"{a.name}_W{start}", L, height, WT, a.coll, material("SCH_Plaster"),
                     loc=(0, 0, z0), openings=ops)
    built = []
    if dado:
        dops = [dict(x=o["x"], width=o["width"] + 0.08, height=1.2, sill=0.0, frame_mat=trim)
                for o in openings if o.get("kind") == "door"]
        d = arch.wall(f"{a.name}_D{start}", L, 0.9, WT + 0.03, a.coll, material("SCH_Dado"),
                      loc=(0, 0, z0), openings=dops, cap_trim=True)
        # buang kusen dado (pintu sudah berkusen dari dinding utama)
        for ch in list(d.children):
            if not ch.get("bkit_cutter"):
                bpy.data.objects.remove(ch, do_unlink=True)
        built.append(d)
    # balok ring / cap atas dinding (menegaskan potongan cutaway dari atas)
    built.append(a.box(-L / 2, L / 2, -WT / 2 - 0.02, WT / 2 + 0.02, z0 + height, z0 + height + 0.1,
                       "SCH_Trim", bevel=0.01))
    if fills:
        for o in openings:
            cx = o["x"] - L / 2
            w, h, sill = o["width"], o["height"], o.get("sill", 0.0)
            kind = o.get("kind", "window")
            if kind == "window":
                built.append(arch.glass_pane(f"{a.name}_G{len(a.parts)}", w, h, a.coll,
                                             material("SCH_Glass"), loc=(cx, 0, z0 + sill + h / 2)))
                a.add(built[-1])
                for fx in (-w / 6, w / 6):
                    built.append(a.cbox(cx + fx, 0, z0 + sill + h / 2, 0.035, 0.07, h, "SCH_Trim", 0))
                built.append(a.cbox(cx, 0, z0 + sill + h * 0.66, w, 0.07, 0.035, "SCH_Trim", 0))
            elif kind == "vent" and roster:
                n = max(3, int(w / 0.16))
                for i in range(n):
                    fx = cx - w / 2 + (i + 0.5) * w / n
                    built.append(a.cbox(fx, 0, z0 + sill + h / 2, 0.045, WT * 0.9, h, "SCH_Plaster", 0))
            elif kind == "door":
                leaf_w = w / o.get("leaves", 1)
                for li in range(o.get("leaves", 1)):
                    side = -1 if li == 0 else 1
                    hinge = Vector((cx + side * w / 2, 0.0, z0))
                    leaf = arch.door_leaf(f"{a.name}_Door{len(a.parts)}", leaf_w, h, a.coll,
                                          material("SCH_DoorWood"),
                                          loc=(hinge.x - side * leaf_w / 2, 0, z0 + h / 2))
                    a.add(leaf)
                    # putar terbuka ke dalam (+Y lokal) pada engsel
                    ang_open = math.radians(door_open) * (-side)
                    core.sync()
                    R = (Matrix.Translation(hinge) @ Matrix.Rotation(ang_open, 4, "Z")
                         @ Matrix.Translation(-hinge))
                    for ob in [leaf, *core.children_recursive(leaf)]:
                        if ob.parent is None:
                            ob.matrix_world = R @ ob.matrix_world
                    built.append(leaf)
    # semua objek baru (parts sejak start) + dinding -> anak base, lalu transform ke posisi akhir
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


def win(x, w=1.6, h=1.35, sill=0.95, vent=True):
    out = [dict(x=x, width=w, height=h, sill=sill, kind="window")]
    if vent:
        out.append(dict(x=x, width=w, height=0.28, sill=sill + h + 0.18, kind="vent"))
    return out


def door(x, w=1.0, h=2.15, leaves=1, transom=True):
    out = [dict(x=x, width=w, height=h, sill=0.0, kind="door", leaves=leaves)]
    if transom:
        out.append(dict(x=x, width=w, height=0.32, sill=h + 0.14, kind="window"))
    return out


def plinth(a, x0, x1, y0, y1, h=FL):
    a.box(x0, x1, y0, y1, 0, h - 0.025, "SCH_Concrete", bevel=0.015)
    a.box(x0 + 0.01, x1 - 0.01, y0 + 0.01, y1 - 0.01, h - 0.025, h, "SCH_Tile", bevel=0.004)


def steps(a, x, y_front, width, rise=FL):
    s = arch.stair_straight(f"{a.name}_Stair{len(a.parts)}", width, rise, step_run=0.3, step_rise=0.15,
                            coll=a.coll, mat=material("SCH_Concrete"), loc=(x, y_front, 0))
    a.add(s)
    return s


def wall_lamp(a, x, y, z, facing="-Y"):
    """Lampu dinding TL/kap (fixture pencahayaan) menempel di muka dinding."""
    d = {"-Y": (0, -1), "+Y": (0, 1), "+X": (1, 0), "-X": (-1, 0)}[facing]
    if d[0] == 0:
        a.box(x - 0.6, x + 0.6, y + min(0, d[1] * 0.1), y + max(0, d[1] * 0.1), z, z + 0.08, "SCH_White", 0.01)
        a.box(x - 0.55, x + 0.55, y + min(d[1] * 0.04, d[1] * 0.1), y + max(d[1] * 0.04, d[1] * 0.1),
              z - 0.035, z, "SCH_Lamp", 0.01)
    else:
        a.box(x + min(0, d[0] * 0.1), x + max(0, d[0] * 0.1), y - 0.6, y + 0.6, z, z + 0.08, "SCH_White", 0.01)
        a.box(x + min(d[0] * 0.04, d[0] * 0.1), x + max(d[0] * 0.04, d[0] * 0.1), y - 0.55, y + 0.55,
              z - 0.035, z, "SCH_Lamp", 0.01)


def plate(a, text, x, y, z, w, h, facing="-Y", panel="SCH_SignGreen", ink="SCH_SignText", th=0.5):
    """Papan nama datar menempel di dinding + teks timbul (arch.sign_panel)."""
    rot = {"-Y": 0, "+X": 90, "+Y": 180, "-X": -90}[facing]
    s = arch.sign_panel(f"{a.name}_Sign{len(a.parts)}", text, w, h, a.coll, material(panel),
                        material(ink), loc=(x, y, z), rot=(0, 0, rot), depth=0.03, text_height=th)
    a.add(s)
    return s


def bush(a, x, y, z, r, n=5, seed=1, mat="SCH_Leaf"):
    rng = __import__("random").Random(seed)
    for i in range(n):
        ang = i / n * math.tau + rng.uniform(-0.3, 0.3)
        rr = r * (0.35 if i else 0)
        blob(a, x + math.cos(ang) * rr, y + math.sin(ang) * rr, z + rng.uniform(0, r * 0.4),
             r * rng.uniform(0.55, 0.75), (1, 1, 0.85), seed + i, mat)


def blob(a, x, y, z, r, scale=(1, 1, 1), seed=0, mat="SCH_Leaf", subdiv=2, rough=0.18):
    rng = __import__("random").Random(seed)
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


# =================================================================== modul furnitur
def build_desk2(m):
    """Meja siswa ganda kayu jati 1,2 x 0,5 x 0,74 + 2 kursi kayu (siswa duduk di +Y, menghadap -Y)."""
    m.box(-0.6, 0.6, -0.25, 0.25, 0.71, 0.74, "SCH_Teak", 0.008)               # daun meja
    m.box(-0.56, 0.56, -0.2, 0.2, 0.56, 0.58, "SCH_Teak", 0)                   # laci/kolong
    m.box(-0.56, 0.56, -0.23, -0.21, 0.3, 0.71, "SCH_Teak", 0)                 # panel depan
    for sx in (-0.55, 0.55):
        for sy in (-0.2, 0.2):
            m.box(sx - 0.025, sx + 0.025, sy - 0.025, sy + 0.025, 0, 0.71, "SCH_Teak", 0)
    m.box(-0.55, 0.55, 0.19, 0.21, 0.12, 0.16, "SCH_Teak", 0)                  # palang kaki
    for cx in (-0.3, 0.3):
        cy = 0.48
        m.box(cx - 0.2, cx + 0.2, cy - 0.19, cy + 0.19, 0.43, 0.46, "SCH_Teak", 0.006)   # dudukan
        m.box(cx - 0.19, cx + 0.19, cy + 0.17, cy + 0.2, 0.62, 0.84, "SCH_Teak", 0.006)  # sandaran
        for sx in (-0.17, 0.17):
            m.box(cx + sx - 0.02, cx + sx + 0.02, cy - 0.17, cy - 0.13, 0, 0.43, "SCH_Teak", 0)
            m.box(cx + sx - 0.02, cx + sx + 0.02, cy + 0.15, cy + 0.19, 0, 0.84, "SCH_Teak", 0)
    # buku & alat tulis di atas meja
    m.box(-0.42, -0.2, -0.12, 0.05, 0.74, 0.755, "SCH_Blue", 0)
    m.box(0.18, 0.4, -0.1, 0.06, 0.74, 0.752, "SCH_Paper", 0)


def build_teacher_desk(m):
    """Meja guru 1,3 x 0,65 + kursi berlengan; guru duduk di -Y, menghadap +Y."""
    m.box(-0.65, 0.65, -0.33, 0.33, 0.73, 0.77, "SCH_Teak", 0.01)
    m.box(0.2, 0.62, -0.3, 0.3, 0.0, 0.73, "SCH_Teak", 0.006)       # pedestal laci
    for zz in (0.22, 0.46):
        m.box(0.24, 0.58, -0.32, -0.3, zz, zz + 0.2, "SCH_DoorWood", 0.004)
    m.box(-0.62, -0.56, -0.3, 0.3, 0.0, 0.73, "SCH_Teak", 0.006)
    m.box(-0.56, 0.2, 0.28, 0.31, 0.25, 0.73, "SCH_Teak", 0.004)    # panel modesty
    # kursi guru
    cy = -0.62
    m.box(-0.25, 0.25, cy - 0.22, cy + 0.22, 0.44, 0.5, "SCH_DoorWood", 0.01)
    m.box(-0.24, 0.24, cy - 0.24, cy - 0.2, 0.6, 1.0, "SCH_DoorWood", 0.01)
    for sx in (-0.21, 0.21):
        for sy in (-0.19, 0.19):
            m.box(sx - 0.022, sx + 0.022, cy + sy - 0.022, cy + sy + 0.022, 0, 0.44, "SCH_DoorWood", 0)
    # buku, map, vas kecil
    m.box(-0.5, -0.2, -0.15, 0.1, 0.77, 0.82, "SCH_Red", 0.003)
    m.box(-0.48, -0.22, -0.13, 0.08, 0.82, 0.85, "SCH_Navy", 0.003)
    m.box(0.0, 0.3, -0.1, 0.12, 0.77, 0.775, "SCH_Paper", 0)
    m.cyl(0.45, 0.1, 0.77, 0.045, 0.12, "SCH_White", 10)
    blob(m, 0.45, 0.1, 0.93, 0.07, (1, 1, 0.8), 3, "SCH_Plant", 1)


def build_office_desk(m):
    """Meja kerja guru dengan monitor & kursi (guru duduk di -Y)."""
    m.box(-0.6, 0.6, -0.3, 0.3, 0.72, 0.75, "SCH_Teak", 0.008)
    m.box(0.22, 0.58, -0.28, 0.28, 0, 0.72, "SCH_Teak", 0.005)
    m.box(-0.58, -0.54, -0.28, 0.28, 0, 0.72, "SCH_Teak", 0.005)
    m.box(-0.1, 0.1, 0.08, 0.18, 0.75, 0.77, "SCH_Black", 0)      # dudukan monitor
    m.box(-0.02, 0.02, 0.12, 0.15, 0.77, 0.9, "SCH_Black", 0)
    m.box(-0.26, 0.26, 0.1, 0.13, 0.88, 1.18, "SCH_Black", 0.004)
    m.box(-0.24, 0.24, 0.095, 0.1, 0.9, 1.16, "SCH_Navy", 0)
    m.box(-0.22, 0.22, -0.12, 0.02, 0.75, 0.765, "SCH_White", 0)  # keyboard
    m.box(-0.5, -0.28, -0.2, 0.05, 0.75, 0.82, "SCH_Paper", 0.002)
    cy = -0.6
    m.box(-0.24, 0.24, cy - 0.22, cy + 0.22, 0.44, 0.5, "SCH_Navy", 0.012)
    m.box(-0.23, 0.23, cy - 0.25, cy - 0.21, 0.58, 0.98, "SCH_Navy", 0.012)
    m.cyl(0, cy, 0.05, 0.03, 0.4, "SCH_Black", 8)
    for k in range(5):
        a = k / 5 * math.tau
        m.box(math.cos(a) * 0.12 - 0.12, math.cos(a) * 0.12 + 0.12, cy + math.sin(a) * 0.12 - 0.015,
              cy + math.sin(a) * 0.12 + 0.015, 0.0, 0.05, "SCH_Black", 0, rot=(0, 0, math.degrees(a)))


# =================================================================== aset: ruang kelas
def ruang_kelas(a):
    X0, X1 = -5.0, 5.0
    YF, YB = -2.2, 4.8           # muka luar dinding depan / belakang
    TER = -4.2                   # tepi teras (selasar)
    plinth(a, X0 - 0.1, X1 + 0.1, TER, YB + 0.1)
    # dinding
    front = door(1.4) + win(3.7) + win(6.2) + win(8.7)
    wall_run(a, (X0, YF + WT / 2), (X1, YF + WT / 2), WALL_H, front)
    back = win(2.2, 1.5, 1.2, 1.2, False) + win(5.0, 1.5, 1.2, 1.2, False) + win(7.8, 1.5, 1.2, 1.2, False)
    wall_run(a, (X1, YB - WT / 2), (X0, YB - WT / 2), WALL_H, back)
    east = win(2.0, 1.4, 1.2, 1.1) + win(4.6, 1.4, 1.2, 1.1)
    wall_run(a, (X1 - WT / 2, YF + WT), (X1 - WT / 2, YB - WT), WALL_H, east)
    wall_run(a, (X0 + WT / 2, YB - WT), (X0 + WT / 2, YF + WT), WALL_H, [])
    # tangga teras (2 titik) + kolom selasar + atap emper genteng
    steps(a, -3.6, TER - 0.9, 1.6)
    steps(a, 3.0, TER - 0.9, 1.6)
    zb = roof_front(a, X0 - 0.2, X1 + 0.2, YF, TER - 0.35, beam_y=TER + 0.2)
    for cx in (-4.85, -1.65, 1.6, 4.85):
        arch_col(a, cx, TER + 0.2, zb)
    # papan nama kelas di lisplang depan (terbaca dari kamera atas) + di atas pintu;
    # teks per instans (KELAS VII-A ...) ditulis polish.py lewat raycast ke muka depan papan
    a.box(-3.6 - 0.75, -3.6 + 0.75, TER - 0.35 - 0.07, TER - 0.35 - 0.04, 3.29, 3.57, "SCH_SignGreen", 0.006)
    a.box(-3.6 - 0.55, -3.6 + 0.55, YF - 0.035, YF, FL + 2.78, FL + 3.06, "SCH_SignGreen", 0.006)
    wall_lamp(a, -1.25, YF - 0.01, FL + 2.95)
    wall_lamp(a, 2.45, YF - 0.01, FL + 2.95)
    # pot bunga di teras
    for px in (-0.05, 4.1):
        pot(a, px, TER + 0.5, FL, 0.28)
    a.cyl(-2.6, TER + 0.45, FL, 0.18, 0.5, "SCH_GreenBin", 12)        # tempat sampah teras
    # ---------------- interior: lantai keramik sudah dari plinth
    # papan tulis di dinding barat (menghadap +X)
    IX = X0 + WT + 0.005
    cy, zc = 1.3, FL + 1.45
    a.box(IX, IX + 0.025, cy - 1.45, cy + 1.45, zc - 0.62, zc + 0.62, "SCH_Alu", 0.004)
    a.box(IX + 0.025, IX + 0.035, cy - 1.4, cy + 1.4, zc - 0.57, zc + 0.57, "SCH_Whiteboard", 0)
    a.box(IX, IX + 0.09, cy - 1.0, cy + 1.0, zc - 0.66, zc - 0.62, "SCH_Alu", 0.003)
    a.text("Matematika - Bab 3", IX + 0.037, cy - 0.35, zc + 0.35, 0.13, "SCH_Navy", "+X", 0.0)
    a.text("2x + 3 = 11", IX + 0.037, cy - 0.5, zc + 0.05, 0.16, "SCH_Navy", "+X", 0.0)
    a.text("x = 4", IX + 0.037, cy - 0.8, zc - 0.22, 0.16, "SCH_Red", "+X", 0.0)
    # Garuda + foto Presiden/Wapres di atas papan tulis
    a.box(IX, IX + 0.03, cy - 0.22, cy + 0.22, zc + 0.85, zc + 1.35, "SCH_Gold", 0.004)
    for dy in (-0.75, 0.75):
        a.box(IX, IX + 0.03, cy + dy - 0.2, cy + dy + 0.2, zc + 0.8, zc + 1.3, "SCH_Black", 0.004)
        a.box(IX + 0.03, IX + 0.036, cy + dy - 0.16, cy + dy + 0.16, zc + 0.84, zc + 1.26, "SCH_Paper", 0)
        a.box(IX + 0.036, IX + 0.04, cy + dy - 0.09, cy + dy + 0.09, zc + 0.86, zc + 1.12, "SCH_Navy", 0)
    # meja & kursi guru (guru di barat menghadap siswa +X)
    td = module(a.name + "_TeacherDesk", build_teacher_desk)
    a.link(td, (-3.35, 1.3, FL), -90)
    # 5 baris x 3 kolom meja ganda, siswa menghadap papan tulis (-X)
    dk = module(a.name + "_Desk2", build_desk2)
    for rx in (-1.75, -0.35, 1.05, 2.45, 3.85):
        for cyy in (-0.6, 1.3, 3.2):
            a.link(dk, (rx, cyy, FL), -90)
    # lemari kelas, papan kelas (gabus), slogan, jam, lampu TL
    a.box(3.65, 4.75, 4.1, 4.58, FL, FL + 1.9, "SCH_DoorWood", 0.01)
    a.box(4.185, 4.215, 4.08, 4.1, FL + 0.1, FL + 1.8, "SCH_Black", 0)
    IY = YB - WT - 0.005
    for bx in (-1.4, 1.4):
        a.box(bx - 0.5, bx + 0.5, IY - 0.03, IY, FL + 1.3, FL + 2.2, "SCH_Cork", 0.005)
        for k, (px, pz, mt) in enumerate(((-0.25, 1.95, "SCH_Paper"), (0.12, 1.98, "SCH_Yellow"),
                                         (-0.2, 1.55, "SCH_Pink"), (0.22, 1.58, "SCH_Paper"))):
            a.box(bx + px - 0.14, bx + px + 0.14, IY - 0.04, IY - 0.03, FL + pz - 0.17, FL + pz + 0.17, mt, 0)
    a.box(-4.2, 4.2, IY - 0.02, IY, FL + 2.72, FL + 3.12, "SCH_SignGreen", 0.004)
    a.text("JUJUR  .  DISIPLIN  .  SANTUN  .  BERPRESTASI", 0.0, IY - 0.022, FL + 2.92, 0.2,
           "SCH_Gold", "-Y", 0.0, max_w=8.0)
    a.cyl(X1 - WT - 0.01, 1.3, FL + 2.75, 0.17, 0.04, "SCH_White", 20, rot=(0, -90, 0))  # jam dinding
    wall_lamp(a, X1 - WT - 0.005, 0.3, FL + 2.8, "-X")
    wall_lamp(a, X1 - WT - 0.005, 3.3, FL + 2.8, "-X")
    wall_lamp(a, 1.0, YF + WT + 0.005, FL + 3.0, "+Y")
    a.cyl(-4.4, -1.6, FL, 0.16, 0.42, "SCH_Navy", 12)                   # tempat sampah kelas
    # bendera merah putih kecil di sudut kelas
    a.cyl(-4.55, 4.3, FL, 0.12, 0.05, "SCH_Black", 10)
    a.cyl(-4.55, 4.3, FL, 0.012, 1.9, "SCH_Gold", 6)
    a.box(-4.54, -4.53, 4.3, 4.75, FL + 1.6, FL + 1.85, "SCH_Red", 0)
    a.box(-4.54, -4.53, 4.3, 4.75, FL + 1.35, FL + 1.6, "SCH_White", 0)


def arch_col(a, x, y, top=None):
    top = top or FL + WALL_H - 0.02
    col = arch.column(f"{a.name}_Col{len(a.parts)}", 0.12, top - FL, a.coll, material("SCH_Plaster"),
                      loc=(x, y, FL), capital=True)
    a.add(col)
    a.box(x - 0.17, x + 0.17, y - 0.17, y + 0.17, FL, FL + 0.6, "SCH_Dado", 0.01)
    return col


def roof_front(a, x0, x1, y_wall, y_edge, z_wall=FL + WALL_H + 0.45, drop=0.65, t=0.1, beam_y=None):
    """Atap emper genteng miring dari dinding depan ke tepi teras + lisplang hijau."""
    z_edge = z_wall - drop
    pts = [(y_edge, z_edge), (y_wall, z_wall), (y_wall, z_wall + t), (y_edge, z_edge + t)]
    r = shapes.extrude_profile(f"{a.name}_Roof{len(a.parts)}", pts, x1 - x0, plane="YZ", coll=a.coll,
                               mat=material("SCH_Roof"), loc=((x0 + x1) / 2, 0, 0), bevel=0.01)
    a.add(r)
    a.box(x0, x1, y_edge - 0.04, y_edge + 0.02, z_edge - 0.18, z_edge + t + 0.04, "SCH_Trim", 0.006)
    # bubungan/nok di sisi dinding
    a.box(x0, x1, y_wall - 0.06, y_wall + 0.12, z_wall + t - 0.02, z_wall + t + 0.08, "SCH_Roof", 0.02)
    # balok penyangga di atas kolom: sisi atas mengikuti bidang bawah atap; kembalikan z dasar balok
    beam_y = y_edge + 0.45 if beam_y is None else beam_y
    z_top = z_edge + (beam_y - 0.1 - y_edge) / (y_wall - y_edge) * drop
    a.box(x0 + 0.05, x1 - 0.05, beam_y - 0.1, beam_y + 0.1, z_top - 0.16, z_top, "SCH_Plaster", 0.01)
    return z_top - 0.16


def pot(a, x, y, z, r, seed=7):
    a.cyl(x, y, z, r * 0.8, r * 1.2, "SCH_Concrete", 14, r_top=r)
    a.cyl(x, y, z + r * 1.15, r * 0.92, 0.03, "SCH_Soil", 14)
    bush(a, x, y, z + r * 1.5, r * 1.15, 5, seed, "SCH_Plant")


# =================================================================== aset: ruang guru
def ruang_guru(a):
    X0, X1 = -6.0, 6.0
    YF, YB = -1.6, 3.4
    TER = -3.4
    plinth(a, X0 - 0.1, X1 + 0.1, TER, YB + 0.1)
    front = win(1.6, 1.6) + win(3.9, 1.6) + door(6.0, 1.5, 2.2, leaves=2) + win(8.1, 1.6) + win(10.4, 1.6)
    wall_run(a, (X0, YF + WT / 2), (X1, YF + WT / 2), WALL_H, front, door_open=80)
    back = win(2.0, 1.4, 1.2, 1.2) + win(10.0, 1.4, 1.2, 1.2)
    wall_run(a, (X1, YB - WT / 2), (X0, YB - WT / 2), WALL_H, back)
    side = win(2.5, 1.3, 1.2, 1.1)
    wall_run(a, (X1 - WT / 2, YF + WT), (X1 - WT / 2, YB - WT), WALL_H, side)
    wall_run(a, (X0 + WT / 2, YB - WT), (X0 + WT / 2, YF + WT), WALL_H, side)
    steps(a, 0.0, TER - 0.9, 2.4)
    zb = roof_front(a, X0 - 0.2, X1 + 0.2, YF, TER - 0.3, beam_y=TER + 0.2)
    for cx in (-5.85, -2.0, 2.0, 5.85):
        arch_col(a, cx, TER + 0.2, zb)
    # papan nama besar di lisplang depan
    plate(a, "RUANG GURU", 0.0, TER - 0.38, 3.43, 3.2, 0.5, th=0.55)
    wall_lamp(a, -3.0, YF - 0.01, FL + 2.95)
    wall_lamp(a, 3.0, YF - 0.01, FL + 2.95)
    a.box(-4.6, -3.0, YF - 0.06, YF - 0.0, FL + 1.0, FL + 1.9, "SCH_Cork", 0.006)   # info di teras
    for px, mt in ((-4.3, "SCH_Paper"), (-3.75, "SCH_Yellow"), (-3.3, "SCH_Paper")):
        a.box(px - 0.18, px + 0.18, YF - 0.07, YF - 0.06, FL + 1.2, FL + 1.75, mt, 0)
    pot(a, -1.2, TER + 0.45, FL, 0.3, 3)
    pot(a, 1.2, TER + 0.45, FL, 0.3, 4)
    # interior: 2 klaster 4 meja guru, lemari arsip, lemari piala, meja tamu
    od = module(a.name + "_OfficeDesk", build_office_desk)
    for gx in (-3.6, 3.4):
        for dx, dy, r in ((-0.62, 0.6, 180), (0.62, 0.6, 180), (-0.62, -0.05, 0), (0.62, -0.05, 0)):
            a.link(od, (gx + dx, 0.55 + dy, FL), r)
    IY = YB - WT - 0.005
    for i in range(3):
        x = -1.5 + i * 0.95
        a.box(x - 0.45, x + 0.45, IY - 0.5, IY, FL, FL + 1.85, "SCH_Alu", 0.01)
        for k in range(4):
            a.box(x - 0.4, x + 0.4, IY - 0.505, IY - 0.5, FL + 0.12 + k * 0.43, FL + 0.48 + k * 0.43,
                  "SCH_White", 0)
    # lemari piala kaca (barat) dengan piala emas
    a.box(X0 + WT + 0.02, X0 + WT + 0.52, 1.45, 2.95, FL, FL + 0.8, "SCH_DoorWood", 0.01)
    a.box(X0 + WT + 0.02, X0 + WT + 0.52, 1.45, 2.95, FL + 0.8, FL + 2.0, "SCH_Glass", 0.004)
    for k, (yy, hh) in enumerate(((1.65, 0.45), (2.0, 0.6), (2.35, 0.4), (2.72, 0.5))):
        cx = X0 + WT + 0.27
        a.cyl(cx, yy, FL + 0.8, 0.07, 0.06, "SCH_Gold", 10)
        a.cyl(cx, yy, FL + 0.86, 0.02, hh * 0.45, "SCH_Gold", 8)
        a.cyl(cx, yy, FL + 0.86 + hh * 0.45, 0.04, hh * 0.4, "SCH_Gold", 12, r_top=0.11)
    # meja rapat kecil + kursi
    a.cyl(-0.1, 0.4, FL, 0.06, 0.72, "SCH_Black", 8)
    a.cyl(-0.1, 0.4, FL + 0.72, 0.55, 0.04, "SCH_Teak", 24)
    # papan visi misi + Garuda + foto di dinding belakang (muka dalam)
    a.box(1.1, 3.2, IY - 0.03, IY, FL + 1.1, FL + 2.1, "SCH_Whiteboard", 0.005)
    a.text("VISI & MISI", 2.15, IY - 0.035, FL + 1.92, 0.15, "SCH_Navy", "-Y", 0.002)
    for k in range(4):
        a.box(1.3, 3.0 - (k % 2) * 0.4, IY - 0.034, IY - 0.032, FL + 1.65 - k * 0.15, FL + 1.7 - k * 0.15,
              "SCH_Navy", 0)
    a.box(1.95, 2.35, IY - 0.03, IY, FL + 2.3, FL + 2.75, "SCH_Gold", 0.004)
    for dx in (1.35, 2.95):
        a.box(dx - 0.2, dx + 0.2, IY - 0.03, IY, FL + 2.25, FL + 2.75, "SCH_Black", 0.004)
        a.box(dx - 0.16, dx + 0.16, IY - 0.036, IY - 0.03, FL + 2.29, FL + 2.71, "SCH_Paper", 0)
    a.box(-5.4, 5.4, IY - 0.02, IY, FL + 2.85, FL + 2.88, "SCH_Trim", 0)
    wall_lamp(a, X1 - WT - 0.005, 1.0, FL + 3.0, "-X")
    wall_lamp(a, X0 + WT + 0.005, 0.0, FL + 3.0, "+X")
    a.cyl(5.3, 2.6, FL, 0.25, 0.1, "SCH_Blue", 14)             # dispenser galon
    a.box(5.08, 5.52, 2.38, 2.82, FL + 0.1, FL + 1.0, "SCH_White", 0.01)
    a.cyl(5.3, 2.6, FL + 1.0, 0.15, 0.45, "SCH_Blue", 14)


# =================================================================== aset: kantin
def kantin(a):
    X0, X1 = -6.0, 6.0
    YF, YB = -1.8, 2.2
    a.box(X0 - 0.05, X1 + 0.05, YF - 0.6, YB + 0.05, 0, 0.12, "SCH_Concrete", 0.01)
    a.box(X0, X1, YF - 0.55, YB, 0.12, 0.14, "SCH_Tile", 0.003)
    H = 2.75
    wall_run(a, (X1, YB - WT / 2), (X0, YB - WT / 2), H, [], z0=0.14)
    wall_run(a, (X1 - WT / 2, YF), (X1 - WT / 2, YB - WT), H, [], z0=0.14)
    wall_run(a, (X0 + WT / 2, YB - WT), (X0 + WT / 2, YF), H, [], z0=0.14)
    for px in (-2.0, 2.0):  # sekat antar kios (setengah tinggi)
        a.box(px - 0.06, px + 0.06, YF + 0.5, YB - WT, 0.14, 2.0, "SCH_Plaster", 0.01)
    # atap pelana genteng (bubungan sepanjang X) di atas kolom depan
    roof = arch.pitched_roof(f"{a.name}_Roof", YB - YF + 0.4, X1 - X0, 1.35, 0.45, a.coll,
                             material("SCH_Roof"), loc=(0, (YF + YB) / 2 - 0.1, 0.14 + H + 0.1))
    roof.rotation_euler = (0, 0, math.radians(90))
    a.add(roof)
    a.box(X0 - 0.5, X1 + 0.5, YF - 0.74, YF - 0.66, 0.14 + H - 0.1, 0.14 + H + 0.12, "SCH_Trim", 0.006)
    a.box(X0 - 0.5, X1 + 0.5, YB + 0.42, YB + 0.5, 0.14 + H - 0.1, 0.14 + H + 0.12, "SCH_Trim", 0.006)
    for cx in (X0 + 0.15, -2.0, 2.0, X1 - 0.15):
        a.box(cx - 0.1, cx + 0.1, YF - 0.5, YF - 0.3, 0.14, 0.14 + H + 0.05, "SCH_Trim", 0.008)
    plate(a, "KANTIN SEHAT", 0.0, YF - 0.78, 0.14 + H + 0.55, 3.6, 0.62, th=0.55,
          panel="SCH_White", ink="SCH_Trim")
    a.box(-0.06, 0.06, YF - 0.76, YF - 0.7, 0.14 + H + 0.1, 0.14 + H + 0.26, "SCH_Trim", 0)
    stalls = (("NASI UDUK", "SCH_Orange"), ("BAKSO & MIE", "SCH_Red"), ("ES & JUS", "SCH_Blue"))
    for i, (name, accent) in enumerate(stalls):
        cx = -4.0 + i * 4.0
        # meja saji + etalase kaca
        a.box(cx - 1.75, cx + 1.75, YF + 0.05, YF + 0.65, 0.14, 1.0, "SCH_Tile", 0.008)
        a.box(cx - 1.78, cx + 1.78, YF + 0.02, YF + 0.68, 1.0, 1.05, "SCH_Teak", 0.006)
        a.box(cx - 1.76, cx + 1.76, YF, YF + 0.04, 0.14, 0.32, accent, 0.004)
        a.box(cx - 1.3, cx - 0.1, YF + 0.12, YF + 0.6, 1.05, 1.45, "SCH_Glass", 0.004)
        for k in range(3):  # toples kerupuk
            a.cyl(cx + 0.25 + k * 0.38, YF + 0.35, 1.05, 0.13, 0.32, "SCH_Glass", 12)
            a.cyl(cx + 0.25 + k * 0.38, YF + 0.35, 1.37, 0.135, 0.04, accent, 12)
            a.cyl(cx + 0.25 + k * 0.38, YF + 0.35, 1.07, 0.11, 0.2, "SCH_Yellow", 10)
        # papan menu di dinding belakang + rak + panci/termos/cooler
        IY = YB - WT - 0.005
        a.box(cx - 0.8, cx + 0.8, IY - 0.03, IY, 1.55, 2.3, "SCH_SignGreen", 0.005)
        a.text(name, cx, IY - 0.035, 2.12, 0.2, "SCH_SignText", "-Y", 0.003, max_w=1.4)
        for k in range(3):
            a.box(cx - 0.65, cx + 0.65, IY - 0.034, IY - 0.032, 1.68 + k * 0.12, 1.71 + k * 0.12, "SCH_Gold", 0)
        a.box(cx - 1.6, cx + 1.6, IY - 0.45, IY, 0.14, 0.95, "SCH_Teak", 0.006)
        if i == 0:
            a.cyl(cx - 0.9, IY - 0.22, 0.95, 0.22, 0.35, "SCH_Alu", 18)
            a.cyl(cx + 0.2, IY - 0.22, 0.95, 0.16, 0.3, "SCH_Red", 16)
        elif i == 1:
            a.cyl(cx - 0.8, IY - 0.22, 0.95, 0.26, 0.4, "SCH_Alu", 18)
            a.cyl(cx + 0.4, IY - 0.22, 0.95, 0.2, 0.3, "SCH_Alu", 18)
            for k in range(4):
                a.cyl(cx + 1.1, IY - 0.22, 0.95 + k * 0.05, 0.1, 0.04, "SCH_White", 12)
        else:
            a.box(cx - 1.2, cx - 0.4, IY - 0.42, IY - 0.02, 0.95, 1.4, "SCH_Blue", 0.02)
            a.box(cx - 1.18, cx - 0.42, IY - 0.43, IY - 0.42, 1.0, 1.35, "SCH_White", 0)
            for k in range(5):
                a.cyl(cx + 0.1 + k * 0.2, IY - 0.2, 0.95, 0.05, 0.25, ("SCH_Orange", "SCH_GreenBin", "SCH_Red")[k % 3], 10)
        # lampu gantung per kios
        a.cyl(cx, YF + 1.2, 2.45, 0.008, 0.6, "SCH_Black", 6)
        a.cyl(cx, YF + 1.2, 2.3, 0.2, 0.15, "SCH_Trim", 16, r_top=0.05)
        blob(a, cx, YF + 1.2, 2.3, 0.07, (1, 1, 1), 1, "SCH_Lamp", 1, 0)
        # papan nama kios di lisplang dalam
        a.box(cx - 1.0, cx + 1.0, YF - 0.62, YF - 0.6, 2.45, 2.72, accent, 0.004)
        a.text(name, cx, YF - 0.625, 2.585, 0.16, "SCH_White", "-Y", 0.003, max_w=1.8)


# =================================================================== aset: gerbang
def gerbang(a):
    # pilar bata + kepala beton + lampu pilar
    for sx in (-1, 1):
        x = sx * 2.95
        a.box(x - 0.45, x + 0.45, -0.45, 0.45, 0, 3.4, "SCH_Brick", 0.01)
        a.box(x - 0.55, x + 0.55, -0.55, 0.55, 3.4, 3.58, "SCH_Concrete", 0.015)
        a.box(x - 0.5, x + 0.5, -0.5, 0.5, 0, 0.35, "SCH_Concrete", 0.012)
        a.cyl(x, 0, 3.58, 0.08, 0.35, "SCH_Iron", 10)
        a.box(x - 0.16, x + 0.16, -0.16, 0.16, 3.93, 4.33, "SCH_Iron", 0.008)
        a.box(x - 0.13, x + 0.13, -0.17, 0.17, 3.97, 4.29, "SCH_Lamp", 0.004)
        a.box(x - 0.13, x + 0.13, -0.17, 0.17, 3.97, 4.29, "SCH_Lamp", 0.004).rotation_euler = (0, 0, math.radians(90))
        a.cyl(x, 0, 4.33, 0.2, 0.12, "SCH_Iron", 10, r_top=0.02)
        # tembok sayap bata rendah + plakat
        w0, w1 = sorted((sx * 3.4, sx * 4.5))
        a.box(w0, w1, -0.2, 0.2, 0, 1.5, "SCH_Brick", 0.01)
        a.box(w0 - 0.03, w1 + 0.03, -0.24, 0.24, 1.5, 1.6, "SCH_Concrete", 0.01)
    plate(a, "NPSN 20261208", -3.95, -0.215, 0.95, 0.95, 0.4, th=0.28, panel="SCH_Navy", ink="SCH_Gold")
    plate(a, "Jl. Pendidikan 1", 3.95, -0.215, 0.95, 0.95, 0.4, th=0.28, panel="SCH_Navy", ink="SCH_Gold")
    # balok papan nama melintang (dua muka)
    s = arch.sign_panel(f"{a.name}_NameBoard", "SMP NEGERI 1 AGORA", 6.9, 0.85, a.coll,
                        material("SCH_SignGreen"), material("SCH_Gold"), loc=(0, 0, 4.05), depth=0.18,
                        text_height=0.5, margin=0.05)
    a.add(s)
    a.text("SELAMAT BELAJAR", 0, 0.095, 4.05, 0.38, "SCH_SignText", "+Y", 0.008, max_w=5.8)
    a.box(-3.5, 3.5, -0.12, 0.12, 3.58, 3.63, "SCH_Trim", 0.004)
    a.box(-3.5, 3.5, -0.12, 0.12, 4.47, 4.55, "SCH_Trim", 0.006)
    # emblem bintang-buku di atas papan
    a.cyl(0, 0, 4.55, 0.08, 0.06, "SCH_Trim", 10)
    emb = a.cyl(0, 0.0, 4.95, 0.36, 0.06, "SCH_Gold", 24, rot=(90, 0, 0))
    a.cyl(0, -0.05, 4.95, 0.28, 0.02, "SCH_Navy", 24, rot=(90, 0, 0))
    a.box(-0.16, 0.16, -0.076, -0.068, 4.85, 5.05, "SCH_White", 0)
    # daun gerbang besi (terbuka ke dalam, +Y)
    for sx in (-1, 1):
        hx = sx * 2.45
        for k in range(13):
            yy = 0.15 + k * 0.18
            a.box(hx - 0.02, hx + 0.02, yy - 0.015, yy + 0.015, 0.08, 1.75, "SCH_Iron", 0)
        for zz in (0.12, 0.95, 1.72):
            a.box(hx - 0.03, hx + 0.03, 0.1, 2.45, zz - 0.03, zz + 0.03, "SCH_Iron", 0.003)
        a.cyl(hx, 2.4, 0.0, 0.05, 0.1, "SCH_Rubber", 10)


def pagar(a):
    """Pagar depan 6 m: plint bata, pilar bata, jeruji besi hijau tua."""
    L = 6.0
    a.box(-L / 2, L / 2, -0.15, 0.15, 0, 0.5, "SCH_Brick", 0.008)
    a.box(-L / 2 - 0.02, L / 2 + 0.02, -0.18, 0.18, 0.5, 0.56, "SCH_Concrete", 0.008)
    for x in (-L / 2 + 0.2, 0, L / 2 - 0.2):
        a.box(x - 0.2, x + 0.2, -0.2, 0.2, 0, 1.9, "SCH_Brick", 0.008)
        a.box(x - 0.24, x + 0.24, -0.24, 0.24, 1.9, 2.0, "SCH_Concrete", 0.01)
    for seg in ((-L / 2 + 0.4, -0.2), (0.2, L / 2 - 0.4)):
        x0, x1 = seg
        for zz in (0.62, 1.7):
            a.box(x0, x1, -0.025, 0.025, zz - 0.025, zz + 0.025, "SCH_Iron", 0.003)
        n = int((x1 - x0) / 0.13)
        for i in range(n):
            x = x0 + (i + 0.5) * (x1 - x0) / n
            a.box(x - 0.012, x + 0.012, -0.012, 0.012, 0.56, 1.82, "SCH_Iron", 0)
            a.cyl(x, 0, 1.82, 0.025, 0.07, "SCH_Iron", 4, r_top=0.002)
    pot(a, -1.5, 0.45, 0, 0.22, 11)
    pot(a, 1.5, 0.45, 0, 0.22, 12)


def pos_satpam(a):
    X0, X1, Y0, Y1 = -1.2, 1.2, -1.0, 1.0
    a.box(X0 - 0.1, X1 + 0.1, Y0 - 0.1, Y1 + 0.1, 0, 0.2, "SCH_Concrete", 0.01)
    a.box(X0, X1, Y0, Y1, 0.18, 0.2, "SCH_Tile", 0.003)
    H = 2.6
    wall_run(a, (X0, Y0 + WT / 2), (X1, Y0 + WT / 2), H,
             [dict(x=1.2, width=1.7, height=1.0, sill=1.0, kind="window")], z0=0.2)
    wall_run(a, (X1 - WT / 2, Y0 + WT), (X1 - WT / 2, Y1 - WT), H, door(0.8, 0.85, 2.05, transom=False), z0=0.2)
    wall_run(a, (X1, Y1 - WT / 2), (X0, Y1 - WT / 2), H,
             [dict(x=1.2, width=1.0, height=0.8, sill=1.2, kind="window")], z0=0.2)
    wall_run(a, (X0 + WT / 2, Y1 - WT), (X0 + WT / 2, Y0 + WT), H,
             [dict(x=0.8, width=0.9, height=0.9, sill=1.1, kind="window")], z0=0.2)
    roof = arch.flat_roof(f"{a.name}_Roof", X1 - X0 + 0.7, Y1 - Y0 + 0.7, a.coll, material("SCH_Concrete"),
                          loc=(0, 0, 0.2 + H + 0.1), thickness=0.15, parapet=0.35)
    a.add(roof)
    plate(a, "POS SATPAM", 0, Y0 - 0.37, 0.2 + H + 0.42, 2.0, 0.36, th=0.58, panel="SCH_Navy")
    a.box(X0 + 0.1, X1 - 0.1, Y0 + WT, Y0 + 0.55, 0.2, 0.95, "SCH_Teak", 0.008)   # meja jaga
    a.box(X0 + 0.1, X1 - 0.1, Y0 - 0.25, Y0, 1.18, 1.22, "SCH_Teak", 0.006)       # ambang loket
    a.box(-0.5, -0.1, Y0 + 0.3, Y0 + 0.5, 0.95, 1.0, "SCH_Paper", 0)              # buku tamu
    a.box(0.1, 0.45, Y0 + 0.75, Y0 + 1.05, 0.2, 0.65, "SCH_Navy", 0.01)          # kursi
    wall_lamp(a, 0.0, Y0 - 0.01, 0.2 + H - 0.2)
    a.box(X1 + 0.01, X1 + 0.12, -0.7, -0.5, 2.35, 2.5, "SCH_White", 0.01)          # CCTV
    a.cyl(X1 + 0.12, -0.6, 2.42, 0.04, 0.12, "SCH_Black", 10, rot=(0, 90, 0))


# =================================================================== aset: lanskap & props
def tiang_bendera(a):
    a.box(-1.5, 1.5, -1.5, 1.5, 0, 0.2, "SCH_Concrete", 0.015)
    a.box(-1.1, 1.1, -1.1, 1.1, 0.2, 0.4, "SCH_Tile", 0.01)
    a.box(-0.7, 0.7, -0.7, 0.7, 0.4, 0.65, "SCH_Concrete", 0.01)
    a.box(-0.72, 0.72, -0.72, 0.72, 0.65, 0.68, "SCH_Tile", 0.004)
    a.cyl(0, 0, 0.68, 0.09, 0.4, "SCH_White", 16)
    a.cyl(0, 0, 1.08, 0.065, 7.7, "SCH_White", 16, r_top=0.045)
    a.cyl(0, 0, 8.78, 0.025, 0.05, "SCH_Gold", 8)
    blob(a, 0, 0, 8.88, 0.08, (1, 1, 1), 2, "SCH_Gold", 2, 0)
    # tali bendera
    a.cyl(0.08, 0, 1.3, 0.006, 7.4, "SCH_White", 4)
    a.box(0.05, 0.11, -0.02, 0.02, 1.3, 1.36, "SCH_Alu", 0)
    # bendera merah putih berkibar (grid bergelombang + tebal)
    flag(a, 0.07, 8.55, 1.8, 1.2)
    # pagar rantai rendah sekeliling
    for sx, sy in ((-1.35, -1.35), (1.35, -1.35), (-1.35, 1.35), (1.35, 1.35)):
        a.cyl(sx, sy, 0.2, 0.04, 0.5, "SCH_White", 8)
        blob(a, sx, sy, 0.72, 0.05, (1, 1, 1), 1, "SCH_Red", 1, 0)
    # plakat di depan
    plate(a, "SANG MERAH PUTIH", 0, -1.11, 0.3, 1.5, 0.16, th=0.6, panel="SCH_Navy", ink="SCH_Gold")


def flag(a, x0, ztop, w, h, nx=16, nz=6):
    for half, mat in ((0, "SCH_Red"), (1, "SCH_White")):
        bm = bmesh.new()
        grid = []
        for j in range(nz + 1):
            row = []
            for i in range(nx + 1):
                u = i / nx
                x = x0 + u * w
                z = ztop - half * h / 2 - (j / nz) * h / 2
                y = math.sin(u * math.pi * 2.2) * 0.09 * u
                row.append(bm.verts.new((x, y, z)))
            grid.append(row)
        for j in range(nz):
            for i in range(nx):
                bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
        o = core.mesh_object(f"{a.name}_Flag{half}", bm, a.coll, material(mat))
        sol = o.modifiers.new("Solid", "SOLIDIFY")
        sol.thickness = 0.012
        for p in o.data.polygons:
            p.use_smooth = True
        a.add(o)


def pohon_ketapang(a, seed=5):
    """Ketapang: batang lurus, tajuk bertingkat mendatar (siluet pagoda khas halaman sekolah)."""
    import random
    rng = random.Random(seed)
    a.cyl(0, 0, 0, 0.22, 5.0, "SCH_Bark", 10, r_top=0.08)
    a.cyl(0, 0, 0, 0.34, 0.3, "SCH_Bark", 10, r_top=0.22)
    # (tinggi, jari-jari tajuk, tebal) -- tingkat bawah paling lebar, ada celah antar tingkat
    tiers = ((2.55, 2.7, 0.42), (3.35, 2.15, 0.4), (4.1, 1.55, 0.38), (4.8, 0.9, 0.36))
    for t, (z, rad, th) in enumerate(tiers):
        n = 7 if rad > 2 else (5 if rad > 1.2 else 3)
        for k in range(n):
            ang = k / n * math.tau + t * 0.7 + rng.uniform(-0.2, 0.2)
            dist = rad * 0.62
            bx, by = math.cos(ang) * dist, math.sin(ang) * dist
            br = a.cyl(0, 0, z - 0.12, 0.045, dist, "SCH_Bark", 5, r_top=0.02)
            br.rotation_euler = (0, math.radians(84), ang)
            r = rad * 0.46
            blob(a, bx, by, z, r, (1.0, 1.0, th / r), seed * 10 + t * 7 + k, "SCH_Leaf", 2, 0.16)
        blob(a, 0, 0, z + 0.04, rad * 0.5, (1, 1, th / (rad * 0.5)), seed + t, "SCH_Leaf", 2, 0.12)
    # bangku melingkar (oktagon) di bawah pohon
    for k in range(8):
        ang = k / 8 * math.tau
        r = 0.95
        seg = a.box(-0.36, 0.36, -0.2, 0.2, 0.42, 0.46, "SCH_Teak", 0.006)
        seg.location = (math.cos(ang) * r, math.sin(ang) * r, 0.44)
        seg.rotation_euler = (0, 0, ang + math.pi / 2)
        leg = a.box(-0.06, 0.06, -0.16, 0.16, 0.0, 0.42, "SCH_Concrete", 0.006)
        leg.location = (math.cos(ang + math.pi / 8) * r, math.sin(ang + math.pi / 8) * r, 0.21)
        leg.rotation_euler = (0, 0, ang + math.pi / 8 + math.pi / 2)


def lampu_taman(a):
    a.cyl(0, 0, 0, 0.16, 0.12, "SCH_Concrete", 12)
    a.cyl(0, 0, 0.12, 0.09, 0.35, "SCH_Iron", 10, r_top=0.06)
    a.cyl(0, 0, 0.47, 0.045, 2.75, "SCH_Iron", 10, r_top=0.035)
    a.cyl(0, 0, 3.2, 0.07, 0.05, "SCH_Iron", 10)
    a.box(-0.13, 0.13, -0.13, 0.13, 3.25, 3.27, "SCH_Iron", 0.004)
    a.box(-0.11, 0.11, -0.11, 0.11, 3.27, 3.6, "SCH_Lamp", 0.004)
    for sx in (-0.115, 0.115):
        for sy in (-0.115, 0.115):
            a.box(sx - 0.012, sx + 0.012, sy - 0.012, sy + 0.012, 3.27, 3.6, "SCH_Iron", 0)
    a.cyl(0, 0, 3.6, 0.19, 0.14, "SCH_Iron", 4, r_top=0.02).rotation_euler = (0, 0, math.radians(45))


def bangku_taman(a):
    for x in (-0.75, 0.75):
        a.box(x - 0.06, x + 0.06, -0.24, 0.22, 0, 0.42, "SCH_Concrete", 0.01)
        a.box(x - 0.05, x + 0.05, 0.16, 0.24, 0.42, 0.82, "SCH_Concrete", 0.008)
    for k in range(3):
        y = -0.2 + k * 0.14
        a.box(-0.9, 0.9, y - 0.06, y + 0.06, 0.42, 0.46, "SCH_Teak", 0.006)
    for k in range(2):
        z = 0.58 + k * 0.17
        a.box(-0.9, 0.9, 0.2, 0.24, z - 0.06, z + 0.06, "SCH_Teak", 0.006)


def mading(a):
    for x in (-1.15, 1.15):
        a.box(x - 0.06, x + 0.06, -0.06, 0.06, 0, 2.15, "SCH_Trim", 0.008)
        a.box(x - 0.15, x + 0.15, -0.25, 0.25, 0, 0.08, "SCH_Concrete", 0.008)
    a.box(-1.12, 1.12, -0.05, 0.03, 0.75, 1.85, "SCH_Trim", 0.008)
    a.box(-1.05, 1.05, -0.06, -0.05, 0.82, 1.78, "SCH_Cork", 0)
    papers = ((-0.8, 1.55, "SCH_Paper"), (-0.35, 1.6, "SCH_Yellow"), (0.15, 1.55, "SCH_Paper"),
              (0.65, 1.6, "SCH_Pink"), (-0.7, 1.1, "SCH_Blue"), (-0.2, 1.12, "SCH_Paper"),
              (0.3, 1.08, "SCH_GreenBin"), (0.78, 1.12, "SCH_Paper"))
    for px, pz, mt in papers:
        a.box(px - 0.19, px + 0.19, -0.067, -0.06, pz - 0.18, pz + 0.18, mt, 0)
    a.box(-1.08, 1.08, -0.09, -0.07, 0.8, 1.8, "SCH_Glass", 0)
    plate(a, "MADING SEKOLAH", 0, -0.08, 2.0, 2.3, 0.3, th=0.6)
    # atap kecil genteng
    for side in (-1, 1):
        r = a.box(-1.35, 1.35, -0.21, 0.21, -0.025, 0.025, "SCH_Roof", 0.006)
        r.location = (0, side * 0.185, 2.27)
        r.rotation_euler = (math.radians(-side * 25), 0, 0)


def wastafel(a):
    a.box(-1.0, 1.0, -0.3, 0.3, 0, 0.8, "SCH_Tile", 0.01)
    a.box(-1.02, 1.02, -0.32, 0.32, 0.8, 0.86, "SCH_Concrete", 0.008)
    a.box(-0.92, 0.92, -0.25, 0.2, 0.7, 0.861, "SCH_Alu", 0.004)
    a.box(-1.0, 1.0, 0.25, 0.32, 0.86, 1.35, "SCH_Tile", 0.006)
    for x in (-0.6, 0.0, 0.6):
        a.cyl(x, 0.22, 1.05, 0.02, 0.1, "SCH_Alu", 8, rot=(90, 0, 0))
        a.cyl(x, 0.12, 0.98, 0.015, 0.08, "SCH_Alu", 8)
    a.box(0.82, 0.92, 0.12, 0.24, 0.86, 1.0, "SCH_Pink", 0.006)
    for x in (-0.95, 0.95):
        a.box(x - 0.04, x + 0.04, 0.24, 0.32, 1.35, 2.0, "SCH_Trim", 0.004)
    plate(a, "CUCI TANGAN PAKAI SABUN", 0, 0.25, 1.75, 1.9, 0.3, th=0.5, panel="SCH_Blue")


def tempat_sampah(a):
    a.box(-0.65, 0.65, -0.04, 0.04, 0, 0.06, "SCH_Iron", 0.003)
    for i, (mat, lab) in enumerate((("SCH_GreenBin", "ORGANIK"), ("SCH_Yellow", "ANORGANIK"), ("SCH_Red", "B3"))):
        x = -0.43 + i * 0.43
        a.cyl(x, 0, 0.06, 0.18, 0.78, mat, 16, r_top=0.2)
        a.cyl(x, 0, 0.84, 0.215, 0.06, mat, 16)
        a.box(x - 0.13, x + 0.13, -0.215, -0.2, 0.5, 0.6, "SCH_White", 0.003)
        a.text(lab, x, -0.2165, 0.55, 0.05, mat, "-Y", 0.0, max_w=0.22)
    a.box(-0.65, 0.65, 0.18, 0.22, 0, 1.02, "SCH_Iron", 0.004)
    a.box(-0.62, 0.62, 0.17, 0.18, 0.93, 1.02, "SCH_Trim", 0)


def ring_basket(a):
    a.box(-0.3, 0.3, 0.4, 1.0, 0, 0.15, "SCH_Concrete", 0.01)
    a.cyl(0, 0.7, 0.15, 0.08, 2.95, "SCH_Navy", 12)
    a.box(-0.05, 0.05, -0.05, 0.75, 2.9, 3.0, "SCH_Navy", 0.006)
    a.box(-0.9, 0.9, -0.08, -0.05, 2.6, 3.65, "SCH_White", 0.008)
    for (x0, x1, z0, z1) in ((-0.3, 0.3, 2.85, 2.89), (-0.3, 0.3, 3.25, 3.29), (-0.3, -0.26, 2.85, 3.29),
                             (0.26, 0.3, 2.85, 3.29)):
        a.box(x0, x1, -0.085, -0.08, z0, z1, "SCH_Red", 0)
    ring = a.add(shapes.torus(f"{a.name}_Rim", 0.23, 0.012, a.coll, material("SCH_Orange"),
                              loc=(0, -0.36, 2.86), seg=24, ring=6))
    a.cyl(0, -0.36, 2.48, 0.15, 0.38, "SCH_White", 12, r_top=0.22).modifiers.new("W", "WIREFRAME").thickness = 0.008
    a.box(-0.04, 0.04, -0.15, -0.05, 2.82, 2.88, "SCH_Orange", 0)


def meja_kantin(a):
    a.box(-1.1, 1.1, -0.4, 0.4, 0.72, 0.76, "SCH_Teak", 0.008)
    for x in (-0.95, 0.95):
        a.box(x - 0.04, x + 0.04, -0.3, 0.3, 0, 0.72, "SCH_Iron", 0.004)
        for y in (-0.62, 0.62):
            a.box(x - 0.035, x + 0.035, y - 0.1, y + 0.1, 0, 0.43, "SCH_Iron", 0.003)
    a.box(-0.95, 0.95, -0.03, 0.03, 0.15, 0.2, "SCH_Iron", 0)
    for y in (-0.62, 0.62):
        a.box(-1.1, 1.1, y - 0.14, y + 0.14, 0.43, 0.47, "SCH_Teak", 0.006)
    # piring & gelas di meja
    for x, y in ((-0.6, -0.2), (0.1, 0.2), (0.7, -0.18)):
        a.cyl(x, y, 0.76, 0.11, 0.015, "SCH_White", 16)
        a.cyl(x + 0.18, y + 0.05, 0.76, 0.035, 0.11, "SCH_Glass", 10)
    a.cyl(-0.1, -0.2, 0.76, 0.05, 0.15, "SCH_Red", 10)  # botol kecap/saus


def pot_tanaman(a):
    a.cyl(0, 0, 0, 0.3, 0.55, "SCH_Concrete", 16, r_top=0.4)
    a.cyl(0, 0, 0.55, 0.43, 0.06, "SCH_Concrete", 16)
    a.cyl(0, 0, 0.56, 0.38, 0.04, "SCH_Soil", 16)
    bush(a, 0, 0, 0.8, 0.42, 6, 21, "SCH_Plant")


def tube(a, p0, p1, r, mat, verts=6):
    """Silinder di antara dua titik (rangka sepeda, pipa)."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    o = a.cyl(p0.x, p0.y, p0.z, r, d.length, mat, verts)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    return o


def sepeda(a, x, y, color, rot=0.0):
    """Sepeda sederhana (roda torus, rangka berlian), menghadap +X lokal, roda menapak z=0."""
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))

    def T(px, pz, py=0.0):
        return (x + px * c - py * s, y + px * s + py * c, pz)
    R = 0.33
    for wx in (-0.52, 0.52):
        w = a.add(shapes.torus(f"{a.name}_Wheel{len(a.parts)}", R - 0.02, 0.022, a.coll, material("SCH_Rubber"),
                               loc=T(wx, R), seg=18, ring=5))
        w.rotation_euler = (math.radians(90), 0, math.radians(rot))
        tube(a, T(wx, R - 0.3), T(wx, R + 0.3), 0.006, "SCH_Alu", 4)
    bb, seat, head = (0.0, 0.3), (-0.12, 0.82), (0.42, 0.85)
    tube(a, T(-0.52, R), T(*bb), 0.018, color)
    tube(a, T(-0.52, R), T(*seat), 0.016, color)
    tube(a, T(*bb), T(*seat), 0.02, color)
    tube(a, T(*bb), T(*head), 0.022, color)
    tube(a, T(*seat), T(*head), 0.02, color)
    tube(a, T(*head), T(0.52, R), 0.018, color)
    tube(a, T(0.42, 0.85), T(0.38, 1.0), 0.016, "SCH_Black")
    tube(a, T(0.38, 1.0, -0.26), T(0.38, 1.0, 0.26), 0.014, "SCH_Black")
    tube(a, T(-0.12, 0.82), T(-0.14, 0.92), 0.014, "SCH_Black")
    sb = a.box(-0.12, 0.12, -0.06, 0.06, 0.9, 0.95, "SCH_Black", 0.01)
    sb.location = T(-0.15, 0.925)
    sb.rotation_euler = (0, 0, math.radians(rot))


def parkir_sepeda(a):
    """Parkir sepeda beratap seng hijau + 4 sepeda siswa (menghadap -Y = jalur masuk)."""
    a.box(-2.6, 2.6, -1.2, 1.2, 0, 0.08, "SCH_Concrete", 0.01)
    for x in (-2.45, 2.45):
        for y in (-1.05, 1.05):
            a.box(x - 0.05, x + 0.05, y - 0.05, y + 0.05, 0.08, 2.17 if y > 0 else 2.43, "SCH_Trim", 0.006)
    roof = a.box(-2.7, 2.7, -1.35, 1.35, -0.03, 0.03, "SCH_Alu", 0.004)
    roof.location = (0, 0, 2.33)
    roof.rotation_euler = (math.radians(-7), 0, 0)
    for k in range(10):
        rr = a.box(-0.025, 0.025, -1.36, 1.36, 0.03, 0.06, "SCH_Trim", 0)
        rr.location = (-2.5 + k * 5.0 / 9, 0, 2.33)
        rr.rotation_euler = (math.radians(-7), 0, 0)
    a.box(-2.4, 2.4, 0.85, 0.9, 0.08, 0.6, "SCH_Iron", 0.003)  # rel parkir
    for i, col in enumerate(("SCH_Red", "SCH_Blue", "SCH_GreenBin", "SCH_Navy")):
        sepeda(a, -1.8 + i * 1.2, 0.2, col, 90)
    plate(a, "PARKIR SEPEDA", 0, -1.42, 2.05, 1.8, 0.28, th=0.55, panel="SCH_Navy")


def bedeng_tanaman(a):
    """Bedeng 'Apotek Hidup': tepi bata, tanah, deret tanaman obat, papan nama di tiang."""
    a.box(-1.5, 1.5, -0.6, 0.6, 0, 0.42, "SCH_Brick", 0.008)
    a.box(-1.42, 1.42, -0.52, 0.52, 0.42, 0.44, "SCH_Soil", 0)
    import random
    rng = random.Random(9)
    for row, mat in ((-0.27, "SCH_Plant"), (0.0, "SCH_Leaf"), (0.27, "SCH_Plant")):
        for k in range(5):
            x = -1.15 + k * 0.575
            blob(a, x, row, 0.5, rng.uniform(0.14, 0.2), (1, 1, 0.9), rng.randint(0, 999), mat, 1, 0.2)
    a.box(-0.03, 0.03, -0.62, -0.56, 0.0, 0.95, "SCH_DoorWood", 0)
    plate(a, "APOTEK HIDUP", 0, -0.64, 0.82, 0.8, 0.22, th=0.5, panel="SCH_SignGreen")


BUILDERS = {
    "ruang-kelas": ruang_kelas,
    "ruang-guru": ruang_guru,
    "kantin": kantin,
    "gerbang": gerbang,
    "pagar": pagar,
    "pos-satpam": pos_satpam,
    "tiang-bendera": tiang_bendera,
    "pohon-ketapang": pohon_ketapang,
    "lampu-taman": lampu_taman,
    "bangku-taman": bangku_taman,
    "mading": mading,
    "wastafel": wastafel,
    "tempat-sampah": tempat_sampah,
    "ring-basket": ring_basket,
    "meja-kantin": meja_kantin,
    "pot-tanaman": pot_tanaman,
    "parkir-sepeda": parkir_sepeda,
    "bedeng-tanaman": bedeng_tanaman,
}
