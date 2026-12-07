"""Desain rumah AGORA. Satu fungsi per rumah, dibangun dari komponen di kit.py.

Setiap desain mengikuti satu gambar referensi di examples/ dan menempati satu slot rumah lama di map
(map-generator/village.py). Ukuran dinding rumah sama dengan rumah lama di slot itu, jadi rintangan
navigasi dan sebaran pohon di map tidak berubah.

Fungsi desain mengembalikan dict info: ukuran badan rumah dan jangkauan terjauh (atap, tangga, teras),
yang dipakai build.py untuk memeriksa tabrakan dengan benda lain di map.
"""
import math
import random

import kit
from kit import Builder, T, Rz, wall_frame

PLINTH = 0.5


def floor_facade(b, rng, side, W, D, z0, z1, items, shutter, braces=True, mid_rail=None, post_w=0.18):
    """Satu lantai di satu dinding: tiang di ujung dan di kiri-kanan tiap bukaan, balok atas-bawah,
    penopang miring di panel kosong yang lebar, lalu jendela/pintu/lentera.
    items: dict dengan 'type' = window | door | lantern dan posisi 'u' (+ opsi lain)."""
    m, L = wall_frame(side, W, D)
    b.push(m)
    posts = {-L / 2 + post_w / 2, L / 2 - post_w / 2}
    for it in items:
        if it["type"] in ("window", "door"):
            half = it.get("w", 0.9 if it["type"] == "window" else 1.05) / 2
            extra = 0.62 if (it["type"] == "window" and it.get("shutter", shutter)) else 0.3
            for s in (-1, 1):
                posts.add(round(it["u"] + s * (half + extra), 3))
    posts = sorted(p for p in posts if -L / 2 <= p <= L / 2)
    rails = [mid_rail] if mid_rail else []
    kit.half_timber(b, L, z0, z1, posts, rails=rails, w=post_w)
    if braces:
        for p0, p1 in zip(posts, posts[1:]):
            gap = p1 - p0
            busy = any(p0 < it["u"] < p1 for it in items if it["type"] in ("window", "door"))
            if gap > 1.0 and not busy:
                # penopang silang (X) seperti gambar referensi
                a, c = p0 + post_w / 2, p1 - post_w / 2
                lo, hi = z0 + post_w, z1 - post_w
                b.beam("timber", (a, -0.05, lo), (c, -0.05, hi), post_w * 0.8, 0.1)
                b.beam("timber", (a, -0.05, hi), (c, -0.05, lo), post_w * 0.8, 0.1)
    for it in items:
        t = it["type"]
        if t == "window":
            kit.window(b, rng, it["u"], it.get("z", z0 + (z1 - z0) * 0.55), w=it.get("w", 0.9), h=it.get("h", 1.1),
                       shutter=it.get("shutter", shutter), box=it.get("box", True), shutter_cut=it.get("cut", False))
        elif t == "door":
            kit.door(b, it["u"], z0, w=it.get("w", 1.05), h=it.get("h", 2.05), arched=it.get("arched", True),
                     surround=it.get("surround", "stone"), rng=rng)
        elif t == "lantern":
            kit.lantern(b, it["u"], it["z"], side=it.get("side", 1))
    b.pop()


def start(name, seed):
    rng = random.Random(seed)
    body = Builder(f"Body_{name}", seed)
    found = Builder(f"Foundation_{name}", seed + 1000)
    return rng, body, found


# ============================================================== 1. timber_house
# Referensi: examples/Meshy_AI_medieval_timber_house.png
# Slot: barat laut (-27, -19), denah lama 11 x 8, dua lantai, genteng merah, daun jendela biru.


def timber_house(coll, parent):
    name = "timber_house"
    rng, b, f = start(name, 11)
    W, D = 11.0, 8.0
    J = 0.25  # lantai atas menjorok (jetty) ke depan dan samping
    Wu, Du = W + 2 * 0.15, D + 2 * J
    z1 = PLINTH + 2.8  # atas lantai dasar
    z2 = z1 + 0.22  # balok lantai
    z3 = z2 + 2.6  # atas lantai dua
    shutter = "shutter_blue"

    # alas batu, tangga, paving depan pintu
    kit.stone_plinth(f, rng, W, D, PLINTH)
    door_u = -0.36  # tepat di ujung jalan setapak dari alun-alun (diukur dari PATH_POLY map, lebar jalan 2.4 m)
    m, _ = wall_frame("front", W, D)
    f.push(m)
    kit.steps(f, rng, door_u, PLINTH, w=1.7, n=2)
    f.pop()
    kit.flagstones(f, rng, door_u - 1.4, door_u + 1.4, -D / 2 - 1.95, -D / 2 - 0.85, z=0.03)

    # lantai dasar
    kit.plaster_walls(b, W, D, PLINTH, z1)
    floor_facade(b, rng, "front", W, D, PLINTH, z1, [
        # jarak antar bukaan dijaga: daun jendela menjangkau +-1.06 m dari tengah jendela, bingkai pintu +-0.8 m
        dict(type="window", u=-3.4),
        dict(type="door", u=door_u, arched=True, surround="stone"),
        dict(type="lantern", u=door_u + 1.05, z=PLINTH + 2.0),
        dict(type="window", u=2.0), dict(type="window", u=4.2),
    ], shutter)
    floor_facade(b, rng, "left", W, D, PLINTH, z1, [dict(type="window", u=-1.4), dict(type="window", u=1.6)], shutter)
    floor_facade(b, rng, "right", W, D, PLINTH, z1, [dict(type="window", u=0.0)], shutter)
    floor_facade(b, rng, "back", W, D, PLINTH, z1, [dict(type="window", u=-2.5, box=False), dict(type="window", u=2.5, box=False)], shutter)

    # balok lantai dan konsol jetty
    b.box("timber_dark", (0, 0, z1 + 0.11), (Wu + 0.12, Du + 0.12, 0.22))
    for side in ("front", "left", "right"):
        m, L = wall_frame(side, W, D)
        b.push(m)
        kit.corbels(b, L, z1, max(3, int(L / 1.6)), depth=J + 0.08 if side == "front" else 0.23)
        b.pop()

    # lantai dua
    kit.plaster_walls(b, Wu, Du, z2, z3)
    floor_facade(b, rng, "front", Wu, Du, z2, z3, [
        dict(type="window", u=-3.6), dict(type="window", u=-0.2), dict(type="window", u=3.4),
    ], shutter)
    floor_facade(b, rng, "left", Wu, Du, z2, z3, [dict(type="window", u=0.0)], shutter)
    floor_facade(b, rng, "right", Wu, Du, z2, z3, [dict(type="window", u=-1.6), dict(type="window", u=1.8)], shutter)
    floor_facade(b, rng, "back", Wu, Du, z2, z3, [dict(type="window", u=0.0, box=False)], shutter)

    # atap genteng merah, curam
    rh = 4.4
    X, Y, z_eave, rr = kit.gable_roof(b, rng, "clay", Wu, Du, z3, rh, ox=0.45, oy=0.6, gable_posts=2)
    slope = rh / (Du / 2)
    # jendela loteng di kedua dinding segitiga
    for side in ("left", "right"):
        m, _ = wall_frame(side, Wu, Du)
        b.push(m)
        kit.window(b, rng, 0.0, z3 + 1.35, w=0.8, h=1.0, shutter=shutter, box=True)
        b.pop()

    # jendela atap (cross gable) di lereng depan, mundur 0.9 m dari dinding
    yd = -Du / 2 + 0.9
    kit.dormer(b, rng, "clay", -2.2, yd, z3 + slope * 0.9, 2.5, 1.75, 3.2, shutter=shutter, rise=1.25)

    # cerobong di belakang kanan, menembus atap
    kit.chimney(b, rng, Wu / 2 - 1.3, 1.1, z3 + 0.4, z3 + rh + 1.3, size=1.0, pots=2)

    # pot bunga tong di samping pintu
    kit.barrel_planter(b, rng, door_u - 1.3, -D / 2 - 0.45, 0.0)

    b.finish(coll, parent)
    f.finish(coll, parent)
    top = z3 + rh + 1.9
    return dict(id=name, W=W, D=D, volumes=[
        ("badan", -W / 2 - 0.15, W / 2 + 0.15, -D / 2 - 0.15, D / 2 + 0.15, 0.0, z1),
        ("lantai atas", -Wu / 2 - 0.15, Wu / 2 + 0.15, -Du / 2 - 0.15, Du / 2 + 0.15, z1 - 0.55, z_eave),  # + konsol jetty
        ("tangga+paving", door_u - 2.0, door_u + 1.45, -D / 2 - 1.95, -D / 2, 0.0, 1.0),
        # ujung bulat jalan setapak (jari-jari 1.2 m) masuk ke bawah alas di belakang tangga; volume datar (z 0..0)
        ("lorong", door_u - 1.3, door_u + 1.3, -D / 2, -D / 2 + 1.3, 0.0, 0.0),
        ("atap", -X - 0.05, X + 0.05, -Y - 0.05, Y + 0.05, z_eave - 0.2, top),
    ])


# ============================================================== 2. cottage_thatch
# Referensi: examples/Meshy_AI_medieval_cottage_diorama.png
# Slot: utara (-4, -27), denah lama 8 x 6.5, satu lantai, atap jerami emas, daun jendela hijau.
# Seperti gambar, pintu ada di dinding segitiga (gable): bubungan atap sejajar sumbu depan-belakang (Y).


def cottage_thatch(coll, parent):
    name = "cottage_thatch"
    rng, b, f = start(name, 22)
    W, D = 8.0, 6.5
    z1 = PLINTH + 2.6  # atas dinding
    shutter = "shutter_green"
    door_u = -2.07  # ujung jalan setapak dari alun-alun (lebar jalan 2.8 m)

    # alas batu, tangga, paving depan pintu
    kit.stone_plinth(f, rng, W, D, PLINTH)
    m, _ = wall_frame("front", W, D)
    f.push(m)
    kit.steps(f, rng, door_u, PLINTH, w=1.5, n=2)
    f.pop()
    kit.flagstones(f, rng, door_u - 1.2, door_u + 1.2, -D / 2 - 1.7, -D / 2 - 0.8, z=0.03)

    # dinding: rangka kayu, pintu papan berkusen kayu (tanpa lengkung, seperti gambar)
    kit.plaster_walls(b, W, D, PLINTH, z1)
    floor_facade(b, rng, "front", W, D, PLINTH, z1, [
        dict(type="door", u=door_u, arched=False, surround="timber"),
        dict(type="window", u=1.3, box=False),
    ], shutter)
    floor_facade(b, rng, "left", W, D, PLINTH, z1, [dict(type="window", u=0.0)], shutter)
    floor_facade(b, rng, "right", W, D, PLINTH, z1, [dict(type="window", u=0.6)], shutter)
    floor_facade(b, rng, "back", W, D, PLINTH, z1, [dict(type="window", u=0.0, box=False)], shutter)

    # atap jerami: bangun dengan bubungan sejajar X lalu putar 90 derajat, jadi segitiga di depan dan belakang
    # Jerami digeser 0.35 m ke depan: teritis depan lebar (seperti gambar), teritis belakang pendek supaya
    # tidak menyentuh tajuk pohon di belakang rumah. Dinding segitiga tetap di dinding.
    rh, ox, oy, shift = 3.4, 0.6, 0.6, 0.35
    b.push(Rz(math.pi / 2))
    kit.gable_end(b, D, W, z1, rh, posts=1)
    X, Y = D / 2 + ox, W / 2 + oy
    drop = rh / (W / 2) * oy
    z_eave = z1 - drop
    b.push(T(-shift, 0, 0))  # sumbu x bingkai berputar = sumbu y rumah; -x = ke depan
    kit.thatch_roof(b, rng, X, Y, z_eave, rh + drop)
    b.pop()
    b.pop()
    # ujung kasau yang menonjol di bawah tepi jerami, dinding segitiga depan
    for i in range(1, 5):
        t = i / 5
        for s in (-1, 1):
            x = s * (W / 2) * (1 - t)
            z = z1 + rh * t - 0.05
            b.box("timber_dark", (x, -D / 2 - 0.25, z), (0.14, 0.5, 0.14))

    # cerobong batu di lereng kanan, satu pipa tanah liat
    cx, cy = 1.7, 1.2
    z_roof = z1 + rh * (1 - cx / (W / 2))
    kit.chimney(b, rng, cx, cy, z1 - 0.2, z_roof + 1.3, size=0.85, pots=1)

    b.finish(coll, parent)
    f.finish(coll, parent)
    top = z1 + rh + 1.0
    return dict(id=name, W=W, D=D, volumes=[
        ("badan", -W / 2 - 0.15, W / 2 + 0.15, -D / 2 - 0.15, D / 2 + 0.15, 0.0, z_eave),
        ("tangga+paving", door_u - 1.6, door_u + 1.6, -D / 2 - 1.75, -D / 2, 0.0, 1.0),
        # ujung bulat jalan setapak (jari-jari 1.4 m) masuk ke bawah alas di belakang tangga; volume datar (z 0..0)
        ("lorong", door_u - 1.5, door_u + 1.5, -D / 2, -D / 2 + 1.5, 0.0, 0.0),
        # jerami lebih tebal dari dek: tambah 0.6 m di tepi, dan cerobong
        ("atap", -Y - 0.6, Y + 0.6, -X - shift - 0.4, X - shift + 0.4, z_eave - 0.6, max(top, z_roof + 2.0)),
    ])


# ============================================================== 3. townhouse_slate
# Referensi: examples/Meshy_AI_medieval_timber_townhouse.png
# Slot: timur laut (19, -22), denah lama 11 x 8, dua lantai, atap batu sabak, dua jendela atap, atap kecil di atas
# pintu, daun jendela merah. Jalur 8 di map (island.py) mulai di pintu depan, menembus bawah rumah, lalu keluar tepat
# di dinding belakang menuju bukit; jadi rumah ini punya pintu belakang di ujung jalur itu (lorong depan-belakang).


def porch(b, rng, u, y_wall, z_eave, rise, half_w, depth, kind="slate"):
    """Atap kecil pelana di atas pintu: dua tiang kayu di atas umpak batu, balok, penopang lengkung, atap genteng
    dengan bubungan tegak lurus dinding. y_wall = muka dinding (bingkai rumah, depan di -y)."""
    yp = y_wall - depth + 0.2  # tiang
    for s in (-1, 1):
        x = u + s * (half_w - 0.25)
        b.box(rng.choice(("stone", "stone_light")), (x, yp, 0.22), (0.32, 0.32, 0.44), win=True)
        b.beam("timber", (x, yp, 0.44), (x, yp, z_eave), 0.16, 0.16, normal=(0, -1, 0))
        b.beam("timber", (x, yp, z_eave - 0.55), (x, y_wall - 0.05, z_eave - 0.05), 0.12, 0.1, normal=(1, 0, 0))
        b.beam("timber", (x, yp, z_eave), (x, y_wall, z_eave), 0.16, 0.16, normal=(1, 0, 0))
    b.box("timber", (u, yp, z_eave - 0.08), (2 * half_w - 0.3, 0.16, 0.16))
    # dinding segitiga terbuka: kasau + tiang raja
    b.beam("timber", (u - half_w + 0.1, yp - 0.02, z_eave), (u, yp - 0.02, z_eave + rise - 0.05), 0.14, 0.1)
    b.beam("timber", (u + half_w - 0.1, yp - 0.02, z_eave), (u, yp - 0.02, z_eave + rise - 0.05), 0.14, 0.1)
    b.beam("timber", (u, yp - 0.02, z_eave), (u, yp - 0.02, z_eave + rise - 0.1), 0.12, 0.1)
    # atap: bubungan sejajar Y (diputar 90 derajat), dari dinding sampai sedikit di depan tiang
    b.push(T(u, y_wall - depth / 2, 0) @ Rz(math.pi / 2))
    sx, sy = depth / 2, half_w
    kit.tile_roof(b, rng, sx, sy, z_eave, rise, kind=kind, tile=(0.4, 0.32), deck=0.08)
    kit.barge_boards(b, sx, sy, z_eave, rise, w=0.16, t=0.08)
    b.pop()


def jetty_corbels(b, L, z, depth, skip=()):
    """Konsol jetty (seperti kit.corbels) tetapi melewati rentang u tertentu, mis. di atas atap pintu."""
    n = max(3, int(L / 1.6))
    for i in range(n):
        u = -L / 2 + 0.3 + i * (L - 0.6) / max(1, n - 1)
        if any(a <= u <= c for a, c in skip):
            continue
        b.box("timber_dark", (u, -depth / 2, z - 0.1), (0.16, depth, 0.16))
        b.beam("timber_dark", (u, -0.02, z - 0.5), (u, -depth + 0.04, z - 0.14), 0.14, 0.12, normal=(1, 0, 0))


def townhouse_slate(coll, parent):
    name = "townhouse_slate"
    rng, b, f = start(name, 33)
    W, D = 11.0, 8.0
    J = 0.25
    Wu, Du = W + 2 * 0.15, D + 2 * J
    z1 = PLINTH + 2.8
    z2 = z1 + 0.22
    z3 = z2 + 2.6
    shutter = "shutter_red"
    door_u = 0.76  # ujung jalur 3 (dari alun-alun) di dinding depan
    back_x = 1.72  # titik jalur 8 di dinding belakang (koordinat x rumah)

    # alas batu, tangga depan + belakang, paving
    kit.stone_plinth(f, rng, W, D, PLINTH)
    m, _ = wall_frame("front", W, D)
    f.push(m)
    kit.steps(f, rng, door_u, PLINTH, w=1.5, n=2)
    f.pop()
    # jalur 3 datang miring dari kanan depan: paving dilebarkan ke kanan mengikuti jalan
    kit.flagstones(f, rng, door_u - 1.5, door_u + 2.0, -D / 2 - 2.0, -D / 2 - 0.85, z=0.03)
    m, _ = wall_frame("back", W, D)
    f.push(m)
    kit.steps(f, rng, -back_x, PLINTH, w=1.3, n=2)
    f.pop()
    kit.flagstones(f, rng, back_x - 1.1, back_x + 1.1, D / 2 + 0.85, D / 2 + 1.75, z=0.03)

    # lantai dasar
    kit.plaster_walls(b, W, D, PLINTH, z1)
    floor_facade(b, rng, "front", W, D, PLINTH, z1, [
        dict(type="window", u=-3.3),
        dict(type="door", u=door_u, arched=True, surround="stone"),
        dict(type="window", u=3.7),
    ], shutter)
    floor_facade(b, rng, "left", W, D, PLINTH, z1, [dict(type="window", u=-1.5, shutter=None, box=False),
                                                     dict(type="window", u=1.5, shutter=None, box=False)], shutter)
    floor_facade(b, rng, "right", W, D, PLINTH, z1, [dict(type="window", u=-1.5, shutter=None, box=False),
                                                      dict(type="window", u=1.5, shutter=None, box=False)], shutter)
    floor_facade(b, rng, "back", W, D, PLINTH, z1, [
        dict(type="window", u=2.6, box=False),
        dict(type="door", u=-back_x, arched=False, surround="timber"),
        dict(type="window", u=-4.2, box=False),
    ], shutter)
    # lentera tergantung di bawah atap pintu
    m, _ = wall_frame("front", W, D)
    b.push(m)
    kit.lantern(b, door_u, PLINTH + 2.45, side=0)
    b.pop()
    porch(b, rng, door_u, -D / 2, PLINTH + 2.3, 0.62, 1.35, 1.25)

    # balok lantai dan konsol jetty (di depan dilewati di atas atap pintu)
    b.box("timber_dark", (0, 0, z1 + 0.11), (Wu + 0.12, Du + 0.12, 0.22))
    for side in ("front", "left", "right"):
        m, L = wall_frame(side, W, D)
        b.push(m)
        skip = ((door_u - 1.6, door_u + 1.6),) if side == "front" else ()
        jetty_corbels(b, L, z1, J + 0.08 if side == "front" else 0.23, skip=skip)
        b.pop()

    # lantai dua
    kit.plaster_walls(b, Wu, Du, z2, z3)
    floor_facade(b, rng, "front", Wu, Du, z2, z3, [dict(type="window", u=-3.3, w=1.0), dict(type="window", u=2.6, w=1.0)], shutter)
    floor_facade(b, rng, "left", Wu, Du, z2, z3, [dict(type="window", u=-1.5, shutter=None, box=False),
                                                   dict(type="window", u=1.5, shutter=None, box=False)], shutter)
    floor_facade(b, rng, "right", Wu, Du, z2, z3, [dict(type="window", u=-1.5, shutter=None, box=False),
                                                    dict(type="window", u=1.5, shutter=None, box=False)], shutter)
    floor_facade(b, rng, "back", Wu, Du, z2, z3, [dict(type="window", u=-2.5, box=False), dict(type="window", u=2.5, box=False)], shutter)

    # atap batu sabak curam, dua jendela atap di lereng depan
    rh = 4.2
    X, Y, z_eave, rr = kit.gable_roof(b, rng, "slate", Wu, Du, z3, rh, ox=0.45, oy=0.6, gable_posts=2)
    slope = rh / (Du / 2)
    yd = -Du / 2 + 0.9
    for x in (-2.6, 2.4):
        kit.dormer(b, rng, "slate", x, yd, z3 + slope * 0.9, 2.2, 1.6, 3.0, shutter=None, rise=1.1, box=False)
    for side in ("left", "right"):
        m, _ = wall_frame(side, Wu, Du)
        b.push(m)
        kit.window(b, rng, 0.0, z3 + 1.3, w=0.7, h=0.95, shutter=None, box=False)
        b.pop()

    # cerobong besar di ujung kanan bubungan
    kit.chimney(b, rng, Wu / 2 - 0.75, 0.0, z3 + 0.5, z3 + rh + 1.4, size=1.1, pots=2)

    b.finish(coll, parent)
    f.finish(coll, parent)
    top = z3 + rh + 2.0
    return dict(id=name, W=W, D=D, volumes=[
        ("badan", -W / 2 - 0.15, W / 2 + 0.15, -D / 2 - 0.15, D / 2 + 0.15, 0.0, z1),
        ("lantai atas", -Wu / 2 - 0.15, Wu / 2 + 0.15, -Du / 2 - 0.15, Du / 2 + 0.15, z1 - 0.55, z_eave),  # + konsol jetty
        ("tangga+paving", door_u - 1.6, door_u + 2.1, -D / 2 - 2.05, -D / 2, 0.0, PLINTH + 3.1),  # + atap pintu
        ("tangga+paving", back_x - 1.2, back_x + 1.2, D / 2, D / 2 + 1.8, 0.0, 1.0),
        # jalur 8 menembus rumah dari pintu depan ke pintu belakang (tertutup alas); volume datar (z 0..0)
        ("lorong", min(door_u, back_x) - 1.4, max(door_u, back_x) + 1.4, -D / 2, D / 2, 0.0, 0.0),
        ("atap", -X - 0.05, X + 0.05, -Y - 0.05, Y + 0.05, z_eave - 0.2, top),
    ])


# ============================================================== 4. farmhouse_porch
# Referensi: examples/Meshy_AI_Medieval Farmhouse Cottage.png
# Slot: barat daya (-27, 18), denah lama 9.5 x 7, satu lantai, atap jerami, daun jendela biru.
# Atap jerami turun menaungi beranda kayu di depan. Beranda ada DI DALAM denah lama (badan tertutup hanya 5.3 m di
# belakang), jadi rintangan navigasi tetap sama.


def farmhouse_porch(coll, parent):
    name = "farmhouse_porch"
    rng, b, f = start(name, 44)
    W, D = 9.5, 7.0
    Db = 5.3  # kedalaman badan tertutup
    yb = D / 2 - Db / 2  # pusat badan (bergeser ke belakang)
    y_porch = -D / 2 + 0.2  # garis tiang beranda
    z1 = PLINTH + 2.9  # dinding lebih tinggi supaya tepi jerami di atas beranda tidak menutupi pintu
    shutter = "shutter_blue"
    step_u = 0.06  # ujung jalan setapak dari alun-alun (lebar 2.8 m)
    door_u = -1.0

    # alas batu seluruh denah, tangga ke beranda, batu pijakan
    kit.stone_plinth(f, rng, W, D, PLINTH)
    m, _ = wall_frame("front", W, D)
    f.push(m)
    kit.steps(f, rng, step_u, PLINTH, w=1.5, n=2)
    f.pop()
    kit.flagstones(f, rng, step_u - 1.1, step_u + 1.1, -D / 2 - 1.5, -D / 2 - 0.85, z=0.03)

    # lantai papan beranda (papan memanjang sejajar dinding)
    y = -D / 2 + 0.02
    while y < -D / 2 + (D - Db) - 0.05:
        bw = min(0.24, -D / 2 + (D - Db) - y)
        f.box(rng.choice(("plank", "plank_light", "plank")), (0, y + bw / 2, PLINTH + 0.03), (W - 0.06, bw - 0.025, 0.06))
        y += bw

    # badan tertutup
    b.push(T(0, yb, 0))
    kit.plaster_walls(b, W, Db, PLINTH, z1)
    floor_facade(b, rng, "front", W, Db, PLINTH, z1, [
        dict(type="window", u=-3.4),
        dict(type="door", u=door_u, arched=False, surround="timber"),
        dict(type="lantern", u=door_u + 0.95, z=PLINTH + 2.0),
        # dinaikkan: kotak bunga (bawah 1.42 m) di atas sandaran bangku (atas 1.39 m)
        dict(type="window", u=2.5, z=PLINTH + 1.8),
    ], shutter)
    floor_facade(b, rng, "left", W, Db, PLINTH, z1, [dict(type="window", u=0.3)], shutter)
    floor_facade(b, rng, "right", W, Db, PLINTH, z1, [dict(type="window", u=-0.3, box=False)], shutter)
    floor_facade(b, rng, "back", W, Db, PLINTH, z1, [dict(type="window", u=-2.0, box=False), dict(type="window", u=2.2, box=False)], shutter)
    b.pop()

    # tiang beranda, balok atas, penopang siku
    posts = (-W / 2 + 0.15, step_u - 1.3, step_u + 1.45, W / 2 - 0.15)
    for x in posts:
        b.box("timber_dark", (x, y_porch, PLINTH + 0.12), (0.3, 0.3, 0.18))
        b.beam("timber", (x, y_porch, PLINTH + 0.2), (x, y_porch, z1), 0.2, 0.2, normal=(0, -1, 0))
    b.box("timber", (0, y_porch, z1 + 0.1), (W + 0.1, 0.22, 0.22))
    for x in (posts[0], posts[-1]):
        b.box("timber", (x, (y_porch + (yb - Db / 2)) / 2, z1 + 0.1), (0.22, (yb - Db / 2) - y_porch, 0.22))
    for x, s in ((posts[0], 1), (posts[1], -1), (posts[2], 1), (posts[3], -1)):
        b.beam("timber", (x, y_porch - 0.02, z1 - 0.6), (x + s * 0.55, y_porch - 0.02, z1 - 0.02), 0.12, 0.1)

    # perabot beranda: bangku di bawah jendela, pot tong di samping pintu, keset
    yw = yb - Db / 2  # muka dinding depan badan
    kit.bench(b, 2.5, yw - 0.32, PLINTH, length=1.4)
    kit.barrel_planter(b, rng, door_u - 0.95, yw - 0.4, PLINTH + 0.06, r=0.26, h=0.45)
    b.box("mat_rug", (door_u, yw - 0.42, PLINTH + 0.07), (1.0, 0.55, 0.02))

    # atap jerami seluruh denah (lereng depan menaungi beranda), jendela di dinding segitiga kiri
    rh = 3.3
    X, Y, z_eave, rr = kit.gable_roof(b, rng, "thatch", W, D, z1, rh, ox=0.6, oy=0.45, gable_posts=2)
    m, _ = wall_frame("left", W, D)
    b.push(m)
    kit.window(b, rng, 0.0, z1 + 1.15, w=0.7, h=0.9, shutter=shutter, box=False)
    b.pop()

    # cerobong batu di belakang kanan, menembus jerami
    kit.chimney(b, rng, W / 2 - 0.9, 0.9, z1 - 0.2, z1 + rh + 1.4, size=0.95, pots=0)

    b.finish(coll, parent)
    f.finish(coll, parent)
    top = z1 + rh + 2.0
    return dict(id=name, W=W, D=D, volumes=[
        ("badan", -W / 2 - 0.15, W / 2 + 0.15, -D / 2 - 0.15, D / 2 + 0.15, 0.0, z_eave),  # termasuk beranda
        ("tangga+paving", step_u - 1.4, step_u + 1.4, -D / 2 - 1.55, -D / 2, 0.0, 1.0),
        # ujung bulat jalan setapak masuk ke bawah alas beranda di belakang tangga; volume datar (z 0..0)
        ("lorong", step_u - 1.5, step_u + 1.5, -D / 2, -D / 2 + 1.5, 0.0, 0.0),
        ("atap", -X - 0.6, X + 0.6, -Y - 0.6, Y + 0.6, z_eave - 0.6, top),
    ])


# ============================================================== 5. cottage_red
# Referensi: examples/Meshy_AI_medieval_cottage_concept.png
# Slot: selatan (-14, 25.5), denah lama 7.5 x 5.5, satu lantai, genteng tanah liat merah, daun jendela merah,
# pintu lengkung berbingkai batu dengan lentera, cerobong batu di ujung kiri. Tidak ada jalan setapak ke slot ini.


def cottage_red(coll, parent):
    name = "cottage_red"
    rng, b, f = start(name, 55)
    W, D = 7.5, 5.5
    z1 = PLINTH + 2.9  # tepi genteng (2.96 m) di atas lengkung batu pintu dan lentera
    shutter = "shutter_red"
    door_u = 0.35

    # tanah tepi sungai turun sampai 0.15 m di sisi belakang: fondasi batu 0.3 m di bawah tanah
    foundation = 0.3
    kit.stone_plinth(f, rng, W, D, PLINTH, below=foundation)
    m, _ = wall_frame("front", W, D)
    f.push(m)
    kit.steps(f, rng, door_u, PLINTH, w=1.4, n=2)
    f.pop()
    kit.flagstones(f, rng, door_u - 1.3, door_u + 1.3, -D / 2 - 1.6, -D / 2 - 0.8, z=0.03)

    kit.plaster_walls(b, W, D, PLINTH, z1)
    floor_facade(b, rng, "front", W, D, PLINTH, z1, [
        dict(type="window", u=-2.3),
        dict(type="lantern", u=door_u - 0.95, z=PLINTH + 2.0, side=-1),
        dict(type="door", u=door_u, arched=True, surround="stone"),
        dict(type="window", u=2.55, w=0.8),
    ], shutter)
    floor_facade(b, rng, "left", W, D, PLINTH, z1, [dict(type="window", u=0.0)], shutter)
    floor_facade(b, rng, "right", W, D, PLINTH, z1, [dict(type="window", u=0.0, box=False)], shutter)
    floor_facade(b, rng, "back", W, D, PLINTH, z1, [dict(type="window", u=-1.6, box=False), dict(type="window", u=1.8, box=False)], shutter)

    rh = 2.7
    X, Y, z_eave, rr = kit.gable_roof(b, rng, "clay", W, D, z1, rh, ox=0.45, oy=0.45, gable_posts=1)
    kit.chimney(b, rng, -W / 2 + 0.75, 0.55, z1 - 0.2, z1 + rh + 1.2, size=0.95, pots=1)

    b.finish(coll, parent)
    f.finish(coll, parent)
    top = z1 + rh + 1.8
    return dict(id=name, W=W, D=D, foundation=foundation, volumes=[
        ("badan", -W / 2 - 0.15, W / 2 + 0.15, -D / 2 - 0.15, D / 2 + 0.15, 0.0, z_eave),
        ("tangga+paving", door_u - 1.4, door_u + 1.4, -D / 2 - 1.65, -D / 2, 0.0, 1.0),
        ("atap", -X - 0.05, X + 0.05, -Y - 0.05, Y + 0.05, z_eave - 0.2, top),
    ])


DESIGNS = {"timber_house": timber_house, "cottage_thatch": cottage_thatch, "townhouse_slate": townhouse_slate,
           "farmhouse_porch": farmhouse_porch, "cottage_red": cottage_red}
