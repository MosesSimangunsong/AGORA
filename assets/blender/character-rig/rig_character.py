"""Memasang rangka (rig) humanoid dan animasi pada karakter statis AGORA.

Jalankan (dari folder repo):
  blender -b --factory-startup --python assets/blender/character-rig/rig_character.py -- <masuk.glb> <keluar.glb>

Hasil: GLB dengan rangka dan klip Idle, Walk, Talk, Listen, Think.
Landmark badan (pinggul, lutut, bahu, dst.) dibaca dari bentuk mesh, jadi skrip yang sama
dipakai untuk model mana pun yang berdiri dalam A-pose dan menghadap -Y (arah bawaan impor glTF).

Gerak jalan memakai IK dua-tulang yang dihitung sendiri: titik telapak yang menyentuh tanah
dibuat diam di dunia (tumit -> telapak rata -> ujung jari), sehingga kaki tidak meluncur.
Kecepatan jalan rancangan ditulis ke extras armature (agora_walk_speed) agar frontend
bisa menyamakan kecepatan gerak dengan langkah kaki.
"""

import json
import math
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

FPS = 30
SMOOTH_PASSES = 1  # penghalusan bobot lewat tetangga mesh; 0 membuat kulit dan baju berbobot identik
HEAD_MESHES = ("eyebrow", "eyelash", "low-poly", "teeth", "tongue", "short", "hair", "afro", "bob", "braid", "long0", "ponytail")
D2R = math.pi / 180.0


# ---------------------------------------------------------------- util umum
def smoothstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def minjerk(t):
    t = min(1.0, max(0.0, t))
    return t**3 * (10 - 15 * t + 6 * t * t)


def seg_dist(points, a, b):
    ab = b - a
    t = np.clip(((points - a) @ ab) / max(ab @ ab, 1e-9), 0.0, 1.0)
    closest = a + t[:, None] * ab
    return np.linalg.norm(points - closest, axis=1)


# ---------------------------------------------------------------- 1. impor dan landmark
def import_model(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    for o in bpy.data.objects:
        if o.type == "EMPTY":
            pass
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    # Buang objek kosong sisa hierarki (jika ada).
    for o in list(bpy.data.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    return [o for o in bpy.data.objects if o.type == "MESH"]


def world_vertices(obj):
    n = len(obj.data.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", co)
    return co.reshape(n, 3)


def is_head_mesh(obj):
    short = obj.name.split(".", 1)[-1].lower()
    return any(k in short for k in HEAD_MESHES)


def centroid(points, mask):
    sel = points[mask]
    return sel.mean(axis=0) if len(sel) else None


def find_landmarks(meshes):
    body_meshes = [m for m in meshes if not is_head_mesh(m) and "shoe" not in m.name.lower()]
    all_pts = np.vstack([world_vertices(m) for m in meshes])
    body_pts = np.vstack([world_vertices(m) for m in body_meshes])
    shoe_pts = np.vstack([world_vertices(m) for m in meshes if "shoe" in m.name.lower()] or [all_pts])

    z_feet, z_top = float(all_pts[:, 2].min()), float(all_pts[:, 2].max())
    H = z_top - z_feet

    # Selangkangan: z terendah (dari bawah ke atas) saat celah antar kaki menutup.
    crotch = z_feet + 0.45 * H
    for z in np.arange(z_feet + 0.2 * H, z_feet + 0.7 * H, 0.01):
        sl = body_pts[(body_pts[:, 2] > z) & (body_pts[:, 2] < z + 0.02)]
        if len(sl) and np.abs(sl[:, 0]).min() < 0.025:
            crotch = float(z)
            break
    hip_z = crotch + 0.07 * H / 1.75

    # Kaki dianggap tegak: x, y dari rata-rata titik kaki kiri di bawah selangkangan.
    leg = body_pts[(body_pts[:, 0] > 0.03) & (body_pts[:, 2] < crotch - 0.05) & (body_pts[:, 2] > z_feet + 0.12)]
    leg_x = float(leg[:, 0].mean())
    leg_y = float(leg[:, 1].mean())

    ankle_z = z_feet + 0.067 * H / 1.75
    knee_z = 0.5 * (hip_z + ankle_z) + 0.01
    heel_y = float(shoe_pts[:, 1].max())
    toe_y = float(shoe_pts[:, 1].min())

    # Bahu kiri (x>0): puncak siluet di sekitar x = 0.2 adalah ujung bahu; sendi sekitar 5 cm di bawahnya.
    k = H / 1.75
    top = body_pts[(body_pts[:, 0] > 0.15 * k) & (body_pts[:, 0] < 0.25 * k) & (body_pts[:, 2] > z_feet + 0.6 * H)]
    shoulder_z = float(top[:, 2].max()) - 0.05 * k
    torso = body_pts[(np.abs(body_pts[:, 0]) < 0.12) & (np.abs(body_pts[:, 2] - shoulder_z) < 0.08)]
    S = np.array([0.17 * k, float(torso[:, 1].mean()), shoulder_z])
    # Ujung tangan: titik-titik paling luar. Arah lengan = dari bahu ke pusat tangan.
    xmax = float(body_pts[:, 0].max())
    hand = body_pts[body_pts[:, 0] > xmax - 0.06 * k]
    HC = hand.mean(axis=0)
    d = (HC - S) / np.linalg.norm(HC - S)
    tip = HC + d * 0.05 * k
    total = float(np.linalg.norm(tip - S))
    W = tip - d * 0.17 * k
    E = S + (W - S) * 0.46

    neck_base_z = float(S[2] + 0.07 * k)
    head_base_z = float(neck_base_z + 0.08 * k)
    return dict(
        z_feet=z_feet, z_top=z_top, H=H, hip_z=hip_z, knee_z=knee_z, ankle_z=ankle_z,
        leg_x=leg_x, leg_y=leg_y, heel_y=heel_y, toe_y=toe_y,
        S=S, E=E, W=W, tip=tip, arm_dir=d, neck_base_z=neck_base_z, head_base_z=head_base_z,
        arm_len=total,
    )


# ---------------------------------------------------------------- 2. rangka
def build_armature(lm):
    arm_data = bpy.data.armatures.new("Armature")
    arm = bpy.data.objects.new("Rig", arm_data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones
    yc = lm["leg_y"]
    hip_z, neck_z, head_z = lm["hip_z"], lm["neck_base_z"], lm["head_base_z"]
    spine_mid = hip_z + 0.45 * (neck_z - hip_z)

    def add(name, head, tail, parent=None, connect=False):
        b = eb.new(name)
        b.head, b.tail = Vector(head), Vector(tail)
        b.align_roll((1, 0, 0))
        if parent:
            b.parent = eb[parent]
            b.use_connect = connect
        return b

    add("Hips", (0, yc, hip_z), (0, yc, hip_z + 0.10))
    add("Spine", (0, yc, hip_z + 0.10), (0, yc, spine_mid), "Hips", True)
    add("Chest", (0, yc, spine_mid), (0, yc, neck_z), "Spine", True)
    add("Neck", (0, yc, neck_z), (0, yc, head_z), "Chest", True)
    add("Head", (0, yc, head_z), (0, yc, lm["z_top"]), "Neck", True)

    for side, sx in (("L", 1.0), ("R", -1.0)):
        def mx(v):
            return Vector((v[0] * sx, v[1], v[2]))

        S, E, W = mx(lm["S"]), mx(lm["E"]), mx(lm["W"])
        tip = mx(lm["tip"])
        add(f"UpperArm.{side}", S, E, "Chest")
        add(f"LowerArm.{side}", E, W, f"UpperArm.{side}", True)
        add(f"Hand.{side}", W, tip, f"LowerArm.{side}", True)
        lx = lm["leg_x"] * sx
        hip = (lx, yc, hip_z)
        knee = (lx, yc, lm["knee_z"])
        ankle = (lx, yc, lm["ankle_z"])
        toe = (lx, lm["toe_y"] + 0.01, lm["ankle_z"] - 0.025)
        add(f"UpperLeg.{side}", hip, knee, "Hips")
        add(f"LowerLeg.{side}", knee, ankle, f"UpperLeg.{side}", True)
        add(f"Foot.{side}", ankle, toe, f"LowerLeg.{side}", True)
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in arm_data.bones:
        b.use_deform = True
    arm_data.display_type = "STICK"
    return arm


# ---------------------------------------------------------------- 3. bobot kulit
def skin_meshes(meshes, arm, lm):
    bones = {b.name: (np.array(b.head_local), np.array(b.tail_local)) for b in arm.data.bones}
    names = list(bones)
    hip_z = lm["hip_z"]
    head_z = lm["head_base_z"]
    for obj in meshes:
        pts = world_vertices(obj)
        n = len(pts)
        obj.parent = arm
        obj.matrix_parent_inverse = Matrix.Identity(4)
        mod = obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        for nm in names:
            obj.vertex_groups.new(name=nm)

        if is_head_mesh(obj):
            idx = list(range(n))
            obj.vertex_groups["Head"].add(idx, 1.0, "REPLACE")
            continue

        shoe = "shoe" in obj.name.lower()
        W = np.zeros((n, len(names)))
        for j, nm in enumerate(names):
            a, b = bones[nm]
            d = seg_dist(pts, a, b)
            p = 8.0 if shoe else 3.5
            w = 1.0 / (d + 0.02) ** p
            side = nm[-1] if nm.endswith((".L", ".R")) else None
            x = pts[:, 0]
            if side == "R":
                w = np.where(x > 0.03, 0.0, w)
            elif side == "L":
                w = np.where(x < -0.03, 0.0, w)
            z = pts[:, 2]
            if nm.startswith(("UpperLeg", "LowerLeg", "Foot")):
                gate = np.vectorize(lambda v: 1.0 - smoothstep(hip_z - 0.02, hip_z + 0.10, v))(z)
                w = w * gate
            if nm.startswith(("UpperArm", "LowerArm", "Hand")):
                gate = np.vectorize(lambda v: smoothstep(0.07, 0.17, abs(v)))(x)
                w = w * gate
            if shoe and not nm.startswith(("LowerLeg", "Foot")):
                w = w * 0.0
            if nm == "Head":
                w = w * np.vectorize(lambda v: smoothstep(head_z - 0.05, head_z + 0.03, v))(z)
            W[:, j] = w
        # Normalisasi, lalu haluskan lewat tetangga mesh agar tidak ada lonjakan bobot.
        W = W / np.maximum(W.sum(axis=1, keepdims=True), 1e-12)
        edges = np.empty(len(obj.data.edges) * 2, dtype=np.int32)
        obj.data.edges.foreach_get("vertices", edges)
        edges = edges.reshape(-1, 2)
        for _ in range(0 if shoe else SMOOTH_PASSES):
            acc = W.copy()
            cnt = np.ones((n, 1))
            np.add.at(acc, edges[:, 0], W[edges[:, 1]])
            np.add.at(acc, edges[:, 1], W[edges[:, 0]])
            np.add.at(cnt, edges[:, 0], 1)
            np.add.at(cnt, edges[:, 1], 1)
            W = acc / cnt
        # Simpan 4 bobot terbesar.
        order = np.argsort(-W, axis=1)[:, :4]
        for i in range(n):
            keep = order[i]
            tot = W[i, keep].sum()
            if tot <= 0:
                obj.vertex_groups["Hips"].add([i], 1.0, "REPLACE")
                continue
            for j in keep:
                if W[i, j] > 1e-4:
                    obj.vertex_groups[names[j]].add([i], float(W[i, j] / tot), "REPLACE")


# ---------------------------------------------------------------- 4. animasi
class Poser:
    """Menyetel pose lewat rotasi sumbu-dunia relatif terhadap induknya.

    Konvensi (tubuh menghadap -Y, kiri karakter = +X, atas = +Z):
      rx: pitch. Tulang yang menunjuk ke atas condong ke depan jika rx>0;
          tulang yang menggantung (lengan, kaki) berayun ke depan jika rx<0.
      ry: roll (miring ke samping). rz: yaw (rz>0 menoleh ke kiri).
    """

    def __init__(self, arm):
        self.arm = arm
        self.rest = {b.name: b.matrix_local.to_3x3() for b in arm.data.bones}
        self.dir = {b.name: (Vector(b.tail_local) - Vector(b.head_local)).normalized() for b in arm.data.bones}
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"

    def apply(self, rot, hips_loc=(0, 0, 0)):
        for pb in self.arm.pose.bones:
            e = rot.get(pb.name)
            m = e if isinstance(e, Matrix) else (Euler(e, "XYZ").to_matrix() if e else Matrix.Identity(3))
            r = self.rest[pb.name]
            pb.rotation_quaternion = (r.inverted() @ m @ r).to_quaternion()
        hp = self.arm.pose.bones["Hips"]
        hp.location = self.rest["Hips"].inverted() @ Vector(hips_loc)

    def key(self, frame):
        for pb in self.arm.pose.bones:
            pb.keyframe_insert("rotation_quaternion", frame=frame)
        self.arm.pose.bones["Hips"].keyframe_insert("location", frame=frame)


def euler_m(rx=0.0, ry=0.0, rz=0.0):
    return Euler((rx, ry, rz), "XYZ").to_matrix()


def align_matrix(rest_dir, target_dir):
    """Rotasi dunia terkecil yang memutar rest_dir ke target_dir."""
    return rest_dir.rotation_difference(Vector(target_dir).normalized()).to_matrix()


def leg_ik(L1, L2, a_f, drop):
    """IK dua-tulang di bidang sagital.

    a_f: pergeseran pergelangan ke depan dari pinggul; drop: jarak vertikal pinggul ke pergelangan.
    Mengembalikan (fleksi paha, fleksi lutut, sudut betis absolut), semuanya positif ke depan.
    """
    d = math.hypot(a_f, drop)
    d = min(d, (L1 + L2) * 0.9995)
    alpha = math.acos(max(-1, min(1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))))
    beta = math.atan2(a_f, drop)
    thigh = beta + alpha
    gamma = math.acos(max(-1, min(1, (L1 * L1 + L2 * L2 - d * d) / (2 * L1 * L2))))
    knee = math.pi - gamma
    return thigh, knee, thigh - knee


def gait_params(lm):
    L = lm["hip_z"] - lm["ankle_z"]
    step_len = 0.74 * L  # panjang langkah (tumit ke tumit kaki berlawanan)
    T = round(1.05 * FPS) / FPS  # selalu kelipatan frame agar loop pas
    v = 2 * step_len / T
    ah = lm["ankle_z"] - lm["z_feet"]
    ankle_y = lm["leg_y"]
    hb = lm["heel_y"] - ankle_y
    toe_ahead = ankle_y - lm["toe_y"]
    ba = 0.75 * toe_ahead
    return dict(L=L, T=T, v=v, ah=ah, hb=hb, ba=ba)


def foot_state(phi, g):
    """Posisi pergelangan (maju, tinggi dari tanah) dan pitch telapak (+ = ujung naik) untuk fase phi."""
    v, T, ah, hb, ba = g["v"], g["T"], g["ah"], g["hb"], g["ba"]
    stance = 0.6
    th_hs, th_to = 15 * D2R, -25 * D2R
    Hw = 0.3 * v * T - hb  # titik tumit tetap di dunia (relatif panggul pada t=0)
    if phi < stance:
        t = phi * T
        if phi < 0.08:
            k = phi / 0.08
            th = th_hs * (1 - smoothstep(0, 1, k))
            f = (Hw - v * t) + hb * math.cos(th) - ah * math.sin(th)
            z = ah * math.cos(th) + hb * math.sin(th)
        elif phi < 0.35:
            th = 0.0
            f = (Hw - v * t) + hb
            z = ah
        else:
            k = (phi - 0.35) / (stance - 0.35)
            th = th_to * smoothstep(0, 1, k)
            f = (Hw + hb + ba - v * t) - (ba * math.cos(th) + ah * math.sin(th))
            z = ah * math.cos(th) - ba * math.sin(th)
        return f, z, th
    s = (phi - stance) / (1 - stance)
    f0, z0, _ = foot_state(stance - 1e-9, g)
    f1, z1, _ = foot_state(0.0, g)
    e = minjerk(s)
    f = f0 + (f1 - f0) * e
    th = th_to + (th_hs - th_to) * smoothstep(0, 1, s)
    z = z0 + (z1 - z0) * e + 0.075 * math.sin(math.pi * s) ** 1.2
    return f, z, th


def periodic_smooth(values, passes):
    n = len(values)
    out = list(values)
    for _ in range(passes):
        out = [(out[i - 1] + 2 * out[i] + out[(i + 1) % n]) / 4 for i in range(n)]
    return out


def make_walk(poser, lm, g, n_frames):
    """Mengembalikan daftar (rot, hips_loc) per frame (frame n_frames = frame 0)."""
    L1 = lm["hip_z"] - lm["knee_z"]
    L2 = lm["knee_z"] - lm["ankle_z"]
    Lmax = 0.975 * (L1 + L2)
    stance_z_ground = lm["ankle_z"] - 0.0  # tinggi pergelangan saat berdiri dari z dunia (z_feet = lantai)
    floor_z = lm["z_feet"]

    # Tinggi panggul per frame: dibatasi jangkauan kaki yang menapak.
    pelvis_h = []
    for i in range(n_frames):
        phi = i / n_frames
        hs = []
        for ph in (phi, (phi + 0.5) % 1.0):
            f, z, _ = foot_state(ph, g)
            if ph < 0.6:
                hs.append(z + math.sqrt(max(Lmax**2 - f**2, 1e-6)))
        pelvis_h.append(min(hs) if hs else lm["hip_z"] - floor_z)
    pelvis_h = periodic_smooth(pelvis_h, 3)

    frames = []
    for i in range(n_frames + 1):
        idx = i % n_frames
        phi = idx / n_frames
        ph_l, ph_r = phi, (phi + 0.5) % 1.0
        h = pelvis_h[idx]
        rest_h = lm["hip_z"] - floor_z
        rot = {}
        yaw = -4.0 * D2R * math.cos(2 * math.pi * phi)
        roll = -2.5 * D2R * math.cos(2 * math.pi * (phi - 0.3))
        lean = 2.5 * D2R
        Dh = euler_m(lean, roll, yaw)
        rot["Hips"] = Dh
        rot["Spine"] = euler_m(-0.6 * lean, -0.6 * roll, 1.0 * 4.0 * D2R * math.cos(2 * math.pi * phi) * 1.0)
        rot["Chest"] = euler_m(-0.4 * lean, -0.4 * roll, 0.7 * 4.0 * D2R * math.cos(2 * math.pi * phi))
        rot["Neck"] = euler_m(-0.3 * lean, 0.0, 0.0)
        rot["Head"] = euler_m(-0.3 * lean, 0.0, -0.7 * 4.0 * D2R * math.cos(2 * math.pi * phi) + 0.0)
        for side, ph in (("L", ph_l), ("R", ph_r)):
            f, zf, th = foot_state(ph, g)
            drop = h - zf
            thigh, knee, shin = leg_ik(L1, L2, f, drop)
            # Rotasi dunia yang diinginkan, lalu hilangkan pengaruh rotasi panggul (Dh) pada kaki.
            rot[f"UpperLeg.{side}"] = Dh.inverted() @ euler_m(-thigh, 0, 0)
            rot[f"LowerLeg.{side}"] = euler_m(knee, 0, 0)
            rot[f"Foot.{side}"] = euler_m(-(th - shin), 0, 0)
        # Lengan: gantung santai + ayun berlawanan kaki.
        for side, ph in (("L", ph_l), ("R", ph_r)):
            swing = -16.0 * D2R * math.cos(2 * math.pi * ph) * (1 if side == "L" else 1)
            elbow = (14 + 10 * (0.5 - 0.5 * math.cos(2 * math.pi * ph + math.pi))) * D2R
            rot[f"UpperArm.{side}"] = euler_m(-swing, 0, 0) @ hang_matrix(poser, side)
            rot[f"LowerArm.{side}"] = euler_m(-(elbow - 0.0 * swing), 0, 0)
            rot[f"Hand.{side}"] = euler_m(-6 * D2R, 0, 0)
        frames.append((rot, (0.0, 0.0, h - rest_h)))
    return frames


def hang_matrix(poser, side):
    """Menurunkan lengan dari A-pose ke posisi menggantung santai."""
    rest = poser.dir[f"UpperArm.{side}"]
    sx = 1.0 if side == "L" else -1.0
    target = Vector((sx * math.sin(7 * D2R), -0.07, -math.cos(7 * D2R)))
    return align_matrix(rest, target)


def make_idle(poser, lm, n):
    out = []
    for i in range(n + 1):
        t = (i % n) / n
        w = 2 * math.pi * t
        rot = {}
        breathe = 0.5 - 0.5 * math.cos(w)
        rot["Hips"] = euler_m(0.0, 1.2 * D2R * math.sin(w), 0.8 * D2R * math.sin(w))
        rot["Spine"] = euler_m(0.6 * D2R * breathe, -0.8 * D2R * math.sin(w), -0.5 * D2R * math.sin(w))
        rot["Chest"] = euler_m(1.6 * D2R * breathe, 0.0, 0.0)
        rot["Neck"] = euler_m(-0.6 * D2R * breathe, 0.0, 1.0 * D2R * math.sin(w))
        rot["Head"] = euler_m(0.8 * D2R * math.sin(2 * w), 0.0, 1.8 * D2R * math.sin(w))
        for side in ("L", "R"):
            sgn = 1 if side == "L" else -1
            rot[f"UpperArm.{side}"] = euler_m(-(1.0 * D2R) * math.sin(w + (0 if side == "L" else 1.2)), 0, 0) @ hang_matrix(poser, side)
            rot[f"LowerArm.{side}"] = euler_m(-(10 + 2 * breathe) * D2R, 0, 0)
            rot[f"Hand.{side}"] = euler_m(-5 * D2R, 0, 0)
            rot[f"UpperLeg.{side}"] = Matrix.Identity(3)
        out.append((rot, (0.0, 0.0, 0.004 * breathe)))
    return out


def arm_raise(poser, side, forward, out_angle):
    """Lengan atas diangkat ke depan (forward, rad) dan sedikit ke luar (out_angle, rad)."""
    sgn = 1 if side == "L" else -1
    return euler_m(-forward, 0, 0) @ euler_m(0, -sgn * out_angle, 0) @ hang_matrix(poser, side)


def make_talk(poser, lm, n):
    """Bicara: gestur tangan bergantian, kepala mengangguk kecil, badan sedikit bergoyang."""
    out = []
    for i in range(n + 1):
        t = (i % n) / n
        w = 2 * math.pi * t
        rot = {}
        sway = math.sin(w)
        rot["Hips"] = euler_m(0.0, 1.5 * D2R * sway, 1.2 * D2R * math.sin(w + 1.0))
        rot["Spine"] = euler_m(1.0 * D2R, -1.0 * D2R * sway, 2.0 * D2R * math.sin(w + 0.5))
        rot["Chest"] = euler_m(1.5 * D2R + 1.0 * D2R * math.sin(2 * w), 0.0, 2.0 * D2R * math.sin(w))
        rot["Neck"] = euler_m(1.0 * D2R * math.sin(3 * w), 0.0, 0.0)
        rot["Head"] = euler_m(2.5 * D2R * math.sin(3 * w) - 1.0 * D2R, 0.0, 4.0 * D2R * math.sin(w + 0.8))
        # Lengan kanan aktif (gestur besar), kiri kecil.
        gR = 0.5 - 0.5 * math.cos(2 * w)
        gL = 0.5 - 0.5 * math.cos(2 * w + math.pi * 0.9)
        pulse_r = max(0.0, math.sin(2 * w - 0.6)) ** 2
        pulse_l = max(0.0, math.sin(2 * w + 2.0)) ** 2
        rot["UpperArm.R"] = arm_raise(poser, "R", (18 + 30 * gR) * D2R, (4 + 8 * pulse_r) * D2R)
        rot["LowerArm.R"] = euler_m(-(62 + 22 * pulse_r - 12 * gR) * D2R, 0, 0)
        rot["Hand.R"] = euler_m(-(8 + 14 * pulse_r) * D2R, 0, 18 * D2R * math.sin(2 * w))
        rot["UpperArm.L"] = arm_raise(poser, "L", (6 + 14 * gL) * D2R, 3 * D2R)
        rot["LowerArm.L"] = euler_m(-(28 + 26 * pulse_l) * D2R, 0, 0)
        rot["Hand.L"] = euler_m(-6 * D2R, 0, 0)
        out.append((rot, (0.0, 0.0, 0.003 * math.sin(2 * w))))
    return out


def make_listen(poser, lm, n):
    """Mendengarkan: tegak, kepala mengangguk pelan, sesekali miring; satu tangan di depan badan."""
    out = []
    for i in range(n + 1):
        t = (i % n) / n
        w = 2 * math.pi * t
        rot = {}
        breathe = 0.5 - 0.5 * math.cos(2 * w)
        nod = max(0.0, math.sin(2 * w - 0.4)) ** 3
        rot["Hips"] = euler_m(0.0, 1.0 * D2R * math.sin(w), 0.5 * D2R * math.sin(w))
        rot["Spine"] = euler_m(0.8 * D2R * breathe, 0, 0)
        rot["Chest"] = euler_m(1.4 * D2R * breathe, 0, 0)
        rot["Neck"] = euler_m(2.0 * D2R * nod, 0, 0)
        rot["Head"] = euler_m(4.0 * D2R * nod - 1.0 * D2R, 3.0 * D2R * math.sin(w), 2.0 * D2R * math.sin(w))
        rot["UpperArm.R"] = arm_raise(poser, "R", 14 * D2R, 2 * D2R)
        rot["LowerArm.R"] = euler_m(-62 * D2R, 0, 0)
        rot["Hand.R"] = euler_m(-8 * D2R, 0, 0)
        rot["UpperArm.L"] = arm_raise(poser, "L", 10 * D2R, 2 * D2R)
        rot["LowerArm.L"] = euler_m(-(52 + 3 * breathe) * D2R, 0, 0)
        rot["Hand.L"] = euler_m(-6 * D2R, 0, 0)
        out.append((rot, (0.0, 0.0, 0.004 * breathe)))
    return out


def make_think(poser, lm, n):
    """Berpikir: tangan kanan ke dagu, kepala sedikit menunduk dan miring."""
    out = []
    for i in range(n + 1):
        t = (i % n) / n
        w = 2 * math.pi * t
        rot = {}
        breathe = 0.5 - 0.5 * math.cos(w)
        rot["Hips"] = euler_m(0.0, 1.5 * D2R * math.sin(w), 0.0)
        rot["Spine"] = euler_m(1.0 * D2R, 0, 0)
        rot["Chest"] = euler_m(1.5 * D2R * breathe + 1.0 * D2R, 0, 0)
        rot["Neck"] = euler_m(4.0 * D2R, 0, 0)
        rot["Head"] = euler_m(3.0 * D2R + 1.0 * D2R * math.sin(w), -4.0 * D2R, 5.0 * D2R)
        rot["UpperArm.R"] = arm_raise(poser, "R", 50 * D2R, -36 * D2R)
        # Lengan bawah menekuk ke atas lalu miring ke tengah supaya tangan sampai di dagu.
        rot["LowerArm.R"] = euler_m(0, 50 * D2R, 0) @ euler_m(-(100 + 3 * math.sin(w)) * D2R, 0, 0)
        rot["Hand.R"] = euler_m(-10 * D2R, 0, 0)
        rot["UpperArm.L"] = arm_raise(poser, "L", 14 * D2R, 2 * D2R)
        rot["LowerArm.L"] = euler_m(-(70) * D2R, 0, 0)
        rot["Hand.L"] = euler_m(-6 * D2R, 0, 0)
        out.append((rot, (0.0, 0.0, 0.003 * breathe)))
    return out


def bake_clip(arm, poser, name, frames):
    act = bpy.data.actions.new(name)
    arm.animation_data_create()
    arm.animation_data.action = act
    for i, (rot, loc) in enumerate(frames):
        poser.apply(rot, loc)
        poser.key(i)
    # Interpolasi linear antar sampel padat 30 fps sudah cukup halus; Bezier bisa overshoot di loop.
    for fc in act.layers[0].strips[0].channelbags[0].fcurves if hasattr(act, "layers") and act.layers else act.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    track = arm.animation_data.nla_tracks.new()
    track.name = name
    strip = track.strips.new(name, 0, act)
    strip.name = name
    arm.animation_data.action = None
    return act


# ---------------------------------------------------------------- 5. ekspor
def main():
    src, dst = sys.argv[sys.argv.index("--") + 1 :][:2]
    meshes = import_model(src)
    lm = find_landmarks(meshes)
    arm = build_armature(lm)
    skin_meshes(meshes, arm, lm)
    g = gait_params(lm)
    print("LANDMARK", {k: (np.round(v, 3).tolist() if isinstance(v, (np.ndarray, Vector)) else round(v, 3)) for k, v in lm.items()})
    print("GAIT", {k: round(v, 3) for k, v in g.items()})

    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    poser = Poser(arm)
    n_walk = round(g["T"] * FPS)
    bake_clip(arm, poser, "Walk", make_walk(poser, lm, g, n_walk))
    bake_clip(arm, poser, "Idle", make_idle(poser, lm, 4 * FPS))
    bake_clip(arm, poser, "Talk", make_talk(poser, lm, round(3.2 * FPS)))
    bake_clip(arm, poser, "Listen", make_listen(poser, lm, 4 * FPS))
    bake_clip(arm, poser, "Think", make_think(poser, lm, 4 * FPS))
    poser.apply({})
    bpy.ops.object.mode_set(mode="OBJECT")

    arm["agora_walk_speed"] = float(g["v"])
    arm["agora_walk_cycle"] = float(g["T"])
    arm["agora_height"] = float(lm["H"])

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=dst,
        export_format="GLB",
        export_yup=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_def_bones=False,
        export_skins=True,
        export_extras=True,
        export_image_format="WEBP",
        export_apply=False,
        export_morph=False,
    )
    print("OK", dst)


main()
