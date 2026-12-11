"""Primitif modeling yang bersih topologinya dan siap untuk hard-surface.

Prinsip:
- Geometri dibangun di data mesh dengan ukuran nyata (skala objek tetap 1) supaya bevel seragam.
- Detail tepi lewat modifier non-destruktif (Bevel -> Weighted Normal). Diterapkan saat ekspor.
- Boolean memakai cutter tersembunyi yang di-parent ke target, sehingga tetap bisa diedit.
- Semua fungsi mengembalikan objek; nama mengikuti konvensi <Asset>_<Bagian>.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import core


# ------------------------------------------------------------------ modifier
def add_bevel(obj, width=0.004, segments=3, angle=30.0, profile=0.5, harden=True, limit="ANGLE"):
    m = obj.modifiers.new("Bevel", "BEVEL")
    m.width = width
    m.segments = segments
    m.limit_method = limit
    if limit == "ANGLE":
        m.angle_limit = math.radians(angle)
    m.profile = profile
    m.use_clamp_overlap = True
    m.harden_normals = harden
    try:
        m.miter_outer = "MITER_ARC"
    except TypeError:
        pass
    return m


def add_weighted_normal(obj):
    m = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    m.keep_sharp = True
    m.weight = 50
    return m


def finish_hard(obj, bevel=0.004, segments=3, angle=30.0):
    """Resep hard-surface standar: bevel tepi + weighted normal + smooth shading."""
    if bevel > 0:
        add_bevel(obj, bevel, segments, angle)
        # bevel di sudut sempit (mis. dekat potongan boolean) bisa menghasilkan vertex kembar < 0.01 mm
        obj.modifiers.new("BevelWeld", "WELD").merge_threshold = 1e-5
    core.smooth_by_angle(obj, 180.0 if bevel > 0 else angle)
    add_weighted_normal(obj)
    return obj


def subsurf(obj, levels=2, render_levels=None):
    m = obj.modifiers.new("Subdivision", "SUBSURF")
    m.levels = levels
    m.render_levels = levels if render_levels is None else render_levels
    return m


def solidify(obj, thickness=0.002, offset=-1.0):
    m = obj.modifiers.new("Solidify", "SOLIDIFY")
    m.thickness = thickness
    m.offset = offset
    m.use_even_offset = True
    return m


def boolean_solver():
    ids = core.enum_ids(bpy.types.BooleanModifier, "solver")
    for s in ("MANIFOLD", "EXACT", "FLOAT"):
        if s in ids:
            return s
    return ids[0]


def boolean(target, cutter, op="DIFFERENCE", hide=True):
    """Boolean non-destruktif. Letakkan SEBELUM bevel di stack (pakai move_first=True default)."""
    m = target.modifiers.new("Bool_" + cutter.name, "BOOLEAN")
    m.operation = op
    m.object = cutter
    try:
        m.solver = boolean_solver()
    except TypeError:
        pass
    # boolean harus dievaluasi sebelum bevel/weighted normal
    idx = len(target.modifiers) - 1
    first_finish = next((i for i, md in enumerate(target.modifiers)
                         if md.type in {"BEVEL", "WEIGHTED_NORMAL"}), None)
    if first_finish is not None and first_finish < idx:
        target.modifiers.move(idx, first_finish)
    # Weld setelah semua boolean: buang face luas-nol & vertex kembar hasil potongan
    wm = target.modifiers.get("CleanWeld") or target.modifiers.new("CleanWeld", "WELD")
    wm.merge_threshold = 1e-5
    names = [md.name for md in target.modifiers]
    last_bool = max(i for i, md in enumerate(target.modifiers) if md.type == "BOOLEAN")
    cur = names.index("CleanWeld")
    if cur != last_bool + 1:
        target.modifiers.move(cur, last_bool + 1 if cur > last_bool else last_bool)
    if hide:
        cutter.display_type = "WIRE"
        cutter.hide_render = True
        cutter.hide_set(True) if bpy.context.view_layer.objects.get(cutter.name) else None
        cutter["bkit_cutter"] = True
    core.parent(cutter, target)
    return m


def array_linear(obj, count, offset=(1, 0, 0), relative=True):
    m = obj.modifiers.new("Array", "ARRAY")
    m.count = count
    m.use_relative_offset = relative
    m.use_constant_offset = not relative
    if relative:
        m.relative_offset_displace = offset
    else:
        m.constant_offset_displace = offset
    return m


def mirror(obj, axes=(True, False, False), merge=True):
    m = obj.modifiers.new("Mirror", "MIRROR")
    m.use_axis = axes
    m.use_mirror_merge = merge
    m.use_clip = True
    return m


# ------------------------------------------------------------------ bmesh primitif
def _finish(name, bm, coll, mat, loc, rot):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = core.mesh_object(name, bm, coll, mat)
    core.place(o, loc, rot)
    return o


def box(name, size, coll=None, mat=None, loc=(0, 0, 0), rot=None, base=False,
        bevel=0.004, segments=3):
    """Kotak berukuran nyata. base=True: dasar di z=0 lokal (pivot bawah)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if base:
        bmesh.ops.translate(bm, vec=(0, 0, sz / 2), verts=bm.verts)
    o = _finish(name, bm, coll, mat, loc, rot)
    return finish_hard(o, bevel, segments) if bevel else core.flat(o)


def cylinder(name, radius, depth, verts=32, coll=None, mat=None, loc=(0, 0, 0), rot=None,
             base=False, bevel=0.002, segments=2, radius_top=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts,
                          radius1=radius, radius2=radius if radius_top is None else radius_top,
                          depth=depth)
    if base:
        bmesh.ops.translate(bm, vec=(0, 0, depth / 2), verts=bm.verts)
    o = _finish(name, bm, coll, mat, loc, rot)
    if bevel:
        add_bevel(o, bevel, segments, 30.0)
        core.smooth_by_angle(o, 180.0)
        add_weighted_normal(o)
    else:
        core.smooth_by_angle(o, 40.0)
    return o


def sphere(name, radius, coll=None, mat=None, loc=(0, 0, 0), segments=32, rings=16, scale=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=radius)
    if scale:
        bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    o = _finish(name, bm, coll, mat, loc, None)
    return core.smooth_by_angle(o, 180.0)


def torus(name, major, minor, coll=None, mat=None, loc=(0, 0, 0), rot=None, seg=48, ring=12):
    prof = [(major + minor * math.cos(t), minor * math.sin(t))
            for t in [i / ring * math.tau for i in range(ring)]]
    return lathe(name, prof, seg, coll, mat, loc, rot, closed_profile=True)


def lathe(name, profile, segments=48, coll=None, mat=None, loc=(0, 0, 0), rot=None,
          closed_profile=False, smooth_angle=40.0):
    """Putar profil [(radius, z), ...] mengelilingi sumbu Z (botol, knob, kaki meja, lampu).

    Titik dengan radius 0 menempel ke sumbu dan otomatis dilas (kutub bersih).
    Urutkan profil dari bawah ke atas; sudut tajam pada profil = edge tajam di hasil.
    """
    bm = bmesh.new()
    vs = [bm.verts.new((max(r, 0.0), 0.0, z)) for r, z in profile]
    es = [bm.edges.new((vs[i], vs[i + 1])) for i in range(len(vs) - 1)]
    if closed_profile:
        es.append(bm.edges.new((vs[-1], vs[0])))
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(0, 0, 1), angle=math.tau,
                   steps=segments, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    # buang face degenerate di sumbu
    bad = [f for f in bm.faces if f.calc_area() < 1e-12]
    if bad:
        bmesh.ops.delete(bm, geom=bad, context="FACES")
    o = _finish(name, bm, coll, mat, loc, rot)
    return core.smooth_by_angle(o, smooth_angle)


def extrude_profile(name, pts, depth, plane="XZ", coll=None, mat=None, loc=(0, 0, 0), rot=None,
                    bevel=0.003, segments=2, center=True):
    """Ekstrusi poligon 2D (siluet samping/depan) setebal depth.

    plane="XZ": pts=(x,z), diekstrusi sepanjang Y (siluet samping kursi, rangka).
    plane="XY": pts=(x,y), diekstrusi sepanjang Z (denah, pelat).
    """
    bm = bmesh.new()
    if plane == "XZ":
        vs = [bm.verts.new((p[0], 0.0, p[1])) for p in pts]
        d = Vector((0, depth, 0))
    elif plane == "YZ":
        vs = [bm.verts.new((0.0, p[0], p[1])) for p in pts]
        d = Vector((depth, 0, 0))
    else:
        vs = [bm.verts.new((p[0], p[1], 0.0)) for p in pts]
        d = Vector((0, 0, depth))
    f = bm.faces.new(vs)
    res = bmesh.ops.extrude_face_region(bm, geom=[f])
    moved = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=d, verts=moved)
    if center:
        bmesh.ops.translate(bm, vec=-d / 2, verts=bm.verts)
    # pecah n-gon caps jadi segitiga rapi agar bevel stabil
    caps = [fc for fc in bm.faces if len(fc.verts) > 4]
    if caps:
        bmesh.ops.triangulate(bm, faces=caps, quad_method="BEAUTY", ngon_method="BEAUTY")
    o = _finish(name, bm, coll, mat, loc, rot)
    return finish_hard(o, bevel, segments) if bevel else core.flat(o)


def sweep(name, points, radius, coll=None, mat=None, resolution=4, smooth=True, caps=True,
          closed=False, profile_object=None):
    """Tabung mengikuti jalur (kabel, pipa, steam wand, rangka besi bengkok). Hasil: mesh."""
    cu = bpy.data.curves.new(name + "_curve", "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 12
    cu.bevel_mode = "OBJECT" if profile_object else "ROUND"
    if profile_object:
        cu.bevel_object = profile_object
    else:
        cu.bevel_depth = radius
        cu.bevel_resolution = resolution
    cu.use_fill_caps = caps
    if smooth:
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(len(points) - 1)
        for bp, p in zip(sp.bezier_points, points):
            bp.co = p
            bp.handle_left_type = bp.handle_right_type = "AUTO"
    else:
        sp = cu.splines.new("POLY")
        sp.points.add(len(points) - 1)
        for pt, p in zip(sp.points, points):
            pt.co = (*p, 1.0)
    sp.use_cyclic_u = closed
    ob = bpy.data.objects.new(name, cu)
    core.link(ob, coll)
    ob = core.apply_modifiers(ob)
    weld(ob)  # tutup ujung kurva tidak terlas ke tabung -> las agar mesh tertutup
    if mat is not None:
        core.set_material(ob, mat)
    return core.smooth_by_angle(ob, 60.0)


def weld(obj, dist=1e-6):
    """Las vertex ganda pada data mesh (setelah konversi kurva/teks atau join)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.dissolve_degenerate(bm, dist=dist, edges=bm.edges)
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def text(name, body, size=0.02, depth=0.001, coll=None, mat=None, loc=(0, 0, 0), rot=None,
         align="CENTER", bevel=0.0, spacing=1.08):
    """Teks 3D (label, angka dial, signage) sebagai mesh.

    spacing > 1: huruf yang bersentuhan (mis. kaki R dan A pada font bawaan) akan dilas remove_doubles
    menjadi edge non-manifold dan artefak garis pada shading; beri sedikit jarak antarhuruf."""
    cu = bpy.data.curves.new(name + "_txt", "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = depth / 2
    cu.bevel_depth = bevel
    cu.space_character = spacing
    cu.align_x = align
    cu.align_y = "CENTER"
    ob = bpy.data.objects.new(name, cu)
    core.link(ob, coll)
    core.place(ob, loc, rot)
    ob = core.apply_modifiers(ob)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.to_mesh(ob.data)
    bm.free()
    if mat is not None:
        core.set_material(ob, mat)
    return core.flat(ob)


def rounded_rect(w, d, r, seg=6, cx=0.0, cy=0.0):
    """Titik 2D persegi panjang bersudut bulat (CCW). Untuk extrude_profile plane=XY dan rail/sweep."""
    pts = []
    corners = ((w / 2 - r, d / 2 - r, 0), (-w / 2 + r, d / 2 - r, 90),
               (-w / 2 + r, -d / 2 + r, 180), (w / 2 - r, -d / 2 + r, 270))
    for x, y, a0 in corners:
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + x + r * math.cos(a), cy + y + r * math.sin(a)))
    return pts


# ------------------------------------------------------------------ pola & duplikat
def duplicate(obj, name, linked=True, coll=None):
    d = obj.copy()
    if not linked and obj.data is not None:
        d.data = obj.data.copy()
    d.name = name
    for c in (coll and [coll]) or obj.users_collection:
        c.objects.link(d)
    return d


def radial_copies(obj, count, center=(0, 0, 0), axis="Z", base_name=None, linked=True):
    """Salinan melingkar (baut, jari-jari, tombol). Mengembalikan [obj, salinan...]."""
    out = [obj]
    core.sync()
    c = Vector(center)
    for i in range(1, count):
        d = duplicate(obj, f"{base_name or obj.name}_{i + 1:02d}", linked)
        R = Matrix.Rotation(math.tau * i / count, 4, axis)
        d.matrix_world = Matrix.Translation(c) @ R @ Matrix.Translation(-c) @ obj.matrix_world
        out.append(d)
    return out


def grid_copies(obj, nx, ny, dx, dy, base_name=None, linked=True):
    out = []
    for j in range(ny):
        for i in range(nx):
            if i == 0 and j == 0:
                out.append(obj)
                continue
            d = duplicate(obj, f"{base_name or obj.name}_{j * nx + i + 1:02d}", linked)
            d.location = obj.location + Vector((i * dx, j * dy, 0))
            out.append(d)
    return out


def slot_cutter(name, size, loc, rot=None, coll=None):
    """Cutter kotak tipis untuk panel line / alur / lubang ventilasi (pakai dengan boolean)."""
    o = box(name, size, coll, None, loc, rot, bevel=0)
    return o
