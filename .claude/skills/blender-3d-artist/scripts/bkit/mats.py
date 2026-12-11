"""Material PBR realistis berbasis Principled BSDF (Blender 4.x/5.x).

Kenapa material sering terlihat "plastik": roughness seragam, warna terlalu jenuh/terlalu terang,
tidak ada variasi mikro, tepi terlalu tajam dan tidak ada kotoran di celah. Fungsi pbr() menambah:
- variasi roughness (noise 3D di koordinat Object, tidak bergantung UV),
- bump mikro (pori, serat, gores),
- edge wear (Pointiness) dan cavity dirt (AO lokal), keduanya bisa di-bake (Cycles),
- edge rounding via node Bevel (tepi lembut tanpa menambah poligon; ikut ter-bake ke normal map).

Node prosedural TIDAK terbaca exporter glTF. Untuk aset web/game: bake.bake_asset() dulu.
Nilai referensi bahan ada di references/materials.md.
"""
import os

import bpy

from . import core


# ------------------------------------------------------------------ util node
def _new(nt, idname, x=0, y=0, **props):
    n = nt.nodes.new(idname)
    n.location = (x, y)
    for k, v in props.items():
        setattr(n, k, v)
    return n


def sock(sockets, key):
    """Ambil socket berdasarkan identifier atau nama (identifier stabil lintas bahasa)."""
    for s in sockets:
        if s.identifier == key:
            return s
    for s in sockets:
        if s.name == key:
            return s
    raise KeyError(key)


def bsdf_of(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def output_of(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL")


def new_material(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    try:  # di 5.x material baru sudah memakai node; properti ini deprecated
        if not m.use_nodes:
            m.use_nodes = True
    except Exception:
        pass
    return m


def _coord(nt, scale=(1, 1, 1), x=-1400, y=0):
    tc = _new(nt, "ShaderNodeTexCoord", x, y)
    mp = _new(nt, "ShaderNodeMapping", x + 200, y)
    mp.inputs["Scale"].default_value = scale
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    return mp


def _noise(nt, vec, scale=20.0, detail=6.0, rough=0.55, x=-900, y=0):
    n = _new(nt, "ShaderNodeTexNoise", x, y)
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    nt.links.new(vec, n.inputs["Vector"])
    return n


def _mix_color(nt, fac, a, b, x, y, blend="MIX"):
    m = _new(nt, "ShaderNodeMix", x, y)
    m.data_type = "RGBA"
    m.blend_type = blend
    for key, val in (("Factor_Float", fac), ("A_Color", a), ("B_Color", b)):
        s = sock(m.inputs, key)
        if isinstance(val, bpy.types.NodeSocket):
            nt.links.new(val, s)
        else:
            s.default_value = val
    return sock(m.outputs, "Result_Color")


def _map_range(nt, val, a, b, c, d, x, y):
    m = _new(nt, "ShaderNodeMapRange", x, y)
    nt.links.new(val, m.inputs["Value"])
    m.inputs["From Min"].default_value = a
    m.inputs["From Max"].default_value = b
    m.inputs["To Min"].default_value = c
    m.inputs["To Max"].default_value = d
    return m.outputs["Result"]


# ------------------------------------------------------------------ material utama
def pbr(name, color="#808080", rough=0.5, metal=0.0, *,
        rough_var=0.08, var_scale=18.0,
        bump=0.0, bump_scale=120.0, bump_detail=8.0,
        brushed=None, brush_scale=600.0,
        edge_wear=0.0, wear_color=None, dirt=0.0, dirt_color="#2b241c",
        edge_round=0.0,
        coat=0.0, coat_rough=0.05, sheen=0.0, sss=0.0, sss_radius=(1.0, 0.4, 0.2),
        transmission=0.0, ior=1.5, alpha=1.0, aniso=0.0,
        emission=None, emission_strength=0.0, specular=0.5,
        color_var=0.0, color_var_scale=4.0):
    """Material Principled dengan detail mikro. Semua parameter opsional; default = bahan dielektrik."""
    m = new_material(name)
    nt = m.node_tree
    b = bsdf_of(m)
    b.location = (300, 0)
    output_of(m).location = (650, 0)
    base = (*core.hex_rgb(color), 1.0) if isinstance(color, str) else (*color, 1.0)

    b.inputs["Metallic"].default_value = metal
    b.inputs["IOR"].default_value = ior
    b.inputs["Specular IOR Level"].default_value = specular
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = coat_rough
    b.inputs["Sheen Weight"].default_value = sheen
    b.inputs["Subsurface Weight"].default_value = sss
    b.inputs["Subsurface Radius"].default_value = sss_radius
    b.inputs["Transmission Weight"].default_value = transmission
    b.inputs["Anisotropic"].default_value = aniso
    b.inputs["Alpha"].default_value = alpha
    if emission:
        b.inputs["Emission Color"].default_value = (*core.hex_rgb(emission), 1.0)
        b.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0:
        try:
            m.surface_render_method = "BLENDED"
        except (AttributeError, TypeError):
            pass

    mp = _coord(nt)
    vec = mp.outputs["Vector"]

    # --- warna dasar (+ variasi tonal halus, + wear, + dirt)
    col = base
    if color_var > 0:
        nz = _noise(nt, vec, color_var_scale, 4.0, 0.5, -900, 500)
        fac = _map_range(nt, nz.outputs["Fac"], 0.3, 0.7, 0.0, color_var, -700, 500)
        darker = tuple(c * 0.75 for c in base[:3]) + (1.0,)
        col = _mix_color(nt, fac, base, darker, -450, 450)

    wear_fac = None
    if edge_wear > 0:
        geo = _new(nt, "ShaderNodeNewGeometry", -1100, -700)
        pn = _map_range(nt, geo.outputs["Pointiness"], 0.5, 0.56, 0.0, 1.0, -900, -700)
        brk = _noise(nt, vec, 35.0, 4.0, 0.6, -900, -900)
        mul = _new(nt, "ShaderNodeMath", -700, -750, operation="MULTIPLY")
        nt.links.new(pn, mul.inputs[0])
        nt.links.new(brk.outputs["Fac"], mul.inputs[1])
        wear_fac = _map_range(nt, mul.outputs["Value"], 0.25, 0.4, 0.0, edge_wear, -500, -750)
        wc = (*core.hex_rgb(wear_color), 1.0) if wear_color else tuple(min(1, c * 1.8 + 0.05) for c in base[:3]) + (1.0,)
        col = _mix_color(nt, wear_fac, col, wc, -250, 300)

    if dirt > 0:
        ao = _new(nt, "ShaderNodeAmbientOcclusion", -1100, 800)
        ao.only_local = True
        ao.inputs["Distance"].default_value = 0.03
        inv = _map_range(nt, ao.outputs["AO"], 0.4, 1.0, dirt, 0.0, -900, 800)
        col = _mix_color(nt, inv, col, (*core.hex_rgb(dirt_color), 1.0), -100, 600, "MULTIPLY")

    if isinstance(col, bpy.types.NodeSocket):
        nt.links.new(col, b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = col

    # --- roughness: variasi mikro (+ goresan arah untuk brushed metal)
    if rough_var > 0 or brushed:
        if brushed:
            axis_scale = {"X": (2, brush_scale, brush_scale), "Y": (brush_scale, 2, brush_scale),
                          "Z": (brush_scale, brush_scale, 2)}[brushed]
            bm = _coord(nt, axis_scale, -1400, -250)
            rn = _noise(nt, bm.outputs["Vector"], 1.0, 2.0, 0.5, -900, -250)
        else:
            rn = _noise(nt, vec, var_scale, 6.0, 0.6, -900, -250)
        r = _map_range(nt, rn.outputs["Fac"], 0.3, 0.7, max(0.0, rough - rough_var),
                       min(1.0, rough + rough_var), -650, -250)
        if wear_fac is not None:  # tepi aus lebih halus
            mr = _new(nt, "ShaderNodeMix", -350, -300)
            mr.data_type = "FLOAT"
            nt.links.new(wear_fac, sock(mr.inputs, "Factor_Float"))
            nt.links.new(r, sock(mr.inputs, "A_Float"))
            sock(mr.inputs, "B_Float").default_value = max(0.05, rough * 0.6)
            r = sock(mr.outputs, "Result_Float")
        nt.links.new(r, b.inputs["Roughness"])
    else:
        b.inputs["Roughness"].default_value = rough

    # --- normal: bump mikro + bevel tepi
    normal = None
    if edge_round > 0:
        bv = _new(nt, "ShaderNodeBevel", -300, -700)
        bv.samples = 8
        bv.inputs["Radius"].default_value = edge_round
        normal = bv.outputs["Normal"]
    if bump > 0:
        bn = _noise(nt, vec, bump_scale, bump_detail, 0.6, -700, -500)
        bp = _new(nt, "ShaderNodeBump", 0, -500)
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.0005
        nt.links.new(bn.outputs["Fac"], bp.inputs["Height"])
        if normal is not None:
            nt.links.new(normal, bp.inputs["Normal"])
        normal = bp.outputs["Normal"]
    if normal is not None:
        nt.links.new(normal, b.inputs["Normal"])

    m["bkit"] = {"color": color if isinstance(color, str) else "", "rough": rough, "metal": metal}
    m.diffuse_color = base  # warna viewport solid
    return m


# ------------------------------------------------------------------ preset bahan
def preset(kind, name=None, color=None, **kw):
    """Preset bahan nyata. color menimpa warna default. kw diteruskan ke pbr()."""
    P = {
        "steel_brushed": dict(color="#b9bab8", rough=0.32, metal=1.0, brushed="X", rough_var=0.1, aniso=0.5),
        "steel_satin": dict(color="#a9aaa8", rough=0.38, metal=1.0, rough_var=0.06),
        "chrome": dict(color="#e6e6e6", rough=0.06, metal=1.0, rough_var=0.02),
        "aluminium": dict(color="#cfd2d4", rough=0.35, metal=1.0, rough_var=0.06),
        "brass": dict(color="#d6a85a", rough=0.28, metal=1.0, rough_var=0.08, dirt=0.4),
        "copper": dict(color="#d98a64", rough=0.3, metal=1.0, rough_var=0.08),
        "painted_metal": dict(color="#2f4a5c", rough=0.38, metal=0.0, coat=0.2, edge_wear=0.6,
                              wear_color="#9a9a96", rough_var=0.06),
        "plastic_gloss": dict(color="#151515", rough=0.18, rough_var=0.03, specular=0.5),
        "plastic_matte": dict(color="#1c1c1c", rough=0.55, rough_var=0.06, bump=0.05, bump_scale=400.0),
        "rubber": dict(color="#121212", rough=0.82, rough_var=0.06, bump=0.08, bump_scale=300.0),
        "glass": dict(color="#f2f5f5", rough=0.02, transmission=1.0, ior=1.45, rough_var=0.0),
        "ceramic": dict(color="#f1eee6", rough=0.12, coat=0.4, rough_var=0.03),
        "wood_oak": dict(color="#9a6b3f", rough=0.55, color_var=0.35, color_var_scale=2.5,
                         bump=0.06, bump_scale=60.0, rough_var=0.1),
        "wood_walnut": dict(color="#5a3a24", rough=0.45, color_var=0.3, coat=0.15, rough_var=0.08),
        "fabric": dict(color="#55606b", rough=0.92, sheen=0.6, bump=0.15, bump_scale=900.0, rough_var=0.04),
        "leather": dict(color="#3b2418", rough=0.5, coat=0.1, bump=0.12, bump_scale=250.0, rough_var=0.12),
        "concrete": dict(color="#9c9a94", rough=0.85, color_var=0.25, bump=0.2, bump_scale=60.0, dirt=0.5),
        "paint_wall": dict(color="#e9e4da", rough=0.8, bump=0.03, bump_scale=200.0, rough_var=0.04),
        "skin": dict(color="#c58c6d", rough=0.45, sss=0.15, sss_radius=(1.0, 0.35, 0.2), rough_var=0.08),
        "emissive": dict(color="#ffffff", rough=0.4, emission="#ffffff", emission_strength=5.0),
    }
    if kind not in P:
        raise KeyError(f"preset tidak dikenal: {kind}. Pilihan: {sorted(P)}")
    args = dict(P[kind])
    if color:
        args["color"] = color
    args.update(kw)
    return pbr(name or kind, **args)


# ------------------------------------------------------------------ tekstur gambar
def image_material(name, folder=None, files=None, box_blend=0.2, scale=1.0, use_uv=False):
    """Material dari set tekstur PBR (mis. Poly Haven): *diff*/*col*, *rough*, *nor_gl*/*normal*, *metal*.

    use_uv=False memakai proyeksi BOX koordinat Object (tanpa UV). Untuk ekspor glTF pakai UV
    (use_uv=True) atau bake terlebih dahulu.
    """
    m = new_material(name)
    nt = m.node_tree
    b = bsdf_of(m)
    files = dict(files or {})
    if folder:
        for f in sorted(os.listdir(folder)):
            low = f.lower()
            p = os.path.join(folder, f)
            if any(k in low for k in ("diff", "_col", "albedo", "basecolor")):
                files.setdefault("color", p)
            elif "rough" in low:
                files.setdefault("rough", p)
            elif "nor_gl" in low or ("normal" in low and "dx" not in low):
                files.setdefault("normal", p)
            elif "metal" in low:
                files.setdefault("metal", p)
    tc = _new(nt, "ShaderNodeTexCoord", -1200, 0)
    mp = _new(nt, "ShaderNodeMapping", -1000, 0)
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs["UV" if use_uv else "Object"], mp.inputs["Vector"])

    def tex(path, noncolor, y):
        t = _new(nt, "ShaderNodeTexImage", -700, y)
        t.image = bpy.data.images.load(path, check_existing=True)
        t.image.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
        if not use_uv:
            t.projection = "BOX"
            t.projection_blend = box_blend
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t

    if "color" in files:
        nt.links.new(tex(files["color"], False, 300).outputs["Color"], b.inputs["Base Color"])
    if "rough" in files:
        nt.links.new(tex(files["rough"], True, 0).outputs["Color"], b.inputs["Roughness"])
    if "metal" in files:
        nt.links.new(tex(files["metal"], True, -300).outputs["Color"], b.inputs["Metallic"])
    if "normal" in files:
        nm = _new(nt, "ShaderNodeNormalMap", -300, -600)
        nt.links.new(tex(files["normal"], True, -600).outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


def canvas(name, w, h, fn, alpha=True, noncolor=False):
    """Buat tekstur dari fungsi numpy fn(u, v) -> array (h, w, 4) bernilai 0..1.

    Dipakai untuk dial, label, logo, panel display, decal. u,v adalah grid 0..1 (v=0 di bawah).
    """
    import numpy as np
    old = bpy.data.images.get(name)
    if old is not None:
        bpy.data.images.remove(old)
    img = bpy.data.images.new(name, w, h, alpha=alpha)
    # PENTING: set colorspace SEBELUM menulis piksel. Mengubah colorspace gambar GENERATED
    # meregenerasi buffer dan menghapus piksel yang sudah ditulis (hasil: tekstur hitam).
    img.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    u, v = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
    px = np.clip(np.asarray(fn(u, v), dtype=np.float32), 0, 1)
    img.pixels.foreach_set(px.reshape(-1))
    img.update()
    img.pack()  # simpan ke .blend; tanpa ini gambar generated kembali kosong saat file dibuka
    if not img.packed_file:
        raise RuntimeError(f"canvas {name}: gagal pack")
    return img


def decal_material(name, img, rough=0.3, metal=0.0, coat=0.0):
    """Material berbasis gambar (pakai UV objek), mis. muka dial atau label."""
    m = new_material(name)
    nt = m.node_tree
    b = bsdf_of(m)
    t = _new(nt, "ShaderNodeTexImage", -400, 0)
    t.image = img
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    m["bkit"] = {"image": img.name, "rough": rough, "metal": metal}
    return m
