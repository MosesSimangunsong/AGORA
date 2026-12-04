"""Pencahayaan sore hari yang hangat (golden hour) untuk map desa AGORA.

Jalankan (Blender 4.2 atau lebih baru):

    blender -b --factory-startup --python lighting.py -- [--glb PATH] [--render DIR] [--blend PATH]

Apa yang dilakukan:
  1. Impor map.glb (default: frontend/public/models/map.glb) ke scene kosong.
  2. Pasang rangkaian cahaya sore: matahari rendah berwarna jingga, langit Nishita senja,
     cahaya isi biru lembut dari sisi berlawanan, cahaya pantul hangat dari tanah.
  3. Atur "color management" (AgX, kontras lembut) supaya warna matahari terbenam tidak gosong.
  4. Tulis semua angka ke frontend/src/lib/lighting.json. Dunia 3D di browser membaca file ini,
     jadi Blender adalah satu-satunya sumber kebenaran untuk suasana sore. Cahaya Blender sendiri tidak ikut
     di .glb (export_lights=False), karena browser memakai mesin cahaya real-time sendiri.
  5. Opsional: render pratinjau (--render) dan simpan scene (--blend).

Koordinat: Blender (x, y, z) -> Three.js (x, z, -y). Arah matahari ditulis di JSON dalam sumbu Three.js.
"""

import json
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

# ---------------------------------------------------------------- parameter suasana (ubah di sini)
SUN_ELEVATION_DEG = 18.0  # tinggi matahari dari cakrawala. Makin kecil makin panjang bayangan
SUN_AZIMUTH_DEG = 235.0  # arah matahari, kompas (0 = utara, 90 = timur, 180 = selatan, 270 = barat). 235 = barat daya
SUN_COLOR = (1.0, 0.56, 0.24)  # jingga keemasan
SUN_STRENGTH = 4.6  # watt/m2 (Blender)
SKY_FILL_COLOR = (0.38, 0.45, 0.80)  # langit sisi timur yang mulai biru keunguan
SKY_FILL_STRENGTH = 0.8
BOUNCE_COLOR = (1.0, 0.66, 0.38)  # pantulan hangat dari rumput dan tanah
BOUNCE_STRENGTH = 0.30
FOG_COLOR = (1.0, 0.74, 0.52)  # kabut tipis senja
EXPOSURE = -0.15
# ---------------------------------------------------------------------------------------------------


def sun_direction_three():
    """Vektor dari tanah menuju matahari, dalam sumbu Three.js (x timur, y atas, z selatan)."""
    el = math.radians(SUN_ELEVATION_DEG)
    az = math.radians(SUN_AZIMUTH_DEG)
    # Kompas: utara = -z Three, timur = +x Three.
    hx = math.sin(az) * math.cos(el)
    hz = -math.cos(az) * math.cos(el)
    return (hx, math.sin(el), hz)


def to_blender(v):
    return Vector((v[0], -v[2], v[1]))


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    opts = {"glb": os.path.join(REPO, "frontend", "public", "models", "map.glb"), "render": None, "blend": None}
    i = 0
    while i < len(argv):
        if argv[i] in ("--glb", "--render", "--blend") and i + 1 < len(argv):
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            i += 1
    return opts


def set_enum(owner, prop, wanted):
    """Atur enum dengan daftar pilihan (urutan prioritas); pakai yang pertama yang diterima versi Blender ini."""
    for value in wanted:
        try:
            setattr(owner, prop, value)
            return value
        except (TypeError, ValueError):
            continue
    return getattr(owner, prop)


def build_world(sc):
    w = bpy.data.worlds.new("GoldenHourSky")
    try:
        w.use_nodes = True  # dibutuhkan Blender < 5; di versi baru sudah otomatis
    except Exception:
        pass
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new("ShaderNodeTexSky")
    set_enum(sky, "sky_type", ["MULTIPLE_SCATTERING", "NISHITA"])  # nama enum berbeda antar versi Blender
    sky.sun_elevation = math.radians(SUN_ELEVATION_DEG)
    # Rotasi Nishita diukur dari +Y searah jarum jam terbalik; kompas Blender: utara = +Y, timur = +X.
    sky.sun_rotation = math.radians(180.0 - SUN_AZIMUTH_DEG) % (2 * math.pi)
    sky.sun_size = math.radians(1.2)
    sky.sun_intensity = 0.6  # langitnya saja; sinar utama dari lampu SUN
    sky.air_density = 2.2  # udara tebal -> langit jingga di dekat cakrawala
    if hasattr(sky, "aerosol_density"):
        sky.aerosol_density = 3.0  # debu sore -> cahaya lembut keemasan
    elif hasattr(sky, "dust_density"):
        sky.dust_density = 3.0
    sky.ozone_density = 1.2
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.65
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out.inputs[0])
    sc.world = w


def add_light(name, kind, color, energy, location=(0, 0, 0), rotation=(0, 0, 0), **extra):
    data = bpy.data.lights.new(name, kind)
    data.color = color
    data.energy = energy
    for key, value in extra.items():
        setattr(data, key, value)
    obj = bpy.data.objects.new(name, data)
    obj.location = location
    obj.rotation_euler = rotation
    bpy.context.scene.collection.objects.link(obj)
    return obj


def point_light_along(obj, toward_light):
    """Putar lampu SUN/AREA supaya sinarnya jatuh dari arah `toward_light` (vektor menuju sumber cahaya)."""
    obj.rotation_euler = (-to_blender(toward_light)).to_track_quat("-Z", "Y").to_euler()


def build_lights():
    sun_dir = sun_direction_three()
    sun = add_light("Sun_GoldenHour", "SUN", SUN_COLOR, SUN_STRENGTH, angle=math.radians(2.5))
    point_light_along(sun, sun_dir)
    sun.location = to_blender(sun_dir) * 120

    # Cahaya isi dari sisi langit yang berlawanan dengan matahari (biru ungu lembut).
    fill_dir = (-sun_dir[0], 0.55, -sun_dir[2])
    fill = add_light("Fill_Langit", "SUN", SKY_FILL_COLOR, SKY_FILL_STRENGTH, angle=math.radians(40))
    point_light_along(fill, fill_dir)
    fill.location = to_blender(fill_dir) * 120

    # Pantulan hangat dari tanah menyinari sisi bawah atap dan dahan.
    bounce = add_light("Pantulan_Tanah", "SUN", BOUNCE_COLOR, BOUNCE_STRENGTH, angle=math.radians(60))
    point_light_along(bounce, (sun_dir[0] * -0.3, -0.9, sun_dir[2] * -0.3))
    bounce.location = (0, 0, -60)


def tune_materials():
    """Jendela rumah menyala hangat di sore hari (material emisi sudah ada di map.glb; diperkuat sedikit)."""
    changed = 0
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED" and "window" in mat.name.lower():
                for key in ("Emission Strength",):
                    if key in node.inputs:
                        node.inputs[key].default_value = max(node.inputs[key].default_value, 1.6)
                        changed += 1
    return changed


def configure_render(sc):
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
    sc.render.image_settings.file_format = "PNG"
    vs = sc.view_settings
    view = set_enum(vs, "view_transform", ["AgX", "Filmic", "Standard"])
    look = set_enum(vs, "look", ["AgX - Punchy", "Punchy", "AgX - Medium High Contrast", "Medium High Contrast", "None"])
    print("look =", look)
    vs.exposure = EXPOSURE
    return view


def write_json(path):
    """Warna ditulis sebagai angka LINEAR [r, g, b] persis seperti di Blender (Three.js memakai ruang warna linear juga)."""
    sun_dir = sun_direction_three()

    def lin(c):
        return [round(float(v), 4) for v in c]

    data = {
        "_catatan": "Dibuat oleh assets/blender/map-generator/lighting.py. Jangan diedit manual; ubah skripnya lalu jalankan ulang.",
        "mood": "golden-hour",
        "sun": {
            "elevationDeg": SUN_ELEVATION_DEG,
            "azimuthDeg": SUN_AZIMUTH_DEG,
            "direction": lin(sun_dir),  # dari tanah menuju matahari, sumbu Three.js
            "color": lin(SUN_COLOR),
            "strength": SUN_STRENGTH,
        },
        "skyFill": {"color": lin(SKY_FILL_COLOR), "strength": SKY_FILL_STRENGTH},
        "bounce": {"color": lin(BOUNCE_COLOR), "strength": BOUNCE_STRENGTH},
        "fog": {"color": lin(FOG_COLOR)},
        "exposure": EXPOSURE,
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def add_camera(sc, loc, look):
    cam = bpy.data.objects.new("Camera_Preview", bpy.data.cameras.new("Camera_Preview"))
    cam.data.lens = 38
    cam.data.clip_end = 1000
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(look) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(cam)
    return cam


def render_views(sc, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    sc.render.resolution_x, sc.render.resolution_y = 1500, 900
    try:
        sc.eevee.taa_render_samples = 32
    except Exception:
        pass
    # Kamera mengikuti sudut pandang di browser: Three.js (60, 52, 60) -> Blender (60, -60, 52).
    views = {
        "sore_isometrik": ((60, -60, 52), (0, 0, 0)),
        "sore_dekat": ((26, -22, 5.5), (-2, 2, 1.5)),
    }
    for name, (loc, look) in views.items():
        sc.camera = add_camera(sc, loc, look)
        sc.render.filepath = os.path.join(out_dir, name + ".png")
        bpy.ops.render.render(write_still=True)
        print("render:", sc.render.filepath)


def main():
    opts = parse_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    if os.path.exists(opts["glb"]):
        bpy.ops.import_scene.gltf(filepath=opts["glb"])
    else:
        print("PERINGATAN: map.glb tidak ditemukan:", opts["glb"])
    build_world(sc)
    build_lights()
    glow = tune_materials()
    view = configure_render(sc)
    write_json(os.path.join(REPO, "frontend", "src", "lib", "lighting.json"))
    print("Pencahayaan sore dipasang. view_transform =", view, "; jendela diperkuat:", glow)
    if opts["render"]:
        render_views(sc, opts["render"])
    if opts["blend"]:
        bpy.ops.wm.save_as_mainfile(filepath=opts["blend"])
        print("Disimpan:", opts["blend"])


main()
