"""Tulis blueprint.svg (berskala, dari planned.json + manifest + floorplan) untuk map city.

python assets/maps/city/src/make_blueprint.py      (dari root repo, sesudah check_plan.py)
"""
import json
import math
from html import escape as esc
from pathlib import Path

from floorplan import REGIONS, H, W, markings

BASE = Path(__file__).resolve().parent.parent
man = json.loads((BASE / "manifest.json").read_text(encoding="utf8"))
plan = json.loads((BASE / "planned.json").read_text(encoding="utf8"))
S = 12.0            # px per meter
M = 60              # margin
LEG = 330           # lebar legenda
WW, HH = 2 * W * S + 2 * M + LEG, 2 * H * S + 2 * M + 40


def X(x):
    return M + (x + W) * S


def Z(z):
    return M + (z + H) * S


FLOOR = {"sidewalk": "#d8d4cc", "plaza": "#b3afa6", "cafe": "#d29a83", "grass": "#9cc47f", "parkpath": "#c9b89c",
         "transit": "#c9c5bd", "asphalt": "#6b6c6e"}
CAT = {"structure": "#b5562f", "hero": "#7a2e8e", "furniture": "#a8743f", "detail": "#2f5d4a", "sign": "#23395b"}
ZC = {"center": "#e8b04a", "north": "#4a90d9", "south": "#d9534f", "east": "#5cb85c", "west": "#9b59b6"}

o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{WW:.0f}" height="{HH:.0f}" viewBox="0 0 {WW:.0f} {HH:.0f}" '
     'font-family="Segoe UI, Arial, sans-serif">',
     f'<rect width="100%" height="100%" fill="#fbfaf7"/>',
     f'<text x="{M}" y="30" font-size="20" font-weight="700">Kota AGORA - pusat kota (map city) - blueprint 1 m = {S:.0f} px</text>',
     f'<text x="{M}" y="48" font-size="12" fill="#555">Koordinat Three (x ke timur, z ke selatan; utara = -Z). '
     f'Walk {2 * W:.0f} x {2 * H:.0f} m. Footprint = AABB berotasi dari planned.json.</text>']
# lantai
for name, x0, x1, z0, z1 in REGIONS:
    o.append(f'<rect x="{X(x0):.1f}" y="{Z(z0):.1f}" width="{(x1 - x0) * S:.1f}" height="{(z1 - z0) * S:.1f}" '
             f'fill="{FLOOR[name]}" stroke="none"/>')
# marka jalan (zebra, garis, petak parkir)
MARK = {'white': '#f4f4ee', 'yellow': '#e3b323'}
for x0, x1, z0, z1, c in markings():
    o.append(f'<rect x="{X(x0):.1f}" y="{Z(z0):.1f}" width="{(x1 - x0) * S:.1f}" height="{(z1 - z0) * S:.1f}" '
             f'fill="{MARK[c]}" stroke="none"/>')
# grid 5 m + sumbu
for v in range(-35, 36, 5):
    if -W <= v <= W:
        o.append(f'<line x1="{X(v):.1f}" y1="{Z(-H):.1f}" x2="{X(v):.1f}" y2="{Z(H):.1f}" stroke="#00000014"/>')
        o.append(f'<text x="{X(v):.1f}" y="{Z(H) + 14:.1f}" font-size="9" text-anchor="middle" fill="#666">{v}</text>')
    if -H <= v <= H:
        o.append(f'<line x1="{X(-W):.1f}" y1="{Z(v):.1f}" x2="{X(W):.1f}" y2="{Z(v):.1f}" stroke="#00000014"/>')
        o.append(f'<text x="{X(-W) - 6:.1f}" y="{Z(v) + 3:.1f}" font-size="9" text-anchor="end" fill="#666">{v}</text>')
o.append(f'<line x1="{X(-W):.1f}" y1="{Z(0):.1f}" x2="{X(W):.1f}" y2="{Z(0):.1f}" stroke="#0004" stroke-dasharray="6 4"/>')
o.append(f'<line x1="{X(0):.1f}" y1="{Z(-H):.1f}" x2="{X(0):.1f}" y2="{Z(H):.1f}" stroke="#0004" stroke-dasharray="6 4"/>')
o.append(f'<rect x="{X(-W):.1f}" y="{Z(-H):.1f}" width="{2 * W * S:.1f}" height="{2 * H * S:.1f}" fill="none" '
         f'stroke="#222" stroke-width="2"/>')
# koridor rute 4 m
aisle = man["clearance"]["aisle"]
for r in plan["waypoints"]:
    (ax, az), (bx, bz) = r["points"]
    x0, x1 = sorted((ax, bx))
    z0, z1 = sorted((az, bz))
    hw = aisle / 2
    o.append(f'<rect x="{X(x0 - hw):.1f}" y="{Z(z0 - hw):.1f}" width="{(x1 - x0 + 2 * hw) * S:.1f}" '
             f'height="{(z1 - z0 + 2 * hw) * S:.1f}" fill="#ffffff55" stroke="#c0392b" stroke-dasharray="4 3"/>')
# disk zona
for k, zn in plan["zones"].items():
    cx, cz = zn["center"]
    o.append(f'<circle cx="{X(cx):.1f}" cy="{Z(cz):.1f}" r="{zn["radius"] * S:.1f}" fill="{ZC[k]}33" '
             f'stroke="{ZC[k]}" stroke-width="2"/>')
    o.append(f'<text x="{X(cx):.1f}" y="{Z(cz) - zn["radius"] * S - 4:.1f}" font-size="11" font-weight="700" '
             f'text-anchor="middle" fill="{ZC[k]}">{k}: {esc(zn["label"])} (r {zn["radius"]} m)</text>')
# footprint aset + nomor
legend = []
idx = {}
for a in man["assets"]:
    for i, p in enumerate(a["placements"]):
        key = f"{a['id']}_{i}"
        b = plan["bounds"][key]
        (x0, _, z0), (x1, _, z1) = b["min"], b["max"]
        if a["id"] not in idx:
            idx[a["id"]] = len(idx) + 1
            legend.append((idx[a["id"]], a))
        n = idx[a["id"]]
        col = CAT.get(a["category"], "#333")
        o.append(f'<rect x="{X(x0):.1f}" y="{Z(z0):.1f}" width="{(x1 - x0) * S:.1f}" height="{(z1 - z0) * S:.1f}" '
                 f'fill="{col}55" stroke="{col}" stroke-width="1.2"/>')
        # panah arah depan (yaw 0 = +Z/selatan)
        yaw = math.radians(p["yaw"])
        fx, fz = math.sin(yaw), math.cos(yaw)
        cx, cz = p["x"], p["z"]
        L = min(x1 - x0, z1 - z0) * 0.45
        o.append(f'<line x1="{X(cx):.1f}" y1="{Z(cz):.1f}" x2="{X(cx + fx * L):.1f}" y2="{Z(cz + fz * L):.1f}" '
                 f'stroke="{col}" stroke-width="1.5" marker-end="url(#ar)"/>')
        o.append(f'<text x="{X(cx):.1f}" y="{Z(cz) + 4:.1f}" font-size="10" font-weight="700" text-anchor="middle" '
                 f'fill="#111">{n}</text>')
        if p.get("label"):
            o.append(f'<text x="{X(cx):.1f}" y="{Z(z0) + 14:.1f}" font-size="10" font-weight="700" text-anchor="middle">{esc(p["label"])}</text>')
o.insert(1, '<defs><marker id="ar" viewBox="0 0 6 6" refX="5" refY="3" markerWidth="5" markerHeight="5" '
            'orient="auto"><path d="M0,0 L6,3 L0,6 z" fill="#333"/></marker></defs>')
# spawn
for sp in plan["spawns"]:
    x, _, z = sp["position"]
    o.append(f'<circle cx="{X(x):.1f}" cy="{Z(z):.1f}" r="{0.55 * S:.1f}" fill="#ffffffaa" stroke="{ZC[sp["zone"]]}"/>')
# ukuran keseluruhan
o.append(f'<text x="{X(0):.1f}" y="{Z(H) + 30:.1f}" font-size="11" text-anchor="middle">{2 * W:.0f} m (X)</text>')
o.append(f'<text x="{X(W) + 10:.1f}" y="{Z(0):.1f}" font-size="11" transform="rotate(90 {X(W) + 10:.1f} {Z(0):.1f})" '
         f'text-anchor="middle">{2 * H:.0f} m (Z)</text>')
# utara & kamera
nx, ny = X(-W) + 25, Z(-H) + 30
o.append(f'<line x1="{nx}" y1="{ny + 18}" x2="{nx}" y2="{ny - 12}" stroke="#111" stroke-width="2" marker-end="url(#ar)"/>'
         f'<text x="{nx}" y="{ny + 32}" font-size="11" text-anchor="middle" font-weight="700">U (-Z)</text>')
cx0, cz0 = X(W) - 40, Z(H) - 40
o.append(f'<line x1="{cx0}" y1="{cz0}" x2="{cx0 - 60}" y2="{cz0 - 60}" stroke="#111" stroke-width="2.5" '
         f'marker-end="url(#ar)"/><text x="{cx0 - 5}" y="{cz0 + 16}" font-size="11" text-anchor="end">'
         f'kamera default [60,52,60] menatap asal</text>')
# legenda
lx, ly = 2 * W * S + 2 * M - 10, M
o.append(f'<text x="{lx}" y="{ly}" font-size="13" font-weight="700">Legenda aset (ID - jumlah - ukuran X x Z x Y m)</text>')
for i, (n, a) in enumerate(legend):
    y = ly + 20 + i * 17
    w, d, h = a["size"]
    o.append(f'<rect x="{lx}" y="{y - 10}" width="12" height="12" fill="{CAT.get(a["category"], "#333")}88" '
             f'stroke="{CAT.get(a["category"], "#333")}"/><text x="{lx + 18}" y="{y}" font-size="11">{n}. {a["id"]} '
             f'x{len(a["placements"])} - {w:g} x {d:g} x {h:g}{"" if a["required"] else " (opsional)"}</text>')
y = ly + 30 + len(legend) * 17
for k, c in CAT.items():
    o.append(f'<rect x="{lx}" y="{y - 10}" width="12" height="12" fill="{c}88" stroke="{c}"/>'
             f'<text x="{lx + 18}" y="{y}" font-size="11">kategori {k}</text>')
    y += 16
y += 8
for k, c in FLOOR.items():
    o.append(f'<rect x="{lx}" y="{y - 10}" width="12" height="12" fill="{c}" stroke="#999"/>'
             f'<text x="{lx + 18}" y="{y}" font-size="11">lantai: {k}</text>')
    y += 16
y += 8
for line in ("Garis putus merah: koridor rute 4 m (bersih 5,6 m)", "Lingkaran putih kecil: 50 spawn (r 0,55 m)",
             "Panah pada footprint: arah depan aset", "Celah antar penghalang >= 0,25 m",
             "Disk zona + 0,8 m bebas penghalang"):
    o.append(f'<text x="{lx}" y="{y}" font-size="11" fill="#333">{line}</text>')
    y += 15
o.append("</svg>")
(BASE / "blueprint.svg").write_text("\n".join(o) + "\n", encoding="utf8")
print("blueprint.svg", len(o), "elemen")
