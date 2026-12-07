# ============ v2_buildings: rumah, kincir, sumur, kios, lentera, spanduk ============
RotY90 = Matrix.Rotation(math.pi / 2, 4, "Y")
OBST = []  # rintangan untuk agent, sumbu Three.js
HOUSES = []  # (cx, cz, lebar, dalam, yaw) rumah yang sudah dibangun
SHELL_OBST = []  # (indeks di OBST, cx, cz, lebar, dalam) rintangan rumah "shell" (lihat house)


def RotX(a):
    return Matrix.Rotation(a, 4, "X")


def RotY(a):
    return Matrix.Rotation(a, 4, "Y")


def obst_poly(cx, cz, w, d, yaw, margin=0.4):
    """Footprint kotak (w x d) di (cx, cz) Three.js; yaw = putaran Blender. Disimpan sebagai poligon Three.js."""
    pts = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        lx, ly = sx * (w / 2 + margin), sy * (d / 2 + margin)
        wx = lx * math.cos(yaw) - ly * math.sin(yaw)
        wy = lx * math.sin(yaw) + ly * math.cos(yaw)
        pts.append([round(cx + wx, 2), round(cz - wy, 2)])
    OBST.append({"type": "poly", "pts": pts})


def wall_frames(W, D):
    return [((0, -1), (1, 0), W, (0, -D / 2)), ((0, 1), (-1, 0), W, (0, D / 2)),
            ((-1, 0), (0, -1), D, (-W / 2, 0)), ((1, 0), (0, 1), D, (W / 2, 0))]


def fm(n, t, o):
    return Matrix(((t[0], -n[0], 0, o[0]), (t[1], -n[1], 0, o[1]), (0, 0, 1, 0), (0, 0, 0, 1)))


def window(g, rng, xc, zc, shut):
    ww, wh = 0.95, 1.15
    g.box("glass", (xc, -0.005, zc), (ww, 0.03, wh))
    g.box("timber", (xc, -0.06, zc + wh / 2 + 0.05), (ww + 0.22, 0.1, 0.1))
    g.box("timber", (xc, -0.09, zc - wh / 2 - 0.04), (ww + 0.34, 0.17, 0.08))
    for s in (-1, 1):
        g.box("timber", (xc + s * (ww / 2 + 0.05), -0.06, zc), (0.1, 0.1, wh + 0.1))
        g.box(shut, (xc + s * (ww / 2 + 0.1 + 0.22), -0.08, zc), (0.42, 0.05, wh + 0.12))
    g.box("timber", (xc, -0.04, zc), (0.05, 0.06, wh))
    g.box("timber", (xc, -0.04, zc), (ww, 0.06, 0.05))
    # kotak bunga
    g.box("timber", (xc, -0.21, zc - wh / 2 - 0.24), (ww + 0.25, 0.26, 0.2))
    for k in range(5):
        kk = rng.choice(["flower_y", "flower_p", "flower_w", "leaf", "leaf"])
        g.sphere(kk, (xc - 0.4 + k * 0.2, -0.21, zc - wh / 2 - 0.06), 0.1, seg=5, rings=3)


def door(g, base):
    g.box("door", (0, -0.03, base + 1.08), (1.0, 0.06, 2.1))
    g.box("timber", (0, -0.08, base + 2.2), (1.4, 0.14, 0.18))
    for s in (-1, 1):
        g.box("timber", (s * 0.62, -0.08, base + 1.12), (0.14, 0.14, 2.25))
    g.box("stone", (0, -0.45, base - 0.1), (1.7, 0.7, 0.3))
    g.box("stone", (0, -0.9, base - 0.22), (2.0, 0.6, 0.12))
    # lentera kecil di sisi pintu
    g.box("iron", (0.95, -0.14, base + 1.7), (0.05, 0.05, 0.3))
    g.box("glass", (1.02, -0.2, base + 1.5), (0.2, 0.2, 0.28))


def facade(g, W, D, z0, z1, rng, door_wall=None, base=0.55, shut="shutter_blue"):
    for idx, (n, t, L, o) in enumerate(wall_frames(W, D)):
        g.push(fm(n, t, o))
        npan = max(2, round(L / 2.6))
        if idx == door_wall:
            npan |= 1
        xs = [-L / 2 + i * L / npan for i in range(npan + 1)]
        zm = (z0 + z1) / 2
        for i, x in enumerate(xs):
            pw = 0.24 if i in (0, npan) else 0.16
            g.box("timber", (x, -0.03, zm), (pw, 0.13, z1 - z0))
        g.box("timber", (0, -0.03, z0 + 0.1), (L + 0.1, 0.13, 0.2))
        g.box("timber", (0, -0.03, z1 - 0.1), (L + 0.1, 0.13, 0.22))
        for i in range(npan):
            xc = (xs[i] + xs[i + 1]) / 2
            is_door = idx == door_wall and i == npan // 2
            if is_door:
                door(g, base)
                continue
            if xs[i + 1] - xs[i] > 1.8:
                window(g, rng, xc, zm + 0.1, shut)
        # penopang diagonal di sekitar tiang
        for x in xs[1:-1]:
            for s in (-1, 1):
                g.beam("timber", (x, -0.04, z1 - 0.2), (x + s * 0.7, -0.04, z1 - 0.9), 0.11, 0.1, up=(0, 1, 0))
        g.pop()


def gable(g, key, wall_key, W, D, zb, over_x, over_y, rh, fascia=True, underside=True):
    X, Y = W / 2 + over_x, D / 2 + over_y
    g.poly(key, [(-X, -Y, zb), (X, -Y, zb), (X, 0, zb + rh), (-X, 0, zb + rh)], ref=(0, 0, zb - 3))
    g.poly(key, [(-X, Y, zb), (X, Y, zb), (X, 0, zb + rh), (-X, 0, zb + rh)], ref=(0, 0, zb - 3))
    if underside:
        g.poly("timber", [(-X, -Y, zb - 0.02), (X, -Y, zb - 0.02), (X, Y, zb - 0.02), (-X, Y, zb - 0.02)], ref=(0, 0, zb + 3))
    e = rh * over_y / Y
    for s in (-1, 1):
        x = s * W / 2
        g.poly(wall_key, [(x, -D / 2, zb), (x, D / 2, zb), (x, D / 2, zb + e), (x, 0, zb + rh), (x, -D / 2, zb + e)], ref=(0, 0, zb))
        if fascia:
            g.beam("timber", (s * X, -Y, zb), (s * X, 0, zb + rh), 0.1, 0.22, up=(1, 0, 0))
            g.beam("timber", (s * X, Y, zb), (s * X, 0, zb + rh), 0.1, 0.22, up=(1, 0, 0))
            g.box("timber", (x + s * 0.03, 0, zb + e * 0.5 + rh * 0.12), (0.1, 0.14, rh * 0.5))
    if fascia:
        for s in (-1, 1):
            g.box("timber", (0, s * Y, zb - 0.05), (2 * X, 0.1, 0.2))
        g.box("timber", (0, 0, zb + rh + 0.03), (2 * X, 0.25, 0.14))


def chimney(g, x, y, z0, z1):
    g.box("stone", (x, y, (z0 + z1) / 2), (0.95, 0.95, z1 - z0))
    g.box("stone", (x, y, z1 + 0.09), (1.15, 1.15, 0.18))
    g.box("iron", (x, y, z1 + 0.22), (0.7, 0.7, 0.06))


def house(g, cx, cz, tx, tz, W, D, floors=2, roof="roof_red", plaster="plaster", shut="shutter_blue",
          seed=0, h0=0.0, chim=-1, dormers=True, door_front=True, shell=False):
    """shell=True: rumah ini diganti model dari assets/blender/houses (dimuat frontend dari houses.json).
    Geometrinya tidak dibuat, tetapi rintangan dan catatan HOUSES tetap sama persis dengan rumah lama,
    sehingga navigasi agen dan sebaran pohon/semak/tong di scatter.py tidak bergeser."""
    rng = random.Random(seed)
    fx, fy = tx - cx, -(tz - cz)
    a = math.atan2(fx, -fy)
    if shell:
        Wt, Dt = (W + 0.3, D + 0.5) if floors == 2 else (W, D)
        SHELL_OBST.append((len(OBST), cx, cz, Wt, Dt))
        obst_poly(cx, cz, Wt + 1.0, Dt + 1.2, a)
        HOUSES.append((cx, cz, Wt, Dt, a))
        return a
    g.push(T(cx, -cz, h0) @ Rz(a))
    base, fh = 0.55, 2.6
    g.box("stone", (0, 0, base / 2), (W + 0.3, D + 0.3, base))
    g.box(plaster, (0, 0, base + fh / 2), (W, D, fh))
    thatch = roof == "roof_thatch"
    facade(g, W, D, base, base + fh, rng, door_wall=0 if door_front else None, base=base, shut=shut)
    zb, Wt, Dt = base + fh, W, D
    if floors == 2:
        Wt, Dt = W + 0.3, D + 0.5
        g.box("timber", (0, 0, zb + 0.05), (Wt + 0.1, Dt + 0.1, 0.22))
        g.box(plaster, (0, 0, zb + fh / 2), (Wt, Dt, fh))
        facade(g, Wt, Dt, zb + 0.1, zb + fh, rng, door_wall=None, base=base, shut=shut)
        zb += fh
    ox, oy = (0.9, 0.9) if thatch else (0.55, 0.75)
    rh = (Dt / 2 + oy) * (1.05 if thatch else 0.82)
    gable(g, roof, plaster, Wt, Dt, zb, ox, oy, rh)
    X, Y = Wt / 2 + ox, Dt / 2 + oy
    if thatch:
        # ujung jerami tebal + bubungan bulat
        for s in (-1, 1):
            g.box("roof_thatch", (0, s * (Y - 0.1), zb + 0.05), (2 * X, 0.42, 0.42))
        g.push(T(-X, 0, zb + rh - 0.05) @ RotY90)
        g.cyl("roof_thatch", (0, 0, 0), 0.42, 0.42, 2 * X, seg=8, cap_top=False)
        g.pop()
    ch_x = chim * (Wt / 2 - 1.3)
    chimney(g, ch_x, -0.35, zb + rh * 0.25, zb + rh + 1.1)
    if dormers and floors == 2 and not thatch:
        for s in (-1, 1):
            xd, yd = s * Wt * 0.22, Y * 0.5
            zs = zb + rh * (1 - yd / Y)
            g.box(plaster, (xd, -yd, zs + 0.45), (1.5, 1.4, 1.3))
            g.box("glass", (xd, -yd - 0.71, zs + 0.5), (0.7, 0.03, 0.75))
            g.box("timber", (xd, -yd - 0.73, zs + 0.5), (0.05, 0.05, 0.77))
            g.push(T(xd, -yd, zs + 1.05) @ Rz(math.pi / 2))
            gable(g, roof, plaster, 1.3, 1.5, 0.0, 0.25, 0.2, 0.75, fascia=True)
            g.pop()
    g.pop()
    obst_poly(cx, cz, Wt + 1.0, Dt + 1.2, a)
    HOUSES.append((cx, cz, Wt, Dt, a))
    return a


# ------------------------------------------------------------------ kincir angin
def windmill(g, x, z, h0, tx, tz):
    fx, fy = tx - x, -(tz - z)
    a = math.atan2(fx, -fy)
    g.push(T(x, -z, h0 - 0.4) @ Rz(a))
    g.cyl("stone", (0, 0, 0), 2.75, 1.95, 7.2, seg=16, cap_top=True)
    for zz in (2.0, 4.6):
        g.cyl("timber", (0, 0, zz), 2.36 - zz * 0.0, 2.36, 0.16, seg=16, cap_top=False) if False else None
    g.box("door", (0, -2.62, 1.2), (1.2, 0.14, 2.0))
    g.box("timber", (0, -2.66, 2.3), (1.5, 0.16, 0.18))
    for zz in (3.8, 5.6):
        g.box("glass", (0, -2.2 + (zz - 3.8) * 0.05, zz), (0.6, 0.05, 0.8))
        g.box("timber", (0, -2.22 + (zz - 3.8) * 0.05, zz), (0.8, 0.07, 1.0))
    g.cyl("roof_red", (0, 0, 7.1), 2.5, 0.05, 2.5, seg=16, cap_top=False)
    g.cyl("timber", (0, 0, 7.05), 2.3, 2.3, 0.15, seg=16)
    # sumbu dan bilah
    g.box("timber", (0, -2.1, 7.0), (0.5, 1.6, 0.5))
    for k in range(4):
        ang = math.pi / 4 + k * math.pi / 2
        g.push(T(0, -2.95, 7.0) @ RotY(ang))
        g.box("timber", (0, 0, 3.4), (0.26, 0.2, 6.8))
        g.box("timber", (0.95, 0, 3.9), (0.1, 0.12, 5.6))
        g.box("timber", (1.85, 0, 3.9), (0.1, 0.12, 5.6))
        g.box("cloth_cream", (0.9, -0.05, 3.9), (1.7, 0.03, 5.4))
        for i in range(6):
            g.box("timber", (0.95, 0, 1.2 + i * 1.0), (1.8, 0.09, 0.09))
        g.pop()
    g.pop()
    OBST.append({"type": "circle", "x": round(x, 2), "z": round(z, 2), "r": 3.4})


# ------------------------------------------------------------------ sumur
def well(g, x, z, h0=0.03):
    g.push(T(x, -z, h0))
    g.cyl("stone", (0, 0, 0), 1.2, 1.1, 0.95, seg=16, cap_top=True)
    g.cyl("wellwater", (0, 0, 0.965), 0.78, 0.78, 0.004, seg=16)
    for s in (-1, 1):
        g.box("timber", (s * 0.95, 0, 1.2), (0.16, 0.16, 2.4))
    g.box("timber", (0, 0, 2.3), (2.2, 0.2, 0.2))
    g.cyl("timber", (0, 0, 1.55), 0.07, 0.07, 1.8, seg=6) if False else None
    g.push(T(-0.95, 0, 1.5) @ RotY90)
    g.cyl("timber", (0, 0, 0), 0.11, 0.11, 1.9, seg=8)
    g.pop()
    gable(g, "roof_slate", "plaster", 1.9, 1.5, 2.45, 0.35, 0.3, 0.85, fascia=True)
    g.cyl("timber", (0.0, 0, 1.0), 0.015, 0.015, 1.3, seg=4)
    g.cyl("timber", (0.0, 0, 0.9), 0.17, 0.14, 0.26, seg=8)
    g.pop()
    OBST.append({"type": "circle", "x": round(x, 2), "z": round(z, 2), "r": 1.8})


# ------------------------------------------------------------------ kios pasar
def stall(g, x, z, tx, tz, c1="cloth_red", c2="cloth_cream", seed=0):
    rng = random.Random(seed)
    fx, fy = tx - x, -(tz - z)
    a = math.atan2(fx, -fy)
    g.push(T(x, -z, 0.03) @ Rz(a))
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.box("timber", (sx * 1.15, sy * 0.85, 1.15), (0.12, 0.12, 2.3))
    g.box("plank", (0, 0.85, 0.8), (2.4, 0.08, 1.6))
    g.box("plank", (0, -0.35, 0.45), (2.3, 0.7, 0.9))
    g.box("timber", (0, -0.35, 0.93), (2.4, 0.8, 0.08))
    # tenda bergaris
    pitch = math.atan(0.45 / 2.0)
    g.push(T(0, 0, 2.28) @ RotX(-pitch))
    for i in range(8):
        g.box(c1 if i % 2 == 0 else c2, (-1.4 + i * 0.4, 0, 0), (0.4, 2.2, 0.05))
    g.pop()
    g.box(c1, (0, -1.08, 2.0), (2.8, 0.04, 0.3))
    for i in range(7):
        g.box(c2, (-1.2 + i * 0.4, -1.08, 2.0), (0.2, 0.05, 0.3)) if i % 2 == 0 else None
    # dagangan
    for i in range(9):
        g.sphere(rng.choice(["cabbage", "carrot", "flower_y", "cloth_red", "cabbage2"]),
                 (-0.9 + (i % 5) * 0.4, -0.35 + (i // 5) * 0.3 - 0.05, 1.05), 0.12, seg=6, rings=4)
    g.box("plank", (1.65, -0.2, 0.25), (0.55, 0.55, 0.5))
    g.box("plank", (1.65, -0.2, 0.72), (0.5, 0.5, 0.4))
    g.pop()
    obst_poly(x, z, 3.0, 2.2, a, margin=0.3)


# ------------------------------------------------------------------ lentera dan spanduk
def lamp(g, x, z, face=1, h0=0.03):
    g.push(T(x, -z, h0))
    g.cyl("timber", (0, 0, 0), 0.11, 0.08, 3.1, seg=6)
    g.box("timber", (0.3 * face, 0, 2.75), (0.8, 0.09, 0.09))
    g.beam("timber", (0, 0, 2.3), (0.6 * face, 0, 2.7), 0.07, 0.07)
    g.box("iron", (0.62 * face, 0, 2.62), (0.04, 0.04, 0.16))
    g.box("glass", (0.62 * face, 0, 2.38), (0.2, 0.2, 0.3))
    g.box("iron", (0.62 * face, 0, 2.56), (0.28, 0.28, 0.05))
    g.box("iron", (0.62 * face, 0, 2.2), (0.26, 0.26, 0.05))
    g.pop()
    OBST.append({"type": "circle", "x": round(x, 2), "z": round(z, 2), "r": 0.35})


def banner(g, x, z, cloth, tx=0, tz=0, h0=0.04):
    fx, fy = tx - x, -(tz - z)
    a = math.atan2(fx, -fy)
    g.push(T(x, -z, h0) @ Rz(a))
    g.cyl("timber", (0, 0, 0), 0.1, 0.08, 3.7, seg=6)
    g.box("timber", (0, 0, 3.5), (1.35, 0.1, 0.1))
    g.box(cloth, (0, -0.02, 2.65), (1.1, 0.03, 1.7))
    g.box("cloth_cream", (0, -0.05, 2.9), (0.45, 0.02, 0.45))
    g.box("iron", (0, -0.06, 2.9), (0.2, 0.02, 0.2))
    g.sphere("iron", (0, 0, 3.78), 0.1, seg=6, rings=4)
    g.pop()
    OBST.append({"type": "circle", "x": round(x, 2), "z": round(z, 2), "r": 0.35})
