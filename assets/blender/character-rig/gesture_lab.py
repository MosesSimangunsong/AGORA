"""Inspeksi visual gestur dan ekspresi (MS-1): render lembar kontak tiap klip dari beberapa sudut.

  blender -b --factory-startup -noaudio --python assets/blender/character-rig/gesture_lab.py -- \
      assets/person/person1/person.glb OUT_DIR [--clips G_Surprised,G_ThumbsUp] [--frames 8] [--seed N] [--hands]

Hasil per klip: OUT_DIR/pN_<klip>.png, baris = sudut kamera (depan, tiga-perempat, samping), kolom = waktu
(frame pertama = berdiri santai, terakhir = kembali berdiri). Wajah diberi ekspresi sesuai metadata klip
(waktu naik/puncak/turun yang sama dengan yang dipakai browser), jadi sinkron badan-wajah juga terlihat.
--hands menambah close-up tangan pada frame puncak (untuk memeriksa jempol, kepalan, kontak tangan-kepala).
"""

import json
import math
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import expressive as ex  # noqa: E402
import gestures  # noqa: E402
import rig_character as rc  # noqa: E402


def face_weight(t, m):
    a, f, r, e = m.get("attack", 0), m.get("full", 0.3), m.get("release", 1), m.get("end", 1.3)
    up = gestures.mj((t - a) / max(f - a, 1e-3))
    down = gestures.mj((t - r) / max(e - r, 1e-3))
    return up * (1 - down) * m.get("intensity", 1.0)


def set_face(meshes, vals):
    for m in meshes:
        if not m.data.shape_keys:
            continue
        for kb in m.data.shape_keys.key_blocks[1:]:
            kb.value = vals.get(kb.name, 0.0)


def render_tile(sc, cam, path):
    sc.camera = cam
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(img)
    return px


def save_sheet(rows, path):
    sheet = np.concatenate(rows[::-1], axis=0)
    out = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0])
    out.pixels = sheet.reshape(-1).tolist()
    out.filepath_raw = path
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(out)
    print("lembar:", path)


def make_cam(sc, name, target, offset, scale):
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    sc.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = scale
    cam.location = Vector(target) + Vector(offset)
    cam.rotation_euler = (-Vector(offset)).to_track_quat("-Z", "Y").to_euler()
    return cam


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :]
    src, out_dir = argv[0], os.path.abspath(argv[1])  # path absolut: image.save() Blender tidak memakai cwd proses

    def opt(flag, default=None):
        return argv[argv.index(flag) + 1] if flag in argv else default

    clips = opt("--clips")
    clips = clips.split(",") if clips else None
    nfr = int(opt("--frames", "8"))
    m = re.search(r"person(\d+)", src.replace("\\", "/"))
    seed = int(opt("--seed", m.group(1) if m else 1))
    os.makedirs(out_dir, exist_ok=True)

    meshes, lm, arm, hands, face = rc.prepare(src)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    poser = rc.Poser(arm)
    ik = rc.LegIK(lm, poser)
    body = ex.Body(arm, lm, hands, face, meshes)
    built, meta = gestures.build_all(body, poser, rc, ik, seed, only=clips)
    print("META", json.dumps(meta))

    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "TEXTURE"
    sh.show_shadows = True
    sh.show_cavity = True
    sc.render.resolution_x, sc.render.resolution_y = 300, 420
    sc.world = sc.world or bpy.data.worlds.new("W")
    sc.world.color = (0.82, 0.86, 0.9)
    H = lm["H"]
    mid = Vector((0, 0, H * 0.56))
    cams = [
        make_cam(sc, "front", mid, (0, -4, 0.25), H * 1.12),
        make_cam(sc, "three", mid, (2.6, -3.0, 0.35), H * 1.12),
        make_cam(sc, "side", mid, (4, 0, 0.2), H * 1.12),
    ]
    tmp = os.path.join(out_dir, "_tmp.png")
    for name, frames in built:
        mm = meta[name]
        n = len(frames) - 1
        rng = opt("--range")
        a, z = (float(v) for v in rng.split(",")) if rng else (0.0, n / gestures.FPS)
        picks = [min(n, round((a + (z - a) * i / (nfr - 1)) * gestures.FPS)) for i in range(nfr)]
        rows = []
        expr = ex.EXPRESSIONS.get(mm.get("face", "neutral"), {})
        for cam in cams:
            tiles = []
            for fr in picks:
                rot, loc = frames[fr]
                poser.apply(rot, loc)
                t = fr / gestures.FPS
                w = face_weight(t, mm)
                set_face(meshes, {k: v * w for k, v in expr.items()})
                bpy.context.view_layer.update()
                tiles.append(render_tile(sc, cam, tmp))
            rows.append(np.concatenate(tiles, axis=1))
        save_sheet(rows, os.path.join(out_dir, f"p{seed}_{name}.png"))
        if "--hands" in argv:
            # close-up pada frame puncak (tengah masa tahan)
            peak = round(0.5 * (mm["full"] + mm["release"]) * gestures.FPS)
            rot, loc = frames[min(peak, n)]
            poser.apply(rot, loc)
            set_face(meshes, expr)
            bpy.context.view_layer.update()
            D, P = body.fk(rot, loc)
            side = mm.get("hand", "R")
            tiles = []
            old = (sc.render.resolution_x, sc.render.resolution_y)
            sc.render.resolution_x = sc.render.resolution_y = 420
            focus = {
                "G_Surprised": P["Head"] + Vector((0, 0, 0.08 * body.k)),
                "G_Think": P["Head"],
                "G_Scratch": P["Head"] + Vector((0, 0, 0.08 * body.k)),
                "G_Clap": 0.5 * (P["Hand.L"] + P["Hand.R"]),
                "G_Confused": P["Chest"],
                "G_Explain": P["Chest"] + Vector((0, -0.1, -0.15)),
            }.get(name, P[f"Hand.{side}"])
            scale = {"G_Surprised": 0.55, "G_Think": 0.45, "G_Scratch": 0.5, "G_Confused": 0.9, "G_Explain": 0.8, "G_Clap": 0.5}.get(name, 0.32)
            sx = 1.0 if side == "L" else -1.0
            for off in ((0, -1.5, 0.15), (sx * 1.1, -1.0, 0.25), (sx * 1.5, 0.2, 0.1), (-sx * 1.0, -1.1, 0.4)):
                cam = make_cam(sc, "close", focus, off, scale)
                tiles.append(render_tile(sc, cam, tmp))
                bpy.data.objects.remove(cam, do_unlink=True)
            save_sheet([np.concatenate(tiles, axis=1)], os.path.join(out_dir, f"p{seed}_{name}_close.png"))
            sc.render.resolution_x, sc.render.resolution_y = old
    if os.path.exists(tmp):
        os.remove(tmp)


if __name__ == "__main__":
    main()
