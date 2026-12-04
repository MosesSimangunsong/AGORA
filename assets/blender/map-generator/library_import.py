import bpy, os, math
from mathutils import Vector

MODELS = ["shrub_02", "shrub_03", "grass_medium_01", "dandelion_01", "celandine_01", "periwinkle_plant", "fern_02",
          "tree_stump_01", "painted_wooden_bench", "wicker_basket_01", "wine_barrel_01", "wooden_bucket_01",
          "wooden_bucket_02", "wooden_crate_01", "wooden_crate_02"]

lib = bpy.data.collections.get("Library") or bpy.data.collections.new("Library")
if lib.name not in bpy.context.scene.collection.children:
    bpy.context.scene.collection.children.link(lib)

for name in MODELS:
    if bpy.data.objects.get("LIB_" + name):
        continue
    fp = os.path.join(PH, "models", name, name + ".gltf")
    before = set(bpy.data.objects.keys())
    try:
        bpy.ops.import_scene.gltf(filepath=fp)
    except Exception as e:
        print("GAGAL impor", name, e)
        continue
    new = [bpy.data.objects[k] for k in bpy.data.objects.keys() if k not in before]
    root = bpy.data.objects.new("LIB_" + name, None)
    lib.objects.link(root)
    meshes = [o for o in new if o.type == "MESH"]
    # lepas dari hierarki impor, pindah ke koleksi Library
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        if o.type == "MESH":
            lib.objects.link(o)
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
            o.parent = root
        else:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
    allv = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    if allv:
        mn = Vector((min(v.x for v in allv), min(v.y for v in allv), min(v.z for v in allv)))
        mx = Vector((max(v.x for v in allv), max(v.y for v in allv), max(v.z for v in allv)))
        dims = tuple(round(v, 2) for v in (mx - mn))
        low = round(mn.z, 2)
    else:
        dims, low = None, None
    print(f"{name}: {len(meshes)} bagian, {tris} segitiga, dim={dims}, z_min={low}, mats={[m.name for o in meshes for m in o.data.materials][:4]}")
lib.hide_viewport = True
lib.hide_render = True
