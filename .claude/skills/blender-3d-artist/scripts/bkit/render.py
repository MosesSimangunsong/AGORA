"""Lighting, kamera dan render untuk inspeksi aset.

- studio(): backdrop cyclorama + key/fill/rim area light + HDRI lingkungan lemah.
  Logam butuh sesuatu untuk dipantulkan; tanpa lingkungan, logam tampak hitam/datar.
- HDRI offline: Blender membawa HDRI studio di datafiles/studiolights/world (forest, city, courtyard,
  interior, night, sunrise, sunset). Untuk HDRI Poly Haven pakai MCP import_asset atau hdri=path.
- render_views(): beauty dari beberapa arah + clay (bentuk/siluet) + wire (topologi) + contact sheet.
"""
import glob
import math
import os

import bpy
from mathutils import Vector

from . import core

VIEWS = {
    "front": (0.0, -1.0, 0.18),
    "three_quarter": (0.75, -1.0, 0.45),
    "side": (1.0, 0.0, 0.15),
    "back_three_quarter": (-0.8, 0.9, 0.5),
    "top": (0.0, -0.05, 1.0),
}


def use_gpu():
    """Aktifkan GPU Cycles bila ada (OPTIX > CUDA > HIP > ONEAPI > METAL), selain itu CPU."""
    sc = bpy.context.scene
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except KeyError:
        return "CPU"
    for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
        except TypeError:
            continue
        devs = [d for d in prefs.devices if d.type == kind]
        if devs:
            for d in prefs.devices:
                d.use = d.type == kind
            sc.cycles.device = "GPU"
            return kind
    sc.cycles.device = "CPU"
    return "CPU"


def setup(samples=128, res=(1280, 960), engine="CYCLES", denoise=True, look=None, exposure=0.0):
    sc = bpy.context.scene
    core.set_engine(sc, (engine, "CYCLES"))
    r = sc.render
    r.resolution_x, r.resolution_y = res
    r.resolution_percentage = 100
    r.film_transparent = False
    r.image_settings.file_format = "PNG"
    if sc.render.engine == "CYCLES":
        use_gpu()
        sc.cycles.samples = samples
        sc.cycles.use_denoising = denoise
        sc.cycles.use_adaptive_sampling = True
        sc.cycles.max_bounces = 8
        sc.cycles.transmission_bounces = 8
    vs = sc.view_settings
    for vt in ("AgX", "Filmic", "Standard"):
        try:
            vs.view_transform = vt
            break
        except TypeError:
            continue
    if look:
        try:
            vs.look = look
        except TypeError:
            pass
    vs.exposure = exposure
    return sc


def builtin_hdri(name="interior"):
    base = bpy.utils.system_resource("DATAFILES", path="studiolights/world")
    files = sorted(glob.glob(os.path.join(base or "", "*.exr")))
    for f in files:
        if name in os.path.basename(f):
            return f
    return files[0] if files else None


def world_hdri(path=None, strength=0.6, rotation_deg=0.0, background_gray=None):
    """HDRI sebagai pencahayaan + refleksi. background_gray: kamera melihat abu polos, bukan HDRI."""
    sc = bpy.context.scene
    w = bpy.data.worlds.get("bkit_world") or bpy.data.worlds.new("bkit_world")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    path = path or builtin_hdri()
    if path and os.path.exists(path):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, 0, math.radians(rotation_deg))
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(path, check_existing=True)
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    else:
        bg.inputs["Color"].default_value = (0.5, 0.5, 0.5, 1)
    if background_gray is not None:
        lp = nt.nodes.new("ShaderNodeLightPath")
        bg2 = nt.nodes.new("ShaderNodeBackground")
        g = background_gray
        bg2.inputs["Color"].default_value = (g, g, g, 1)
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
        nt.links.new(bg.outputs["Background"], mix.inputs[1])
        nt.links.new(bg2.outputs["Background"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    else:
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return w


def bbox(objs):
    core.sync()
    pts = []
    for o in objs:
        if o.type in {"MESH", "CURVE", "FONT"} and not o.hide_render:
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def area_light(name, loc, target, power, size, color=(1, 1, 1), coll=None):
    ld = bpy.data.lights.get(name) or bpy.data.lights.new(name, "AREA")
    ld.energy = power
    ld.size = size
    ld.color = color
    ob = bpy.data.objects.get(name) or bpy.data.objects.new(name, ld)
    if not ob.users_collection:
        core.link(ob, coll)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


def studio(objs, hdri=None, hdri_strength=0.5, key_power=1.0, backdrop=True,
           backdrop_color="#8a8a88", warm=True):
    """Studio 3 titik berskala otomatis terhadap ukuran aset. Kembalikan koleksi studio."""
    coll = core.collection("bkit_studio")
    lo, hi = bbox(objs)
    c = (lo + hi) / 2
    size = max((hi - lo).length, 0.05)
    k = size * size * 40 * key_power  # daya area light ~ kuadrat jarak
    rig = bpy.data.objects.get("bkit_rig") or core.empty("bkit_rig", coll)
    rig.location = c
    rig.rotation_euler = (0, 0, 0)
    key_col = (1.0, 0.95, 0.88) if warm else (1, 1, 1)
    rim_col = (0.85, 0.92, 1.0) if warm else (1, 1, 1)
    area_light("bkit_key", c + Vector((-1.4, -1.6, 1.5)) * size, c, k * 1.0, size * 1.2, key_col, coll)
    area_light("bkit_fill", c + Vector((1.8, -1.0, 0.6)) * size, c, k * 0.3, size * 2.0, (1, 1, 1), coll)
    area_light("bkit_rim", c + Vector((0.6, 1.8, 1.3)) * size, c, k * 0.7, size * 0.8, rim_col, coll)
    world_hdri(hdri, hdri_strength, background_gray=0.42)
    if backdrop:
        _cyclorama(coll, lo, hi, size, backdrop_color)
    for n in ("bkit_key", "bkit_fill", "bkit_rim", "bkit_backdrop"):
        o = bpy.data.objects.get(n)
        if o is not None:
            core.parent(o, rig)
    return coll


def orient_rig(direction):
    """Putar rig studio (lampu key/fill + backdrop) mengikuti azimut kamera: tiap sudut mendapat
    pencahayaan dan latar yang sama (turntable). Rim light ikut berputar karena ikut rig."""
    rig = bpy.data.objects.get("bkit_rig")
    if rig is None:
        return
    dx, dy = direction[0], direction[1]
    if abs(dx) + abs(dy) < 1e-6:
        return
    rig.rotation_euler = (0, 0, math.atan2(dx, -dy))
    core.sync()


def _cyclorama(coll, lo, hi, size, color):
    """Lantai + dinding belakang melengkung (tanpa garis horizon)."""
    import bmesh
    from .mats import pbr
    name = "bkit_backdrop"
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    W, D, H, R = size * 8, size * 5, size * 4, size * 1.2
    prof = [(-D, 0.0)]
    for i in range(13):
        a = i / 12 * math.pi / 2
        prof.append((D * 0.3 + R * math.sin(a), R * (1 - math.cos(a))))
    prof.append((D * 0.3 + R, H))
    bm = bmesh.new()
    rows = []
    for x in (-W / 2, W / 2):
        rows.append([bm.verts.new((x, y, z)) for y, z in prof])
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = core.mesh_object(name, bm, coll, pbr("bkit_backdrop_mat", color, 0.65, rough_var=0.0))
    ob.location = ((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z - 0.0005)
    for p in ob.data.polygons:
        p.use_smooth = True
    if ob.data.polygons[0].normal.z < 0:
        ob.data.flip_normals()
    return ob


def camera(name="bkit_cam", lens=60.0):
    cd = bpy.data.cameras.get(name) or bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.01
    cd.clip_end = 1000
    ob = bpy.data.objects.get(name) or bpy.data.objects.new(name, cd)
    if not ob.users_collection:
        core.link(ob, core.collection("bkit_studio"))
    bpy.context.scene.camera = ob
    return ob


def frame(cam, objs, direction, margin=1.15, ortho=False):
    lo, hi = bbox(objs)
    c = (lo + hi) / 2
    rad = (hi - lo).length / 2
    d = Vector(direction).normalized()
    cd = cam.data
    sc = bpy.context.scene
    aspect = sc.render.resolution_x / sc.render.resolution_y
    if ortho:
        cd.type = "ORTHO"
        cd.ortho_scale = rad * 2 * margin * max(1.0, aspect)
        dist = rad * 4
    else:
        cd.type = "PERSP"
        # sensor_fit AUTO: sensor mengikuti sisi terpanjang; ambil FOV sisi terpendek
        fov = 2 * math.atan(cd.sensor_width / (2 * cd.lens))
        short = max(aspect, 1 / aspect)
        fov_min = 2 * math.atan(math.tan(fov / 2) / short)
        dist = rad * margin / math.sin(fov_min / 2)
    cam.location = c + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    return cam


def _override_material(kind):
    from .mats import new_material, bsdf_of, _new, sock
    name = f"bkit_{kind}"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = new_material(name)
    b = bsdf_of(m)
    b.inputs["Base Color"].default_value = (0.38, 0.38, 0.37, 1)
    b.inputs["Roughness"].default_value = 0.55
    if kind == "wire":
        nt = m.node_tree
        wf = _new(nt, "ShaderNodeWireframe", -600, 200)
        wf.use_pixel_size = True
        wf.inputs["Size"].default_value = 1.0
        mix = _new(nt, "ShaderNodeMix", -300, 200)
        mix.data_type = "RGBA"
        nt.links.new(wf.outputs["Fac"], sock(mix.inputs, "Factor_Float"))
        sock(mix.inputs, "A_Color").default_value = (0.42, 0.42, 0.41, 1)
        sock(mix.inputs, "B_Color").default_value = (0.03, 0.05, 0.08, 1)
        nt.links.new(sock(mix.outputs, "Result_Color"), b.inputs["Base Color"])
    return m


def render_views(objs, out_dir, prefix="beauty", views=None, passes=("beauty",), lens=60.0,
                 margin=1.15):
    """Render setiap view x pass. passes: beauty, clay, wire. Kembalikan daftar path PNG."""
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    vl = bpy.context.view_layer
    cam = camera(lens=lens)
    views = views or ["front", "three_quarter", "side", "back_three_quarter"]
    backdrop = bpy.data.objects.get("bkit_backdrop")
    out = []
    for p in passes:
        prev_over = vl.material_override
        vl.material_override = None if p == "beauty" else _override_material(p)
        backdrop_vis = backdrop.hide_render if backdrop else None
        for v in views:
            direction = VIEWS[v] if isinstance(v, str) else v
            vname = v if isinstance(v, str) else "custom"
            orient_rig(direction)
            frame(cam, objs, direction, margin)
            if backdrop is not None:
                backdrop.hide_render = vname == "top" or p != "beauty" or backdrop_vis
            path = os.path.join(out_dir, f"{prefix}_{p}_{vname}.png")
            sc.render.filepath = path
            bpy.ops.render.render(write_still=True)
            out.append(path)
        if backdrop is not None:
            backdrop.hide_render = backdrop_vis
        vl.material_override = prev_over
    return out


def contact_sheet(paths, out_path, cols=4, thumb=640):
    """Gabungkan beberapa PNG menjadi satu grid untuk inspeksi cepat (urutan = urutan paths)."""
    import numpy as np
    imgs = []
    for p in paths:
        im = bpy.data.images.load(p, check_existing=False)
        im.scale(thumb, int(thumb * im.size[1] / im.size[0]))
        w, h = im.size
        imgs.append(np.array(im.pixels[:], np.float32).reshape(h, w, 4))
        bpy.data.images.remove(im)
    if not imgs:
        return None
    h = max(i.shape[0] for i in imgs)
    rows = math.ceil(len(imgs) / cols)
    sheet = np.ones((rows * h, cols * thumb, 4), np.float32) * 0.1
    sheet[..., 3] = 1
    for i, im in enumerate(imgs):
        r, c = divmod(i, cols)
        y0 = (rows - 1 - r) * h  # piksel Blender dari bawah
        sheet[y0:y0 + im.shape[0], c * thumb:c * thumb + im.shape[1]] = im
    out = bpy.data.images.new("bkit_sheet", sheet.shape[1], sheet.shape[0], alpha=True)
    out.pixels.foreach_set(sheet.reshape(-1))
    out.filepath_raw = out_path
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    return out_path
