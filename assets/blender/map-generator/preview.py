# Pratinjau: langit + matahari + kamera isometrik, render Eevee ke PNG.
import bpy, math, os
from mathutils import Euler, Vector

args = globals().get("PREVIEW", {})
out = args.get("out") or os.path.join(globals().get("WORKDIR") or os.path.expanduser("~"), "prev.png")
center = args.get("center", (0, 0, 0))
scale = args.get("scale", 110)
rot = args.get("rot", (54.7, 0, 45))
res = args.get("res", (1600, 1000))
persp = args.get("persp", None)  # (lokasi, lensa) untuk kamera perspektif

sc = bpy.context.scene
engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
sc.render.resolution_x, sc.render.resolution_y = res
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
try:
    sc.eevee.taa_render_samples = 24
except Exception:
    pass
sc.view_settings.view_transform = "Standard"

# langit
w = bpy.data.worlds.get("PreviewSky") or bpy.data.worlds.new("PreviewSky")
w.use_nodes = True
nt = w.node_tree
nt.nodes.clear()
bg = nt.nodes.new("ShaderNodeBackground")
bg.inputs["Color"].default_value = (0.55, 0.72, 0.95, 1.0)
bg.inputs["Strength"].default_value = 0.55
outn = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(bg.outputs[0], outn.inputs[0])
sc.world = w

# matahari
for n in ("Sun",):
    if n in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[n], do_unlink=True)
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 2.2
sun.data.angle = math.radians(2.0)
sun.rotation_euler = Euler((math.radians(48), math.radians(8), math.radians(32)))
sc.collection.objects.link(sun)

# kamera
if "Camera_Iso" in bpy.data.objects:
    bpy.data.objects.remove(bpy.data.objects["Camera_Iso"], do_unlink=True)
cam = bpy.data.objects.new("Camera_Iso", bpy.data.cameras.new("Camera_Iso"))
sc.collection.objects.link(cam)
if persp is None:
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = scale
    cam.rotation_euler = Euler((math.radians(rot[0]), math.radians(rot[1]), math.radians(rot[2])))
    d = Vector((0, 0, 1)) @ cam.rotation_euler.to_matrix().transposed()
    fwd = cam.rotation_euler.to_matrix() @ Vector((0, 0, -1))
    cam.location = Vector(center) - fwd * 200
    cam.data.clip_end = 1000
else:
    cam.data.type = "PERSP"
    cam.data.lens = persp[1]
    cam.location = Vector(persp[0])
    look = Vector(args.get("look", (0, 0, 1.5)))
    cam.rotation_euler = (look - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = 1000
sc.camera = cam
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
print("render ok", out, os.path.getsize(out) // 1024, "KB")
