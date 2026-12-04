import bpy, os
out = globals().get("EXPORT_OUT") or os.path.join(SP, "map_raw.glb")
coll_ = bpy.data.collections["Map"]
objs = [o for o in coll_.objects if o.type == "MESH"]

HERO = ("cobblestone_floor_04", "leafy_grass", "gravel_floor", "clay_roof_tiles_02", "roof_slates_03", "reed_roof_03",
        "white_stucco", "stone_wall", "dark_wood", "medieval_wood", "excavated_soil_wall", "weathered_brown_planks", "farm_soil")

# ---- perkecil tekstur yang dipakai (hanya di memori; file asli tidak diubah) ----
used = set()
for o in objs:
    for m in o.data.materials:
        if m and m.use_nodes:
            for n in m.node_tree.nodes:
                if n.type == "TEX_IMAGE" and n.image:
                    used.add(n.image)
scaled = 0
for img in used:
    w, h = img.size
    nm = img.name.lower()
    hero = any(nm.startswith(k) for k in HERO)
    if "arm" in nm or "rough" in nm or "_ao" in nm or "metal" in nm:
        tgt = 256
    elif "nor" in nm:
        tgt = 1024 if hero else 512
    else:
        tgt = 1024 if hero else 512
    if max(w, h) > tgt:
        img.scale(tgt, tgt)
        scaled += 1

bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
kw = dict(filepath=out, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
          export_materials="EXPORT", export_cameras=False, export_lights=False, export_extras=False,
          export_image_format="WEBP", export_image_quality=80)
try:
    bpy.ops.export_scene.gltf(export_vertex_color="MATERIAL", **kw)
except TypeError as e:
    print("parameter ditolak:", e)
    kw.pop("export_image_quality", None)
    bpy.ops.export_scene.gltf(**kw)
print("EXPORT:", out, round(os.path.getsize(out) / 1048576, 2), "MB; objek:", len(objs), "; tekstur diperkecil:", scaled, "/", len(used))
