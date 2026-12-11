"""LOD dengan Decimate (collapse). Bekerja pada salinan; UV dan material dipertahankan.

Pedoman rasio: LOD1 ~50%, LOD2 ~20-25% tris LOD0. Bandingkan siluet tiap LOD (render clay) sebelum dipakai.
Objek kecil (< min_tris) tidak didecimate karena hemat sedikit tetapi merusak bentuk.
"""
import bpy

from . import core


def make_lod(root, ratio, suffix, min_tris=200):
    coll = core.collection(f"{root.name}{suffix}")
    new_root = core.empty(f"{root.name}{suffix}", coll)
    core.sync()
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in core.asset_meshes(root):
        if o.hide_render or o.get("bkit_cutter"):
            continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True,
                                            depsgraph=dg)
        me.name = o.name + suffix
        d = bpy.data.objects.new(o.name + suffix, me)
        coll.objects.link(d)
        d.matrix_world = o.matrix_world.copy()
        me.calc_loop_triangles()
        if len(me.loop_triangles) > min_tris and ratio < 1:
            m = d.modifiers.new("Decimate", "DECIMATE")
            m.decimate_type = "COLLAPSE"
            m.ratio = ratio
            m.use_collapse_triangulate = True
            core.apply_modifiers(d)
        core.parent(d, new_root)
        out.append(d)
    return new_root


def make_lods(root, ratios=(0.5, 0.2)):
    return [make_lod(root, r, f"_LOD{i + 1}") for i, r in enumerate(ratios)]
