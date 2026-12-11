"""UV mapping: unwrap otomatis, proyeksi kotak/planar, dan texel density.

Aturan praktis:
- Tiap mesh bertekstur wajib punya UV tanpa face degenerate dan tanpa island bertumpuk (kecuali sengaja).
- Atlas bake memakai layer UV terpisah ("atlas") agar UV kerja/tiling tetap utuh.
- Texel density seragam antar komponen; target web: 256-512 px/m untuk props, 1024 px/m untuk hero close-up.
"""
import math

import bmesh
import bpy
from mathutils import Vector


def ensure_layer(obj, name="UVMap", active=True):
    uvs = obj.data.uv_layers
    lay = uvs.get(name) or uvs.new(name=name)
    if active:
        uvs.active = lay
    return lay


def _select_only(objs):
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    vl.objects.active = objs[0]


def smart_unwrap(objs, layer="UVMap", angle=66.0, margin=0.004, pack=True):
    """Smart UV Project bersama untuk banyak objek (satu ruang UV, tanpa tumpang tindih).

    Memakai operator edit-mode multi-objek; berjalan headless. Jika gagal, jatuh ke box_project.
    """
    objs = [o for o in objs if o.type == "MESH" and len(o.data.polygons)]
    if not objs:
        return
    for o in objs:
        ensure_layer(o, layer)
    try:
        _select_only(objs)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin,
                                 area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
        if pack:
            bpy.ops.uv.select_all(action="SELECT")
            try:
                bpy.ops.uv.average_islands_scale()
            except Exception:
                pass
            bpy.ops.uv.pack_islands(rotate=True, margin=margin)
        bpy.ops.object.mode_set(mode="OBJECT")
    except Exception as e:  # konteks operator tidak tersedia
        print("[bkit.uv] smart_project gagal, pakai box_project:", e)
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass
        for o in objs:
            box_project(o, layer=layer)


def box_project(obj, scale=1.0, layer="UVMap"):
    """Proyeksi kotak berbasis ukuran dunia (1 unit UV = 1/scale meter). Cocok untuk tekstur tiling."""
    lay = ensure_layer(obj, layer)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uvl = bm.loops.layers.uv.get(lay.name) or bm.loops.layers.uv.new(lay.name)
    s = obj.matrix_world.to_scale()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for lp in f.loops:
            co = Vector((lp.vert.co.x * s.x, lp.vert.co.y * s.y, lp.vert.co.z * s.z))
            if ax == 0:
                u, v = co.y * math.copysign(1, n.x), co.z
            elif ax == 1:
                u, v = -co.x * math.copysign(1, n.y), co.z
            else:
                u, v = co.x, co.y * math.copysign(1, n.z)
            lp[uvl].uv = (u * scale, v * scale)
    bm.to_mesh(obj.data)
    bm.free()


def planar_fit(obj, axis="Z", layer="UVMap"):
    """Proyeksi planar yang mengisi 0..1 penuh (untuk muka dial, label, layar)."""
    lay = ensure_layer(obj, layer)
    me = obj.data
    idx = {"X": (1, 2), "Y": (0, 2), "Z": (0, 1)}[axis]
    cs = [v.co for v in me.vertices]
    lo = [min(c[i] for c in cs) for i in idx]
    hi = [max(c[i] for c in cs) for i in idx]
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            lay.data[li].uv = tuple((co[i] - l) / max(h - l, 1e-9) for i, l, h in zip(idx, lo, hi))


def texel_density(obj, tex_size=1024, layer=None):
    """Kepadatan texel rata-rata (px per meter) untuk resolusi tekstur tertentu."""
    me = obj.data
    lay = me.uv_layers.get(layer) if layer else me.uv_layers.active
    if lay is None:
        return 0.0
    mw = obj.matrix_world
    a3 = a2 = 0.0
    for p in me.polygons:
        vs = [mw @ me.vertices[me.loops[li].vertex_index].co for li in p.loop_indices]
        uv = [lay.data[li].uv for li in p.loop_indices]
        for i in range(1, len(vs) - 1):
            a3 += ((vs[i] - vs[0]).cross(vs[i + 1] - vs[0])).length / 2
            e1, e2 = uv[i] - uv[0], uv[i + 1] - uv[0]
            a2 += abs(e1.x * e2.y - e1.y * e2.x) / 2
    return math.sqrt(a2 / a3) * tex_size if a3 > 0 else 0.0


def uv_coverage(objs, layer):
    """Proporsi ruang UV 0..1 yang terpakai (efisiensi atlas). Target >= 0.55."""
    a2 = 0.0
    for o in objs:
        lay = o.data.uv_layers.get(layer)
        if not lay:
            continue
        for p in o.data.polygons:
            uv = [lay.data[li].uv for li in p.loop_indices]
            for i in range(1, len(uv) - 1):
                e1, e2 = uv[i] - uv[0], uv[i + 1] - uv[0]
                a2 += abs(e1.x * e2.y - e1.y * e2.x) / 2
    return a2
