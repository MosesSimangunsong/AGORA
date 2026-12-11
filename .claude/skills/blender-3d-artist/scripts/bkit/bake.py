"""Bake material prosedural ke satu atlas PBR per aset (glTF metallic-roughness).

Hasil:
  <name>_basecolor.png (sRGB), <name>_orm.png (R=AO, G=roughness, B=metallic), <name>_normal.png (OpenGL, tangent)
  Semua komponen tetap objek terpisah (nama asli dipertahankan) tetapi berbagi SATU material
  "<name>_Baked" -> 1 draw call setelah join di engine. Material "keep" (kaca/transmisi, emissive)
  tidak di-bake dan diekspor sebagai faktor konstan.

Sumber asli dipindah ke nama "src.<nama>" dan disembunyikan dari render; tetap bisa diedit dan di-bake ulang.
"""
import os

import bpy

from . import core, render, uv


def _is_keep(mat):
    if mat is None:
        return True
    if mat.get("bkit_keep"):
        return True
    b = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        return False
    return (b.inputs["Transmission Weight"].default_value > 0.01
            or b.inputs["Alpha"].default_value < 0.99
            or b.inputs["Emission Strength"].default_value > 0.0)


def _image(name, res, noncolor, color=(0, 0, 0, 1)):
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    img = bpy.data.images.new(name, res, res, alpha=False, float_buffer=False)
    img.generated_color = color
    img.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    return img


def _source_of(nt, sock):
    """(socket_pemberi | None, default_value) untuk input BSDF."""
    if sock.is_linked:
        return sock.links[0].from_socket, None
    return None, sock.default_value


def _emit_rewire(mat, input_name):
    """Sambungkan input BSDF ke Emission->Output sementara. Kembalikan fungsi restore."""
    nt = mat.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    prev = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].is_linked else None
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.0
    src, val = _source_of(nt, b.inputs[input_name])
    if src is not None:
        nt.links.new(src, em.inputs["Color"])
    else:
        v = val if hasattr(val, "__len__") else (val, val, val, 1.0)
        em.inputs["Color"].default_value = tuple(v)[:3] + (1.0,)
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    def restore():
        nt.nodes.remove(em)
        if prev is not None:
            nt.links.new(prev, out.inputs["Surface"])
    return restore


def _set_target(mats, img):
    nodes = []
    for m in mats:
        nt = m.node_tree
        n = nt.nodes.get("BKIT_TARGET") or nt.nodes.new("ShaderNodeTexImage")
        n.name = "BKIT_TARGET"
        n.image = img
        n.location = (900, 400)
        nt.nodes.active = n
        nodes.append(n)
    return nodes


def _bake(objs, kind, margin, samples, uv_layer, **kw):
    import time
    t = time.time()
    sc = bpy.context.scene
    sc.cycles.samples = samples
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    vl.objects.active = objs[0]
    bpy.ops.object.bake(type=kind, margin=margin, uv_layer=uv_layer, use_clear=True,
                        target="IMAGE_TEXTURES", **kw)
    print(f"[bake] {kind} {samples} spp, {len(objs)} objek: {time.time() - t:.1f}s")


def _gltf_output_group():
    g = bpy.data.node_groups.get("glTF Material Output")
    if g is None:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return g


def _baked_material(name, base, orm, normal, uv_layer):
    from .mats import new_material, bsdf_of, _new
    m = new_material(name)
    nt = m.node_tree
    b = bsdf_of(m)
    uvn = _new(nt, "ShaderNodeUVMap", -1000, 0)
    uvn.uv_map = uv_layer

    def tex(img, y):
        t = _new(nt, "ShaderNodeTexImage", -700, y)
        t.image = img
        nt.links.new(uvn.outputs["UV"], t.inputs["Vector"])
        return t

    nt.links.new(tex(base, 300).outputs["Color"], b.inputs["Base Color"])
    t_orm = tex(orm, 0)
    sep = _new(nt, "ShaderNodeSeparateColor", -400, 0)
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], b.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], b.inputs["Metallic"])
    nm = _new(nt, "ShaderNodeNormalMap", -300, -400)
    nm.uv_map = uv_layer
    nt.links.new(tex(normal, -400).outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    grp = _new(nt, "ShaderNodeGroup", 300, -500)
    grp.node_tree = _gltf_output_group()
    nt.links.new(sep.outputs["Red"], grp.inputs["Occlusion"])
    return m


def _pack_orm(ao, rough, metal, name, out_dir):
    import numpy as np
    w, h = rough.size
    px = lambda im: np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
    a = px(ao)[..., 0] if ao is not None else np.ones((h, w), np.float32)
    o = np.stack([a, px(rough)[..., 0], px(metal)[..., 0], np.ones((h, w), np.float32)], -1)
    img = _image(name, w, True)
    img.pixels.foreach_set(o.reshape(-1))
    _save(img, out_dir)
    return img


def _save(img, out_dir):
    if out_dir:
        path = os.path.join(out_dir, img.name + ".png")
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
    img.pack()
    return img


def _web_glass(mat, alpha=0.18):
    """Salinan kaca untuk real-time: transmisi -> alpha blend.

    Three.js merender KHR_materials_transmission dengan satu pass scene tambahan (mahal untuk dunia
    50 agen), dan kaca tipis bersisi ganda di depan permukaan lain (dial manometer) tampil HITAM.
    Kaca tipis cukup alpha blend + spekular. Sumber Cycles tetap memakai transmisi."""
    web = mat.copy()
    mat.name = "src." + mat.name
    web.name = mat.name[4:]
    b = next(n for n in web.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Transmission Weight"].default_value = 0.0
    b.inputs["Alpha"].default_value = alpha
    if hasattr(web, "surface_render_method"):
        web.surface_render_method = "BLENDED"
    return web


def bake_asset(root, name=None, res=2048, out_dir=None, margin=8, ao=True, ao_samples=64,
               normal_samples=16, uv_margin=0.004, web_glass=True):
    """Bake seluruh mesh di bawah root. Mengembalikan root baru (Empty) berisi salinan ter-bake.

    web_glass=True: material transmisi (kaca) diganti salinan alpha blend (lihat _web_glass)."""
    name = name or root.name
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    prev_engine = sc.render.engine
    core.set_engine(sc, ("CYCLES",))
    render.use_gpu()

    src = [o for o in core.asset_meshes(root) if not o.get("bkit_cutter") and not o.hide_render]
    coll = core.collection(f"{name}_BAKED")
    new_root = core.empty("__tmp_root__", coll)
    root_name = root.name
    root.name = "src." + root_name
    new_root.name = root_name

    dups = []
    core.sync()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in src:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True,
                                            depsgraph=dg)
        oname = o.name
        o.name = "src." + oname
        me.name = oname
        d = bpy.data.objects.new(oname, me)
        coll.objects.link(d)
        d.matrix_world = o.matrix_world.copy()
        core.parent(d, new_root)
        dups.append(d)
    for o in [root, *core.children_recursive(root)]:
        o.hide_render = True
        o.hide_set(True)

    # UV atlas bersama (layer baru; UV kerja dipakai saat sampling tekstur gambar)
    for d in dups:
        if d.data.uv_layers:
            d.data.uv_layers[0].active_render = True
    import time
    t = time.time()
    uv.smart_unwrap(dups, layer="atlas", margin=uv_margin)
    print(f"[bake] unwrap atlas {len(dups)} objek: {time.time() - t:.1f}s, "
          f"coverage {uv.uv_coverage(dups, 'atlas'):.2f}")

    mats = []
    for d in dups:
        for m in d.data.materials:
            if m is not None and m not in mats:
                mats.append(m)
    bake_mats = [m for m in mats if not _is_keep(m)]
    keep_mats = [m for m in mats if _is_keep(m)]
    baked_objs = [d for d in dups if any(m in bake_mats for m in d.data.materials)]
    if not baked_objs:
        sc.render.engine = prev_engine
        return new_root

    imgs = {}
    dummy = _image("__bkit_dummy", 8, True)
    _set_target(keep_mats, dummy)
    for key, inp, noncol in (("basecolor", "Base Color", False), ("rough", "Roughness", True),
                             ("metal", "Metallic", True)):
        img = _image(f"{name}_{key}", res, noncol)
        _set_target(bake_mats, img)
        restores = [_emit_rewire(m, inp) for m in bake_mats]
        _bake(baked_objs, "EMIT", margin, 1, "atlas")
        for r in restores:
            r()
        imgs[key] = img

    img = _image(f"{name}_normal", res, True, (0.5, 0.5, 1.0, 1.0))
    _set_target(bake_mats, img)
    _bake(baked_objs, "NORMAL", margin, normal_samples, "atlas", normal_space="TANGENT")
    imgs["normal"] = img
    if ao:
        img = _image(f"{name}_ao", res, True, (1, 1, 1, 1))
        _set_target(bake_mats, img)
        _bake(baked_objs, "AO", margin, ao_samples, "atlas")
        imgs["ao"] = img

    for m in mats:
        n = m.node_tree.nodes.get("BKIT_TARGET")
        if n:
            m.node_tree.nodes.remove(n)
    bpy.data.images.remove(dummy)

    _save(imgs["basecolor"], out_dir)
    _save(imgs["normal"], out_dir)
    orm = _pack_orm(imgs.get("ao"), imgs["rough"], imgs["metal"], f"{name}_orm", out_dir)
    for k in ("rough", "metal", "ao"):
        if k in imgs:
            bpy.data.images.remove(imgs[k])
    baked = _baked_material(f"{name}_Baked", imgs["basecolor"], orm, imgs["normal"], "atlas")

    for d in dups:
        me = d.data
        for i, m in enumerate(me.materials):
            if m in bake_mats:
                me.materials[i] = baked
        # sisakan hanya layer atlas -> TEXCOORD_0
        for lay in [l for l in me.uv_layers if l.name != "atlas"]:
            me.uv_layers.remove(lay)
        if me.uv_layers:
            me.uv_layers["atlas"].active = True
            me.uv_layers["atlas"].active_render = True
        # gabungkan slot material duplikat
        _merge_slots(d)
    if web_glass:
        swap = {}
        for m in keep_mats:
            b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m else None
            if b is not None and b.inputs["Transmission Weight"].default_value > 0.5:
                swap[m] = _web_glass(m)
        for d in dups:
            for i, m in enumerate(d.data.materials):
                if m in swap:
                    d.data.materials[i] = swap[m]
    sc.render.engine = prev_engine
    return new_root


def _merge_slots(obj):
    me = obj.data
    uniq = []
    remap = []
    for m in me.materials:
        if m not in uniq:
            uniq.append(m)
        remap.append(uniq.index(m))
    if len(uniq) == len(me.materials):
        return
    idx = [0] * len(me.polygons)
    me.polygons.foreach_get("material_index", idx)
    me.polygons.foreach_set("material_index", [remap[i] for i in idx])
    me.materials.clear()
    for m in uniq:
        me.materials.append(m)
