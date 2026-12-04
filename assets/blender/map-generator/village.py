# ============ v3_village: penataan desa ============
gv = Geo()
CENTER = (0.0, 0.0)

# ---- rumah ----
house(gv, -27, -19, 0, 0, 11, 8, floors=2, roof="roof_red", shut="shutter_blue", seed=1, chim=-1)
house(gv, -4, -27, 0, 0, 8, 6.5, floors=1, roof="roof_thatch", shut="shutter_green", seed=2, chim=1)
house(gv, 19, -22, 0, 0, 11, 8, floors=2, roof="roof_slate", shut="shutter_red", seed=3, chim=1)
house(gv, -27, 18, 0, 0, 9.5, 7, floors=1, roof="roof_thatch", shut="shutter_blue", seed=4, chim=-1)
house(gv, 34, 12, 0, 0, 8, 6, floors=1, roof="roof_thatch", plaster="plank", shut="shutter_green", seed=5, chim=1)
house(gv, -14, 25.5, 0, 0, 7.5, 5.5, floors=1, roof="roof_red", shut="shutter_red", seed=6, chim=1)

# ---- kincir angin di bukit ----
windmill(gv, HILL[0], HILL[1], height(HILL[0], HILL[1]), HILL[0] + 10, HILL[1] + 10)  # menghadap arah kamera
OBST.append({"type": "circle", "x": HILL[0], "z": HILL[1], "r": HILL[2] - 1.0})

# ---- alun-alun: sumur, kios, lentera, spanduk ----
well(gv, 5.3, 1.8)
stall(gv, 9.8, 4.6, 0, 0, "cloth_red", "cloth_cream", seed=1)
stall(gv, -9.4, -3.4, 0, 0, "cloth_n", "cloth_cream", seed=2)
stall(gv, -3.4, 9.8, 0, 0, "cloth_s", "cloth_cream", seed=3)
for ang in (10, 105, 190, 285):
    r = 8.5
    lx, lz = r * math.cos(math.radians(ang)), r * math.sin(math.radians(ang))
    lamp(gv, lx, lz, face=1 if lx < 0 else -1)
for zid, cloth in (("north", "cloth_n"), ("east", "cloth_e"), ("south", "cloth_s"), ("west", "cloth_w")):
    (cx, cz), r, _ = ZONES[zid]
    banner(gv, cx + r * 0.62, cz - r * 0.62, cloth, 0, 0)

# ---- pagar ----
def fence(g, pts, closed=False, hh=0.0):
    segs = list(zip(pts, pts[1:] + ([pts[0]] if closed else [])))
    for (x0, z0), (x1, z1) in segs:
        L = math.hypot(x1 - x0, z1 - z0)
        n = max(1, round(L / 1.9))
        for i in range(n + 1):
            t = i / n
            x, z = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t
            g.box("plank", (x, -z, 0.52), (0.14, 0.14, 1.04))
        for hz in (0.5, 0.85):
            g.beam("plank", (x0, -z0, hz), (x1, -z1, hz), 0.07, 0.1)
        nx, nz = -(z1 - z0) / L, (x1 - x0) / L
        OBST.append({"type": "poly", "pts": [[round(x0 + nx * 0.3, 2), round(z0 + nz * 0.3, 2)], [round(x1 + nx * 0.3, 2), round(z1 + nz * 0.3, 2)],
                                              [round(x1 - nx * 0.3, 2), round(z1 - nz * 0.3, 2)], [round(x0 - nx * 0.3, 2), round(z0 - nz * 0.3, 2)]]})


# kebun sayur (barat laut) dengan pagar dan pintu di sisi timur
GX0, GX1, GZ0, GZ1 = -36.0, -25.0, -9.0, 5.0
fence(gv, [(GX1, -1.2), (GX1, GZ0), (GX0, GZ0), (GX0, GZ1), (GX1, GZ1), (GX1, 2.0)])
rng_g = random.Random(11)
for i, x in enumerate((-34.0, -31.8, -29.6, -27.4)):
    gv.box("soil", (x, -(GZ0 + GZ1) / 2, 0.16), (1.1, GZ1 - GZ0 - 1.6, 0.32))
    z = GZ0 + 1.2
    while z < GZ1 - 1.0:
        kind = ["cabbage", "cabbage2", "cabbage", "carrot"][(i + int(z)) % 4]
        if kind == "carrot":
            for k in (-0.25, 0.0, 0.25):
                gv.cyl("leaf", (x + k, -(z), 0.3), 0.06, 0.0, 0.45, seg=5, cap_top=False)
        else:
            gv.sphere(kind, (x, -z, 0.42), 0.3, seg=7, rings=4, sz=0.22)
        z += 0.95
# orang-orangan sawah
gv.push(T(-30.8, -(-1.0), 0.0))
gv.cyl("timber", (0, 0, 0), 0.06, 0.05, 2.2, seg=5)
gv.box("timber", (0, 0, 1.7), (1.5, 0.08, 0.08))
gv.box("cloth_n", (0, 0, 1.35), (0.5, 0.3, 0.8))
gv.sphere("hay", (0, 0, 2.05), 0.22, seg=7, rings=4)
gv.cyl("timber", (0, 0, 2.2), 0.4, 0.2, 0.28, seg=8)
gv.pop()

# kandang kecil di dekat gudang timur
fence(gv, [(28.0, 15.5), (28.0, 21.0), (37.0, 21.0), (37.0, 15.8)])
for i in range(3):
    gv.push(T(30.0 + i * 1.1, -(19.0), 0.45) @ RotY90 @ Rz(0))
    gv.cyl("hay", (0, 0, -0.45), 0.45, 0.45, 0.9, seg=10, cap_bot=True)
    gv.pop()
gv.push(T(30.6, -(19.0), 1.25) @ RotY90)
gv.cyl("hay", (0, 0, -0.45), 0.45, 0.45, 0.9, seg=10, cap_bot=True)
gv.pop()

# pagar di tepi jalan menuju jembatan
fence(gv, [(2.2, 14.0), (3.6, 20.5), (3.6, 25.0)])
fence(gv, [(9.8, 14.5), (9.6, 21.0), (8.6, 25.0)])

# ---- sungai + jembatan ----
def water_ribbon(g):
    pts = []
    x = -50.0
    while x <= 50.0:
        z = stream_z(x)
        if inside(x, z, 0.8):
            pts.append((x, z))
        x += 1.5
    for a, b in zip(pts, pts[1:]):
        if b[0] - a[0] > 2.0:
            continue
        w = 2.3
        q = [P(a[0], a[1] - w, -0.16), P(b[0], b[1] - w, -0.16), P(b[0], b[1] + w, -0.16), P(a[0], a[1] + w, -0.16)]
        g.face("water", q, up=True)
    # air terjun di kedua ujung
    for end, sgn in ((pts[0], -1), (pts[-1], 1)):
        x, z = end
        a = P(x, z - 2.3, -0.16)
        b = P(x, z + 2.3, -0.16)
        a2 = P(x + sgn * 0.6, z - 2.3, -6.5)
        b2 = P(x + sgn * 0.6, z + 2.3, -6.5)
        g.face("water", [a, b, b2, a2], ref=P(x - sgn * 20, z, -3))
    return pts


wpts = water_ribbon(gv)

BX = 6.0
bz = stream_z(BX)
gv.push(T(BX, -bz, 0.0) @ Rz(math.pi / 2))
N = 18
L2 = 4.9
zt = lambda x: 0.16 + 1.3 * (1 - (x / L2) ** 2)
za = lambda x: (-0.55 + 1.35 * math.sqrt(max(0.0, 1 - (x / 2.7) ** 2))) if abs(x) < 2.7 else -0.55
xs_b = [-L2 + 2 * L2 * i / N for i in range(N + 1)]
for i in range(N):
    x0, x1 = xs_b[i], xs_b[i + 1]
    gv.face("cobble", [(x0, -1.6, zt(x0)), (x1, -1.6, zt(x1)), (x1, 1.6, zt(x1)), (x0, 1.6, zt(x0))], up=True)
    for s in (-1, 1):
        gv.face("stone", [(x0, s * 1.6, za(x0)), (x1, s * 1.6, za(x1)), (x1, s * 1.6, zt(x1)), (x0, s * 1.6, zt(x0))], ref=(0, 0, 0.3))
        gv.beam("stone", (x0, s * 1.4, zt(x0) + 0.02), (x1, s * 1.4, zt(x1) + 0.02), 0.45, 0.7, up=(0, 0, 1))
    if abs(x0) < 2.7 and abs(x1) < 2.7:
        gv.face("stone", [(x0, -1.6, za(x0)), (x1, -1.6, za(x1)), (x1, 1.6, za(x1)), (x0, 1.6, za(x0))], ref=(0, 0, 2.5))
gv.pop()
OBST.append({"type": "poly", "pts": [[BX - 2.0, bz - 3.0], [BX - 2.0, bz + 3.0], [BX - 3.4, bz + 3.0], [BX - 3.4, bz - 3.0]]}) if False else None

# rintangan sungai (kecuali celah jembatan)
xa = -48.0
while xa < 48.0:
    xb = min(xa + 6.0, 48.0)
    if not (xa < BX + 2.4 and xb > BX - 2.4):
        OBST.append({"type": "poly", "pts": [[round(xa, 2), round(stream_z(xa) - 2.8, 2)], [round(xb, 2), round(stream_z(xb) - 2.8, 2)],
                                              [round(xb, 2), round(stream_z(xb) + 2.8, 2)], [round(xa, 2), round(stream_z(xa) + 2.8, 2)]]})
    xa = xb

# ---- plaza: bangku dan tong dibuat di v4 dari pustaka. Bangun mesh ----
gv_objs = gv.build(coll)
print("v3 selesai. objek:", len(coll.objects), "rintangan:", len(OBST))
