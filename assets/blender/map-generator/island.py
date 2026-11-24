# ============ v1_scene: susun pulau, alun-alun, zona, jalan ============
# (dijalankan setelah v1_core.py di namespace yang sama)

# ---- bersihkan peta lama (manusia di koleksi "Characters" tidak disentuh) ----
old = bpy.data.collections.get("Map")
if old:
    for o in list(old.objects):
        me = o.data if o.type == "MESH" else None
        bpy.data.objects.remove(o, do_unlink=True)
        if me and me.users == 0:
            bpy.data.meshes.remove(me)
    bpy.data.collections.remove(old)
for m in list(bpy.data.materials):
    if m.name.startswith("M_") and m.users == 0:
        bpy.data.materials.remove(m)
_MATS.clear()

coll = bpy.data.collections.new("Map")
bpy.context.scene.collection.children.link(coll)

# ---- tata letak (sumbu Three.js: x, z; z negatif = utara) ----
ZONES = {
    "center": ((0, 0), 4.2, "zone_center"),
    "north": ((-11, -10), 3.6, "zone_n"),
    "east": ((13, -9), 3.6, "zone_e"),
    "south": ((11, 10), 3.6, "zone_s"),
    "west": ((-13, 9), 3.6, "zone_w"),
}
PLAZA_R = 7.6

PATHS = [
    ([(-4.5, -4.5), (-8, -8), (-11, -10), (-9, -17), (-5.5, -23.0)], 2.8, 1),
    ([(-11, -10), (-17, -12), (-22, -14.5), (-22.8, -15.6)], 2.4, 2),
    ([(4.5, -3), (9, -6), (13, -9), (16, -14), (16.9, -18.4)], 2.8, 3),
    ([(2, 6), (6, 9), (11, 10), (10, 16), (7, 22), (6, 26)], 3.0, 4),
    ([(-4.5, 3), (-9, 6), (-13, 9), (-19, 13), (-23.2, 15.4)], 2.8, 5),
    ([(-13, 9), (-18, 3), (-23.5, -0.5)], 2.2, 6),
    ([(11, 10), (18, 10.5), (26, 11.5), (29.6, 11.2)], 2.6, 7),
    ([(16.9, -18.4), (23, -24), (29, -25)], 2.2, 8),
]

# ---- pulau + tebing ----
build_island(None, coll)

# ---- alun-alun + zona ----
g = Geo()
disc(g, "cobble", 0, 0, PLAZA_R, 0.03, seg=64, rings=6)
ring_wall(g, "stone", 0, 0, PLAZA_R, PLAZA_R + 0.45, 0.0, 0.14, seg=64)
ring_wall(g, "stone", 0, 0, 4.2, 4.42, 0.03, 0.08, seg=48)
for zid, ((cx, cz), r, key) in ZONES.items():
    if zid == "center":
        continue
    ring_wall(g, "stone", cx, cz, r, r + 0.3, 0.0, 0.1, seg=36)
for key, bm in list(g.g.items()):
    pass
g.build(coll, smooth_keys=())

for zid, ((cx, cz), r, key) in ZONES.items():
    gz = Geo()
    disc(gz, key, cx, cz, r, 0.045 if zid == "center" else 0.04, seg=48 if zid == "center" else 36, rings=3)
    for ob in gz.build(coll):
        ob.name = "zone_" + zid

# ---- jalan setapak ----
g = Geo()
PATH_POLY = []
for pts, w, seed in PATHS:
    PATH_POLY.append((ribbon(g, "path", pts, w, seed=seed), w))
g.build(coll)

print("v1 selesai. objek:", len(coll.objects))
