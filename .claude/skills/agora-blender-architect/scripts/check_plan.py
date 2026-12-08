"""Validate planned footprints and capacity without Blender."""

import json, math, sys
from plan import root, prompts, save
from layout import audit, need


def check(d):
    boxes = {}
    cost = 12
    for a in d["assets"]:
        w, h, t = a["size"]
        need(
            min(w, h, t) > 0 and a["placements"] and a["triangles"] > 0, "Invalid asset"
        )
        for i, p in enumerate(a["placements"]):
            need(p["zone"] in d["zones"], "Unknown zone")
            cost += a["triangles"]
            yaw = math.radians(p["yaw"])
            c, s = abs(math.cos(yaw)), abs(math.sin(yaw))
            u, v = (w * c + h * s) / 2, (h * c + w * s) / 2
            x, z = p["x"], p["z"]
            boxes[a["id"] + "_" + str(i)] = [x - u, z - v, 0, x + u, z + v, t]
    need(cost <= d["budgets"]["triangles"], "Planned triangle budget exceeded")
    return dict(audit(d, boxes), plannedTriangleCeiling=cost)


if __name__ == "__main__":
    base = root(" ".join(sys.argv[1:]))
    d = json.loads((base / "manifest.json").read_text(encoding="utf8"))
    prompts(d, base)
    save(base / "planned.json", check(d))
    print("Planned clearance passed", base)
