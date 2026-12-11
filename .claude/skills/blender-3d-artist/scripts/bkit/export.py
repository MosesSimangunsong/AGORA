"""Ekspor GLB dan verifikasi isi file tanpa mengimpor ulang ke scene.

glb_summary() membaca chunk JSON GLB langsung: node, mesh, primitive, material, tekstur, ukuran gambar,
ekstensi, bbox POSITION dan jumlah segitiga. Gunakan juga `npm run glb:inspect` di frontend.
"""
import json
import os
import struct

import bpy

from . import core


def export_glb(root, path, draco=False, yup=True, extras=False):
    """Ekspor root + seluruh turunannya (tanpa cutter) sebagai GLB. Modifier diterapkan."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    vl = bpy.context.view_layer
    objs = [root, *core.children_recursive(root)]
    objs = [o for o in objs if not o.get("bkit_cutter")]
    for o in vl.objects:
        o.select_set(False)
    hidden = []
    for o in objs:
        if o.hide_get():
            hidden.append(o)
            o.hide_set(False)
        o.select_set(True)
    vl.objects.active = root
    kw = dict(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
              export_yup=yup, export_texcoords=True, export_normals=True, export_tangents=False,
              export_materials="EXPORT", export_cameras=False, export_lights=False,
              export_extras=extras, export_animations=False, export_image_format="AUTO",
              export_draco_mesh_compression_enable=draco)
    props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    bpy.ops.export_scene.gltf(**{k: v for k, v in kw.items() if k in props or k == "filepath"})
    for o in hidden:
        o.hide_set(True)
    return path


class downscaled_textures:
    """Context manager: selama blok, tekstur material root yang > max_px diganti salinan kecil.

    Dipakai untuk LOD (LOD1 1024, LOD2 512): material LOD dibagi dengan LOD0, jadi gambarnya ditukar
    sementara lalu dikembalikan.
        with export.downscaled_textures(lod_root, 1024):
            export.export_glb(lod_root, path)
    """

    def __init__(self, root, max_px):
        self.root, self.max_px, self.swaps, self.copies = root, max_px, [], {}

    def __enter__(self):
        mats = {s.material for o in core.asset_meshes(self.root) for s in o.material_slots if s.material}
        for m in mats:
            if not m.node_tree:
                continue
            for n in m.node_tree.nodes:
                img = getattr(n, "image", None)
                if n.type != "TEX_IMAGE" or img is None or max(img.size) <= self.max_px:
                    continue
                small = self.copies.get(img.name)
                if small is None:
                    small = img.copy()
                    small.name = f"{img.name}_{self.max_px}"
                    f = self.max_px / max(img.size)
                    small.scale(max(1, int(img.size[0] * f)), max(1, int(img.size[1] * f)))
                    small.pack()
                    self.copies[img.name] = small
                self.swaps.append((n, img))
                n.image = small
        return self

    def __exit__(self, *exc):
        for n, img in self.swaps:
            n.image = img
        for small in self.copies.values():
            bpy.data.images.remove(small)
        return False


def glb_summary(path):
    with open(path, "rb") as f:
        data = f.read()
    magic, ver, total = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF", "bukan GLB"
    jlen, jtype = struct.unpack_from("<I4s", data, 12)
    g = json.loads(data[20:20 + jlen])
    acc = g.get("accessors", [])
    tris = 0
    lo = [1e9] * 3
    hi = [-1e9] * 3
    prims = 0
    for m in g.get("meshes", []):
        for p in m["primitives"]:
            prims += 1
            if "indices" in p:
                tris += acc[p["indices"]]["count"] // 3
            else:
                tris += acc[p["attributes"]["POSITION"]]["count"] // 3
    # bbox dunia: komposisi TRS node (parent chain) x 8 sudut bbox accessor POSITION
    from mathutils import Matrix, Quaternion, Vector
    nodes = g.get("nodes", [])
    par = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}

    def local(n):
        if "matrix" in n:
            return Matrix([n["matrix"][i::4] for i in range(4)])
        t = Matrix.Translation(n.get("translation", [0, 0, 0]))
        x, y, z, w = n.get("rotation", [0, 0, 0, 1])
        r = Quaternion((w, x, y, z)).to_matrix().to_4x4()
        return t @ r @ Matrix.Diagonal((*n.get("scale", [1, 1, 1]), 1))

    def world(i):
        m = local(nodes[i])
        while i in par:
            i = par[i]
            m = local(nodes[i]) @ m
        return m

    for i, n in enumerate(nodes):
        if "mesh" not in n:
            continue
        mw = world(i)
        for p in g["meshes"][n["mesh"]]["primitives"]:
            a = acc[p["attributes"]["POSITION"]]
            for cx in (a["min"][0], a["max"][0]):
                for cy in (a["min"][1], a["max"][1]):
                    for cz in (a["min"][2], a["max"][2]):
                        v = mw @ Vector((cx, cy, cz))
                        for k in range(3):
                            lo[k] = min(lo[k], v[k])
                            hi[k] = max(hi[k], v[k])
    imgs = []
    for im in g.get("images", []):
        bv = g["bufferViews"][im["bufferView"]] if "bufferView" in im else None
        size = None
        if bv is not None:
            off = 28 + jlen + bv.get("byteOffset", 0)  # header 12 + json hdr 8 + json + bin hdr 8
            raw = data[off:off + 32]
            if raw[:8] == b"\x89PNG\r\n\x1a\n":
                size = struct.unpack(">II", raw[16:24])
        imgs.append({"name": im.get("name"), "mime": im.get("mimeType"), "size": size,
                     "bytes": bv["byteLength"] if bv else None})
    return {
        "file": path, "bytes": total, "nodes": len(g.get("nodes", [])), "meshes": len(g.get("meshes", [])),
        "primitives": prims, "tris": tris, "materials": [m.get("name") for m in g.get("materials", [])],
        "textures": len(g.get("textures", [])), "images": imgs,
        "extensions": g.get("extensionsUsed", []),
        "bbox_yup": {"min": [round(v, 4) for v in lo], "max": [round(v, 4) for v in hi]},
        "node_names": [n.get("name") for n in g.get("nodes", [])][:60],
    }
