"""Periksa apakah rumah baru (houses.json) bertabrakan dengan isi map.

Map dibangun di memori persis seperti map-generator/build_all.py (rumah yang diganti jadi "shell"), tanpa ekspor,
lalu rumah-rumah dibangun dari designs.py di sesi yang sama. Untuk setiap rumah:
  1. Geometri: setiap titik geometri map (pohon, semak, tong, pagar, jembatan, air, kincir, kios, rumah lain) di
     dekat rumah diuji terhadap mesh rumah yang sebenarnya (BVH). TABRAKAN = titik di dalam mesh rumah atau
     menempel (< 1 cm). Titik di dalam volume pemeriksaan tetapi di luar mesh hanya dicatat sebagai jarak terdekat.
  2. Denah: bagian yang menyentuh tanah diuji terhadap jalan setapak, sungai, alun-alun, lingkaran zona, tepi pulau,
     dan rumah baru lain; atap diuji terhadap sungai dan tepi pulau. Jalan setapak di area tangga/paving atau di
     volume "lorong" yang dideklarasikan desain memang disengaja (jalan menuju pintu) dan dilaporkan sebagai info.
  3. Tinggi tanah di bawah denah: alas tidak boleh melayang (tanah di bawah 0) dan tanah tidak boleh menyentuh
     dinding plester (di atas alas batu). Tanah miring yang menutupi sebagian alas batu itu wajar, jadi mesh tanah
     tidak ikut uji geometri di bawah puncak alas.

Jalankan dari root repo:
    blender -b --factory-startup --python assets/blender/houses/check_map.py
Keluar dengan kode 1 jika ada tabrakan.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
MAPGEN = os.path.join(REPO, "assets", "blender", "map-generator")
MANIFEST = os.path.join(REPO, "frontend", "src", "components", "houses", "houses.json")
GROUND_EPS = 0.08  # titik tanah/jalan di bawah ini diabaikan pada uji geometri
TOUCH = 0.01  # jarak "menempel"
PLINTH = 0.5  # tinggi alas batu (designs.PLINTH)
GROUND_TOUCH = ("badan", "tangga+paving", "teras", "perabot")
ENTRANCE = ("tangga+paving", "teras")

# ---------------------------------------------------------------- 1. map di memori
ns = {"WORKDIR": os.environ.get("AGORA_WORKDIR") or os.path.join(MAPGEN, "work"), "EXPORT_OUT": None, "MAPGEN_DIR": MAPGEN}
for name in ["core.py", "library_import.py", "island.py", "buildings.py", "village.py", "library_prep.py", "scatter.py"]:
    path = os.path.join(MAPGEN, name)
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"), ns)

with open(MANIFEST, encoding="utf-8") as fh:
    houses = json.load(fh)["houses"]

VERTS = []
for o in bpy.data.collections["Map"].all_objects:
    if o.type != "MESH":
        continue
    co = np.empty(len(o.data.vertices) * 3, dtype=np.float64)
    o.data.vertices.foreach_get("co", co)
    mw = np.array(o.matrix_world)
    VERTS.append((o.name, co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]))

# ---------------------------------------------------------------- 2. rumah dari designs.py (lokal, di titik asal)
sys.path.insert(0, HERE)
import build as hb  # noqa: E402

hb.build([h["id"] for h in houses])
BVH = {}
for h in houses:
    trees = []
    for ob in bpy.data.objects[f"House_{h['id']}"].children:
        me = ob.data
        trees.append(BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons]))
    BVH[h["id"]] = trees


def house_matrix(h):
    cx, _, cz = h["position"]
    return Matrix.Translation((cx, -cz, 0.0)) @ Matrix.Rotation(h["rotationY"], 4, "Z")


def to_world_xz(h, lx, ly):
    p = house_matrix(h) @ Vector((lx, ly, 0.0))
    return p.x, -p.y


def footprint_points(h, kinds, step=0.25):
    pts = []
    for v in h["volumes"]:
        if v[0] not in kinds:
            continue
        _, x0, x1, y0, y1, _, _ = v
        nx, ny = max(2, int((x1 - x0) / step) + 1), max(2, int((y1 - y0) / step) + 1)
        for i in range(nx):
            for j in range(ny):
                lx, ly = x0 + (x1 - x0) * i / (nx - 1), y0 + (y1 - y0) * j / (ny - 1)
                pts.append((v[0], lx, ly, *to_world_xz(h, lx, ly)))
    return pts


def dist_seg(x, z, a, b):
    (ax, az), (bx, bz) = a, b
    dx, dz = bx - ax, bz - az
    L2 = dx * dx + dz * dz
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / L2))
    return math.hypot(x - ax - t * dx, z - az - t * dz)


def inside_mesh(trees, p):
    """(di dalam/menempel?, jarak ke permukaan terdekat)."""
    best = None
    for t in trees:
        hit = t.find_nearest(p)
        if hit[0] is None:
            continue
        co, nrm, _i, dist = hit
        if best is None or dist < best[1]:
            best = ((p - co).dot(nrm) < 0, dist)
    if best is None:
        return False, 1e9
    # Tanda normal saja tidak cukup: di tepi permukaan terbuka (lapisan jerami) titik di luar bisa bertanda "di dalam".
    # Titik yang benar-benar di dalam rumah selalu punya bagian rumah di atas dan di bawahnya.
    if best[0] and best[1] >= TOUCH:
        up = any(t.ray_cast(p, Vector((0, 0, 1)))[0] is not None for t in trees)
        down = any(t.ray_cast(p, Vector((0, 0, -1)))[0] is not None for t in trees)
        return up and down, best[1]
    return best[1] < TOUCH, best[1]


problems = 0
for h in houses:
    print(f"\n=== {h['id']} di ({h['position'][0]}, {h['position'][2]}), putar {math.degrees(h['rotationY']):.1f} derajat")
    inv = np.array(house_matrix(h).inverted())
    trees = BVH[h["id"]]
    hits, near = {}, {}
    for name, world in VERTS:
        local = world @ inv[:3, :3].T + inv[:3, 3]
        for v in h["volumes"]:
            label, x0, x1, y0, y1, z0, z1 = v
            m = ((local[:, 0] > x0) & (local[:, 0] < x1) & (local[:, 1] > y0) & (local[:, 1] < y1)
                 & (local[:, 2] > max(z0, GROUND_EPS)) & (local[:, 2] < z1))
            for idx in np.nonzero(m)[0]:
                p = Vector(local[idx])
                if name.startswith("ground") and p.z < PLINTH - 0.05:
                    continue  # tanah di sisi alas batu: diuji lewat tinggi tanah di bawah
                bad, dist = inside_mesh(trees, p)
                w = world[idx]
                rec = (round(w[0], 2), round(-w[1], 2), round(w[2], 2))
                if bad:
                    n, _, d0 = hits.get(name, (0, rec, 1e9))
                    hits[name] = (n + 1, rec, min(d0, dist))
                elif dist < near.get(name, (1e9, None))[0]:
                    near[name] = (dist, rec)
    for name, (n, c, d) in sorted(hits.items()):
        print(f"  TABRAKAN geometri: {name} menembus/menempel rumah ({n} titik, jarak ke permukaan {d:.2f} m, "
              f"contoh Three.js x={c[0]} z={c[1]} tinggi={c[2]})")
        problems += 1
    for name, (d, c) in sorted(near.items()):
        if name not in hits:
            print(f"  info: {name} dekat rumah, jarak terdekat {d:.2f} m (x={c[0]} z={c[1]} tinggi={c[2]})")

    flags, info, heights = {}, set(), []
    for label, lx, ly, x, z in footprint_points(h, GROUND_TOUCH):
        heights.append(ns["height"](x, z))
        on_path = any(dist_seg(x, z, path[i], path[i + 1]) < w / 2
                      for path, w in ns["PATH_POLY"] for i in range(len(path) - 1))
        if on_path:
            # Jalan yang berakhir di tangga, atau lorong yang dideklarasikan desain (volume "lorong": ujung bulat jalan
            # di bawah alas tepat di belakang tangga, atau jalan yang menembus rumah dari pintu depan ke pintu belakang),
            # tertutup alas rumah dan memang disengaja.
            entrance = label in ENTRANCE or any(
                (v[0] == "lorong" or v[0] in ENTRANCE) and v[1] <= lx <= v[2] and v[3] <= ly <= v[4] for v in h["volumes"])
            if entrance:
                info.add("jalan setapak berakhir di tangga/paving depan pintu (disengaja)")
            else:
                flags.setdefault(("jalan setapak", label), (x, z, lx, ly))
        if abs(z - ns["stream_z"](x)) < 2.8:
            flags.setdefault(("sungai", label), (x, z, lx, ly))
        if math.hypot(x, z) < ns["PLAZA_R"]:
            flags.setdefault(("alun-alun", label), (x, z, lx, ly))
        for zid, ((zx, zz), r, _k) in ns["ZONES"].items():
            if math.hypot(x - zx, z - zz) < r:
                flags.setdefault((f"zona {zid}", label), (x, z, lx, ly))
        if not ns["inside"](x, z, 0.5):
            flags.setdefault(("tepi pulau", label), (x, z, lx, ly))
        for other in houses:
            if other is h:
                continue
            p = house_matrix(other).inverted() @ Vector((x, -z, 0.0))
            if any(v[1] < p.x < v[2] and v[3] < p.y < v[4] for v in other["volumes"]):
                flags.setdefault((f"rumah {other['id']}", label), (x, z, lx, ly))
    for label, lx, ly, x, z in footprint_points(h, ("atap",), step=0.5):
        if abs(z - ns["stream_z"](x)) < 2.8:
            flags.setdefault(("sungai", "atap"), (x, z, lx, ly))
        if not ns["inside"](x, z, 0.2):
            flags.setdefault(("tepi pulau", "atap"), (x, z, lx, ly))
    for (what, label), (x, z, lx, ly) in sorted(flags.items()):
        print(f"  TABRAKAN denah: '{label}' mengenai {what} (Three.js x={x:.2f} z={z:.2f}; lokal x={lx:.2f} y={ly:.2f})")
        problems += 1
    for line in sorted(info):
        print(f"  info: {line}")
    lo, hi = min(heights), max(heights)
    fd = h.get("foundation", 0.0)
    print(f"  tinggi tanah di bawah denah: {lo:.3f} .. {hi:.3f} m (alas batu {-fd if fd else 0:g}..{PLINTH} m)")
    if lo < -(h.get("foundation", 0.0) * 0.6 + 0.05) or hi > PLINTH - 0.05:
        print("  MASALAH: alas akan melayang, atau tanah menyentuh dinding plester")
        problems += 1
    if not hits and not flags:
        print("  bersih: tidak ada tabrakan")

print(f"\nHASIL: {problems} masalah pada {len(houses)} rumah")
if bpy.app.background:
    sys.exit(1 if problems else 0)
