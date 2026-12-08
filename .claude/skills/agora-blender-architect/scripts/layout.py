"""Conservative static clearance on a flat floor. Horizontal coordinates are Three X,Z."""

from math import hypot, isfinite
from itertools import combinations
from plan import ZONES

EPS = 0.0001


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def distance(p, b):
    x, z = p
    return hypot(max(b[0] - x, 0, x - b[3]), max(b[1] - z, 0, z - b[4]))


def audit(d, boxes):
    zones = d["zones"]
    need(set(zones) == set(ZONES), "Five AGORA zone IDs required")
    w, h = (d["walk"][k] for k in ("halfWidth", "halfDepth"))
    c = d["clearance"]
    r, g, s, aisle = (c[k] for k in ("agentRadius", "gap", "spawnSpacing", "aisle"))
    need(
        all(isfinite(n) for n in (w, h, r, g, s, aisle))
        and min(w, h) > 0
        and r >= 0.55
        and g >= 0.05
        and s >= 2 * r + g
        and aisle >= max(3, 2 * r + g),
        "Unsafe clearance",
    )
    spawns = []
    routes = []
    for key, v in zones.items():
        x, z = v["center"]
        rad = v["radius"]
        need(
            all(isfinite(n) for n in (x, z, rad))
            and abs(x) + rad <= w
            and abs(z) + rad <= h
            and rad >= hypot(2 * s, s / 2) + r,
            "Zone too small/outside: " + key,
        )
        need(
            (key == "center" and x == z == 0)
            or (key == "north" and x == 0 and z < 0)
            or (key == "south" and x == 0 and z > 0)
            or (key == "east" and z == 0 and x > 0)
            or (key == "west" and z == 0 and x < 0),
            "Use cardinal axes: " + key,
        )
        if key != "center":
            routes.append(dict(zone=key, points=[[0, 0], [x, z]], width=aisle))
        for i in range(-2, 3):
            for j in (-0.5, 0.5):
                spawns.append(dict(zone=key, position=[x + i * s, 0, z + j * s]))
    for a, b in combinations(spawns, 2):
        x, _, z = a["position"]
        u, _, v = b["position"]
        need(hypot(x - u, z - v) >= s - EPS, "Spawn overlap")
    obstacles = []
    for name, b in boxes.items():
        x, z, y, X, Z, Y = b
        need(
            all(isfinite(n) for n in b)
            and -w <= x < X <= w
            and -h <= z < Z <= h
            and abs(y) <= EPS
            and Y > y,
            "Floor contact/bounds: " + name,
        )
        for key, v in zones.items():
            need(
                distance(v["center"], b) >= v["radius"] + r + g,
                "Blocked gathering area " + key + " " + name,
            )
        for route in routes:
            u, v = route["points"][1]
            dx = max(x - max(0, u), min(0, u) - X, 0)
            dz = max(z - max(0, v), min(0, v) - Z, 0)
            need(hypot(dx, dz) >= aisle / 2 + r + g, "Blocked route " + name)
        obstacles.append(dict(type="poly", pts=[[x, z], [X, z], [X, Z], [x, Z]]))
    for (n, a), (m, b) in combinations(boxes.items(), 2):
        overlap = [min(a[i + 3], b[i + 3]) - max(a[i], b[i]) for i in range(3)]
        need(min(overlap) <= EPS, "AABB collision: " + n + " / " + m)
        need(
            hypot(max(0, -overlap[0]), max(0, -overlap[1])) >= g - EPS,
            "Insufficient gap: " + n + " / " + m,
        )
    return dict(
        walk=d["walk"],
        zones=zones,
        plaza=zones["center"],
        obstacles=obstacles,
        spawns=spawns,
        waypoints=routes,
        clearance=c,
        bounds={
            k: dict(min=[b[0], b[2], b[1]], max=[b[3], b[5], b[4]])
            for k, b in boxes.items()
        },
    )
