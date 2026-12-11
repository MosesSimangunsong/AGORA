"""Laporan kesehatan mesh: angka objektif untuk gerbang kualitas (references/qa.md).

Dihitung pada mesh TER-EVALUASI (setelah modifier) karena itulah yang diekspor.
Severity: error = harus diperbaiki sebelum ekspor; warn = periksa visual, boleh disengaja.
"""
import json

import bmesh
import bpy


def _signed_volume(bm):
    v = 0.0
    for f in bm.faces:
        vs = [l.vert.co for l in f.loops]
        for i in range(1, len(vs) - 1):
            v += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
    return v


def mesh_stats(obj, dg=None):
    dg = dg or bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    me.calc_loop_triangles()
    tris = len(me.loop_triangles)
    ev.to_mesh_clear()

    nm_edges = [e for e in bm.edges if not e.is_manifold]
    boundary = [e for e in bm.edges if e.is_boundary]
    wire = [e for e in bm.edges if e.is_wire]
    loose_v = [v for v in bm.verts if not v.link_edges]
    zero_f = [f for f in bm.faces if f.calc_area() < 1e-10]
    ngons = [f for f in bm.faces if len(f.verts) > 4 and
             max(abs((v.co - f.calc_center_median()).dot(f.normal)) for v in f.verts) > 1e-4]
    quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    doubles = bmesh.ops.find_doubles(bm, verts=bm.verts, dist=1e-5)["targetmap"]
    closed = not boundary and not nm_edges and len(bm.faces) > 0
    vol = _signed_volume(bm) if closed else None
    nfaces = len(bm.faces)
    bm.free()

    base = obj.data
    s = obj.scale
    mw = obj.matrix_world
    zs = [(mw @ v.co).z for v in base.vertices] or [0.0]
    st = {
        "name": obj.name,
        "tris": tris,
        "faces": nfaces,
        "quad_ratio": round(quads / nfaces, 3) if nfaces else 0,
        "ngons_eval": len(ngons),
        "non_manifold_edges": len(nm_edges) - len(boundary),
        "boundary_edges": len(boundary),
        "wire_edges": len(wire),
        "loose_verts": len(loose_v),
        "zero_area_faces": len(zero_f),
        "duplicate_verts": len(doubles),
        "closed": closed,
        "inverted": bool(vol is not None and vol < 0),
        "scale_applied": all(abs(a - 1) < 1e-4 for a in s),
        "negative_scale": any(a < 0 for a in s),
        "uv_layers": [l.name for l in base.uv_layers],
        "materials": [m.name if m else None for m in base.materials],
        "modifiers": [m.type for m in obj.modifiers],
        "min_z": round(min(zs), 5),
        "dims": [round(d, 4) for d in obj.dimensions],
    }
    issues = []
    if st["inverted"]:
        issues.append(("error", "normal terbalik (volume negatif)"))
    if st["negative_scale"]:
        issues.append(("error", "skala negatif"))
    if st["zero_area_faces"]:
        issues.append(("error", f"{st['zero_area_faces']} face luas nol"))
    if st["loose_verts"] or st["wire_edges"]:
        issues.append(("error", f"geometri lepas: {st['loose_verts']} vert, {st['wire_edges']} edge"))
    if st["non_manifold_edges"] > 0:
        issues.append(("warn", f"{st['non_manifold_edges']} edge non-manifold (>2 face)"))
    if st["duplicate_verts"]:
        issues.append(("warn", f"{st['duplicate_verts']} vertex ganda (<0.01 mm)"))
    if st["boundary_edges"]:
        issues.append(("warn", f"mesh terbuka ({st['boundary_edges']} boundary edge) - sengaja?"))
    if None in st["materials"] or not st["materials"]:
        issues.append(("error", "slot material kosong"))
    if not st["scale_applied"] and any(t in st["modifiers"] for t in ("BEVEL", "SOLIDIFY", "ARRAY")):
        issues.append(("warn", "skala belum diterapkan; bevel/solidify tidak seragam"))
    if st["ngons_eval"]:
        issues.append(("warn", f"{st['ngons_eval']} n-gon non-planar (shading rusak, triangulasi tak terduga)"))
    st["issues"] = issues
    return st


def report(objs, budget_tris=None, target_size=None, tol=0.05):
    from .render import bbox
    objs = [o for o in objs if o.type == "MESH" and not o.get("bkit_cutter") and not o.hide_render]
    dg = bpy.context.evaluated_depsgraph_get()
    per = [mesh_stats(o, dg) for o in objs]
    lo, hi = bbox(objs)
    dims = [round(v, 4) for v in (hi - lo)]
    total = sum(p["tris"] for p in per)
    asset_issues = []
    if abs(lo.z) > 0.001:
        asset_issues.append(("error", f"dasar aset tidak di z=0 (min z = {lo.z:.4f} m)"))
    if budget_tris and total > budget_tris:
        asset_issues.append(("error", f"tris {total} melebihi anggaran {budget_tris}"))
    if target_size:
        for ax, a, b in zip("XYZ", dims, target_size):
            if b and abs(a - b) / b > tol:
                asset_issues.append(("warn", f"dimensi {ax} {a:.3f} m vs target {b:.3f} m"))
    seen = {}
    for o in objs:
        olo, ohi = bbox([o])
        key = (o.data.name, tuple(round(v, 4) for v in (*olo, *ohi)))
        if key in seen:
            asset_issues.append(("error", f"objek bertumpuk identik: {seen[key]} & {o.name}"))
        seen[key] = o.name
    names = [o.name for o in objs]
    bad_names = [n for n in names if "." in n or " " in n]
    if bad_names:
        asset_issues.append(("warn", f"nama tidak bersih: {bad_names[:5]}"))
    n_err = sum(1 for p in per for s, _ in p["issues"] if s == "error") + \
        sum(1 for s, _ in asset_issues if s == "error")
    return {"objects": len(per), "tris_total": total, "dims": dims, "min": list(lo), "max": list(hi),
            "asset_issues": asset_issues, "errors": n_err, "per_object": per}


def summary_text(rep):
    lines = [f"objek {rep['objects']}, tris {rep['tris_total']}, dimensi {rep['dims']} m, error {rep['errors']}"]
    for s, msg in rep["asset_issues"]:
        lines.append(f"  [{s}] ASET: {msg}")
    for p in rep["per_object"]:
        for s, msg in p["issues"]:
            lines.append(f"  [{s}] {p['name']}: {msg}")
    return "\n".join(lines)


def save(rep, path):
    with open(path, "w", encoding="utf8") as f:
        json.dump(rep, f, indent=1, default=str)
