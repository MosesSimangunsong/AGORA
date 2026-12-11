"""Primitif arsitektur modular: dinding berlubang, lantai, atap, tangga, kolom, signage.

Dibangun di atas shapes.py/core.py (bukan duplikat). Tujuan: membangun gedung/environment
fungsional (sekolah, rumah sakit, kota) langsung lewat bpy tanpa bergantung pada Meshy untuk
struktur dasar. Semua ukuran dalam meter, 1 unit = 1 meter, dasar objek di z=0 (base=True style),
mengikuti konvensi core.py dan kontrak map (lihat agora-blender-architect/references/contract.md).

Konvensi modul:
- wall(): panel dinding lurus di bidang XZ sepanjang X, boleh berlubang pintu/jendela.
- Openings dipotong dengan boolean DIFFERENCE (shapes.boolean), lalu diberi kusen/sill tipis
  agar tidak terlihat seperti lubang mentah.
- Semua fungsi mengembalikan objek root tunggal (sudah di-join bila punya banyak bagian kecil)
  supaya gampang di-parent ke root aset bangunan.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import core, mats, shapes


# ------------------------------------------------------------------ dinding
def wall(name, length, height, thickness=0.2, coll=None, mat=None, loc=(0, 0, 0), rot=None,
         openings=None, cap_trim=True):
    """Dinding lurus sepanjang X, tebal di Y, tinggi di Z, dasar di z=0 lokal.

    openings: list {"x": pusat lubang dari ujung kiri (m), "width", "height", "sill": tinggi dari lantai}.
    Jendela dapat sill>0 (lubang tidak sampai lantai); pintu pakai sill=0.
    """
    base = shapes.box(f"{name}_Core", (length, thickness, height), coll, mat, loc=loc, rot=rot,
                      base=True, bevel=0)
    trims = []
    for i, op in enumerate(openings or []):
        w = op["width"]
        h = op["height"]
        sill = op.get("sill", 0.0)
        cx = op["x"] - length / 2  # pusat lubang relatif ke pusat dinding
        cz = sill + h / 2
        cutter = shapes.box(f"{name}_OpCut_{i + 1:02d}", (w, thickness * 2.4, h), coll,
                            loc=(loc[0] + cx, loc[1], loc[2] + cz), bevel=0)
        shapes.boolean(base, cutter)
        # kusen tipis mengelilingi lubang (frame) supaya tepi tidak telanjang
        frame_mat = op.get("frame_mat")
        fw = 0.04
        jamb_h = h + fw
        for side, fx in ((("L"), -w / 2 - fw / 2), (("R"), w / 2 + fw / 2)):
            jb = shapes.box(f"{name}_Frame_{i + 1:02d}_{side}", (fw, thickness * 1.05, jamb_h),
                            coll, frame_mat or mat,
                            loc=(loc[0] + cx + fx, loc[1], loc[2] + sill + jamb_h / 2), bevel=0.003)
            trims.append(jb)
        head = shapes.box(f"{name}_Frame_{i + 1:02d}_Head", (w + fw * 2, thickness * 1.05, fw),
                          coll, frame_mat or mat,
                          loc=(loc[0] + cx, loc[1], loc[2] + sill + h + fw / 2), bevel=0.003)
        trims.append(head)
        if sill > 0.01:
            sb = shapes.box(f"{name}_Sill_{i + 1:02d}", (w + fw * 3, thickness * 1.5, 0.05), coll,
                            frame_mat or mat, loc=(loc[0] + cx, loc[1], loc[2] + sill - 0.025),
                            bevel=0.004)
            trims.append(sb)
    if cap_trim:
        shapes.finish_hard(base, bevel=0.004)
    # kusen/ambang tetap objek anak terpisah (bukan di-join dari mesh mentah): join() membaca
    # obj.data pre-modifier, jadi men-join base di sini akan membuang potongan boolean di atas.
    for t in trims:
        core.parent(t, base)
    return base


def glass_pane(name, width, height, coll=None, mat=None, loc=(0, 0, 0), thickness=0.012):
    """Panel kaca tipis untuk mengisi lubang jendela (pakai mats.preset('glass'))."""
    g = shapes.box(name, (width * 0.96, thickness, height * 0.96), coll, mat, loc=loc, bevel=0.001)
    return g


def door_leaf(name, width, height, coll=None, mat=None, loc=(0, 0, 0), thickness=0.045,
              panel_inset=True):
    """Daun pintu dengan panel jahit sederhana (2 panel, insetan dangkal via boolean)."""
    leaf = shapes.box(name, (width * 0.94, thickness, height * 0.98), coll, mat, loc=loc, bevel=0.003)
    if panel_inset:
        for j, fz in enumerate((0.28, 0.72)):
            cutter = shapes.box(f"{name}_PanelCut_{j+1}",
                                (width * 0.6, thickness * 0.4, height * 0.32), coll,
                                loc=(loc[0], loc[1], loc[2] - height / 2 + height * fz), bevel=0)
            shapes.boolean(leaf, cutter)
    handle = shapes.cylinder(f"{name}_Handle", 0.012, 0.11, 12, coll,
                              mats.preset("steel_satin", f"{name}_HandleMat"),
                              loc=(loc[0] + width * 0.38, loc[1] - thickness * 0.9, loc[2]),
                              rot=(90, 0, 0), bevel=0.002)
    core.parent(handle, leaf)
    return leaf


# ------------------------------------------------------------------ lantai, atap, kolom
def floor_slab(name, size_x, size_y, coll=None, mat=None, loc=(0, 0, 0), thickness=0.12):
    f = shapes.box(name, (size_x, size_y, thickness), coll, mat,
                   loc=(loc[0], loc[1], loc[2] - thickness / 2), bevel=0.003)
    return f


def column(name, radius, height, coll=None, mat=None, loc=(0, 0, 0), capital=True):
    col = shapes.cylinder(name, radius, height, 16, coll, mat, loc=loc, base=True, bevel=0.004)
    if capital:
        cap = shapes.box(f"{name}_Capital", (radius * 2.6, radius * 2.6, radius * 0.6), coll, mat,
                         loc=(loc[0], loc[1], loc[2] + height), bevel=0.004)
        core.parent(cap, col)
    return col


def flat_roof(name, size_x, size_y, coll=None, mat=None, loc=(0, 0, 0), thickness=0.15,
              parapet=0.5):
    # dasar slab tepat di loc.z (konvensi base z=0; versi lama menaruh pusat slab di loc.z)
    loc = (loc[0], loc[1], loc[2] + thickness / 2)
    slab = shapes.box(name + "_Slab", (size_x, size_y, thickness), coll, mat, loc=loc, bevel=0.004)
    if parapet > 0:
        wall_t = 0.12
        parts = [slab]
        for dx, dy, L, axis in (
            (0, size_y / 2 - wall_t / 2, size_x, "x"),
            (0, -size_y / 2 + wall_t / 2, size_x, "x"),
            (size_x / 2 - wall_t / 2, 0, size_y, "y"),
            (-size_x / 2 + wall_t / 2, 0, size_y, "y"),
        ):
            sx, sy = (L, wall_t) if axis == "x" else (wall_t, L)
            p = shapes.box(f"{name}_Parapet", (sx, sy, parapet), coll, mat,
                           loc=(loc[0] + dx, loc[1] + dy, loc[2] + thickness / 2 + parapet / 2),
                           bevel=0.003)
            parts.append(p)
        for p in parts:
            core.apply_modifiers(p)  # bake bevel dulu: join() membaca mesh mentah pre-modifier
        out = core.join(parts, name)
        for p in parts[1:]:
            bpy.data.objects.remove(p, do_unlink=True)
        bpy.data.objects.remove(parts[0], do_unlink=True)
        core.origin_to_bottom(out)
        out.name = name
        return out
    slab.name = name
    return slab


def pitched_roof(name, width, depth, ridge_height, overhang=0.3, coll=None, mat=None,
                 loc=(0, 0, 0)):
    """Atap pelana simetris (gable), diekstrusi sepanjang depth. Puncak di tengah lebar."""
    hw = width / 2 + overhang
    pts = [(-hw, 0.0), (0.0, ridge_height), (hw, 0.0)]
    bm = bmesh.new()
    vs_bottom = [bm.verts.new((x, -(depth / 2 + overhang), z)) for x, z in pts]
    vs_top = [bm.verts.new((x, depth / 2 + overhang, z)) for x, z in pts]
    for i in range(2):
        bm.faces.new((vs_bottom[i], vs_bottom[i + 1], vs_top[i + 1], vs_top[i]))
    bm.faces.new((vs_bottom[2], vs_bottom[1], vs_bottom[0]))
    bm.faces.new((vs_top[0], vs_top[1], vs_top[2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = core.mesh_object(name, bm, coll, mat)
    core.place(o, loc)
    shapes.add_bevel(o, 0.01, 2, 45.0)
    core.smooth_by_angle(o, 45.0)
    shapes.add_weighted_normal(o)
    return o


def stair_straight(name, width, total_rise, step_run=0.28, step_rise=0.17, coll=None, mat=None,
                   loc=(0, 0, 0)):
    """Tangga masif naik ke arah +Y lokal: anak tangga pertama di y=0..step_run, puncak di total_rise.

    Tiap anak tangga = balok penuh dari lantai (z=0) sampai tinggi pijakannya, jadi tidak ada
    overhang/bagian menggantung. (Versi lama membuat balok makin panjang ke atas -> tangga terbalik.)
    """
    steps = max(1, round(total_rise / step_rise))
    rise = total_rise / steps  # bagi rata agar puncak tepat total_rise
    parts = []
    for i in range(steps):
        h = rise * (i + 1)
        s = shapes.box(f"{name}_Step_{i+1:02d}", (width, step_run, h), coll, mat,
                       loc=(loc[0], loc[1] + step_run * (i + 0.5), loc[2] + h / 2),
                       bevel=0.004)
        parts.append(s)
    for p in parts:
        core.apply_modifiers(p)
    out = core.join(parts, name)
    for p in parts:
        if p is not out:
            bpy.data.objects.remove(p, do_unlink=True)
    core.origin_to_bottom(out)
    return out


# ------------------------------------------------------------------ signage
def sign_panel(name, text, width, height, coll=None, panel_mat=None, text_mat=None,
              loc=(0, 0, 0), rot=None, depth=0.02, text_height=0.45, margin=0.08, both_sides=False):
    """Papan tegak (bidang XZ) dengan teks timbul di muka depan -Y (depan aset/glTF +Z).

    loc = pusat papan; rot (derajat) memutar SELURUH papan+teks sesudah dirakit (mis. (0,0,90)
    agar menghadap +X). Teks dibuat Blender di bidang XY lalu diputar +90 derajat di X supaya
    berdiri menghadap -Y, dan diskalakan agar muat lebar papan dikurangi margin.
    (Versi lama memberi rot yang sama ke panel & teks: teks tetap rebah/tidak terlihat.)
    both_sides=True menambah teks yang sama di muka belakang (+Y).
    """
    panel = shapes.box(f"{name}_Panel", (width, depth, height), coll, panel_mat, bevel=0.006)
    for side in ((-1, 1) if both_sides else (-1,)):
        lab = shapes.text(f"{name}_Text" + ("" if side < 0 else "_Back"), text,
                          size=height * text_height, depth=0.004, coll=coll,
                          mat=text_mat or panel_mat)
        xs = [v.co.x for v in lab.data.vertices]
        max_w = width * (1 - 2 * margin)
        if xs and max(xs) - min(xs) > max_w > 0:
            lab.data.transform(Matrix.Scale(max_w / (max(xs) - min(xs)), 4))
        # rebah (XY, menghadap +Z) -> berdiri menghadap -Y; sisi belakang diputar 180 derajat di Z
        m = Matrix.Rotation(math.radians(90), 4, "X")
        if side > 0:
            m = Matrix.Rotation(math.pi, 4, "Z") @ m
        lab.data.transform(m)
        lab.location = (0, side * (depth / 2 + 0.0025), 0)
        core.parent(lab, panel)
    core.place(panel, loc, rot)
    return panel
