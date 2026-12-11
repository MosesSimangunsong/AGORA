"""Builder aset modular map city (Blender bpy, prosedural, tanpa Meshy).

Konvensi lokal Blender: X kanan, depan aset menghadap -Y (= glTF/Three +Z), Z atas, dasar z=0.
Tiap builder menerima Asset (kit.Asset) dan mengisi parts; export_raw.py melakukan finalize+ekspor.
Struktur memakai bkit.arch (wall, glass_pane, door_leaf, column, flat_roof, pitched_roof,
stair_straight, sign_panel); gedung tinggi memakai tekstur fasad tileable (kaca tirai / jendela
apartemen) + sirip/balkon geometri supaya hemat segitiga; furnitur jalan & kendaraan memakai shapes + kit.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from kit import Asset, arch, core, material, module, shapes

FLOOR_H = 3.5      # tinggi lantai ruko/kolonial
WT = 0.2


# =================================================================== helper umum
def plate(a, text, x, y, z, w, h, facing="-Y", panel="CTY_SignGreen", ink="CTY_SignText", th=0.5,
          depth=0.03, both=False):
    """Papan nama + teks timbul (arch.sign_panel). facing = arah muka teks."""
    rot = {"-Y": 0, "+X": 90, "+Y": 180, "-X": -90}[facing]
    s = arch.sign_panel(f"{a.name}_Sign{len(a.parts)}", text, w, h, a.coll, material(panel),
                        material(ink), loc=(x, y, z), rot=(0, 0, rot), depth=depth, text_height=th,
                        both_sides=both)
    a.add(s)
    return s


def blob(a, x, y, z, r, scale=(1, 1, 1), seed=0, mat="CTY_Leaf", subdiv=2, rough=0.18):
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


def bush(a, x, y, z, r, n=4, seed=1, mat="CTY_Plant"):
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


def prism(a, pts, x0, x1, mat, bevel=0.0):
    """Ekstrusi profil (y, z) sepanjang X dari x0 ke x1."""
    o = shapes.extrude_profile(f"{a.name}_P{len(a.parts)}", pts, x1 - x0, plane="YZ", coll=a.coll,
                               mat=material(mat), loc=((x0 + x1) / 2, 0, 0), bevel=bevel)
    return a.add(o)


def pyramid(a, cx, cy, z0, w, d, h, mat, top_w=0.0, top_d=0.0):
    """Limas/limas terpancung (atap joglo, puncak tugu)."""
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


def window(a, x, y, z0, w, h, glass="CTY_GlassDark", frame="CTY_Trim", hood=True, mull=True, sill=True,
           facing=-1):
    """Jendela fasad datar di muka y (facing -1 = muka -Y): kaca + kusen menonjol + tritisan beton."""
    s = facing
    gy = sorted((y + s * 0.004, y + s * 0.012))
    a.box(x - w / 2, x + w / 2, gy[0], gy[1], z0, z0 + h, glass, 0)
    f = 0.06
    y0, y1 = sorted((y, y + s * 0.06))
    a.box(x - w / 2 - f, x - w / 2, y0, y1, z0, z0 + h, frame, 0)
    a.box(x + w / 2, x + w / 2 + f, y0, y1, z0, z0 + h, frame, 0)
    a.box(x - w / 2 - f, x + w / 2 + f, y0, y1, z0 + h, z0 + h + f, frame, 0)
    if mull:
        a.box(x - 0.02, x + 0.02, y0, y1, z0, z0 + h, frame, 0)
        a.box(x - w / 2, x + w / 2, y0, y1, z0 + h * 0.68, z0 + h * 0.68 + 0.04, frame, 0)
    if sill:
        ys = sorted((y, y + s * 0.12))
        a.box(x - w / 2 - 0.1, x + w / 2 + 0.1, ys[0], ys[1], z0 - 0.07, z0, "CTY_Concrete", 0.005)
    if hood:
        ys = sorted((y, y + s * 0.45))
        a.box(x - w / 2 - 0.2, x + w / 2 + 0.2, ys[0], ys[1], z0 + h + 0.16, z0 + h + 0.24, "CTY_Concrete", 0.008)


def ac_unit(a, x, y, z, facing=-1):
    ys = sorted((y, y + facing * 0.28))
    a.box(x - 0.38, x + 0.38, ys[0], ys[1], z, z + 0.55, "CTY_White", 0.01)
    a.cyl(x + 0.1, y + facing * 0.285, z + 0.27, 0.19, 0.01, "CTY_Charcoal", 14, rot=(90, 0, 0))


def toren(a, x, y, z, mat="CTY_Orange"):
    """Tangki air 'toren' di atap (khas Indonesia) di atas dudukan besi."""
    for sx in (-0.35, 0.35):
        for sy in (-0.35, 0.35):
            a.box(x + sx - 0.03, x + sx + 0.03, y + sy - 0.03, y + sy + 0.03, z, z + 0.8, "CTY_Steel", 0)
    a.box(x - 0.45, x + 0.45, y - 0.45, y + 0.45, z + 0.8, z + 0.86, "CTY_Steel", 0.004)
    a.cyl(x, y, z + 0.86, 0.5, 1.0, mat, 16)
    a.cyl(x, y, z + 1.86, 0.5, 0.12, mat, 16, r_top=0.2)


# =================================================================== ruko (shophouse)
def ruko(a, wall="CTY_PlasterCream", awning="CTY_AwningRed", name="TOKO", floors=3, shutter=False,
         sign_panel="CTY_Navy", sign_ink="CTY_SignText", year="1978", seed=1, tank="CTY_Orange"):
    """Ruko 5 x 7 m (2-4 lantai): toko kaca/rolling door di lantai dasar, kanopi, papan nama,
    jendela berkusen + tritisan di lantai atas, balkon besi, AC outdoor, parapet bermahkota, toren."""
    X0, X1 = -2.5, 2.5
    YF, YB = -2.9, 4.1               # muka depan lantai atas / belakang
    G = 3.8                           # tinggi lantai dasar
    top = G + (floors - 1) * FLOOR_H
    rng = random.Random(seed)
    # badan atas (lantai 2..n)
    a.box(X0, X1, YF, YB, G, top, wall, 0.01)
    # lantai dasar: dinding belakang & samping, muka toko mundur 0,35 m
    a.box(X0, X1, YF + 0.35, YB, 0, G, wall, 0.01)
    for sx in (X0, X1 - 0.3):
        a.box(sx, sx + 0.3, YF, YF + 0.4, 0, G, wall, 0.008)              # pilar depan
    a.box(X0, X1, YF - 0.04, YF + 0.35, G - 0.35, G, wall, 0.008)         # balok atas toko
    yt = YF + 0.34
    if shutter:
        # rolling door setengah terbuka + kaca toko di bawahnya
        a.box(X0 + 0.3, X1 - 0.3, yt - 0.01, yt, 0.05, G - 0.35, "CTY_ShopGlass", 0)
        a.box(X0 + 0.32, X1 - 0.32, yt - 0.06, yt - 0.01, 1.9, G - 0.35, "CTY_Shutter", 0.004)
        a.box(X0 + 0.32, X1 - 0.32, yt - 0.08, yt - 0.05, 1.86, 1.92, "CTY_Steel", 0.003)
    else:
        a.box(X0 + 0.3, X1 - 0.3, yt - 0.01, yt, 0.05, G - 0.35, "CTY_ShopGlass", 0)
        for fx in (-1.2, 0.0, 1.2):
            a.box(fx - 0.03, fx + 0.03, yt - 0.06, yt - 0.01, 0.05, G - 0.35, "CTY_Charcoal", 0)
        a.box(X0 + 0.3, X1 - 0.3, yt - 0.06, yt - 0.01, 2.55, 2.6, "CTY_Charcoal", 0)
        # pintu kaca terbuka + rak barang terlihat
        a.box(-0.55, 0.55, yt - 0.02, yt - 0.005, 0.05, 2.45, "CTY_GlassDark", 0)
    for k in range(3):  # rak/etalase di balik kaca (siluet barang)
        a.box(X0 + 0.5 + k * 1.4, X0 + 1.4 + k * 1.4, yt + 0.05, yt + 0.5, 0.0, 1.1 + 0.2 * (k % 2),
              rng.choice(("CTY_Red", "CTY_Yellow", "CTY_Paper", "CTY_Green")), 0.004)
    a.box(X0, X1, YF - 0.06, yt, 0.0, 0.08, "CTY_Concrete", 0.004)         # ambang/teras toko
    # kanopi (awning) miring + lisplang
    k = a.box(X0 - 0.05, X1 + 0.05, -0.65, 0.65, -0.03, 0.03, awning, 0.004)
    k.location = (0, YF - 0.7, G - 0.68)
    k.rotation_euler = (math.radians(12), 0, 0)
    a.box(X0 - 0.05, X1 + 0.05, YF - 1.33, YF - 1.27, G - 0.92, G - 0.7, awning, 0.003)
    for sx in (X0 + 0.15, X1 - 0.15):  # rangka penyangga kanopi
        tube(a, (sx, YF - 0.02, G - 0.2), (sx, YF - 1.25, G - 0.8), 0.02, "CTY_Charcoal", 5)
    # papan nama toko di atas kanopi
    plate(a, name, 0, YF - 0.06, G + 0.45, 4.6, 0.7, panel=sign_panel, ink=sign_ink, th=0.55, depth=0.08)
    # lantai atas: lis lantai, jendela, balkon, AC
    for f in range(1, floors):
        z = G + (f - 1) * FLOOR_H
        a.box(X0, X1, YF - 0.12, YF, z - 0.05, z + 0.12, "CTY_Trim", 0.006)
        if f == 2 and floors >= 3:
            # balkon besi dengan pintu kaca
            a.box(X0 + 0.4, X1 - 0.4, YF - 0.9, YF, z + 0.05, z + 0.2, "CTY_Concrete", 0.008)
            a.box(X0 + 0.4, X1 - 0.4, YF - 0.9, YF - 0.86, z + 1.1, z + 1.15, "CTY_Charcoal", 0)
            for i in range(17):
                px = X0 + 0.45 + i * (X1 - X0 - 0.9) / 16
                a.box(px - 0.012, px + 0.012, YF - 0.89, YF - 0.87, z + 0.2, z + 1.1, "CTY_Charcoal", 0)
            for sx in (-1, 1):
                a.box(sx * 2.1 - 0.02 * sx, sx * 2.1, YF - 0.9, YF, z + 0.2, z + 1.15, "CTY_Charcoal", 0)
            window(a, -1.0, YF, z + 0.25, 1.2, 2.3, hood=False, sill=False)
            window(a, 1.0, YF, z + 0.25, 1.2, 2.3, hood=False, sill=False)
            a.box(X0 + 0.3, X1 - 0.3, YF - 1.0, YF, z + 2.9, z + 2.98, "CTY_Concrete", 0.006)
        else:
            window(a, -1.15, YF, z + 1.0, 1.3, 1.5)
            window(a, 1.15, YF, z + 1.0, 1.3, 1.5)
            if f >= 2 and rng.random() > 0.3:   # di bawah ambang jendela, tidak menutupi papan nama
                ac_unit(a, rng.choice((-1.15, 1.15)), YF, z + 0.15)
    # parapet depan bermahkota + tahun berdiri
    a.box(X0, X1, YF - 0.1, YF + 0.15, top, top + 0.9, wall, 0.01)
    a.box(X0 - 0.03, X1 + 0.03, YF - 0.16, YF + 0.15, top - 0.1, top + 0.02, "CTY_Trim", 0.006)
    a.box(-0.9, 0.9, YF - 0.1, YF + 0.15, top + 0.9, top + 1.45, wall, 0.01)
    a.box(-1.0, 1.0, YF - 0.16, YF + 0.15, top + 1.42, top + 1.52, "CTY_Trim", 0.006)
    a.text(year, 0, YF - 0.105, top + 1.12, 0.3, "CTY_Trim", "-Y", 0.012)
    # atap datar + toren + parapet samping/belakang
    a.box(X0, X1, YF + 0.15, YB, top, top + 0.12, "CTY_ConcreteDark", 0.005)
    a.box(X0, X0 + 0.15, YF + 0.15, YB, top, top + 0.6, wall, 0.005)
    a.box(X1 - 0.15, X1, YF + 0.15, YB, top, top + 0.6, wall, 0.005)
    a.box(X0, X1, YB - 0.15, YB, top, top + 0.6, wall, 0.005)
    toren(a, rng.choice((-1.2, 1.2)), 2.4, top + 0.12, tank)
    # jendela belakang kecil
    for f in range(1, floors):
        z = G + (f - 1) * FLOOR_H
        window(a, 0, YB, z + 1.2, 0.9, 1.0, facing=1, hood=False, mull=False)
    # sisi belakang (terlihat dari kamera tenggara): pintu servis, AC, pipa air, kotak meter listrik
    a.box(-0.5, 0.5, YB, YB + 0.05, 0.0, 2.2, "CTY_Steel", 0.004)
    a.box(-0.65, 0.65, YB, YB + 0.5, 2.3, 2.38, "CTY_Concrete", 0.004)
    for f in range(1, floors):
        z = G + (f - 1) * FLOOR_H
        ac_unit(a, 1.6, YB, z + 0.3, facing=1)
    a.cyl(-2.1, YB + 0.08, 0, 0.05, top, "CTY_Steel", 6)
    a.box(1.1, 1.6, YB, YB + 0.12, 1.2, 1.8, "CTY_Charcoal", 0.006)
    # pipa talang di sisi depan
    a.cyl(X1 - 0.08, YF - 0.06, 0, 0.04, top, "CTY_Steel", 6)


def ruko_a(a):
    ruko(a, "CTY_PlasterCream", "CTY_AwningRed", "TOKO EMAS SINAR", 3, False, "CTY_Red", "CTY_Yellow", "1978", 1)


def ruko_b(a):
    ruko(a, "CTY_PlasterSalmon", "CTY_AwningGreen", "APOTEK SEHAT", 2, False, "CTY_Green", "CTY_SignText", "1985", 2,
         "CTY_SignBlue")


def ruko_c(a):
    ruko(a, "CTY_PlasterTeal", "CTY_AwningCream", "KEDAI KOPI AGORA", 4, False, "CTY_Charcoal", "CTY_AwningCream",
         "1992", 3)


def ruko_d(a):
    ruko(a, "CTY_PlasterSky", "CTY_AwningBlue", "TOKO BUKU PELITA", 3, True, "CTY_SignBlue", "CTY_SignText", "1981", 4,
         "CTY_SignBlue")


def ruko_e(a):
    ruko(a, "CTY_PlasterWhite", "CTY_AwningRed", "RUMAH MAKAN PADANG", 3, False, "CTY_Red", "CTY_Yellow", "1974", 5)


def ruko_f(a):
    ruko(a, "CTY_PlasterCream", "CTY_AwningGreen", "TOKO ELEKTRONIK JAYA", 2, True, "CTY_Navy", "CTY_Yellow",
         "1988", 6, "CTY_SignBlue")


# =================================================================== balai kota (hero utara)
def balai_kota(a):
    """Balai kota bergaya kolonial (indische): 2 lantai putih, serambi 4 kolom setinggi 2 lantai dengan
    pediment 'BALAI KOTA AGORA', menara jam di tengah, atap genteng perisai, tangga depan."""
    X0, X1 = -7.4, 7.4
    YF, YB = -1.8, 5.0
    PL = 0.6
    a.box(X0 - 0.2, X1 + 0.2, YF - 2.6, YB + 0.2, 0, PL - 0.03, "CTY_Andesite", 0.01)   # plint batu
    a.box(X0 - 0.18, X1 + 0.18, YF - 2.58, YB + 0.18, PL - 0.03, PL, "CTY_Tile", 0.004)
    s = arch.stair_straight(f"{a.name}_Stair", 4.4, PL, step_run=0.32, step_rise=0.15, coll=a.coll,
                            mat=material("CTY_Andesite"), loc=(0, YF - 2.6 - 0.32 * 4, 0))
    a.add(s)
    H1, H2 = 3.9, 3.6
    top = PL + H1 + H2
    trim = material("CTY_Trim")
    # dinding depan dua lantai (arch.wall dengan lubang jendela tinggi + pintu utama)
    for zf, hh, ops in ((PL, H1, [dict(x=x, width=1.3, height=2.4, sill=0.8, frame_mat=trim)
                                  for x in (1.1, 3.3, 11.5, 13.7)] + [dict(x=7.4, width=2.0, height=3.0, sill=0,
                                                                           frame_mat=trim)]),
                        (PL + H1, H2, [dict(x=x, width=1.3, height=2.1, sill=0.8, frame_mat=trim)
                                       for x in (1.1, 3.3, 5.5, 9.3, 11.5, 13.7)])):
        w = arch.wall(f"{a.name}_Wf{zf}", X1 - X0, hh, WT, a.coll, material("CTY_PlasterWhite"),
                      loc=(0, YF + WT / 2, zf), openings=ops)
        a.add(w)
        for o in ops:
            cx = X0 + o["x"]
            if o["sill"] > 0:
                a.add(arch.glass_pane(f"{a.name}_G{len(a.parts)}", o["width"], o["height"], a.coll,
                                      material("CTY_GlassDark"), loc=(cx, YF + WT / 2, zf + o["sill"] + o["height"] / 2)))
                # krepyak/jalusi hijau tua di kedua sisi (ciri bangunan kolonial)
                for sx in (-1, 1):
                    a.box(cx + sx * (o["width"] / 2 + 0.05), cx + sx * (o["width"] / 2 + 0.62), YF - 0.04, YF,
                          zf + o["sill"], zf + o["sill"] + o["height"], "CTY_SignGreen", 0.004)
            else:
                for sx in (-1, 1):  # daun pintu kayu terbuka
                    leaf = a.box(-0.48, 0.48, -0.03, 0.03, zf, zf + 2.95, "CTY_Teak", 0.004)
                    leaf.location = (cx + sx * 1.0, YF + WT + 0.45, zf + 1.475)
                    leaf.rotation_euler = (0, 0, math.radians(sx * 70))
                a.box(cx - 1.0, cx + 1.0, YF + WT, YF + WT + 2.5, zf, zf + 3.0, "CTY_Charcoal", 0)
    # badan samping/belakang (masif berplester + jendela datar)
    a.box(X0, X1, YF + WT, YB, PL, top, "CTY_PlasterWhite", 0.01)
    for f, (zf, hh) in enumerate(((PL, H1), (PL + H1, H2))):
        for y in (0.6, 3.2):
            for side, xx in ((1, X1), (-1, X0)):
                a.box(xx - 0.01 if side > 0 else xx - 0.05, xx + 0.05 if side > 0 else xx + 0.01,
                      y - 0.6, y + 0.6, zf + 0.9, zf + 0.9 + (2.2 if f == 0 else 1.9), "CTY_GlassDark", 0)
        for x in (-5.5, -2.5, 2.5, 5.5):
            window(a, x, YB, zf + 0.9, 1.2, 1.9 if f else 2.2, facing=1, hood=False, mull=True)
    # lis antar lantai & cornice
    a.box(X0 - 0.1, X1 + 0.1, YF - 0.12, YB + 0.1, PL + H1 - 0.06, PL + H1 + 0.12, "CTY_Trim", 0.008)
    a.box(X0 - 0.25, X1 + 0.25, YF - 0.3, YB + 0.25, top, top + 0.3, "CTY_Trim", 0.01)
    a.box(X0, X1, YF - 0.05, YF, PL, PL + 0.9, "CTY_Andesite", 0.004)  # lis bawah batu
    # atap genteng perisai (dua pelana + ujung limas) bertumpu di cornice
    ro = arch.pitched_roof(f"{a.name}_Roof", YB - YF + 0.4, X1 - X0 - 3.0, 2.4, overhang=0.35, coll=a.coll,
                           mat=material("CTY_Roof"), loc=(0, (YF + YB) / 2, top + 0.3))
    ro.rotation_euler = (0, 0, math.radians(90))
    a.add(ro)
    for sx in (-1, 1):  # ujung limas
        bm = bmesh.new()
        hw = (YB - YF + 0.4) / 2 + 0.35
        cy = (YF + YB) / 2
        xe = sx * ((X1 - X0 - 3.0) / 2 + 0.35)
        xo = sx * ((X1 - X0) / 2 + 0.6)
        v = [bm.verts.new((xe, cy - hw, top + 0.3)), bm.verts.new((xe, cy + hw, top + 0.3)),
             bm.verts.new((xe, cy, top + 0.3 + 2.4)), bm.verts.new((xo, cy - hw, top + 0.3)),
             bm.verts.new((xo, cy + hw, top + 0.3))]
        bm.faces.new((v[3], v[4], v[2]))
        bm.faces.new((v[0], v[3], v[2]))
        bm.faces.new((v[4], v[1], v[2]))
        bm.faces.new((v[0], v[1], v[4], v[3]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        a.add(core.mesh_object(f"{a.name}_Hip{sx}", bm, a.coll, material("CTY_Roof")))
    # serambi: 4 kolom setinggi 2 lantai + pediment segitiga + balkon lantai 2
    PY = YF - 2.2
    for cx in (-2.6, -0.9, 0.9, 2.6):
        a.add(arch.column(f"{a.name}_Col{len(a.parts)}", 0.24, top - PL - 0.35, a.coll,
                          material("CTY_PlasterWhite"), loc=(cx, PY, PL), capital=True))
        a.box(cx - 0.36, cx + 0.36, PY - 0.36, PY + 0.36, PL, PL + 0.45, "CTY_Andesite", 0.01)
    a.box(-3.2, 3.2, PY - 0.4, YF, top - 0.4, top + 0.3, "CTY_Trim", 0.01)                # entablature
    a.box(-3.0, 3.0, PY - 0.2, YF, PL + H1 - 0.1, PL + H1 + 0.1, "CTY_PlasterWhite", 0.008)   # lantai balkon
    for i in range(21):
        px = -2.9 + i * 0.29
        a.box(px - 0.03, px + 0.03, PY - 0.17, PY - 0.11, PL + H1 + 0.1, PL + H1 + 1.0, "CTY_Trim", 0)
    a.box(-3.0, 3.0, PY - 0.2, PY - 0.08, PL + H1 + 1.0, PL + H1 + 1.08, "CTY_Trim", 0.004)
    ped = shapes.extrude_profile(f"{a.name}_Ped", [(-3.35, 0), (3.35, 0), (0, 1.7)], 0.5, plane="XZ", coll=a.coll, mat=material("CTY_PlasterWhite"),
                                 loc=(0, PY - 0.15, top + 0.3), bevel=0.01)
    a.add(ped)
    a.box(-3.4, 3.4, PY - 0.45, PY + 0.2, top + 0.25, top + 0.35, "CTY_Trim", 0.005)
    a.text("BALAI KOTA AGORA", 0, PY - 0.42, top - 0.05, 0.32, "CTY_Gold", "-Y", 0.02, max_w=5.6)
    # lambang kota di pediment (cakram emas)
    a.cyl(0, PY - 0.41, top + 0.95, 0.38, 0.04, "CTY_Gold", 20, rot=(90, 0, 0))
    a.cyl(0, PY - 0.44, top + 0.95, 0.26, 0.03, "CTY_SignGreen", 20, rot=(90, 0, 0))
    # menara jam di tengah atap
    T0 = top + 0.3
    a.box(-1.6, 1.6, 0.0, 3.2, T0, T0 + 4.6, "CTY_PlasterWhite", 0.01)
    a.box(-1.75, 1.75, -0.15, 3.35, T0 + 4.6, T0 + 4.85, "CTY_Trim", 0.008)
    # muka jam (cakram tipis; cyl berdasar di loc lalu diputar -> menonjol keluar dari dinding menara)
    for (loc, rot) in (((0, 0.0, T0 + 3.3), (90, 0, 0)), ((0, 3.25, T0 + 3.3), (-90, 0, 0)),
                       ((-1.6, 1.6, T0 + 3.3), (0, -90, 0)), ((1.6, 1.6, T0 + 3.3), (0, 90, 0))):
        a.cyl(loc[0], loc[1], loc[2], 0.72, 0.05, "CTY_Trim", 24, rot=rot)
    for (fx, fy, axis) in ((0, -0.05, "y"), (0, 3.25, "y"), (-1.65, 1.6, "x"), (1.65, 1.6, "x")):
        d = 0.03
        if axis == "y":
            a.box(fx - 0.6, fx + 0.6, fy - d, fy + d, T0 + 3.27, T0 + 3.33, "CTY_Black", 0)
            a.box(fx - 0.035, fx + 0.035, fy - d, fy + d, T0 + 3.3, T0 + 3.85, "CTY_Black", 0)
            a.box(fx - 0.03, fx + 0.38, fy - d, fy + d, T0 + 3.27, T0 + 3.33, "CTY_Black", 0)
        else:
            a.box(fx - d, fx + d, fy - 0.035, fy + 0.035, T0 + 3.3, T0 + 3.85, "CTY_Black", 0)
            a.box(fx - d, fx + d, fy - 0.03, fy + 0.38, T0 + 3.27, T0 + 3.33, "CTY_Black", 0)
    for sx in (-1, 1):  # jendela lengkung menara (kisi)
        a.box(sx * 0.5 - 0.3, sx * 0.5 + 0.3, -0.04, 0.0, T0 + 0.8, T0 + 2.2, "CTY_GlassDark", 0)
    o = pyramid(a, 0, 1.6, T0 + 4.85, 3.3, 3.3, 2.0, "CTY_Roof")
    a.cyl(0, 1.6, T0 + 6.85, 0.05, 2.2, "CTY_White", 8)
    a.box(0.05, 1.25, 1.585, 1.615, T0 + 8.45, T0 + 8.85, "CTY_Flag")
    a.box(0.05, 1.25, 1.585, 1.615, T0 + 8.05, T0 + 8.45, "CTY_White")
    # lampu dinding & plakat di serambi
    plate(a, "PEMERINTAH KOTA AGORA", 0, YF - 0.02, PL + 3.35, 3.0, 0.32, panel="CTY_SignGreen", ink="CTY_Gold",
          th=0.55)
    for sx in (-1.6, 1.6):
        a.box(sx - 0.1, sx + 0.1, YF - 0.12, YF, PL + 2.5, PL + 2.9, "CTY_Gold", 0.01)
        a.box(sx - 0.07, sx + 0.07, YF - 0.16, YF - 0.12, PL + 2.55, PL + 2.85, "CTY_Lamp", 0)
    # pot tanaman pengapit tangga
    for sx in (-2.8, 2.8):
        a.cyl(sx, YF - 2.9 - 1.3, 0, 0.32, 0.6, "CTY_Concrete", 14, r_top=0.4)
        bush(a, sx, YF - 4.2, 0.85, 0.42, 4, 31 + int(sx), "CTY_Plant")


# =================================================================== menara kantor (landmark NE)
def menara_kantor(a):
    """Menara kantor 'MENARA AGORA': podium granit + lobi kaca 2 lantai, badan dinding tirai kaca 6 lantai
    (tekstur 3,6 m/lantai) dengan sirip aluminium vertikal, mahkota ruang mesin + papan nama, kanopi lobi."""
    P = 7.2       # setengah lebar podium
    T = 6.3       # setengah lebar menara
    PH = 7.2      # tinggi podium (2 x 3,6)
    TOP = PH + 6 * 3.6
    # podium: granit, lobi kaca di depan, kaca tirai di samping
    a.box(-P, P, -P, P, 0, 0.9, "CTY_Granite", 0.01)
    a.box(-P, P, -P + 1.2, P, 0.9, PH, "CTY_Curtain", 0.0)
    a.box(-P + 0.5, P - 0.5, -P + 1.19, -P + 1.2, 0.9, PH - 0.8, "CTY_Glass", 0)   # muka lobi
    a.box(-P, P, -P, -P + 1.2, PH - 0.8, PH, "CTY_Granite", 0.01)                 # balok lobi
    for cx in (-P + 0.25, -2.4, 2.4, P - 0.25):
        a.box(cx - 0.25, cx + 0.25, -P, -P + 0.5, 0.9, PH - 0.8, "CTY_Granite", 0.008)
    a.box(-P + 1.0, P - 1.0, -P + 1.25, -P + 4.0, 0.9, 0.95, "CTY_Tile", 0)       # lantai lobi
    a.box(-1.6, 1.6, -P + 3.2, -P + 3.9, 0.9, 1.95, "CTY_Teak", 0.01)              # meja resepsionis
    a.box(-2.5, 2.5, -P + 4.4, -P + 4.45, 1.2, 4.2, "CTY_Teak", 0)
    a.text("MENARA AGORA", 0, -P + 4.39, 3.0, 0.45, "CTY_Gold", "-Y", 0.01, max_w=4.4)
    for k, x in enumerate((-1.2, 0.0, 1.2)):  # pintu putar
        a.box(x - 0.55, x + 0.55, -P + 1.1, -P + 1.2, 0.9, 3.2, "CTY_GlassDark", 0)
    # kanopi lobi kaca + rangka
    a.box(-4.0, 4.0, -P - 2.6, -P + 0.1, PH - 1.6, PH - 1.45, "CTY_Steel", 0.01)
    a.box(-3.9, 3.9, -P - 2.5, -P, PH - 1.45, PH - 1.42, "CTY_Glass", 0)
    for sx in (-3.8, 3.8):
        a.cyl(sx, -P - 2.4, 0, 0.12, PH - 1.6, "CTY_Steel", 12)
    # tangga landai + anak tangga lobi
    a.add(arch.stair_straight(f"{a.name}_St", 6.0, 0.9, step_run=0.32, step_rise=0.15, coll=a.coll,
                              mat=material("CTY_Granite"), loc=(0, -P - 1.92, 0)))
    # badan menara: tirai kaca + lis lantai tipis + sirip vertikal
    a.box(-T, T, -T, T, PH, TOP, "CTY_Curtain", 0.0)
    a.box(-P, P, -P, P, PH - 0.05, PH + 0.25, "CTY_Granite", 0.01)  # atap podium/teras
    for f in range(7):
        z = PH + f * 3.6
        a.box(-T - 0.06, T + 0.06, -T - 0.06, T + 0.06, z - 0.08, z + 0.04, "CTY_Alu", 0)
    nf = 8
    for i in range(nf + 1):
        u = -T + i * (2 * T) / nf
        for (x0, x1, y0, y1) in ((u - 0.05, u + 0.05, -T - 0.4, -T), (u - 0.05, u + 0.05, T, T + 0.4),
                                 (-T - 0.4, -T, u - 0.05, u + 0.05), (T, T + 0.4, u - 0.05, u + 0.05)):
            a.box(x0, x1, y0, y1, PH + 0.25, TOP, "CTY_Alu", 0)
    # mahkota: ruang mesin mundur + kisi + papan nama menyala
    a.box(-T - 0.2, T + 0.2, -T - 0.2, T + 0.2, TOP, TOP + 0.5, "CTY_Granite", 0.01)
    a.box(-T + 1.2, T - 1.2, -T + 1.2, T - 1.2, TOP + 0.5, TOP + 3.6, "CTY_ConcreteDark", 0.01)
    for i in range(16):
        x = -T + 1.4 + i * (2 * T - 2.8) / 15
        a.box(x - 0.04, x + 0.04, -T + 1.12, -T + 1.2, TOP + 0.7, TOP + 3.4, "CTY_Alu", 0)
    a.box(-4.6, 4.6, -T - 0.35, -T - 0.2, TOP - 1.9, TOP - 0.25, "CTY_Charcoal", 0.01)
    a.text("MENARA AGORA", 0, -T - 0.36, TOP - 1.08, 0.95, "CTY_Lamp", "-Y", 0.03, max_w=8.6)
    # papan kedua di sisi +X lokal (= selatan setelah yaw -90, terbaca dari kamera tenggara)
    a.box(T + 0.2, T + 0.35, -4.0, 4.0, TOP - 1.9, TOP - 0.25, "CTY_Charcoal", 0.01)
    a.text("MENARA AGORA", T + 0.36, 0, TOP - 1.08, 0.8, "CTY_Lamp", "+X", 0.03, max_w=7.6)
    a.cyl(T - 2.2, T - 2.2, TOP + 3.6, 0.08, 4.5, "CTY_Steel", 8)                  # antena
    a.cyl(T - 2.2, T - 2.2, TOP + 8.1, 0.12, 0.2, "CTY_TrafficRed", 8)
    for sx in (-1, 1):  # unit AC/chiller di atap podium
        a.box(sx * 5.2 - 0.9, sx * 5.2 + 0.9, P - 1.4, P - 0.2, PH + 0.25, PH + 1.6, "CTY_Alu", 0.01)


# =================================================================== apartemen (NW)
def apartemen(a):
    """Apartemen 6 lantai 'APARTEMEN TAMAN AGORA': fasad tekstur jendela 3 m + balkon beton berkaca
    berselang-seling, lantai dasar minimarket & lobi, atap dengan toren dan ruang tangga."""
    X0, X1, Y0, Y1 = -7.0, 7.0, -5.4, 5.4
    G = 4.0
    N = 5
    TOP = G + N * 3.0
    a.box(X0, X1, Y0 + 0.6, Y1, 0, G, "CTY_PlasterWhite", 0.01)
    a.box(X0, X1, Y0 + 0.6 - 0.01, Y0 + 0.6, 0.0, 3.2, "CTY_ShopGlass", 0)
    for cx in (X0 + 0.2, -3.5, 0.0, 3.5, X1 - 0.2):
        a.box(cx - 0.2, cx + 0.2, Y0, Y0 + 0.6, 0, G, "CTY_PlasterWhite", 0.008)
    a.box(X0, X1, Y0 - 0.3, Y0 + 0.6, G - 0.6, G, "CTY_Charcoal", 0.008)
    plate(a, "MINIMARKET 24 JAM", -3.6, Y0 - 0.32, G - 0.3, 3.2, 0.5, panel="CTY_Red", ink="CTY_SignText", th=0.55)
    plate(a, "APARTEMEN TAMAN AGORA", 3.4, Y0 - 0.32, G - 0.3, 3.4, 0.5, panel="CTY_Charcoal", ink="CTY_Gold",
          th=0.5)
    a.box(X0, X1, Y0, Y1, G, TOP, "CTY_Apartment", 0.0)
    rng = random.Random(7)
    for f in range(N):
        z = G + f * 3.0
        a.box(X0 - 0.05, X1 + 0.05, Y0 - 0.05, Y1 + 0.05, z - 0.06, z + 0.06, "CTY_PlasterWhite", 0)
        for i, x in enumerate((-4.5, 1.5)):
            if (f + i) % 2 == 0:
                # balkon: pelat + pagar kaca + jemuran (khas apartemen tropis)
                a.box(x - 1.4, x + 1.4, Y0 - 1.1, Y0, z, z + 0.16, "CTY_PlasterWhite", 0.008)
                a.box(x - 1.4, x + 1.4, Y0 - 1.1, Y0 - 1.06, z + 0.16, z + 1.1, "CTY_Glass", 0)
                a.box(x - 1.4, x + 1.4, Y0 - 1.12, Y0 - 1.04, z + 1.08, z + 1.14, "CTY_Steel", 0)
                if rng.random() > 0.4:
                    a.box(x - 0.8, x + 0.4, Y0 - 0.65, Y0 - 0.6, z + 1.0, z + 1.6,
                          rng.choice(("CTY_Pink", "CTY_SignBlue", "CTY_Yellow", "CTY_White")), 0)
                if rng.random() > 0.5:
                    bush(a, x + 1.0, Y0 - 0.6, z + 0.35, 0.28, 3, f * 7 + i, "CTY_Plant")
    for f in range(N):  # AC outdoor di sisi timur
        z = G + f * 3.0
        a.box(X1, X1 + 0.28, -1.5 + (f % 2) * 2.5, -0.74 + (f % 2) * 2.5, z + 0.3, z + 0.85, "CTY_White", 0.01)
    # atap: parapet, ruang tangga, toren ganda, antena parabola
    a.box(X0, X1, Y0, Y1, TOP, TOP + 0.15, "CTY_ConcreteDark", 0.005)
    for (x0, x1, y0, y1) in ((X0, X1, Y0, Y0 + 0.15), (X0, X1, Y1 - 0.15, Y1), (X0, X0 + 0.15, Y0, Y1),
                             (X1 - 0.15, X1, Y0, Y1)):
        a.box(x0, x1, y0, y1, TOP, TOP + 1.0, "CTY_PlasterWhite", 0.005)
    a.box(-2.0, 1.0, 0.5, 4.0, TOP, TOP + 2.8, "CTY_PlasterWhite", 0.01)
    toren(a, 3.5, 2.5, TOP + 0.15, "CTY_SignBlue")
    toren(a, 5.0, 2.5, TOP + 0.15, "CTY_SignBlue")
    a.cyl(-4.5, 2.0, TOP + 0.15, 0.04, 1.0, "CTY_Steel", 6)
    dish = a.add(shapes.sphere(f"{a.name}_Dish", 0.45, a.coll, material("CTY_White"), loc=(-4.5, 2.0, TOP + 1.2),
                               segments=12, rings=6, scale=(1, 0.35, 1)))
    dish.rotation_euler = (math.radians(-30), 0, 0)


# =================================================================== kantor pos (SW, kolonial)
def kantor_pos(a):
    """Kantor pos kolonial 1 lantai tinggi: dinding putih-oranye, deret jendela kaca patri tinggi,
    gable depan bertulis 'KANTOR POS', atap genteng, bis surat oranye, tangga & teras."""
    X0, X1, YF, YB = -6.6, 6.6, -2.6, 4.4
    PL = 0.45
    H = 5.2
    a.box(X0 - 0.15, X1 + 0.15, YF - 1.6, YB + 0.15, 0, PL, "CTY_Andesite", 0.01)
    a.add(arch.stair_straight(f"{a.name}_St", 3.2, PL, step_run=0.3, step_rise=0.15, coll=a.coll,
                              mat=material("CTY_Andesite"), loc=(0, YF - 1.6 - 0.9, 0)))
    trim = material("CTY_Trim")
    ops = [dict(x=x, width=1.2, height=2.8, sill=0.9, frame_mat=trim) for x in (1.3, 3.5, 9.7, 11.9)]
    ops.append(dict(x=6.6, width=2.2, height=3.2, sill=0, frame_mat=trim))
    w = arch.wall(f"{a.name}_Wf", X1 - X0, H, WT, a.coll, material("CTY_PlasterWhite"), loc=(0, YF + WT / 2, PL),
                  openings=ops)
    a.add(w)
    for o in ops:
        cx = X0 + o["x"]
        if o["sill"] > 0:
            a.add(arch.glass_pane(f"{a.name}_G{len(a.parts)}", o["width"], o["height"], a.coll,
                                  material("CTY_GlassDark"), loc=(cx, YF + WT / 2, PL + o["sill"] + o["height"] / 2)))
            a.box(cx - 0.6, cx + 0.6, YF - 0.02, YF, PL + o["sill"] + 2.1, PL + o["sill"] + 2.14, "CTY_Trim", 0)
            # kaca patri di atas jendela (bovenlicht berwarna)
            a.box(cx - 0.55, cx + 0.55, YF - 0.03, YF - 0.01, PL + o["sill"] + 2.25, PL + o["sill"] + 2.7,
                  "CTY_Orange", 0)
        else:
            a.box(cx - 1.1, cx + 1.1, YF + WT, YF + WT + 2, PL, PL + 3.2, "CTY_Charcoal", 0)
    a.box(X0, X1, YF + WT, YB, PL, PL + H, "CTY_PlasterWhite", 0.01)
    # pita oranye pos (lis bawah) + cornice
    a.box(X0 - 0.03, X1 + 0.03, YF - 0.05, YB + 0.03, PL, PL + 0.75, "CTY_Orange", 0.004)
    a.box(X0 - 0.2, X1 + 0.2, YF - 0.25, YB + 0.2, PL + H, PL + H + 0.25, "CTY_Trim", 0.01)
    for x in (-4.6, -1.6, 1.6, 4.6):
        window(a, x, YB, PL + 1.3, 1.1, 2.2, facing=1, hood=False)
    for side, xx in ((1, X1), (-1, X0)):
        for y in (-0.2, 2.4):
            a.box(xx - 0.01 if side > 0 else xx - 0.04, xx + 0.04 if side > 0 else xx + 0.01, y - 0.55, y + 0.55,
                  PL + 1.3, PL + 3.6, "CTY_GlassDark", 0)
    ro = arch.pitched_roof(f"{a.name}_Roof", X1 - X0 + 0.2, YB - YF + 0.2, 2.6, overhang=0.45, coll=a.coll,
                           mat=material("CTY_Roof"), loc=(0, (YF + YB) / 2, PL + H + 0.25))
    a.add(ro)
    # gable depan menonjol (fronton) dengan tulisan
    a.box(-2.4, 2.4, YF - 0.5, YF + 0.2, PL, PL + H + 0.25, "CTY_PlasterWhite", 0.01)
    a.box(-1.3, 1.3, YF - 0.52, YF - 0.48, PL, PL + 3.5, "CTY_Charcoal", 0)
    gp = shapes.extrude_profile(f"{a.name}_Gab", [(-2.7, 0), (2.7, 0), (0, 1.9)], 0.7, plane="XZ", coll=a.coll,
                                mat=material("CTY_PlasterWhite"), loc=(0, YF - 0.15, PL + H + 0.25), bevel=0.01)
    a.add(gp)
    a.box(-2.8, 2.8, YF - 0.55, YF + 0.2, PL + H + 0.15, PL + H + 0.3, "CTY_Trim", 0.006)
    a.text("KANTOR POS", 0, YF - 0.52, PL + H - 0.45, 0.42, "CTY_Orange", "-Y", 0.03, max_w=4.4)
    a.text("1928", 0, YF - 0.52, PL + H + 0.75, 0.3, "CTY_Trim", "-Y", 0.02)
    # bis surat oranye di teras
    a.box(2.9, 3.4, YF - 1.3, YF - 0.9, PL, PL + 1.1, "CTY_Orange", 0.03)
    a.box(2.88, 3.42, YF - 1.32, YF - 0.88, PL + 1.1, PL + 1.2, "CTY_Orange", 0.02)
    a.box(3.0, 3.3, YF - 1.31, YF - 1.3, PL + 0.85, PL + 0.9, "CTY_Black", 0)
    for sx in (-3.6, 3.6):
        a.box(sx - 0.1, sx + 0.1, YF - 0.12, YF, PL + 2.8, PL + 3.2, "CTY_Gold", 0.01)


# =================================================================== gedung bank (selatan)
def gedung_bank(a):
    """Bank modern 2 lantai 'BANK AGORA': alas granit, pita jendela horizontal, kanopi baja,
    ATM center di sisi, logo & papan nama di parapet."""
    X0, X1, Y0, Y1 = -7.0, 7.0, -3.4, 3.6
    a.box(X0, X1, Y0, Y1, 0, 0.6, "CTY_Granite", 0.01)
    a.box(X0, X1, Y0 + 0.4, Y1, 0.6, 4.2, "CTY_Granite", 0.01)
    a.box(X0 + 0.6, X1 - 0.6, Y0 + 0.39, Y0 + 0.4, 0.6, 3.8, "CTY_Glass", 0)
    for x in (-4.0, -1.3, 1.3, 4.0):
        a.box(x - 0.04, x + 0.04, Y0 + 0.34, Y0 + 0.4, 0.6, 3.8, "CTY_Steel", 0)
    a.box(-1.2, 1.2, Y0 + 0.36, Y0 + 0.38, 0.6, 3.0, "CTY_GlassDark", 0)
    a.box(X0, X1, Y0, Y1, 4.2, 7.6, "CTY_PlasterWhite", 0.01)
    for f, z in enumerate((5.0,)):
        a.box(X0 - 0.01, X1 + 0.01, Y0 - 0.02, Y1 + 0.02, z, z + 1.8, "CTY_GlassDark", 0)
        a.box(X0 - 0.06, X1 + 0.06, Y0 - 0.3, Y0, z - 0.15, z, "CTY_Granite", 0.006)
        for i in range(15):
            x = X0 + 0.5 + i * (X1 - X0 - 1.0) / 14
            a.box(x - 0.03, x + 0.03, Y0 - 0.05, Y0, z, z + 1.8, "CTY_Alu", 0)
    a.box(X0, X1, Y0, Y1, 7.6, 8.8, "CTY_Granite", 0.01)
    a.box(X0, X1, Y0 - 0.05, Y0, 7.75, 8.65, "CTY_SignBlue", 0.005)
    a.text("BANK AGORA", -1.2, Y0 - 0.055, 8.2, 0.7, "CTY_SignText", "-Y", 0.03, max_w=7.5)
    a.cyl(4.6, Y0, 8.2, 0.4, 0.04, "CTY_Yellow", 20, rot=(90, 0, 0))
    a.cyl(4.6, Y0 - 0.04, 8.2, 0.25, 0.03, "CTY_SignBlue", 20, rot=(90, 0, 0))
    # sisi belakang & samping lantai dasar: jendela kantor + pintu servis (tidak polos dari kamera)
    for x in (-5.0, -2.0, 2.0, 5.0):
        window(a, x, Y1, 1.4, 1.6, 1.8, glass="CTY_GlassDark", frame="CTY_Alu", facing=1, hood=False)
    a.box(-0.6, 0.6, Y1, Y1 + 0.05, 0.6, 2.8, "CTY_Steel", 0.004)
    for y in (-1.0, 1.6):
        a.box(X1, X1 + 0.02, y - 0.7, y + 0.7, 1.4, 3.2, "CTY_GlassDark", 0)
    # kanopi baja di atas pintu + pilar
    a.box(-3.0, 3.0, Y0 - 2.2, Y0 + 0.4, 3.9, 4.15, "CTY_Steel", 0.01)
    for sx in (-2.8, 2.8):
        a.cyl(sx, Y0 - 2.0, 0.0, 0.1, 3.9, "CTY_Steel", 10)
    a.add(arch.stair_straight(f"{a.name}_St", 4.0, 0.6, step_run=0.3, step_rise=0.15, coll=a.coll,
                              mat=material("CTY_Granite"), loc=(0, Y0 - 1.2, 0)))
    # ATM center (kotak kaca di kiri depan)
    a.box(X0 + 0.3, X0 + 2.8, Y0 - 1.4, Y0 + 0.4, 0, 2.8, "CTY_Glass", 0.006)
    a.box(X0 + 0.25, X0 + 2.85, Y0 - 1.45, Y0 + 0.4, 2.8, 3.3, "CTY_SignBlue", 0.006)
    a.text("ATM 24 JAM", X0 + 1.55, Y0 - 1.46, 3.05, 0.28, "CTY_Yellow", "-Y", 0.01, max_w=2.2)
    for k in range(2):
        a.box(X0 + 0.6 + k * 1.1, X0 + 1.3 + k * 1.1, Y0 - 0.3, Y0 + 0.2, 0, 1.6, "CTY_Charcoal", 0.01)
        a.box(X0 + 0.72 + k * 1.1, X0 + 1.18 + k * 1.1, Y0 - 0.31, Y0 - 0.3, 1.1, 1.45, "CTY_SignBlue", 0)
    # atap: unit AC & ruang mesin
    a.box(-2.0, 2.0, 0.0, 3.0, 8.8, 10.4, "CTY_PlasterWhite", 0.01)
    for x in (3.5, 5.3):
        a.box(x - 0.6, x + 0.6, 1.0, 2.6, 8.8, 9.8, "CTY_Alu", 0.01)


# =================================================================== pendopo taman (barat)
def pendopo(a):
    """Pendopo joglo di taman kota: umpak batu, 4 soko guru + 12 soko pengarak kayu jati, lantai
    teraso bertingkat, atap joglo bersusun (brunjung curam + penanggap landai) beratap sirap."""
    a.box(-3.6, 3.6, -3.6, 3.6, 0, 0.3, "CTY_Andesite", 0.01)
    a.box(-3.3, 3.3, -3.3, 3.3, 0.3, 0.5, "CTY_Tile", 0.01)
    a.add(arch.stair_straight(f"{a.name}_St", 1.8, 0.5, step_run=0.3, step_rise=0.17, coll=a.coll,
                              mat=material("CTY_Andesite"), loc=(0, -3.6 - 0.9, 0)))
    outer = [(-2.9, -2.9), (-1.0, -2.9), (1.0, -2.9), (2.9, -2.9), (-2.9, 2.9), (-1.0, 2.9), (1.0, 2.9), (2.9, 2.9),
             (-2.9, -1.0), (-2.9, 1.0), (2.9, -1.0), (2.9, 1.0)]
    for x, y in outer:
        a.box(x - 0.16, x + 0.16, y - 0.16, y + 0.16, 0.5, 0.72, "CTY_Andesite", 0.01)
        a.box(x - 0.08, x + 0.08, y - 0.08, y + 0.08, 0.72, 3.2, "CTY_Teak", 0.006)
    for x, y in ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)):
        a.box(x - 0.2, x + 0.2, y - 0.2, y + 0.2, 0.5, 0.75, "CTY_Andesite", 0.01)
        a.box(x - 0.11, x + 0.11, y - 0.11, y + 0.11, 0.75, 4.6, "CTY_Teak", 0.006)
    # balok keliling (blandar) di atas soko
    for (x0, x1, y0, y1) in ((-3.0, 3.0, -3.0, -2.8), (-3.0, 3.0, 2.8, 3.0), (-3.0, -2.8, -3.0, 3.0),
                             (2.8, 3.0, -3.0, 3.0)):
        a.box(x0, x1, y0, y1, 3.2, 3.4, "CTY_Teak", 0.006)
    for (x0, x1, y0, y1) in ((-1.15, 1.15, -1.15, -0.95), (-1.15, 1.15, 0.95, 1.15), (-1.15, -0.95, -1.15, 1.15),
                             (0.95, 1.15, -1.15, 1.15)):
        a.box(x0, x1, y0, y1, 4.6, 4.8, "CTY_Teak", 0.006)
    # atap penanggap (landai) + brunjung (curam) + mahkota
    pyramid(a, 0, 0, 3.4, 8.4, 8.4, 1.3, "CTY_Sirap", 3.0, 3.0)
    pyramid(a, 0, 0, 4.7, 3.4, 3.4, 2.6, "CTY_Sirap", 0.5, 0.5)
    a.box(-0.3, 0.3, -0.3, 0.3, 7.25, 7.4, "CTY_Teak", 0.005)
    a.cyl(0, 0, 7.4, 0.12, 0.5, "CTY_Gold", 8, r_top=0.02)
    # lisplang
    for (x0, x1, y0, y1) in ((-4.2, 4.2, -4.25, -4.15), (-4.2, 4.2, 4.15, 4.25), (-4.25, -4.15, -4.2, 4.2),
                             (4.15, 4.25, -4.2, 4.2)):
        a.box(x0, x1, y0, y1, 3.32, 3.48, "CTY_Teak", 0)
    plate(a, "PENDOPO TAMAN KOTA", 0, -3.7, 0.55, 2.4, 0.3, panel="CTY_Teak", ink="CTY_Gold", th=0.5)
    # gamelan kecil / tikar di dalam (detail)
    a.box(-1.6, 1.6, -0.8, 0.8, 0.5, 0.52, "CTY_AwningRed", 0)


# =================================================================== tugu kota (landmark pusat)
def tugu_kota(a):
    """Tugu kota: alas andesit 3 tingkat, prasasti, obelisk meruncing berlapis marmer putih,
    puncak emas (bola + nyala api), dikelilingi 4 tiang rantai rendah."""
    a.box(-1.1, 1.1, -1.1, 1.1, 0, 0.35, "CTY_Andesite", 0.01)
    a.box(-0.85, 0.85, -0.85, 0.85, 0.35, 0.9, "CTY_Andesite", 0.01)
    a.box(-0.7, 0.7, -0.7, 0.7, 0.9, 2.2, "CTY_Granite", 0.01)
    a.box(-0.75, 0.75, -0.75, 0.75, 2.2, 2.35, "CTY_Trim", 0.008)
    plate(a, "TUGU KOTA AGORA", 0, -0.72, 1.6, 1.2, 0.36, panel="CTY_Gold", ink="CTY_Charcoal", th=0.38,
          depth=0.02)
    a.text("17 . 08 . 1945", 0, -0.72, 1.12, 0.14, "CTY_Gold", "-Y", 0.01)
    pyramid(a, 0, 0, 2.35, 0.95, 0.95, 9.0, "CTY_PlasterWhite", 0.42, 0.42)
    for z in (4.4, 7.4):
        a.box(-0.62 + (z - 2.35) * 0.029, 0.62 - (z - 2.35) * 0.029, -0.62 + (z - 2.35) * 0.029,
              0.62 - (z - 2.35) * 0.029, z, z + 0.1, "CTY_Gold", 0.004)
    pyramid(a, 0, 0, 11.35, 0.5, 0.5, 0.6, "CTY_Gold")
    blob(a, 0, 0, 12.1, 0.32, (1, 1, 1), 2, "CTY_Gold", 2, 0)
    flame = blob(a, 0, 0, 12.6, 0.22, (0.7, 0.7, 1.9), 5, "CTY_Gold", 2, 0.25)
    for sx, sy in ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)):
        a.cyl(sx, sy, 0.35, 0.05, 0.6, "CTY_Charcoal", 8)
        blob(a, sx, sy, 0.98, 0.065, (1, 1, 1), 1, "CTY_Gold", 1, 0)


# =================================================================== perabot jalan
def lampu_jalan(a):
    """Lampu jalan PJU 8 m: dasar beton, tiang baja galvanis bertingkat, lengan 1,3 m, kap kobra LED."""
    a.cyl(0, 0, 0, 0.2, 0.35, "CTY_Concrete", 12)
    a.cyl(0, 0, 0.35, 0.1, 0.5, "CTY_Steel", 10)
    a.cyl(0, 0, 0.85, 0.075, 6.9, "CTY_Steel", 10, r_top=0.055)
    tube(a, (0, 0, 7.55), (0, -1.25, 7.95), 0.04, "CTY_Steel", 6)
    a.box(-0.16, 0.16, -1.65, -1.0, 7.88, 8.02, "CTY_Steel", 0.02)
    a.box(-0.12, 0.12, -1.6, -1.05, 7.86, 7.88, "CTY_Lamp", 0)
    a.box(-0.1, 0.1, -0.02, 0.02, 2.4, 3.0, "CTY_SignBlue", 0.004)  # banner kecil


def lampu_lalulintas(a):
    """Lampu lalu lintas di tiang 3,4 m: kepala 3 lampu menghadap depan + samping, timer hitung mundur,
    tombol penyeberang."""
    a.cyl(0, 0, 0, 0.16, 0.2, "CTY_Concrete", 10)
    a.cyl(0, 0, 0.2, 0.06, 3.6, "CTY_Charcoal", 10)
    for rot, (ox, oy) in ((0, (0, -0.16)), (90, (0.16, 0))):
        if rot == 0:
            a.box(-0.18, 0.18, oy - 0.12, oy + 0.12, 2.55, 3.55, "CTY_Charcoal", 0.02)
            for k, mat in enumerate(("CTY_TrafficGreen", "CTY_TrafficAmber", "CTY_TrafficRed")):
                a.cyl(0, oy - 0.125, 2.72 + k * 0.32, 0.11, 0.02, mat, 14, rot=(90, 0, 0))
                a.box(-0.13, 0.13, oy - 0.3, oy - 0.12, 2.83 + k * 0.32, 2.86 + k * 0.32, "CTY_Charcoal", 0)
        else:
            a.box(ox - 0.12, ox + 0.12, -0.18, 0.18, 2.55, 3.55, "CTY_Charcoal", 0.02)
            for k, mat in enumerate(("CTY_TrafficGreen", "CTY_TrafficAmber", "CTY_TrafficRed")):
                a.cyl(ox + 0.125, 0, 2.72 + k * 0.32, 0.11, 0.02, mat, 14, rot=(0, 90, 0))
    a.box(-0.15, 0.15, -0.2, -0.06, 2.1, 2.42, "CTY_Black", 0.01)
    a.text("15", 0, -0.205, 2.26, 0.16, "CTY_TrafficRed", "-Y", 0.004)
    a.box(-0.07, 0.07, -0.14, -0.06, 1.05, 1.3, "CTY_Yellow", 0.008)


def rambu_jalan(a):
    """Tiang nama jalan: dua daun hijau bersilang 'JL. MERDEKA' / 'JL. SUDIRMAN' + rambu biru
    penyeberangan orang di bawahnya."""
    a.cyl(0, 0, 0, 0.12, 0.15, "CTY_Concrete", 10)
    a.cyl(0, 0, 0.15, 0.045, 3.2, "CTY_Steel", 8)
    plate(a, "JL. MERDEKA", 0.62, 0.0, 3.05, 1.2, 0.26, panel="CTY_SignGreen", th=0.6, depth=0.025, both=True)
    s = plate(a, "JL. SUDIRMAN", 0, 0.0, 3.35, 1.2, 0.26, panel="CTY_SignGreen", th=0.6, depth=0.025, both=True)
    s.rotation_euler = (0, 0, math.radians(90))
    s.location = (0, -0.62, 3.35)
    # rambu penyeberangan: kotak biru, segitiga putih, figur pejalan
    a.box(-0.3, 0.3, -0.07, -0.05, 1.9, 2.5, "CTY_SignBlue", 0.01)
    tri = shapes.extrude_profile(f"{a.name}_Tri", [(-0.24, 0), (0.24, 0), (0, 0.42)], 0.006, plane="XZ", coll=a.coll,
                                 mat=material("CTY_White"), loc=(0, -0.075, 1.98))
    a.add(tri)
    a.box(-0.02, 0.02, -0.08, -0.078, 2.06, 2.2, "CTY_Black", 0)
    a.cyl(0, -0.079, 2.24, 0.03, 0.002, "CTY_Black", 8, rot=(90, 0, 0))
    for d in (-1, 1):
        t = a.box(-0.012, 0.012, -0.08, -0.078, 2.0, 2.08, "CTY_Black", 0)
        t.rotation_euler = (0, math.radians(20 * d), 0)
        t.location = (d * 0.03, -0.079, 2.04)
    for k in range(4):  # garis zebra kecil di bawah figur
        a.box(-0.16 + k * 0.09, -0.11 + k * 0.09, -0.08, -0.078, 1.97, 1.99, "CTY_Black", 0)


def halte_bus(a):
    """Halte 'TRANSAGORA': rangka baja biru, atap lengkung landai, panel kaca belakang + peta rute,
    bangku besi berlubang, papan nama di lisplang, tiang rambu bus."""
    W, D = 2.1, 0.85
    a.box(-W, W, -D, D, 0, 0.12, "CTY_Concrete", 0.01)
    for x in (-W + 0.15, 0, W - 0.15):
        a.box(x - 0.05, x + 0.05, D - 0.25, D - 0.15, 0.12, 2.75, "CTY_SignBlue", 0.006)
        tube(a, (x, D - 0.2, 2.75), (x, -D, 2.6), 0.04, "CTY_SignBlue", 6)
    roof = prism(a, [(-D - 0.15, 2.58), (0, 2.82), (D + 0.1, 2.8), (D + 0.1, 2.88), (0, 2.9), (-D - 0.15, 2.66)],
                 -W - 0.15, W + 0.15, "CTY_Alu")
    a.box(-W, W, D - 0.22, D - 0.2, 0.4, 2.4, "CTY_Glass", 0)
    a.box(-1.95, -0.25, D - 0.23, D - 0.22, 1.0, 2.0, "CTY_SignBlue", 0)
    for k in range(5):
        a.box(-1.85, -0.35, D - 0.235, D - 0.23, 1.15 + k * 0.17, 1.18 + k * 0.17,
              ("CTY_Red", "CTY_Yellow", "CTY_Green", "CTY_Orange", "CTY_White")[k], 0)
    a.box(0.4, 1.9, D - 0.23, D - 0.22, 1.2, 2.1, "CTY_Paper", 0)
    a.box(-1.7, 1.7, 0.0, 0.42, 0.45, 0.5, "CTY_Steel", 0.006)
    a.box(-1.7, 1.7, 0.4, 0.44, 0.5, 0.9, "CTY_Steel", 0.004)
    for x in (-1.5, 1.5):
        a.box(x - 0.03, x + 0.03, 0.05, 0.4, 0.12, 0.45, "CTY_Charcoal", 0)
    a.box(-W, W, -D - 0.2, -D - 0.12, 2.42, 2.66, "CTY_SignBlue", 0.004)
    a.text("HALTE  TRANSAGORA", 0, -D - 0.205, 2.54, 0.16, "CTY_SignText", "-Y", 0.006, max_w=3.6)
    # tiang rambu bus di ujung
    a.cyl(W - 0.1, -D + 0.1, 0.12, 0.035, 2.8, "CTY_Steel", 8)
    a.box(W - 0.32, W + 0.12, -D + 0.07, -D + 0.09, 2.4, 2.84, "CTY_SignBlue", 0.004)
    a.text("BUS", W - 0.1, -D + 0.068, 2.62, 0.16, "CTY_SignText", "-Y", 0.004)
    a.cyl(-W + 0.4, -0.4, 0.12, 0.17, 0.65, "CTY_Green", 12)  # tempat sampah


def bangku_kota(a):
    """Bangku kota: kaki besi cor hitam, dudukan & sandaran bilah kayu jati."""
    for x in (-0.78, 0.78):
        a.box(x - 0.04, x + 0.04, -0.25, 0.22, 0, 0.42, "CTY_Charcoal", 0.006)
        a.box(x - 0.04, x + 0.04, 0.16, 0.24, 0.42, 0.85, "CTY_Charcoal", 0.006)
        a.box(x - 0.05, x + 0.05, -0.26, 0.26, 0.38, 0.42, "CTY_Charcoal", 0.004)
    for k in range(4):
        y = -0.22 + k * 0.12
        a.box(-0.9, 0.9, y - 0.05, y + 0.05, 0.42, 0.46, "CTY_Teak", 0.006)
    for k in range(3):
        z = 0.56 + k * 0.12
        a.box(-0.9, 0.9, 0.2, 0.24, z - 0.045, z + 0.045, "CTY_Teak", 0.006)


def tempat_sampah(a):
    """Tempat sampah terpilah 2 warna (ORGANIK / ANORGANIK) di rangka besi."""
    a.box(-0.48, 0.48, -0.04, 0.04, 0, 0.06, "CTY_Steel", 0.003)
    for i, (mat, lab) in enumerate((("CTY_Green", "ORGANIK"), ("CTY_Yellow", "ANORGANIK"))):
        x = -0.24 + i * 0.48
        a.cyl(x, 0, 0.06, 0.19, 0.74, mat, 14, r_top=0.21)
        a.cyl(x, 0, 0.8, 0.225, 0.06, mat, 14)
        a.box(x - 0.14, x + 0.14, -0.225, -0.21, 0.46, 0.56, "CTY_White", 0.003)
        a.text(lab, x, -0.226, 0.51, 0.05, mat, "-Y", 0.0, max_w=0.24)
    for x in (-0.47, 0.47):
        a.box(x - 0.02, x + 0.02, 0.2, 0.24, 0, 0.98, "CTY_Steel", 0.003)
    a.box(-0.49, 0.49, 0.2, 0.24, 0.94, 0.98, "CTY_Steel", 0.003)
    a.box(-0.49, 0.49, 0.2, 0.24, 0.6, 0.63, "CTY_Steel", 0.003)


def pohon_glodokan(a, seed=3):
    """Glodokan tiang (Polyalthia longifolia): pohon peneduh jalan kota Indonesia, siluet kolom ramping
    berdaun menjuntai; berdiri di kisi pohon besi + tepi beton."""
    rng = random.Random(seed)
    a.box(-0.65, 0.65, -0.65, 0.65, 0, 0.04, "CTY_Charcoal", 0.004)
    a.box(-0.42, 0.42, -0.42, 0.42, 0.04, 0.045, "CTY_Soil", 0)
    a.cyl(0, 0, 0, 0.13, 2.0, "CTY_Bark", 8, r_top=0.1)
    a.cyl(0, 0, 2.0, 0.1, 5.4, "CTY_Bark", 6, r_top=0.03)
    for k in range(9):
        z = 1.9 + k * 0.62
        rad = 0.85 * (1 - (k / 9) ** 1.4) + 0.15
        for j in range(3):
            ang = j / 3 * math.tau + k * 0.9 + rng.uniform(-0.3, 0.3)
            rr = rad * 0.45
            blob(a, math.cos(ang) * rr, math.sin(ang) * rr, z + rng.uniform(-0.1, 0.1), rad * 0.6,
                 (1, 1, 1.35), seed * 31 + k * 3 + j, "CTY_Leaf", 1, 0.2)
    blob(a, 0, 0, 7.6, 0.3, (1, 1, 1.6), seed + 99, "CTY_Leaf", 1, 0.15)


def pohon_trembesi(a, seed=8):
    """Trembesi (pohon hujan) taman kota: batang pendek bercabang, tajuk payung lebar mendatar."""
    rng = random.Random(seed)
    a.cyl(0, 0, 0, 0.42, 0.4, "CTY_Bark", 10, r_top=0.3)
    a.cyl(0, 0, 0.4, 0.3, 2.4, "CTY_Bark", 10, r_top=0.22)
    for k in range(5):
        ang = k / 5 * math.tau + rng.uniform(-0.2, 0.2)
        tube(a, (0, 0, 2.6), (math.cos(ang) * 2.0, math.sin(ang) * 2.0, 4.3), 0.12, "CTY_Bark", 6)
    for k in range(9):
        ang = k / 9 * math.tau + rng.uniform(-0.2, 0.2)
        r = rng.uniform(1.7, 2.5)
        blob(a, math.cos(ang) * r, math.sin(ang) * r, 4.6 + rng.uniform(-0.2, 0.3), 1.35, (1, 1, 0.55),
             seed * 13 + k, "CTY_Leaf", 2, 0.16)
    blob(a, 0, 0, 5.1, 2.0, (1, 1, 0.45), seed + 5, "CTY_Leaf", 2, 0.12)
    # bangku melingkar batu di bawah pohon
    for k in range(8):
        ang = k / 8 * math.tau
        rbox(a, math.cos(ang) * 1.05, math.sin(ang) * 1.05, math.degrees(ang) + 90,
             -0.42, 0.42, -0.18, 0.18, 0.0, 0.44, "CTY_Andesite", 0.01)


def pot_bunga(a):
    """Bak tanaman beton 1,6 x 0,6 m dengan perdu & bunga (pembatas trotoar)."""
    a.box(-0.8, 0.8, -0.3, 0.3, 0, 0.55, "CTY_Concrete", 0.02)
    a.box(-0.72, 0.72, -0.22, 0.22, 0.5, 0.56, "CTY_Soil", 0)
    for k, x in enumerate((-0.48, 0.0, 0.48)):
        bush(a, x, 0, 0.72, 0.3, 3, 40 + k, "CTY_Plant")
    for k, x in enumerate((-0.25, 0.25, 0.62, -0.62)):
        blob(a, x, -0.12, 0.92, 0.07, (1, 1, 1), 50 + k, ("CTY_Pink", "CTY_Red", "CTY_Yellow", "CTY_Pink")[k], 1, 0.2)


def meja_kafe(a):
    """Set kafe trotoar: meja bundar, 4 kursi rotan sintetis, payung krem bertiang."""
    a.cyl(0, 0, 0, 0.25, 0.04, "CTY_Charcoal", 14)
    a.cyl(0, 0, 0.04, 0.035, 0.7, "CTY_Charcoal", 8)
    a.cyl(0, 0, 0.72, 0.42, 0.04, "CTY_Teak", 18)
    for k in range(4):
        ang = k * math.pi / 2 + math.pi / 4
        cx, cy = math.cos(ang) * 0.75, math.sin(ang) * 0.75
        d = math.degrees(ang)
        rbox(a, cx, cy, d, -0.22, 0.22, -0.22, 0.22, 0.42, 0.47, "CTY_Teak", 0.01)
        rbox(a, cx, cy, d, 0.18, 0.22, -0.21, 0.21, 0.47, 0.85, "CTY_Teak", 0.006)
        for lx, ly in ((-0.18, -0.18), (0.18, -0.18), (-0.18, 0.18), (0.18, 0.18)):
            rbox(a, cx, cy, d, lx - 0.015, lx + 0.015, ly - 0.015, ly + 0.015, 0, 0.42, "CTY_Charcoal", 0)
    a.cyl(0, 0, 0.76, 0.02, 1.7, "CTY_Teak", 6)
    a.cyl(0, 0, 2.05, 1.1, 0.35, "CTY_AwningCream", 12, r_top=0.05)
    a.cyl(0, 0, 1.98, 1.1, 0.07, "CTY_AwningCream", 12)
    for x, y in ((-0.15, 0.1), (0.18, -0.1)):  # cangkir kopi
        a.cyl(x, y, 0.76, 0.04, 0.08, "CTY_White", 8)


def gerobak_bakso(a):
    """Gerobak bakso pikul-dorong: lemari kaca etalase, panci kuah, atap seng, roda sepeda,
    tulisan 'BAKSO MALANG', bangku plastik pembeli."""
    a.box(-0.9, 0.9, -0.35, 0.35, 0.45, 1.05, "CTY_Teak", 0.01)
    a.box(-0.88, 0.88, -0.37, -0.35, 0.55, 0.95, "CTY_SignBlue", 0)
    a.text("BAKSO MALANG", 0, -0.372, 0.75, 0.15, "CTY_Yellow", "-Y", 0.004, max_w=1.6)
    a.box(-0.9, 0.1, -0.33, 0.33, 1.05, 1.5, "CTY_Glass", 0.004)
    for k in range(3):
        blob(a, -0.6 + k * 0.25, 0, 1.12, 0.06, (1, 1, 1), k, "CTY_Paper", 1, 0.1)
    a.cyl(0.5, 0, 1.05, 0.25, 0.4, "CTY_Steel", 14)
    a.cyl(0.5, 0, 1.45, 0.26, 0.03, "CTY_Steel", 14)
    for x in (-0.85, 0.85):
        a.box(x - 0.025, x + 0.025, -0.3, -0.25, 1.05, 2.0, "CTY_Steel", 0)
        a.box(x - 0.025, x + 0.025, 0.25, 0.3, 1.05, 2.0, "CTY_Steel", 0)
    a.box(-1.05, 1.05, -0.5, 0.5, 2.0, 2.05, "CTY_Alu", 0.004)
    for sx in (-1, 1):
        w = a.add(shapes.torus(f"{a.name}_W{len(a.parts)}", 0.3, 0.025, a.coll, material("CTY_Rubber"),
                               loc=(0.45, sx * 0.42, 0.33), seg=16, ring=5))
        w.rotation_euler = (math.radians(90), 0, 0)
    a.box(-0.95, -0.85, -0.05, 0.05, 0.0, 0.45, "CTY_Teak", 0)
    tube(a, (-0.9, -0.3, 0.9), (-1.35, -0.3, 0.95), 0.02, "CTY_Steel", 5)
    tube(a, (-0.9, 0.3, 0.9), (-1.35, 0.3, 0.95), 0.02, "CTY_Steel", 5)
    for x in (-0.5, 0.4):
        a.cyl(x, -0.75, 0, 0.16, 0.42, "CTY_Red", 10, r_top=0.13)


# =================================================================== kendaraan statis
def car(a, kind="sedan", paint="CTY_CarWhite", plate_text="B 1745 AG", taxi=False):
    """Mobil statis berparkir (depan -Y): bodi bawah diekstrusi dari profil samping, kabin kaca gelap
    lebih sempit, atap cat, roda + velg, lampu, gril, bumper, spion, pelat nomor hitam."""
    if kind == "sedan":
        L, Wd = 4.5, 1.74
        low = [(-2.25, 0.32), (2.25, 0.32), (2.25, 0.72), (2.12, 0.92), (1.25, 0.98), (-1.3, 0.98), (-2.15, 0.86),
               (-2.25, 0.68)]
        cab = [(-1.25, 0.97), (1.2, 0.97), (0.65, 1.44), (-0.55, 1.46)]
    else:  # mpv
        L, Wd = 4.4, 1.73
        low = [(-2.2, 0.34), (2.2, 0.34), (2.2, 0.8), (2.12, 1.0), (-1.45, 1.0), (-2.12, 0.92), (-2.2, 0.72)]
        cab = [(-1.5, 0.99), (2.08, 0.99), (2.02, 1.7), (-0.6, 1.72)]
    hw = Wd / 2
    prism(a, low, -hw, hw, paint, 0.03)
    prism(a, cab, -hw + 0.1, hw - 0.1, "CTY_GlassDark", 0.01)
    # atap cat di atas kabin + pilar B
    ys = [p[0] for p in cab]
    top_z = max(p[1] for p in cab)
    y0 = min(p[0] for p in cab[2:])
    y1 = max(p[0] for p in cab[2:])
    a.box(-hw + 0.12, hw - 0.12, y0 - 0.05, y1 + 0.05, top_z - 0.02, top_z + 0.05, paint, 0.02)
    for sx in (-1, 1):
        a.box(sx * (hw - 0.11) - 0.02, sx * (hw - 0.11) + 0.02, (y0 + y1) / 2 - 0.06, (y0 + y1) / 2 + 0.06,
              0.98, top_z, paint, 0)
    # roda (4) + velg
    for wy in ((-L / 2 + 0.78), (L / 2 - 0.75)):
        for sx in (-1, 1):
            # cyl berdasar di loc, diputar +90 di Y -> memanjang ke +X dari loc
            a.cyl(hw - 0.23 if sx > 0 else -hw + 0.01, wy, 0.32, 0.32, 0.22, "CTY_Rubber", 14, rot=(0, 90, 0))
            a.cyl(hw - 0.005 if sx > 0 else -hw - 0.015, wy, 0.32, 0.2, 0.02, "CTY_Chrome", 10, rot=(0, 90, 0))
    # lampu, gril, bumper, pelat
    fy, ry = -L / 2, L / 2
    for sx in (-1, 1):
        a.box(sx * 0.62 - 0.2, sx * 0.62 + 0.2, fy - 0.01, fy + 0.04, 0.68, 0.8, "CTY_Headlight", 0.005)
        a.box(sx * 0.66 - 0.17, sx * 0.66 + 0.17, ry - 0.04, ry + 0.01, 0.75, 0.88, "CTY_Taillight", 0.005)
        a.box(sx * (hw + 0.01) - 0.06, sx * (hw + 0.01) + 0.06, fy + 1.2, fy + 1.3, 0.98, 1.08, paint, 0.01)
    a.box(-0.42, 0.42, fy - 0.015, fy + 0.04, 0.5, 0.66, "CTY_Black", 0.004)
    a.box(-hw + 0.02, hw - 0.02, fy - 0.06, fy + 0.2, 0.3, 0.46, "CTY_Charcoal", 0.03)
    a.box(-hw + 0.02, hw - 0.02, ry - 0.2, ry + 0.06, 0.3, 0.46, "CTY_Charcoal", 0.03)
    for yy, face in ((fy - 0.065, "-Y"), (ry + 0.065, "+Y")):
        a.box(-0.25, 0.25, min(yy, yy + (0.01 if face == "-Y" else -0.01)), max(yy, yy + (0.01 if face == "-Y" else -0.01)),
              0.33, 0.44, "CTY_Black", 0)
        a.text(plate_text, 0, yy - 0.002 if face == "-Y" else yy + 0.002, 0.385, 0.075, "CTY_White", face, 0.0,
               max_w=0.46)
    if taxi:
        a.box(-0.28, 0.28, -0.12, 0.12, top_z + 0.05, top_z + 0.22, "CTY_Yellow", 0.02)
        a.text("TAKSI", 0, -0.125, top_z + 0.135, 0.1, "CTY_SignBlue", "-Y", 0.0)
        a.text("TAKSI", 0, 0.125, top_z + 0.135, 0.1, "CTY_SignBlue", "+Y", 0.0)
        for sx in (-1, 1):
            a.box(sx * (hw + 0.002) - 0.003, sx * (hw + 0.002) + 0.003, -0.9, 0.9, 0.62, 0.7, "CTY_Yellow", 0)


def mobil_sedan_putih(a):
    car(a, "sedan", "CTY_CarWhite", "B 1745 AG")


def mobil_sedan_merah(a):
    car(a, "sedan", "CTY_CarRed", "B 2208 KT")


def mobil_mpv_silver(a):
    car(a, "mpv", "CTY_CarSilver", "D 1290 AA")


def mobil_mpv_hitam(a):
    car(a, "mpv", "CTY_CarBlack", "B 9017 AGR")


def taksi(a):
    car(a, "sedan", "CTY_CarBlue", "B 1503 TX", taxi=True)


def angkot(a):
    """Angkot (mikrolet) toska: bodi kotak minibus, kaca keliling, pintu geser samping terbuka di kiri,
    bangku penumpang memanjang, strip putih, papan trayek 'KOTA - TERMINAL' di atap."""
    L, W, H = 3.9, 1.6, 1.9
    hw = W / 2
    a.box(-hw, hw, -L / 2 + 0.45, L / 2, 0.32, H, "CTY_Angkot", 0.05)
    prism(a, [(-L / 2, 0.32), (-L / 2 + 0.5, 0.32), (-L / 2 + 0.5, 1.75), (-L / 2 + 0.2, 1.65), (-L / 2, 1.0)],
          -hw, hw, "CTY_Angkot", 0.03)
    # kaca: depan miring, samping pita, belakang
    a.box(-hw + 0.06, hw - 0.06, -L / 2 + 0.2, -L / 2 + 0.26, 1.05, 1.62, "CTY_GlassDark", 0).rotation_euler = \
        (math.radians(-18), 0, 0)
    for sx in (-1, 1):
        a.box(sx * hw - 0.01 if sx > 0 else -hw - 0.01, sx * hw + 0.01 if sx > 0 else -hw + 0.01, -1.4, 1.85,
              1.15, 1.65, "CTY_GlassDark", 0)
        a.box(sx * hw - 0.012 if sx > 0 else -hw - 0.012, sx * hw + 0.012 if sx > 0 else -hw + 0.012, -1.95,
              1.95, 0.75, 0.82, "CTY_White", 0)
    a.box(-hw + 0.1, hw - 0.1, L / 2 - 0.01, L / 2 + 0.01, 1.15, 1.65, "CTY_GlassDark", 0)
    # pintu samping terbuka di sisi kiri kendaraan (+X lokal; lalu lintas lajur kiri -> sisi trotoar)
    a.box(hw - 0.03, hw + 0.02, -0.75, 0.15, 0.35, 1.7, "CTY_Charcoal", 0)
    a.box(hw - 0.45, hw - 0.1, -0.6, 1.7, 0.35, 0.75, "CTY_Navy", 0.01)
    # roda
    for wy in (-L / 2 + 0.7, L / 2 - 0.6):
        for sx in (-1, 1):
            a.cyl(hw - 0.2 if sx > 0 else -hw + 0.0, wy, 0.3, 0.3, 0.2, "CTY_Rubber", 14, rot=(0, 90, 0))
            a.cyl(hw - 0.005 if sx > 0 else -hw - 0.015, wy, 0.3, 0.17, 0.02, "CTY_Chrome", 10, rot=(0, 90, 0))
    for sx in (-1, 1):
        a.box(sx * 0.55 - 0.15, sx * 0.55 + 0.15, -L / 2 - 0.02, -L / 2 + 0.02, 0.62, 0.74, "CTY_Headlight", 0.004)
        a.box(sx * 0.6 - 0.1, sx * 0.6 + 0.1, L / 2 - 0.01, L / 2 + 0.02, 0.6, 0.8, "CTY_Taillight", 0.004)
    a.box(-hw, hw, -L / 2 - 0.06, -L / 2 + 0.1, 0.3, 0.45, "CTY_Charcoal", 0.02)
    a.box(-hw, hw, L / 2 - 0.1, L / 2 + 0.06, 0.3, 0.45, "CTY_Charcoal", 0.02)
    # papan trayek di atap + rak
    a.box(-0.6, 0.6, -L / 2 + 0.6, -L / 2 + 0.68, H, H + 0.28, "CTY_Yellow", 0.006)
    a.text("KOTA - TERMINAL", 0, -L / 2 + 0.595, H + 0.14, 0.12, "CTY_Black", "-Y", 0.0, max_w=1.1)
    for x in (-0.6, 0.6):
        a.box(x - 0.02, x + 0.02, -0.5, 1.6, H, H + 0.12, "CTY_Steel", 0)
    a.text("03", -hw - 0.012, 0.5, 0.98, 0.24, "CTY_White", "-X", 0.0)
    a.box(-0.25, 0.25, -L / 2 - 0.07, -L / 2 - 0.06, 0.32, 0.43, "CTY_Black", 0)
    a.text("F 1803 AB", 0, -L / 2 - 0.072, 0.375, 0.075, "CTY_White", "-Y", 0.0, max_w=0.46)


def motor(a, x, y, paint, rot=0.0):
    """Sepeda motor bebek/skuter parkir (panjang sepanjang Y lokal setelah rot)."""
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))

    def T(px, py, pz):
        return (x + px * c - py * s, y + px * s + py * c, pz)
    for wy in (-0.65, 0.65):
        w = a.add(shapes.torus(f"{a.name}_Wh{len(a.parts)}", 0.24, 0.05, a.coll, material("CTY_Rubber"),
                               loc=T(0, wy, 0.29), seg=14, ring=5))
        w.rotation_euler = (0, math.radians(90), math.radians(rot))
    rbox(a, x, y, rot, -0.16, 0.16, -0.5, 0.45, 0.35, 0.7, paint, 0.04)
    rbox(a, x, y, rot, -0.14, 0.14, -0.1, 0.55, 0.7, 0.82, "CTY_Black", 0.03)
    rbox(a, x, y, rot, -0.1, 0.1, 0.45, 0.75, 0.45, 0.62, "CTY_Charcoal", 0.02)   # knalpot/mesin
    tube(a, T(0, -0.62, 0.3), T(0, -0.5, 1.0), 0.025, "CTY_Steel", 5)
    tube(a, T(-0.32, -0.5, 1.0), T(0.32, -0.5, 1.0), 0.018, "CTY_Black", 5)
    rbox(a, x, y, rot, -0.18, 0.18, -0.62, -0.5, 0.4, 0.98, paint, 0.03)
    rbox(a, x, y, rot, -0.06, 0.06, -0.66, -0.62, 0.86, 0.94, "CTY_Headlight", 0)


def parkir_motor(a):
    """Deret 4 sepeda motor parkir miring di depan ruko (pemandangan khas kota Indonesia)."""
    a.box(-1.7, 1.7, -0.95, 0.95, 0, 0.02, "CTY_Concrete", 0)
    for i, p in enumerate(("CTY_Red", "CTY_Black", "CTY_SignBlue", "CTY_White")):
        motor(a, -1.2 + i * 0.8, 0.0, p, 15)


BUILDERS = {
    "balai-kota": balai_kota,
    "menara-kantor": menara_kantor,
    "apartemen": apartemen,
    "kantor-pos": kantor_pos,
    "gedung-bank": gedung_bank,
    "ruko-a": ruko_a,
    "ruko-b": ruko_b,
    "ruko-c": ruko_c,
    "ruko-d": ruko_d,
    "ruko-e": ruko_e,
    "ruko-f": ruko_f,
    "pendopo": pendopo,
    "tugu-kota": tugu_kota,
    "halte-bus": halte_bus,
    "lampu-jalan": lampu_jalan,
    "lampu-lalulintas": lampu_lalulintas,
    "rambu-jalan": rambu_jalan,
    "bangku-kota": bangku_kota,
    "tempat-sampah": tempat_sampah,
    "pohon-glodokan": pohon_glodokan,
    "pohon-trembesi": pohon_trembesi,
    "pot-bunga": pot_bunga,
    "meja-kafe": meja_kafe,
    "gerobak-bakso": gerobak_bakso,
    "mobil-sedan-putih": mobil_sedan_putih,
    "mobil-sedan-merah": mobil_sedan_merah,
    "mobil-mpv-silver": mobil_mpv_silver,
    "mobil-mpv-hitam": mobil_mpv_hitam,
    "taksi": taksi,
    "angkot": angkot,
    "parkir-motor": parkir_motor,
}
