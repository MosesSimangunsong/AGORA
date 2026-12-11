"""Daftar SEMUA pelanggaran tata letak sekaligus (check_plan.py berhenti di pelanggaran pertama).

python assets/maps/sekolah/src/lint_layout.py   -- logika sama dengan agora-blender-architect/scripts/layout.py
"""
import json
import math
from itertools import combinations
from pathlib import Path

d = json.loads((Path(__file__).resolve().parent.parent / "manifest.json").read_text(encoding="utf8"))
c = d["clearance"]
r, g, aisle = c["agentRadius"], c["gap"], c["aisle"]
W, H = d["walk"]["halfWidth"], d["walk"]["halfDepth"]
boxes = {}
for a in d["assets"]:
    w, h, t = a["size"]
    for i, p in enumerate(a["placements"]):
        yaw = math.radians(p["yaw"])
        cc, s = abs(math.cos(yaw)), abs(math.sin(yaw))
        u, v = (w * cc + h * s) / 2, (h * cc + w * s) / 2
        boxes[f"{a['id']}_{i}"] = [p["x"] - u, p["z"] - v, p["x"] + u, p["z"] + v]


def dist(pt, b):
    x, z = pt
    return math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - z, 0, z - b[3]))


bad = 0
for n, b in boxes.items():
    if not (-W <= b[0] and b[2] <= W and -H <= b[1] and b[3] <= H):
        print("BOUNDS", n, [round(v, 2) for v in b]); bad += 1
    for k, zn in d["zones"].items():
        dd = dist(zn["center"], b)
        if dd < zn["radius"] + r + g:
            print(f"ZONE {k} {n} dist={dd:.2f} need={zn['radius'] + r + g:.2f}"); bad += 1
        if k != "center":
            u, v = zn["center"]
            dx = max(b[0] - max(0, u), min(0, u) - b[2], 0)
            dz = max(b[1] - max(0, v), min(0, v) - b[3], 0)
            if math.hypot(dx, dz) < aisle / 2 + r + g:
                print(f"ROUTE {k} {n} dist={math.hypot(dx, dz):.2f}"); bad += 1
for (n, a), (m, b) in combinations(boxes.items(), 2):
    ox = min(a[2], b[2]) - max(a[0], b[0])
    oz = min(a[3], b[3]) - max(a[1], b[1])
    if ox > 1e-4 and oz > 1e-4:
        print("OVERLAP", n, m); bad += 1
    elif math.hypot(max(0, -ox), max(0, -oz)) < g - 1e-4:
        print(f"GAP {n} {m} {math.hypot(max(0, -ox), max(0, -oz)):.3f}"); bad += 1
print("violations:", bad)
