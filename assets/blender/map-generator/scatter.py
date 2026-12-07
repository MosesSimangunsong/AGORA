# ============ v4_scatter: pohon, semak, bunga, batu, properti ============
R = random.Random(2026)
TREES = []  # (x, z, s)


def ground_z(x, z):
    return 0.03 if math.hypot(x, z) < PLAZA_R else height(x, z)


def _pt_in_poly(x, z, pts):
    inside_ = False
    n = len(pts)
    for i in range(n):
        x1, z1 = pts[i]
        x2, z2 = pts[(i + 1) % n]
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1 + 1e-12) + x1:
            inside_ = not inside_
    return inside_


def _dist_seg(x, z, a, b):
    ax, az = a
    bx, bz = b
    dx, dz = bx - ax, bz - az
    L2 = dx * dx + dz * dz or 1e-9
    t = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / L2))
    return math.hypot(x - (ax + dx * t), z - (az + dz * t))


def _dist_poly(x, z, pts):
    if _pt_in_poly(x, z, pts):
        return 0.0
    return min(_dist_seg(x, z, pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))


def free(x, z, pad=0.0, ground_only=False, water_ok=False):
    """Apakah titik bebas untuk ditaruh sesuatu (menghindari alun-alun, zona, jalan, bangunan, air)?"""
    if not inside(x, z, 2.0 + (0 if ground_only else 0.5)):
        return False
    if math.hypot(x, z) < PLAZA_R + 0.8 + pad:
        return False
    for _, ((cx, cz), r, _k) in ZONES.items():
        if math.hypot(x - cx, z - cz) < r + 0.8 + pad:
            return False
    for path, w in PATH_POLY:
        for i in range(0, len(path) - 1):
            if _dist_seg(x, z, path[i], path[i + 1]) < w / 2 + 0.6 + pad:
                return False
    for o in OBST:
        if o["type"] == "circle":
            if math.hypot(x - o["x"], z - o["z"]) < o["r"] + pad + 0.2:
                return False
        elif _dist_poly(x, z, o["pts"]) < pad + 0.5 and not (ground_only and False):
            return False
    if not water_ok and abs(z - stream_z(x)) < 3.4 + pad:
        return False
    if math.hypot(x - HILL[0], z - HILL[1]) < 4.8 + pad:
        return False
    return True


# ---- pohon procedural bergaya tajuk bergumpal ----
def tree(g, x, z, s=1.0, seed=0):
    rng = random.Random(seed)
    g.push(T(x, -z, height(x, z) - 0.15))
    th = (2.3 + rng.random() * 0.9) * s
    g.cyl("bark", (0, 0, 0), 0.36 * s, 0.17 * s, th, seg=7, cap_top=False)
    for _ in range(3):
        a = rng.uniform(0, 2 * math.pi)
        g.beam("bark", (0, 0, th * 0.55), (math.cos(a) * 1.0 * s, math.sin(a) * 1.0 * s, th * 0.55 + 1.1 * s), 0.15 * s, 0.15 * s)
    cz = th + 0.8 * s
    keys = ["canopy_a", "canopy_b", "canopy_c"]
    n = rng.randint(7, 10)
    for i in range(n):
        ox, oy = rng.uniform(-1.2, 1.2) * s, rng.uniform(-1.2, 1.2) * s
        oz = rng.uniform(-0.6, 1.3) * s
        r = rng.uniform(1.0, 1.65) * s
        g.jsphere(keys[(i + seed) % 3], (ox, oy, cz + oz), r, 10, 6, 0.16, rng, sz=r * 0.85)
    g.pop()


def bush(g, x, z, s=1.0, seed=0, flowers=True):
    rng = random.Random(seed)
    g.push(T(x, -z, height(x, z)))
    keys = ["canopy_a", "canopy_b", "canopy_c"]
    for i in range(rng.randint(2, 3)):
        ox, oy = rng.uniform(-0.45, 0.45) * s, rng.uniform(-0.45, 0.45) * s
        r = rng.uniform(0.5, 0.8) * s
        g.jsphere(keys[(i + seed) % 3], (ox, oy, 0.35 * s), r, 9, 5, 0.18, rng, sz=r * 0.8)
        if flowers and rng.random() < 0.7:
            kk = rng.choice(["flower_y", "flower_p", "flower_w"])
            for _ in range(5):
                a = rng.uniform(0, 2 * math.pi)
                rr = r * rng.uniform(0.2, 0.9)
                g.sphere(kk, (ox + rr * math.cos(a), oy + rr * math.sin(a), 0.35 * s + r * 0.7 * (1 - rr / r) + 0.05), 0.06 * s, seg=5, rings=3)
    g.pop()


# ---- pustaka Poly Haven ----
def in_garden(x, z, pad=0.3):
    """Di dalam pagar kebun sayur (GX0..GZ1 dari village.py)?"""
    return GX0 - pad < x < GX1 + pad and GZ0 - pad < z < GZ1 + pad


def lib_place(name, x, z, h=None, s=1.0, rot=None, part=None, zoff=0.0, y=None, plant=False):
    inf = LIBPARTS[name][part if part is not None else R.randrange(len(LIBPARTS[name]))]
    if h:
        s = h / inf["height"]
    rot = R.uniform(0, 2 * math.pi) if rot is None else rot
    if in_garden(x, z) or (plant and under_new_house(x, z)):
        # di dalam kebun (garden.glb), atau tanaman di bawah rumah baru (houses.json);
        # undian acak di atas tetap terpakai agar urutan acak tidak bergeser
        return inf
    gz = ground_z(x, z) if y is None else y
    base = T(x, -z, gz + zoff) @ Rz(rot) @ Matrix.Diagonal((s, s, s, 1.0)) @ T(-inf["cx"], -inf["cy"], -inf["zmin"])
    for o in inf["parts"]:
        ob = bpy.data.objects.new(name, o.data)
        ob.matrix_world = base @ o.matrix_world
        coll.objects.link(ob)
    return inf


def add_circle(x, z, r):
    OBST.append({"type": "circle", "x": round(x, 2), "z": round(z, 2), "r": round(r, 2)})


def right_back(x, z, tx=0.0, tz=0.0):
    """Sumbu 'kanan' dan 'belakang' (Three.js) untuk objek di (x, z) yang menghadap (tx, tz)."""
    fx, fy = tx - x, -(tz - z)
    a = math.atan2(fx, -fy)
    return (math.cos(a), -math.sin(a)), (-math.sin(a), -math.cos(a)), a


gt = Geo()

# ---- A. pohon di tepi pulau ----
tries = 0
while len(TREES) < 26 and tries < 4000:
    tries += 1
    th = R.uniform(0, 2 * math.pi)
    r = outline_r(th) - R.uniform(3.0, 8.5)
    x, z = r * math.cos(th), r * math.sin(th)
    if not free(x, z, pad=1.2):
        continue
    if any(math.hypot(x - a, z - b) < 5.5 for a, b, _ in TREES):
        continue
    TREES.append((x, z, R.uniform(0.95, 1.5)))
n_edge = len(TREES)
# ---- B. pohon di dalam desa (menjadi rintangan) ----
tries = 0
while len(TREES) < n_edge + 14 and tries < 4000:
    tries += 1
    x, z = R.uniform(-38, 38), R.uniform(-28, 26)
    if math.hypot(x, z) < 15 or not free(x, z, pad=2.2):
        continue
    if any(math.hypot(x - a, z - b) < 7.5 for a, b, _ in TREES):
        continue
    TREES.append((x, z, R.uniform(0.85, 1.25)))


def tree_spot(x, z, s):
    """Posisi gambar pohon tepi (tanpa rintangan) yang tajuknya menyentuh rumah baru (houses.json): tempat bebas
    terdekat, dicari berurutan tanpa angka acak. TREES tidak diubah, jadi sebaran tanaman sesudahnya tetap sama.
    Tajuk menjangkau sekitar 3.6 x skala dari batang (lihat tree())."""
    need = 3.6 * s + 0.4
    if new_house_gap(x, z) >= need:
        return x, z
    for ring in range(1, 17):
        r = ring * 0.5
        for k in range(32):
            a = k * math.tau / 32
            nx, nz = x + r * math.cos(a), z + r * math.sin(a)
            if (new_house_gap(nx, nz) >= need and inside(nx, nz, 3.0) and free(nx, nz, pad=1.2)
                    and not (abs(nx) < WALK_HW and abs(nz) < WALK_HD)
                    and all(math.hypot(nx - a2, nz - b2) >= 4.5 for a2, b2, _ in TREES if (a2, b2) != (x, z))):
                print(f"pohon tepi ({x:.1f}, {z:.1f}) digeser {r:.1f} m ke ({nx:.1f}, {nz:.1f}) agar tidak menyentuh rumah baru")
                return nx, nz
    print(f"pohon tepi ({x:.1f}, {z:.1f}) tidak digambar: tajuknya menyentuh rumah baru dan tidak ada tempat bebas di dekatnya")
    return None


for i, (x, z, s) in enumerate(TREES):
    walk = abs(x) < WALK_HW and abs(z) < WALK_HD
    spot = (x, z) if walk else tree_spot(x, z, s)  # pohon berintangan tidak pernah digeser
    if spot and not in_garden(*spot):  # rintangannya tetap dicatat di bawah supaya acakan sesudahnya tidak bergeser
        tree(gt, spot[0], spot[1], s, seed=i + 3)
    if walk:
        add_circle(x, z, 0.5 * s + 0.3)

# ---- C. semak di sekeliling rumah ----
for hi, (cx, cz, W, D, a) in enumerate(HOUSES):
    spots = []
    for lx in (-W / 2 - 0.9, -W / 4, W / 4, W / 2 + 0.9):
        spots.append((lx, D / 2 + 1.0))
    spots += [(-W / 2 - 1.0, -D / 4), (W / 2 + 1.0, -D / 4), (-W / 2 - 1.0, D / 4), (W / 2 + 1.0, D / 4)]
    def bush_ok(x, z):
        return (inside(x, z, 2.0) and abs(z - stream_z(x)) > 3.6
                and not any(_dist_seg(x, z, p[i], p[i + 1]) < w / 2 + 0.2 for p, w in PATH_POLY for i in range(len(p) - 1)))

    def to_world(lx, ly, frame=None):
        ox, oz, oa = frame or (cx, cz, a)
        return ox + lx * math.cos(oa) - ly * math.sin(oa), oz - (lx * math.sin(oa) + ly * math.cos(oa))

    for k, (lx, ly) in enumerate(spots):
        x, z = to_world(lx, ly)
        if bush_ok(x, z):  # syarat dan undian acak tetap di posisi lama supaya urutan acak tidak bergeser
            bs = R.uniform(0.8, 1.2)
            if slot(cx, cz):
                # rumah baru (houses.json) berdinding tegak penuh: semak digeser 0.6 m keluar agar tidak menempel,
                # dan mengikuti posisi rumah baru jika rumah itu dipindah dari slot lamanya
                if abs(ly) > D / 2:
                    ly += 0.6 * math.copysign(1, ly)
                else:
                    lx += 0.6 * math.copysign(1, lx)
                x, z = to_world(lx, ly, new_slot(cx, cz))
                if not bush_ok(x, z):
                    continue
            bush(gt, x, z, s=bs, seed=hi * 10 + k)

# ---- D. tanaman pustaka ----
def scatter(name, count, h_rng, near_trees=0.0, tries_max=3000, ground=True, part=None, pad=0.0):
    placed = 0
    t = 0
    while placed < count and t < tries_max:
        t += 1
        if near_trees and TREES and R.random() < near_trees:
            tx, tz, ts = R.choice(TREES)
            a, rr = R.uniform(0, 2 * math.pi), R.uniform(1.2, 3.6) * ts
            x, z = tx + rr * math.cos(a), tz + rr * math.sin(a)
        else:
            x, z = R.uniform(-46, 46), R.uniform(-36, 36)
        if not free(x, z, pad=pad, ground_only=ground):
            continue
        lib_place(name, x, z, h=R.uniform(*h_rng), part=part, plant=True)
        placed += 1


scatter("shrub_03", 34, (0.55, 0.85), near_trees=0.6)
scatter("shrub_02", 7, (0.9, 1.3), near_trees=0.8)
scatter("fern_02", 18, (0.45, 0.7), near_trees=0.8)
scatter("grass_medium_01", 70, (0.35, 0.6), near_trees=0.3, pad=-0.5)
scatter("celandine_01", 22, (0.25, 0.4), near_trees=0.2, pad=-0.4)
scatter("dandelion_01", 12, (0.3, 0.45), near_trees=0.2, pad=-0.4)
scatter("periwinkle_plant", 10, (0.22, 0.34), near_trees=0.5, pad=-0.4)

# ---- E. batu procedural: tepi sungai, tepi tebing, kaki bukit ----
gr = Geo()


def rock(x, z, h, seed, zoff=-0.1):
    rng = random.Random(seed)
    gr.push(T(x, -z, height(x, z) + zoff))
    gr.jsphere("stone", (0, 0, h * 0.35), h * 0.62, 9, 5, 0.26, rng, sz=h * 0.5)
    for _ in range(rng.randint(1, 2)):
        a = rng.uniform(0, 2 * math.pi)
        gr.jsphere("stone", (math.cos(a) * h * 0.55, math.sin(a) * h * 0.55, h * 0.2), h * rng.uniform(0.25, 0.4), 7, 4, 0.25, rng, sz=h * 0.25)
    gr.pop()


nrock = 0
for i in range(18):
    x = R.uniform(-44, 44)
    side = R.choice((-1, 1))
    z = stream_z(x) + side * R.uniform(2.5, 3.6)
    if inside(x, z, 1.5) and not (abs(x - 6.0) < 4.2):
        rock(x, z, R.uniform(0.6, 1.4), nrock)
        nrock += 1
t = 0
rim = 0
while rim < 20 and t < 400:
    t += 1
    th = R.uniform(0, 2 * math.pi)
    r = outline_r(th) - R.uniform(0.6, 1.4)
    x, z = r * math.cos(th), r * math.sin(th)
    if abs(z - stream_z(x)) < 4.0:
        continue
    rock(x, z, R.uniform(0.8, 1.9), 100 + rim, zoff=-0.2)
    rim += 1
for i in range(8):
    a = R.uniform(0, 2 * math.pi)
    r = HILL[2] * R.uniform(0.8, 1.05)
    x, z = HILL[0] + r * math.cos(a), HILL[1] + r * math.sin(a)
    if inside(x, z, 1.0):
        rock(x, z, R.uniform(0.8, 1.5), 200 + i, zoff=-0.15)
# batu di tengah sungai dan tepi kolam sumur
for i, (x, z) in enumerate(((-30, stream_z(-30) + 0.4), (-8, stream_z(-8) - 0.5), (22, stream_z(22) + 0.2))):
    rock(x, z, 0.55, 300 + i, zoff=-0.2)
gr.build(coll, prefix="rocks_")

# ---- F. properti: tong, peti, keranjang, ember, bangku ----
def props_near(x, z, tx, tz, spec):
    """spec: daftar (lib, lateral, belakang, tinggi). lateral = sepanjang 'kanan' objek."""
    rgt, back, a = right_back(x, z, tx, tz)
    for name, lat, bk, hh in spec:
        px, pz = x + rgt[0] * lat + back[0] * bk, z + rgt[1] * lat + back[1] * bk
        lib_place(name, px, pz, h=hh)
        add_circle(px, pz, 0.45)


for (sx, sz) in ((9.8, 4.6), (-9.4, -3.4), (-3.4, 9.8)):
    props_near(sx, sz, 0, 0, [("wine_barrel_01", 2.1, 0.2, 0.9), ("wine_barrel_01", 2.1, -0.7, 0.85), ("wooden_crate_01", -2.1, 0.0, 0.4),
                              ("wicker_basket_01", -1.9, -0.9, 0.25), ("wooden_crate_02", 2.7, 0.9, 0.5)])
props_near(34, 12, 0, 0, [("wine_barrel_01", 4.9, 1.2, 0.9), ("wine_barrel_01", 4.9, -0.2, 0.9), ("wooden_crate_01", 4.8, -1.5, 0.45),
                          ("wooden_crate_02", -4.9, 0.6, 0.5)])
for hi, (cx, cz, W, D, a) in enumerate(HOUSES[:4]):
    rgt, back, _ = right_back(cx, cz, 0, 0)
    fwd = (-back[0], -back[1])
    px, pz = cx + rgt[0] * (W / 2 - 0.3) + fwd[0] * (D / 2 + 0.9), cz + rgt[1] * (W / 2 - 0.3) + fwd[1] * (D / 2 + 0.9)
    lib_place("wine_barrel_01", px, pz, h=0.9)
    add_circle(px, pz, 0.4)
    px2, pz2 = cx - rgt[0] * (W / 2 - 0.5) + fwd[0] * (D / 2 + 0.8), cz - rgt[1] * (W / 2 - 0.5) + fwd[1] * (D / 2 + 0.8)
    lib_place("wooden_bucket_01", px2, pz2, h=0.4)
lib_place("wooden_bucket_02", 6.8, 3.0, h=0.3)
lib_place("wooden_bucket_01", 4.3, 3.3, h=0.4)
for ang in (-84, 108, 185):
    r = 6.7
    bx, bz = r * math.cos(math.radians(ang)), r * math.sin(math.radians(ang))
    lib_place("painted_wooden_bench", bx, bz, h=0.85, rot=math.atan2(-bz, -(-bx)) + 0 if False else math.atan2(bx, bz) + math.pi)
    add_circle(bx, bz, 0.9)
for (sx, sz) in ((-20.5, -3.0), (24.0, 13.0), (-18.0, 21.0)):
    if free(sx, sz, pad=0.5):
        lib_place("tree_stump_01", sx, sz, h=0.5, plant=True)  # tidak digambar di bawah rumah baru

# ---- bangun mesh pohon/semak ----
gt.build(coll, prefix="veg_", smooth_keys=("canopy_a", "canopy_b", "canopy_c"))

# ---- rintangan blok bedeng kebun (garden.glb). Ditambahkan setelah semua penaburan acak supaya
# posisi pohon/semak di bagian lain peta tidak berubah. Harus cocok dengan GARDEN di build_farm.py.
OBST.append({"type": "poly", "pts": [[-35.5, -8.56], [-25.5, -8.56], [-25.5, 4.56], [-35.5, 4.56]]})

# ---- rintangan rumah baru yang dipindah dari slot lamanya (houses.json "replaces"). Diganti di indeks yang sama
# setelah semua penaburan acak, jadi sebaran lain tidak bergeser dan urutan rintangan di map.json tetap.
for idx, cx, cz, Wt, Dt in SHELL_OBST:
    ncx, ncz, na = new_slot(cx, cz)
    if (ncx, ncz) != (float(cx), float(cz)):
        obst_poly(ncx, ncz, Wt + 1.0, Dt + 1.2, na)
        OBST[idx] = OBST.pop()
        print(f"rintangan rumah slot ({cx}, {cz}) dipindah ke ({ncx}, {ncz})")

# ---- metadata untuk frontend ----
meta = {
    "world": {"halfWidth": 22, "halfDepth": 16},
    "walk": {"halfWidth": WALK_HW, "halfDepth": WALK_HD},
    "zones": {z: {"center": list(v[0]), "radius": v[1]} for z, v in ZONES.items()},
    "plaza": {"center": [0, 0], "radius": PLAZA_R},
    "obstacles": OBST,
}
with open(SP + r"\map.json", "w") as f:
    json.dump(meta, f, indent=1)
tris_total = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in coll.objects if o.type == "MESH")
print("v4 selesai. objek:", len(coll.objects), "| pohon:", len(TREES), "| rintangan:", len(OBST), "| segitiga peta:", tris_total)
