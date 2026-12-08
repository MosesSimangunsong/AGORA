"""Blender 4.3+, static GLB assembly. Always use --python-exit-code 1."""

import bpy, sys, json, math, struct, tempfile, hashlib
from pathlib import Path
from mathutils import Vector, Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan import root, save, prompts
from layout import audit, need


def glb(path):
    data = path.read_bytes()
    magic, version, total, n, tag = struct.unpack_from("<4sIIII", data)
    need(
        magic == b"glTF" and version == 2 and total == len(data) and tag == 0x4E4F534A,
        "Invalid GLB header",
    )
    doc = json.loads(data[20 : 20 + n])
    need(
        doc.get("meshes") and not doc.get("animations") and not doc.get("skins"),
        "Static meshes required",
    )
    need(
        all("uri" not in v for k in ("buffers", "images") for v in doc.get(k, [])),
        "Embed buffers and images",
    )
    need(
        all("bufferView" in v for v in doc.get("images", [])), "Missing embedded image"
    )
    return doc


def points(objects):
    return [o.matrix_world @ v.co for o in objects for v in o.data.vertices]


def limits(ps):
    need(
        ps and all(math.isfinite(t) for p in ps for t in p), "Empty/nonfinite geometry"
    )
    return [Vector([fn(p[i] for p in ps) for i in range(3)]) for fn in (min, max)]


def material(name, color):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (
        *color,
        1,
    )
    return m


def cube(name, size, color):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.name = name
    o.dimensions = size
    bpy.context.view_layer.update()
    o.data.materials.append(material(name, color))
    return o


def verify(o, cap):
    mesh = o.data
    mesh.calc_loop_triangles()
    need(
        len(mesh.loop_triangles) > 0
        and all(p.area > 0 and p.normal.length > 0.9 for p in mesh.polygons),
        "Degenerate faces " + o.name,
    )
    need(
        all(
            p.material_index < len(mesh.materials) and mesh.materials[p.material_index]
            for p in mesh.polygons
        ),
        "Missing material " + o.name,
    )
    textures = []
    for m in mesh.materials:
        if not m or not m.use_nodes:
            continue
        for node in m.node_tree.nodes:
            if node.type != "TEX_IMAGE":
                continue
            im = node.image
            need(
                im and min(im.size) > 0 and max(im.size) <= cap and len(im.pixels) > 0,
                "Unreadable/oversize image " + m.name,
            )
            textures.append([im.name, list(im.size), im.colorspace_settings.name])
    if textures:
        uv = mesh.uv_layers.active
        need(uv is not None, "Missing UV")
        for tri in mesh.loop_triangles:
            a, b, c = [uv.data[i].uv for i in tri.loops]
            area = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)
            need(math.isfinite(area) and abs(area) > 1e-14, "Collapsed UV " + o.name)
    return dict(triangles=len(mesh.loop_triangles), textures=textures)


def previews(out, w, h):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = False
    scene.cycles.device = "CPU"
    scene.render.resolution_x = scene.render.resolution_y = 768
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.color = (0.45, 0.48, 0.52)
    bpy.ops.object.light_add(type="SUN", rotation=(0.48, -0.45, -0.5))
    bpy.context.object.data.energy = 2.4
    bpy.context.object.data.angle = 0.22
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    scene.camera = cam
    radius = math.hypot(w, h)
    cam.data.clip_end = 12 * radius
    for name, direction in [
        ("top", (0, 0, 1)),
        ("entry", (1, -1, 0.95)),
        ("reverse", (-1, 1, 0.8)),
    ]:
        cam.location = Vector(direction).normalized() * 3.1 * radius
        cam.rotation_euler = (
            (0, 0, 0)
            if name == "top"
            else (-cam.location).to_track_quat("-Z", "Y").to_euler()
        )
        cam.data.type = "ORTHO" if name == "top" else "PERSP"
        cam.data.ortho_scale = max(w, h) * 2.2
        cam.data.lens = 46
        path = out / (name + ".png")
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        need(path.is_file() and path.stat().st_size > 100, "Render failed")


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    base = root(args[0]).resolve()
    d = json.loads((base / "manifest.json").read_text(encoding="utf8"))
    need(
        root(d["theme"]).resolve() == base
        and d["version"] == 1
        and d["units"] == "m"
        and d["assets"],
        "Manifest mismatch",
    )
    prompts(d, base)
    audit(d, {})
    out = Path(tempfile.mkdtemp(prefix="run-", dir=base))
    print("OUTPUT", out, flush=True)
    budget = d["budgets"]
    inventory = {}
    for a in d["assets"]:
        p = base / a["file"]
        need(p.resolve().parent == (base / "raw").resolve(), "Unsafe path")
        need(
            type(a["required"]) is bool
            and a["placements"]
            and len(a["size"]) == 3
            and all(math.isfinite(n) and n > 0 for n in a["size"]),
            "Bad asset " + a["id"],
        )
        status = "missing"
        if p.is_file():
            try:
                glb(p)
                status = "present"
            except Exception as e:
                status = "invalid: " + str(e)
        inventory[a["file"]] = dict(status=status, required=a["required"])
    extras = sorted(
        p.name for p in (base / "raw").iterdir() if "raw/" + p.name not in inventory
    )
    save(out / "inventory.json", dict(files=inventory, extra=extras))
    print(inventory, extras, flush=True)
    need(
        not any(v["status"].startswith("invalid") for v in inventory.values()),
        "Repair invalid GLB",
    )
    missing = [
        k for k, v in inventory.items() if v["required"] and v["status"] == "missing"
    ]
    need(
        not missing or "--approved-placeholder" in args,
        "Missing required: " + str(missing),
    )
    if "--scan" in args:
        return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    w, h = d["walk"]["halfWidth"], d["walk"]["halfDepth"]
    floor = cube("Floor", (2 * w, 2 * h, 0.18), (0.54, 0.55, 0.49))
    floor.location.z = -0.09
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    boxes = {}
    details = {}
    warnings = []
    for a in d["assets"]:
        path = base / a["file"]
        if not path.exists() and not a["required"]:
            continue
        if path.exists():
            before = set(scene.objects)
            need(
                "FINISHED" in bpy.ops.import_scene.gltf(filepath=str(path)),
                "Import failed",
            )
            new = set(scene.objects) - before
            objs = sorted([o for o in new if o.type == "MESH"], key=lambda o: o.name)
            need(objs, "No mesh")
            bpy.context.view_layer.update()
            baked = [(o, o.matrix_world.copy(), o.data.copy()) for o in objs]
            for o, m, mesh in baked:
                o.parent = None
                o.data = mesh
                mesh.transform(m)
                if m.determinant() < 0:
                    mesh.flip_normals()
                o.matrix_world = Matrix.Identity(4)
            for o in new - set(objs):
                bpy.data.objects.remove(o, do_unlink=True)
        else:
            objs = [cube("Placeholder", a["size"], (0.95, 0.32, 0.04))]
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        for o in objs:
            o.data.transform(
                Matrix.Rotation(math.radians(a["frontCorrection"]), 4, "Z")
            )
        bpy.context.view_layer.update()
        lo, hi = limits(points(objs))
        ratio = [a["size"][i] / (hi[i] - lo[i]) for i in range(3)]
        need(
            max(ratio) / min(ratio) <= 1.15,
            "Aspect mismatch; repair source or dimensions: " + a["id"],
        )
        pivot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
        info = []
        for o in objs:
            o.data.transform(
                Matrix.Diagonal(Vector((*ratio, 1))) @ Matrix.Translation(-pivot)
            )
            o.data.update()
            info.append(verify(o, budget["texture"]))
        need(
            sum(i["triangles"] for i in info) <= a["triangles"],
            "Triangle budget " + a["id"],
        )
        details[a["id"]] = dict(
            meshes=info,
            scale=ratio,
            instances=len(a["placements"]),
            sha256=(
                hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
            ),
        )
        for j, p in enumerate(a["placements"]):
            need(p["zone"] in d["zones"], "Unknown zone")
            name = a["id"] + "_" + str(j)
            group = []
            for k, src in enumerate(objs):
                o = src.copy()
                scene.collection.objects.link(o)
                o.name = name + "_" + str(k)
                o.location = (p["x"], -p["z"], 0)
                o.rotation_mode = "XYZ"  # importer glTF memakai QUATERNION; euler diabaikan tanpa ini
                o.rotation_euler = (0, 0, math.radians(p["yaw"]))
                group.append(o)
            bpy.context.view_layer.update()
            lo, hi = limits([(v.x, -v.y, v.z) for v in points(group)])
            boxes[name] = [*lo, *hi]
        for src in objs:
            bpy.data.objects.remove(src, do_unlink=True)
    meta = audit(d, boxes)
    total = sum(
        verify(o, budget["texture"])["triangles"]
        for o in scene.objects
        if o.type == "MESH"
    )
    need(total <= budget["triangles"], "Scene triangle budget")
    path = out / "map.glb"
    need(
        "FINISHED"
        in bpy.ops.export_scene.gltf(
            filepath=str(path),
            export_format="GLB",
            export_yup=True,
            export_cameras=False,
            export_lights=False,
            export_animations=False,
        ),
        "Export failed",
    )
    doc = glb(path)
    size = path.stat().st_size
    need(size <= budget["bytes"], "GLB size budget")
    channels = {}
    for i, m in enumerate(doc.get("materials", [])):
        p = m.get("pbrMetallicRoughness", {})
        channels[str(i)] = dict(
            name=m.get("name"),
            base=p.get("baseColorTexture", p.get("baseColorFactor", "default")),
            metalRough=p.get(
                "metallicRoughnessTexture",
                {
                    "metal": p.get("metallicFactor", 1),
                    "rough": p.get("roughnessFactor", 1),
                },
            ),
            normal=m.get("normalTexture"),
        )
        if not m.get("normalTexture"):
            warnings.append("Review normal/flat material: " + str(i))
    save(out / "map.json", meta)
    previews(out, w, h)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "scene.blend"))
    save(
        out / "report.json",
        dict(
            status=(
                "DRAFT_PLACEHOLDERS"
                if missing
                else "STATIC_CHECKS_PASSED_REVIEW_REQUIRED"
            ),
            placeholders=missing,
            assets=details,
            triangles=total,
            bytes=size,
            materials=channels,
            warnings=warnings,
            staticAABBcollisions=0,
            checkedInstances=len(boxes),
            spawnCount=len(meta["spawns"]),
            runtime="UNTESTED",
            visual="REVIEW_REQUIRED",
        ),
    )
    print("0 collisions (static instance AABB only)", out)


main()
