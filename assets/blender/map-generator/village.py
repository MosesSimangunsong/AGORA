# ============ v3_village: penataan desa ============
gv = Geo()
CENTER = (0.0, 0.0)

# Rumah yang sudah diganti model baru (assets/blender/houses, dimuat frontend dari houses.json) dibuat sebagai
# "shell": hanya rintangan + catatan HOUSES, tanpa geometri. Daftar dibaca dari houses.json supaya map dan
# frontend selalu sepakat rumah mana yang diganti.
_MAPGEN = globals().get("MAPGEN_DIR") or os.environ.get("AGORA_MAPGEN_DIR")
_HOUSES_JSON = os.path.join(_MAPGEN, "..", "..", "..", "frontend", "src", "components", "houses", "houses.json") if _MAPGEN else None
NEW_HOUSES = []
if _HOUSES_JSON and os.path.exists(_HOUSES_JSON):
    with open(_HOUSES_JSON, encoding="utf-8") as _fh:
        NEW_HOUSES = json.load(_fh)["houses"]
# Slot lama -> rumah baru. Rumah baru bisa dipindah dari slot lamanya ("replaces" di houses.json), mis. karena slot
# lama terlalu dekat sungai. Selama penaburan acak rintangan tetap di slot lama (supaya sebaran lain tidak bergeser);
# scatter.py memindahkannya ke posisi baru sesudahnya.
SLOT_TO_NEW = {}
for _h in NEW_HOUSES:
    _old = tuple(float(v) for v in (_h.get("replaces") or (_h["position"][0], _h["position"][2])))
    SLOT_TO_NEW[_old] = (_h["position"][0], _h["position"][2], _h["rotationY"])
REPLACED = set(SLOT_TO_NEW)
print("rumah diganti model baru:", sorted(REPLACED) or "tidak ada")
for _old, _new in sorted(SLOT_TO_NEW.items()):
    if _old != _new[:2]:
        print(f"  slot {_old} dipindah ke {_new[:2]}")


def slot(cx, cz):
    return (float(cx), float(cz)) in REPLACED


def new_slot(cx, cz):
    """(cx, cz, yaw) rumah baru untuk slot lama (cx, cz), atau None."""
    return SLOT_TO_NEW.get((float(cx), float(cz)))


def _house_local(h, x, z):
    cx, _, cz = h["position"]
    c, s = math.cos(h["rotationY"]), math.sin(h["rotationY"])
    dx, dy = x - cx, -(z - cz)  # sumbu Blender
    return c * dx + s * dy, -s * dx + c * dy  # putar balik sebesar rotationY


def new_house_gap(x, z):
    """Jarak datar (m) dari (x, z) Three.js ke tepi terluar rumah baru terdekat (semua volume, termasuk atap)."""
    best = 1e9
    for h in NEW_HOUSES:
        lx, ly = _house_local(h, x, z)
        for v in h["volumes"]:
            dx = max(v[1] - lx, 0.0, lx - v[2])
            dy = max(v[3] - ly, 0.0, ly - v[4])
            best = min(best, math.hypot(dx, dy))
    return best


def under_new_house(x, z, margin=0.5):
    """Apakah titik (x, z) Three.js ada di bawah rumah baru (badan, tangga/paving, teras) ditambah margin?
    Dipakai scatter.py untuk tidak menaruh rumput/tanaman di dalam rumah baru. Rumah lama berupa kotak padat
    sehingga tanaman yang tersebar di dalam rintangannya tidak pernah terlihat."""
    for h in NEW_HOUSES:
        lx, ly = _house_local(h, x, z)
        for v in h["volumes"]:
            if v[0] in ("badan", "tangga+paving", "teras", "perabot"):
                if v[1] - margin < lx < v[2] + margin and v[3] - margin < ly < v[4] + margin:
                    return True
    return False

# ---- rumah ----
house(gv, -27, -19, 0, 0, 11, 8, floors=2, roof="roof_red", shut="shutter_blue", seed=1, chim=-1, shell=slot(-27, -19))
house(gv, -4, -27, 0, 0, 8, 6.5, floors=1, roof="roof_thatch", shut="shutter_green", seed=2, chim=1, shell=slot(-4, -27))
house(gv, 19, -22, 0, 0, 11, 8, floors=2, roof="roof_slate", shut="shutter_red", seed=3, chim=1, shell=slot(19, -22))
house(gv, -27, 18, 0, 0, 9.5, 7, floors=1, roof="roof_thatch", shut="shutter_blue", seed=4, chim=-1, shell=slot(-27, 18))
house(gv, 34, 12, 0, 0, 8, 6, floors=1, roof="roof_thatch", plaster="plank", shut="shutter_green", seed=5, chim=1, shell=slot(34, 12))
house(gv, -14, 25.5, 0, 0, 7.5, 5.5, floors=1, roof="roof_red", shut="shutter_red", seed=6, chim=1, shell=slot(-14, 25.5))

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
    """g=None: hanya rintangan (geometrinya dibuat di tempat lain, mis. kebun dari farm-diorama)."""
    segs = list(zip(pts, pts[1:] + ([pts[0]] if closed else [])))
    for (x0, z0), (x1, z1) in segs:
        L = math.hypot(x1 - x0, z1 - z0)
        if g is not None:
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


# kebun sayur (barat laut), pintu di sisi timur. Geometrinya (pagar, 12 bedeng, sayur) dibuat
# assets/blender/farm-diorama/build_farm.py mode "garden" -> frontend/public/models/garden.glb.
# Di sini hanya rintangan pagar; bentuknya sengaja sama dengan pagar lama supaya acakan scatter.py
# (pohon, semak) di bagian peta lain tidak bergeser. Rintangan bedeng ditambahkan setelah scatter.
GX0, GX1, GZ0, GZ1 = -36.0, -25.0, -9.0, 5.0
fence(None, [(GX1, -1.2), (GX1, GZ0), (GX0, GZ0), (GX0, GZ1), (GX1, GZ1), (GX1, 2.0)])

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
