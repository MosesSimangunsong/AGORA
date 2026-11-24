# ============ lib_prep: pangkas segitiga model pustaka (idempotent) + kelompokkan varian ============
from mathutils import Vector

# Pustaka berisi beberapa VARIAN dalam satu baris: tiap bagian = satu varian.
# Selain itu, semua bagian membentuk SATU objek utuh (peti, ember, keranjang, dst).
VARIANT_SETS = {"shrub_02", "shrub_03", "grass_medium_01", "dandelion_01", "celandine_01", "periwinkle_plant", "fern_02"}
CAP_TOTAL = {"boulder_01": 2500, "tree_stump_01": 2500, "wicker_basket_01": 2500, "planter_box_01": 2500,
             "wooden_crate_01": 3000, "wooden_crate_02": 3000, "wooden_bucket_01": 2500, "wooden_bucket_02": 2500,
             "wine_barrel_01": 2600, "painted_wooden_bench": 700}
CAP_PART = {"dandelion_01": 2200, "periwinkle_plant": 3000, "grass_medium_01": 1400, "fern_02": 2200,
            "shrub_03": 2100, "shrub_02": 4500, "celandine_01": 1600}
UNUSED = {"island_tree_01", "island_tree_02", "shrub_01", "stone_01", "rock_07", "wooden_barrels_01", "Lantern_01",
          "wooden_lantern_01", "wooden_ladder", "planter_box_01", "Barrel_01", "Barrel_02", "barrel_03", "boulder_01"}


def _tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def _decimate(o, target):
    t = _tris(o)
    if t <= target:
        return t
    mod = o.modifiers.new("dec", "DECIMATE")
    mod.ratio = max(0.003, target / t)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.remove(mod)
    old = o.data
    o.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return _tris(o)


lib = bpy.data.collections["Library"]
lib.hide_viewport = False
lib.hide_render = False
for lc in bpy.context.view_layer.layer_collection.children:
    if lc.name == "Library":
        lc.hide_viewport = False
        lc.exclude = False
bpy.context.view_layer.update()

LIBPARTS = {}
for root in [o for o in bpy.data.objects if o.name.startswith("LIB_")]:
    name = root.name[4:]
    if name in UNUSED:
        continue
    parts = [c for c in root.children if c.type == "MESH"]
    for p in parts:
        cap = CAP_PART.get(name) if name in VARIANT_SETS else (CAP_TOTAL.get(name, 6000) // max(1, len(parts)))
        _decimate(p, cap or 6000)
    bpy.context.view_layer.update()
    groups = [[p] for p in parts] if name in VARIANT_SETS else [parts]
    LIBPARTS[name] = []
    for grp in groups:
        ws = [p.matrix_world @ Vector(c) for p in grp for c in p.bound_box]
        mn = Vector((min(v.x for v in ws), min(v.y for v in ws), min(v.z for v in ws)))
        mx = Vector((max(v.x for v in ws), max(v.y for v in ws), max(v.z for v in ws)))
        LIBPARTS[name].append({"parts": grp, "cx": (mn.x + mx.x) / 2, "cy": (mn.y + mx.y) / 2, "zmin": mn.z,
                               "height": max(0.01, mx.z - mn.z), "w": mx.x - mn.x, "d": mx.y - mn.y})

lib.hide_viewport = True
lib.hide_render = True
for lc in bpy.context.view_layer.layer_collection.children:
    if lc.name == "Library":
        lc.hide_viewport = True
print("pustaka siap:", {k: len(v) for k, v in LIBPARTS.items()})
print("tinggi varian (m):", {k: [round(v['height'], 2) for v in vs][:4] for k, vs in LIBPARTS.items() if k in ('boulder_01', 'wooden_crate_01', 'Barrel_01', 'painted_wooden_bench')})
print("segitiga per varian:", {k: [sum(_tris(p) for p in v['parts']) for v in vs][:3] for k, vs in LIBPARTS.items()})
