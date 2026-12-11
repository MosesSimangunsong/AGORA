"""Scene, koleksi, penamaan, hierarki dan transform.

Konvensi aset (lihat references/modeling.md):
- 1 unit = 1 meter, ukuran dunia nyata.
- Root: Empty bernama <Asset> di origin, dasar aset di z=0, depan menghadap -Y (glTF +Z).
- Komponen: <Asset>_<Bagian>[_<Sub>][_<NN>], misalnya Espresso_Body, Espresso_Knob_01.
- Semua objek aset di koleksi bernama <Asset>.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector


# ------------------------------------------------------------------ scene
def sync():
    """Perbarui matrix_world. WAJIB sebelum membaca matrix_world setelah mengubah location/rotation/parent:
    Blender baru menghitung ulang matriks saat depsgraph dievaluasi, jadi tanpa ini nilainya basi."""
    bpy.context.view_layer.update()


def reset_scene(unit_scale=1.0):
    """Kosongkan scene (objek, mesh, material, gambar yatim) dan set unit metrik."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for blocks in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.images,
                   bpy.data.node_groups, bpy.data.lights, bpy.data.cameras, bpy.data.worlds):
        for b in list(blocks):
            if b.users == 0:
                blocks.remove(b)
    s = bpy.context.scene
    s.unit_settings.system = "METRIC"
    s.unit_settings.scale_length = unit_scale
    return s


def collection(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def link(obj, coll=None):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def empty(name, coll=None, loc=(0, 0, 0), size=0.2):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = size
    e.location = loc
    return link(e, coll)


def mesh_object(name, bm_or_mesh, coll=None, mat=None):
    """Buat objek dari bmesh (dibebaskan) atau Mesh."""
    if isinstance(bm_or_mesh, bmesh.types.BMesh):
        me = bpy.data.meshes.new(name)
        bm_or_mesh.to_mesh(me)
        bm_or_mesh.free()
    else:
        me = bm_or_mesh
        me.name = name
    o = bpy.data.objects.new(name, me)
    link(o, coll)
    if mat is not None:
        set_material(o, mat)
    return o


def set_material(obj, mat, slot=None):
    me = obj.data
    if slot is None:
        me.materials.clear()
        me.materials.append(mat)
    else:
        while len(me.materials) <= slot:
            me.materials.append(None)
        me.materials[slot] = mat
    return obj


def parent(child, par, keep_world=True):
    sync()
    mw = child.matrix_world.copy()
    child.parent = par
    if keep_world:
        child.matrix_world = mw
    return child


def place(obj, loc=None, rot_deg=None, scale=None):
    if loc is not None:
        obj.location = loc
    if rot_deg is not None:
        obj.rotation_euler = [math.radians(a) for a in rot_deg]
    if scale is not None:
        obj.scale = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    return obj


def apply_transform(obj, loc=False, rot=True, scale=True):
    """Bake rotasi/skala ke data mesh tanpa operator (aman headless)."""
    if obj.type != "MESH":
        return obj
    basis = Matrix.Identity(4)
    l, r, s = obj.matrix_basis.decompose()
    m = Matrix.Identity(4)
    if loc:
        m = m @ Matrix.Translation(l)
    if rot:
        m = m @ r.to_matrix().to_4x4()
    if scale:
        m = m @ Matrix.Diagonal(s.to_4d())
    obj.data.transform(m)
    obj.data.update()
    new_l = Vector((0, 0, 0)) if loc else l
    new_r = basis.to_quaternion() if rot else r
    new_s = Vector((1, 1, 1)) if scale else s
    obj.matrix_basis = Matrix.LocRotScale(new_l, new_r, new_s)
    return obj


def _drop_empty_slots(me):
    """Boolean yang diterapkan menyalin slot material cutter (biasanya kosong) ke target; face dinding
    potongan lalu menunjuk slot kosong. Pindahkan face itu ke slot pertama yang berisi, hapus slot kosong."""
    mats = list(me.materials)
    if not mats or all(m is not None for m in mats):
        return
    keep = [i for i, m in enumerate(mats) if m is not None]
    if not keep:
        return
    remap = {old: new for new, old in enumerate(keep)}
    idx = [0] * len(me.polygons)
    me.polygons.foreach_get("material_index", idx)
    idx = [remap.get(i, 0) for i in idx]
    me.materials.clear()
    for i in keep:
        me.materials.append(mats[i])
    me.polygons.foreach_set("material_index", idx)


def apply_modifiers(obj):
    """Ganti mesh dengan hasil evaluasi (semua modifier diterapkan), tanpa operator."""
    if obj.type not in {"MESH", "CURVE", "FONT"}:
        return obj
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg), preserve_all_data_layers=True,
                                        depsgraph=dg)
    _drop_empty_slots(me)
    if obj.type == "MESH":
        old = obj.data
        obj.modifiers.clear()
        obj.data = me
        if old.users == 0:
            bpy.data.meshes.remove(old)
        return obj
    # kurva/teks: buat objek mesh pengganti dengan nama & hierarki sama
    new = bpy.data.objects.new(obj.name + "_m", me)
    for c in obj.users_collection:
        c.objects.link(new)
    new.matrix_world = obj.matrix_world
    new.parent = obj.parent
    if new.parent:
        new.matrix_parent_inverse = obj.matrix_parent_inverse.copy()
    name = obj.name
    bpy.data.objects.remove(obj, do_unlink=True)
    new.name = name
    me.name = name
    return new


def origin_to_bottom(obj):
    """Geser origin ke dasar-tengah bbox lokal (pivot standar aset)."""
    if obj.type != "MESH" or not obj.data.vertices:
        return obj
    vs = [v.co for v in obj.data.vertices]
    c = Vector(((min(v.x for v in vs) + max(v.x for v in vs)) / 2,
                (min(v.y for v in vs) + max(v.y for v in vs)) / 2,
                min(v.z for v in vs)))
    sync()
    mw = obj.matrix_world.copy()
    obj.data.transform(Matrix.Translation(-c))
    obj.matrix_world = mw @ Matrix.Translation(c)
    return obj


def join(objs, name):
    """Gabung beberapa mesh menjadi satu (bmesh, tanpa operator). Material dipertahankan per face."""
    objs = [o for o in objs if o.type == "MESH"]
    sync()
    bm = bmesh.new()
    mats_all = []
    for o in objs:
        tmp = bmesh.new()
        tmp.from_mesh(o.data)
        tmp.transform(o.matrix_world)
        remap = []
        for m in o.data.materials:
            if m not in mats_all:
                mats_all.append(m)
            remap.append(mats_all.index(m))
        for f in tmp.faces:
            if remap:
                f.material_index = remap[min(f.material_index, len(remap) - 1)]
        me_tmp = bpy.data.meshes.new("_tmp")
        tmp.to_mesh(me_tmp)
        tmp.free()
        bm.from_mesh(me_tmp)
        bpy.data.meshes.remove(me_tmp)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats_all:
        me.materials.append(m)
    out = bpy.data.objects.new(name, me)
    link(out, objs[0].users_collection[0] if objs else None)
    return out


def children_recursive(root):
    out = []
    for c in root.children:
        out.append(c)
        out.extend(children_recursive(c))
    return out


def asset_meshes(root):
    return [o for o in [root, *children_recursive(root)] if o.type == "MESH"]


# ------------------------------------------------------------------ warna
def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgb(h, linear=True):
    """'#A0522D' -> (r, g, b) linear (untuk input shader)."""
    h = h.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(srgb_to_linear(c) for c in rgb) if linear else tuple(rgb)


# ------------------------------------------------------------------ shading
def smooth_by_angle(obj, angle_deg=35.0):
    """Shade smooth + tandai edge tajam di atas sudut (pengganti auto smooth 4.1+).

    Menulis atribut sharp_edge sehingga ekspor glTF memecah normal di edge tajam.
    """
    if obj.type != "MESH":
        return obj
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    lim = math.radians(angle_deg)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) != 2:
            e.smooth = False
        else:
            e.smooth = e.calc_face_angle(0.0) < lim
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def flat(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for f in bm.faces:
        f.smooth = False
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def enum_ids(rna_type, prop):
    return [i.identifier for i in rna_type.bl_rna.properties[prop].enum_items]


def set_engine(scene, prefer=("CYCLES", "BLENDER_EEVEE_NEXT", "BLENDER_EEVEE")):
    for e in prefer:
        try:
            scene.render.engine = e
            return e
        except TypeError:
            continue
    return scene.render.engine
