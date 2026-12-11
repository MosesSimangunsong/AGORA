"""Tata lantai map city (koordinat Three x,z; utara = -Z). Dipakai polish.py (mesh lantai + marka) dan
make_blueprint.py (gambar blueprint) supaya keduanya selalu sama.

Jaringan jalan: dua jalan utara-selatan (Jl. Sudirman timur x 8,5..15, Jl. Diponegoro barat x -15..-8,5)
sepanjang map, dihubungkan Jl. Merdeka (timur-barat, z 5,5..12) di selatan alun-alun. Alun-alun +
pelataran balai kota menyatu (x -8,5..8,5, z -31..5,5) sebagai ruang terbuka pejalan kaki utama.
"""
import json
from pathlib import Path

_m = json.loads((Path(__file__).resolve().parent.parent / "manifest.json").read_text(encoding="utf8"))
W, H = _m["walk"]["halfWidth"], _m["walk"]["halfDepth"]

ROAD_E = (8.5, 15.0)      # x
ROAD_W = (-15.0, -8.5)    # x
ROAD_S = (5.5, 12.0)      # z  (x dari -15 ke 15)
PLAZA = (-8.5, 8.5, -H, 5.5)
CAFE = (15.0, 26.4, -16.4, 16.4)
PARK = (-W, -15.0, -15.0, 15.0)
LOT = (17.0, W, 17.2, H)

REGIONS = [
    ("sidewalk", -W, W, -H, H),
    ("plaza",) + PLAZA,
    ("cafe",) + CAFE,
    ("grass",) + PARK,
    ("parkpath", -26.6, -15.0, -1.6, 1.6),           # jalan setapak taman ke pendopo
    ("parkpath", -23.0, -19.0, -15.0, 15.0),           # setapak utara-selatan taman
    ("grass", -W, -17.5, 15.0, H),                     # halaman kantor pos
    ("parkpath", -21.8, -17.5, 15.0, H),               # akses kantor pos
    ("grass", -W, -17.5, -H, -15.0),                   # halaman apartemen
    ("parkpath", -21.8, -17.5, -H, -15.0),
    ("transit", -8.5, 8.5, 12.0, H),                   # pelataran halte & bank
    ("asphalt",) + LOT,
    ("asphalt", ROAD_E[0], ROAD_E[1], -H, H),
    ("asphalt", ROAD_W[0], ROAD_W[1], -H, H),
    ("asphalt", -15.0, 15.0, ROAD_S[0], ROAD_S[1]),
]


def _dash(x0, x1, z, along="x", dash=3.0, gap=3.0, w=0.12, skip=()):
    out = []
    a = x0
    while a < x1 - 0.1:
        b = min(a + dash, x1)
        if not any(s0 < (a + b) / 2 < s1 for s0, s1 in skip):
            out.append((a, b, z - w / 2, z + w / 2) if along == "x" else (z - w / 2, z + w / 2, a, b))
        a += dash + gap
    return out


def markings():
    """Marka jalan sebagai persegi (x0, x1, z0, z1, warna). Dicetak 2 cm di atas lantai (cat)."""
    m = []
    white, yellow = "white", "yellow"
    ex, wx = sum(ROAD_E) / 2, sum(ROAD_W) / 2
    sz = sum(ROAD_S) / 2
    jn = (ROAD_S[0] - 0.5, ROAD_S[1] + 0.5)     # simpang (tanpa marka memanjang)
    zebra_ns = (-2.2, 2.2)                      # zebra di sumbu rute timur/barat (z)
    # garis tengah putus-putus + garis tepi menerus
    for cx, (x0, x1) in ((ex, ROAD_E), (wx, ROAD_W)):
        for z0, z1 in ((-H, jn[0]), (jn[1], H)):
            for d in _dash(z0, z1, cx, "z", 3.0, 3.0, 0.12, skip=[zebra_ns]):
                m.append(d + (white,))
        for ex_ in (x0 + 0.35, x1 - 0.35):
            for z0, z1 in ((-H, zebra_ns[0] - 1.0), (zebra_ns[1] + 1.0, jn[0]), (jn[1], H)):
                if z1 - z0 > 0.2:
                    m.append((ex_ - 0.06, ex_ + 0.06, z0, z1, white))
    skip_s = [(-2.2 - 1.0, 2.2 + 1.0)]
    for d in _dash(ROAD_W[1] + 0.5, ROAD_E[0] - 0.5, sz, "x", 3.0, 3.0, 0.12, skip=skip_s):
        m.append(d + (white,))
    for ez in (ROAD_S[0] + 0.35, ROAD_S[1] - 0.35):
        for x0, x1 in ((ROAD_W[1], -3.2), (3.2, ROAD_E[0])):
            m.append((x0, x1, ez - 0.06, ez + 0.06, white))
    # zebra cross: Jl. Merdeka di sumbu x=0 (rute selatan), Jl. Sudirman/Diponegoro di z=0 (rute timur/barat)
    for k in range(9):
        x = -2.0 + k * 0.5
        m.append((x - 0.2, x + 0.2, ROAD_S[0] + 0.6, ROAD_S[1] - 0.6, white))
    for (x0, x1) in (ROAD_E, ROAD_W):
        for k in range(9):
            z = -2.0 + k * 0.5
            m.append((x0 + 0.6, x1 - 0.6, z - 0.2, z + 0.2, white))
        # garis henti sebelum zebra
        m.append((x0 + 0.3, (x0 + x1) / 2, -3.1, -2.9, white))
        m.append(((x0 + x1) / 2, x1 - 0.3, 2.9, 3.1, white))
    # garis henti di kedua sisi zebra Jl. Merdeka (lajur kiri: timur di utara, barat di selatan)
    m.append((-3.0, -0.1, ROAD_S[0] + 0.3, ROAD_S[0] + 0.45, white))
    m.append((0.1, 3.0, ROAD_S[1] - 0.45, ROAD_S[1] - 0.3, white))
    # zebra tambahan di kaki selatan simpang (agen menyeberang ke parkir / kantor pos)
    for (x0, x1) in (ROAD_E, ROAD_W):
        for k in range(9):
            z = 14.0 + k * 0.5
            m.append((x0 + 0.6, x1 - 0.6, z - 0.2, z + 0.2, white))
    # kotak kuning 'BUS' di depan halte + panah arah
    m.append((3.4, 8.4, ROAD_S[1] - 1.9, ROAD_S[1] - 1.8, yellow))
    m.append((3.4, 8.4, ROAD_S[1] - 0.6, ROAD_S[1] - 0.5, yellow))
    m.append((3.4, 3.5, ROAD_S[1] - 1.9, ROAD_S[1] - 0.5, yellow))
    m.append((8.3, 8.4, ROAD_S[1] - 1.9, ROAD_S[1] - 0.5, yellow))
    # garis parkir (petak 2,6 m) di pelataran parkir tenggara
    for k in range(7):
        x = LOT[0] + 1.2 + k * 2.8
        m.append((x - 0.05, x + 0.05, 22.0, 27.0, white))
    m.append((LOT[0] + 1.2, LOT[0] + 1.2 + 6 * 2.8, 21.95, 22.05, white))
    return [r for r in m if r[1] > r[0] and r[3] > r[2]]


def curbs():
    """Kansteen cat hitam-putih (khas kota Indonesia) di tepi jalan yang berbatasan dengan trotoar:
    (sumbu, koordinat tepi, awal, akhir). Tepi dalam jalan utara-selatan terputus di simpang Jl. Merdeka."""
    segs = []
    for x in (ROAD_E[0], ROAD_W[1]):             # tepi dalam (sisi alun-alun / pelataran selatan)
        for z0, z1 in ((-H, ROAD_S[0]), (ROAD_S[1], H)):
            segs.append(("z", x, z0, z1))
    for x in (ROAD_E[1], ROAD_W[0]):             # tepi luar menerus
        segs.append(("z", x, -H, H))
    for z in ROAD_S:
        segs.append(("x", z, ROAD_W[1], ROAD_E[0]))
    return segs
