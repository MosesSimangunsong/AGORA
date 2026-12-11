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
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anatomy  # noqa: E402
import expressive  # noqa: E402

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
def build_armature(lm, hands=None, face=None):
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
    if hands and face:
        # MS-1: bahu (klavikula), jari, dan mata untuk gestur dan ekspresi
        expressive.add_bones(arm, lm, hands, face)
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in arm_data.bones:
        b.use_deform = True
    arm_data.display_type = "STICK"
    return arm


# ---------------------------------------------------------------- 3. bobot kulit
def skin_meshes(meshes, arm, lm, face=None):
    bones = {b.name: (np.array(b.head_local), np.array(b.tail_local)) for b in arm.data.bones}
    all_names = list(bones)
    # Jari dan mata dibobot belakangan (expressive.skin_extras) dari bagian Hand/Head; bobot dasar tidak memakainya.
    names = [nm for nm in all_names if not expressive.is_extra(nm)]
    shoulder_z = float(lm["S"][2])
    hip_z = lm["hip_z"]
    head_z = lm["head_base_z"]
    head_y = float(bones["Head"][0][1])
    for obj in meshes:
        pts = world_vertices(obj)
        # Batas kepala-leher: bidang miring. Di belakang = pangkal tengkorak (head_z); di depan wajah = bawah dagu,
        # supaya seluruh wajah (pipi, bibir, dagu) ikut Head bersama gigi, lidah, mata, dan alis yang kaku.
        neck_cut = np.full(len(pts), head_z)
        if face is not None:
            chin = np.asarray(face["chin"], dtype=float)
            front = np.vectorize(lambda v: smoothstep(head_y, float(chin[1]) + 0.02, v))(pts[:, 1])
            neck_cut = head_z + (min(head_z, float(chin[2]) - 0.015) - head_z) * front
        n = len(pts)
        obj.parent = arm
        obj.matrix_parent_inverse = Matrix.Identity(4)
        mod = obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm
        for nm in all_names:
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
            rel = z - neck_cut
            if nm == "Head":
                w = w * np.vectorize(lambda v: smoothstep(-0.05, 0.03, v))(rel)
            else:
                # Wajah dan tengkorak hanya ikut Head. Tanpa ini dahi, pipi, dan bibir ikut tertarik Neck/Chest (jarak ke
                # tulang leher dekat), sehingga saat kepala menengadah kulit tertinggal: menutupi alis dan bola mata yang
                # kaku pada kepala, dan bibir bergeser dari gigi.
                w = w * np.vectorize(lambda v: 1.0 - smoothstep(-0.03, 0.04, v))(rel)
            if nm.startswith("Shoulder"):
                # klavikula: hanya bahu atas dan pangkal leher samping, bukan perut atau lengan
                w = 0.75 * w * np.vectorize(lambda v: smoothstep(shoulder_z - 0.16, shoulder_z - 0.05, v))(z)
                w = w * np.vectorize(lambda v: smoothstep(0.03, 0.07, abs(v)))(x)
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


def bump(t, t0, t1, rise):
    """Pulsa halus: naik 0->1 mulai t0, turun 1->0 mulai t1 (lama naik/turun = rise)."""
    return smoothstep(t0, t0 + rise, t) - smoothstep(t1, t1 + rise, t)


# ------------------------------------------------------------ gaya jalan per karakter
def make_style(seed, kind="walk"):
    """Parameter gaya gerak. Seed (nomor karakter) membuat tiap orang punya cara jalan sendiri.

    kind 'walk': jalan biasa, bertujuan. kind 'stroll': santai, langkah pendek, lebih banyak goyang.
    """
    import random

    rnd = random.Random(seed * 7919 + (17 if kind == "stroll" else 3))

    def vary(lo, hi):
        return lo + (hi - lo) * rnd.random()

    if kind == "walk":
        return dict(
            T=round(vary(0.98, 1.08) * FPS) / FPS,
            step=vary(0.80, 0.88),  # panjang langkah relatif terhadap panjang kaki
            arm_swing=vary(16, 25) * D2R,
            elbow=vary(9, 17) * D2R,
            elbow_gain=vary(8, 15) * D2R,
            hip_yaw=vary(4.0, 6.0) * D2R,
            chest_yaw=vary(6.5, 9.5) * D2R,
            roll=vary(2.2, 3.6) * D2R,
            sway=vary(0.016, 0.028),
            lean=vary(1.5, 4.0) * D2R,
            head_up=vary(-1.0, 1.0) * D2R,
            width=vary(0.78, 0.9),
            lift=vary(0.07, 0.095),
            shoulder_roll=vary(1.0, 2.2) * D2R,
        )
    return dict(
        T=round(vary(1.18, 1.30) * FPS) / FPS,
        step=vary(0.66, 0.74),
        arm_swing=vary(8, 14) * D2R,
        elbow=vary(8, 15) * D2R,
        elbow_gain=vary(4, 9) * D2R,
        hip_yaw=vary(3.0, 5.0) * D2R,
        chest_yaw=vary(4.0, 6.5) * D2R,
        roll=vary(2.8, 4.2) * D2R,
        sway=vary(0.024, 0.036),
        lean=vary(-1.0, 1.5) * D2R,
        head_up=vary(0.0, 2.5) * D2R,
        width=vary(0.84, 0.95),
        lift=vary(0.055, 0.075),
        shoulder_roll=vary(1.2, 2.6) * D2R,
    )


# ------------------------------------------------------------ IK kaki 3D
class LegIK:
    """IK dua-tulang untuk kedua kaki dalam 3D. Telapak ditentukan di dunia (posisi, pitch, yaw), sehingga
    kaki tetap menapak walau pinggul bergeser ke samping, berputar, atau naik-turun."""

    def __init__(self, lm, poser):
        self.lx, self.yc = lm["leg_x"], lm["leg_y"]
        self.hip_z, self.knee_z, self.ankle_z = lm["hip_z"], lm["knee_z"], lm["ankle_z"]
        self.floor = lm["z_feet"]
        self.L1 = self.hip_z - self.knee_z
        self.L2 = self.knee_z - self.ankle_z
        self.H0 = Vector((0.0, self.yc, self.hip_z))
        self.dir_up = poser.dir["UpperLeg.L"]
        self.dir_low = poser.dir["LowerLeg.L"]
        self.ah = self.ankle_z - self.floor  # tinggi pergelangan saat telapak rata di lantai

    def joint(self, side, t, Dh):
        sx = 1.0 if side == "L" else -1.0
        Jr = Vector((sx * self.lx, self.yc, self.hip_z))
        return self.H0 + Vector(t) + Dh @ (Jr - self.H0)

    def ankle_rest(self, side, width=1.0):
        sx = 1.0 if side == "L" else -1.0
        return Vector((sx * self.lx * width, self.yc, self.floor + self.ah))

    def min_height(self, side, t_xy, Dh, A, ratio):
        """Tinggi (translasi z pinggul) agar kaki sisi ini tidak terentang melebihi ratio * panjang kaki."""
        J = self.joint(side, (t_xy[0], t_xy[1], 0.0), Dh)
        dxy2 = (A.x - J.x) ** 2 + (A.y - J.y) ** 2
        reach = (ratio * (self.L1 + self.L2)) ** 2
        dz = math.sqrt(max(reach - dxy2, 1e-6))
        return (A.z + dz) - J.z

    def pose(self, rot, side, t, Dh, A, th, yaw=0.0):
        """Mengisi rot[UpperLeg/LowerLeg/Foot.<side>] agar pergelangan sampai di A dan telapak berpitch th (+ ujung naik)."""
        sx = 1.0 if side == "L" else -1.0
        J = self.joint(side, t, Dh)
        d = A - J
        D = d.length
        D = min(max(D, abs(self.L1 - self.L2) + 1e-4), (self.L1 + self.L2) * 0.9995)
        dh = d.normalized()
        A2 = J + dh * D
        cos_a = (self.L1 ** 2 + D ** 2 - self.L2 ** 2) / (2 * self.L1 * D)
        alpha = math.acos(max(-1.0, min(1.0, cos_a)))
        pole = Vector((sx * 0.12, -1.0, 0.0))  # lutut menghadap ke depan, sedikit ke luar
        perp = pole - dh * pole.dot(dh)
        perp.normalize()
        K = J + (dh * math.cos(alpha) + perp * math.sin(alpha)) * self.L1
        u1 = (K - J).normalized()
        u2 = (A2 - K).normalized()
        m_up = align_matrix(self.dir_up, u1)
        m_low = align_matrix(self.dir_low, u2)
        m_foot = euler_m(0, 0, yaw) @ euler_m(-th, 0, 0)
        rot[f"UpperLeg.{side}"] = Dh.inverted() @ m_up
        rot[f"LowerLeg.{side}"] = m_up.inverted() @ m_low
        rot[f"Foot.{side}"] = m_low.inverted() @ m_foot
        return A2


def hang_matrix(poser, side):
    """Menurunkan lengan dari A-pose ke posisi menggantung santai."""
    rest = poser.dir[f"UpperArm.{side}"]
    sx = 1.0 if side == "L" else -1.0
    target = Vector((sx * math.sin(7 * D2R), -0.07, -math.cos(7 * D2R)))
    return align_matrix(rest, target)


def arm_raise(poser, side, forward, out_angle):
    """Lengan atas diangkat ke depan (forward, rad) dan sedikit ke luar (out_angle, rad)."""
    sgn = 1 if side == "L" else -1
    return euler_m(-forward, 0, 0) @ euler_m(0, -sgn * out_angle, 0) @ hang_matrix(poser, side)


# ------------------------------------------------------------ kaki di tempat (berdiri)
def plant_feet(ik, frames, shift_amp=0.0, shift_cycles=1.0, shift_phase=0.0, roll_gain=1.0, ratio=0.997, toe_out=6.0):
    """Mengganti kaki dan tinggi pinggul pada klip berdiri: telapak menapak di lantai (tidak melayang atau meluncur),
    pinggul boleh bergeser ke samping (perpindahan tumpuan). frames: daftar (rot, hips_loc) yang kakinya belum diatur."""
    out = []
    n = len(frames) - 1
    feet = {s: ik.ankle_rest(s, 1.0) for s in ("L", "R")}
    yaw = toe_out * D2R
    for i, (rot, loc) in enumerate(frames):
        rot = dict(rot)
        w = 2 * math.pi * (i % n) / n
        s = shift_amp * math.sin(shift_cycles * w + shift_phase)  # + = pinggul bergeser ke kiri karakter
        Dh = rot.get("Hips", Matrix.Identity(3))
        if not isinstance(Dh, Matrix):
            Dh = Euler(Dh, "XYZ").to_matrix()
        if shift_amp:
            # pinggul miring turun di sisi yang tidak menopang (kontrapos), dada dan kepala menyeimbangkan
            lean = roll_gain * (s / max(shift_amp, 1e-6)) * 2.2 * D2R * (shift_amp / 0.03)
            Dh = euler_m(0, -lean, 0) @ Dh
            rot["Spine"] = euler_m(0, 0.55 * lean, 0) @ (rot["Spine"] if isinstance(rot.get("Spine"), Matrix) else Matrix.Identity(3))
            rot["Chest"] = euler_m(0, 0.45 * lean, 0) @ (rot["Chest"] if isinstance(rot.get("Chest"), Matrix) else Matrix.Identity(3))
            rot["Head"] = euler_m(0, 0.35 * lean, 0) @ (rot["Head"] if isinstance(rot.get("Head"), Matrix) else Matrix.Identity(3))
        rot["Hips"] = Dh
        # Tinggi pinggul ditentukan kaki penumpu (paling dekat ke tegak): dua kaki ditimbang lalu diambil yang membatasi.
        t_xy = (s, 0.0)
        tz = min(ik.min_height("L", t_xy, Dh, feet["L"], ratio), ik.min_height("R", t_xy, Dh, feet["R"], ratio))
        tz = max(tz, -0.09)
        # sedikit napas/getar vertikal dari klip asal
        tz += loc[2]
        t = (s, 0.0, tz)
        ik.pose(rot, "L", t, Dh, feet["L"], 0.0, yaw)
        ik.pose(rot, "R", t, Dh, feet["R"], 0.0, -yaw)
        out.append((rot, t))
    return out


# ------------------------------------------------------------ jalan
def gait_params(lm, style):
    L = lm["hip_z"] - lm["ankle_z"]
    step_len = style["step"] * L  # panjang langkah (tumit ke tumit kaki berlawanan)
    T = style["T"]
    v = 2 * step_len / T
    ah = lm["ankle_z"] - lm["z_feet"]
    ankle_y = lm["leg_y"]
    hb = lm["heel_y"] - ankle_y
    toe_ahead = ankle_y - lm["toe_y"]
    ba = 0.75 * toe_ahead
    return dict(L=L, T=T, v=v, ah=ah, hb=hb, ba=ba, lift=style["lift"])


def foot_state(phi, g):
    """Posisi pergelangan (maju, tinggi dari tanah) dan pitch telapak (+ = ujung naik) untuk fase phi."""
    v, T, ah, hb, ba = g["v"], g["T"], g["ah"], g["hb"], g["ba"]
    stance = 0.6
    th_hs, th_to = 18 * D2R, -28 * D2R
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
    # Kaki terangkat paling tinggi di awal-tengah ayun (lutut mendahului), lalu turun lembut ke tumit.
    z = z0 + (z1 - z0) * e + g["lift"] * math.sin(math.pi * min(1.0, s ** 0.85)) ** 1.3
    return f, z, th


def periodic_smooth(values, passes):
    n = len(values)
    out = list(values)
    for _ in range(passes):
        out = [(out[i - 1] + 2 * out[i] + out[(i + 1) % n]) / 4 for i in range(n)]
    return out


def make_walk(poser, ik, lm, g, n_frames, style):
    """Daftar (rot, hips_loc) per frame (frame n_frames = frame 0). Pinggul bergoyang, bahu berputar melawan
    pinggul, lengan mengayun, kepala tetap stabil. Kaki memakai IK 3D sehingga telapak tidak meluncur."""
    ratio = 0.975
    floor = lm["z_feet"]
    two_pi = 2 * math.pi
    sway_amp = style["sway"]

    def sway_at(phi):
        return sway_amp * math.cos(two_pi * (phi - 0.3))  # + = ke kiri; maksimum saat kaki kiri menumpu

    def hips_dh(phi):
        yaw = -style["hip_yaw"] * math.cos(two_pi * phi)
        roll = -style["roll"] * math.cos(two_pi * (phi - 0.3))
        return euler_m(style["lean"], roll, yaw), yaw, roll

    # Tinggi pinggul per frame dibatasi jangkauan kaki yang menapak, lalu dihaluskan (bobot naik turun lembut).
    heights = []
    for i in range(n_frames):
        phi = i / n_frames
        Dh, _, _ = hips_dh(phi)
        reqs = []
        for side, ph in (("L", phi), ("R", (phi + 0.5) % 1.0)):
            f, zf, th = foot_state(ph, g)
            if ph < 0.6:
                A = Vector(((1 if side == "L" else -1) * ik.lx * style["width"], ik.yc - f, floor + zf))
                reqs.append(ik.min_height(side, (sway_at(phi), 0.0), Dh, A, ratio))
        heights.append(min(reqs) if reqs else 0.0)
    heights = periodic_smooth(heights, 3)

    frames = []
    for i in range(n_frames + 1):
        idx = i % n_frames
        phi = idx / n_frames
        Dh, yaw, roll = hips_dh(phi)
        sw = sway_at(phi)
        t = (sw, 0.0, heights[idx])
        rot = {"Hips": Dh}
        # Badan atas: memutar melawan pinggul (kontra-rotasi), kepala menstabilkan pandangan ke depan.
        cyaw = style["chest_yaw"] * math.cos(two_pi * phi)
        spine_yaw = 0.55 * cyaw
        chest_yaw = 0.45 * cyaw
        spine_roll = -0.55 * roll
        chest_roll = -0.30 * roll + style["shoulder_roll"] * math.cos(two_pi * (phi - 0.3))
        rot["Spine"] = euler_m(-0.6 * style["lean"], spine_roll, spine_yaw)
        rot["Chest"] = euler_m(-0.4 * style["lean"], chest_roll, chest_yaw)
        net_yaw = yaw + spine_yaw + chest_yaw
        net_roll = roll + spine_roll + chest_roll
        rot["Neck"] = euler_m(-0.3 * style["lean"] + 0.5 * style["head_up"], -0.35 * net_roll, -0.35 * net_yaw)
        # kepala menstabilkan; sedikit ayun anggukan mengikuti langkah (naik turun pinggul)
        bob = 1.2 * D2R * math.cos(two_pi * 2 * (phi - 0.05))
        rot["Head"] = euler_m(-0.3 * style["lean"] + 0.5 * style["head_up"] + bob, -0.5 * net_roll, -0.55 * net_yaw)
        for side, ph in (("L", phi), ("R", (phi + 0.5) % 1.0)):
            sx = 1 if side == "L" else -1
            f, zf, th = foot_state(ph, g)
            A = Vector((sx * ik.lx * style["width"], ik.yc - f, floor + zf))
            ik.pose(rot, side, t, Dh, A, th, sx * 5 * D2R)
            # Lengan: ayun berlawanan dengan kaki sisi yang sama. Siku menekuk lebih banyak saat lengan di depan.
            c = math.cos(two_pi * ph)  # +1 saat kaki sisi ini paling depan -> lengan paling belakang
            lag = math.cos(two_pi * ph - 0.35)  # tangan sedikit tertinggal dari lengan atas
            swing = -style["arm_swing"] * c
            fwd = -lag  # +1 = lengan paling depan
            elbow = style["elbow"] + style["elbow_gain"] * (0.5 + 0.5 * fwd)
            out_angle = 2.0 * D2R
            rot[f"UpperArm.{side}"] = euler_m(-swing, 0, 0) @ euler_m(0, -sx * out_angle, 0) @ hang_matrix(poser, side)
            rot[f"LowerArm.{side}"] = euler_m(-elbow, 0, 0)
            rot[f"Hand.{side}"] = euler_m(-6 * D2R - 6 * D2R * fwd, 0, sx * 4 * D2R * lag)
        frames.append((rot, t))
    return frames


def make_turn_step(poser, ik, lm, n_frames):
    """Melangkah di tempat sambil berputar: kaki bergantian terangkat, badan bergeser ke kaki penumpu."""
    floor = lm["z_feet"]
    two_pi = 2 * math.pi
    ratio = 0.992
    sway_amp = 0.022
    lift = 0.07
    frames = []
    raw = []
    for i in range(n_frames):
        phi = i / n_frames
        sw = sway_amp * math.cos(two_pi * (phi - 0.25))
        roll = -2.5 * D2R * math.cos(two_pi * (phi - 0.25))
        Dh = euler_m(1.0 * D2R, roll, 0)
        heights = []
        for side, ph in (("L", phi), ("R", (phi + 0.5) % 1.0)):
            z = lift * (math.sin(math.pi * (ph / 0.5)) ** 1.4 if ph < 0.5 else 0.0)
            sx = 1 if side == "L" else -1
            A = Vector((sx * ik.lx * 0.95, ik.yc, floor + ik.ah + z))
            if ph >= 0.5:
                heights.append(ik.min_height(side, (sw, 0.0), Dh, A, ratio))
        raw.append(min(heights))
    raw = periodic_smooth(raw, 2)
    for i in range(n_frames + 1):
        idx = i % n_frames
        phi = idx / n_frames
        sw = sway_amp * math.cos(two_pi * (phi - 0.25))
        roll = -2.5 * D2R * math.cos(two_pi * (phi - 0.25))
        Dh = euler_m(1.0 * D2R, roll, 0)
        t = (sw, 0.0, raw[idx])
        rot = {"Hips": Dh}
        rot["Spine"] = euler_m(0, -0.5 * roll, 0)
        rot["Chest"] = euler_m(0, -0.3 * roll, 0)
        rot["Neck"] = euler_m(0, 0, 0)
        rot["Head"] = euler_m(0, -0.4 * roll, 0)
        for side, ph in (("L", phi), ("R", (phi + 0.5) % 1.0)):
            sx = 1 if side == "L" else -1
            z = lift * (math.sin(math.pi * (ph / 0.5)) ** 1.4 if ph < 0.5 else 0.0)
            A = Vector((sx * ik.lx * 0.95, ik.yc, floor + ik.ah + z))
            th = 10 * D2R * (math.sin(math.pi * (ph / 0.5)) if ph < 0.5 else 0.0)
            ik.pose(rot, side, t, Dh, A, -th, sx * 6 * D2R)
            swing = 5 * D2R * math.cos(two_pi * ph)
            rot[f"UpperArm.{side}"] = euler_m(swing, 0, 0) @ hang_matrix(poser, side)
            rot[f"LowerArm.{side}"] = euler_m(-14 * D2R, 0, 0)
            rot[f"Hand.{side}"] = euler_m(-6 * D2R, 0, 0)
        frames.append((rot, t))
    return frames


# ------------------------------------------------------------ berdiri, bicara, mendengar, berpikir
def make_idle(poser, lm, n):
    """Berdiri santai: napas, goyang halus, sesekali menoleh sekilas (kepala lalu badan menyusul)."""
    out = []
    for i in range(n + 1):
        t = (i % n) / n
        w = 2 * math.pi * t
        rot = {}
        breathe = 0.5 - 0.5 * math.cos(w)
        glance = 14 * D2R * bump(t, 0.22, 0.52, 0.12) - 10 * D2R * bump(t, 0.70, 0.84, 0.08)
        look_down = 3 * D2R * bump(t, 0.24, 0.50, 0.12)
        rot["Hips"] = euler_m(0.0, 1.0 * D2R * math.sin(w), 0.8 * D2R * math.sin(w) + 0.15 * glance)
        rot["Spine"] = euler_m(0.6 * D2R * breathe, -0.8 * D2R * math.sin(w), -0.5 * D2R * math.sin(w) + 0.2 * glance)
        rot["Chest"] = euler_m(1.6 * D2R * breathe, 0.0, 0.25 * glance)
        rot["Neck"] = euler_m(-0.6 * D2R * breathe + look_down * 0.4, 0.0, 0.3 * glance)
        rot["Head"] = euler_m(0.8 * D2R * math.sin(2 * w) + look_down * 0.6, 0.0, 1.0 * D2R * math.sin(w) + 0.45 * glance)
        for side in ("L", "R"):
            sgn = 1 if side == "L" else -1
            drift = math.sin(w + (0 if side == "L" else 1.2))
            rot[f"UpperArm.{side}"] = euler_m(-(1.4 * D2R) * drift, 0, 0) @ hang_matrix(poser, side)
            rot[f"LowerArm.{side}"] = euler_m(-(10 + 2 * breathe + 1.5 * drift) * D2R, 0, 0)
            rot[f"Hand.{side}"] = euler_m(-5 * D2R, 0, sgn * 2 * D2R * drift)
        out.append((rot, (0.0, 0.0, 0.004 * breathe)))
    return out


def make_idle_shift(poser, lm, n):
    """Berdiri sambil memindahkan tumpuan dari satu kaki ke kaki lain; satu tangan pelan ke depan perut."""
    out = []
    for i in range(n + 1):
        t = (i % n) / n
        w = 2 * math.pi * t
        rot = {}
        breathe = 0.5 - 0.5 * math.cos(2 * w)
        head_turn = 8 * D2R * math.sin(w - 0.6)
        rot["Hips"] = euler_m(0.5 * D2R, 0.0, 1.5 * D2R * math.sin(w + 0.4))
        rot["Spine"] = euler_m(0.5 * D2R * breathe, 0, -0.8 * D2R * math.sin(w + 0.4))
        rot["Chest"] = euler_m(1.4 * D2R * breathe, 0, -0.5 * D2R * math.sin(w + 0.4))
        rot["Neck"] = euler_m(-0.3 * D2R, 0.0, 0.4 * head_turn)
        rot["Head"] = euler_m(1.0 * D2R * math.sin(w), -2.0 * D2R * math.sin(w), 0.6 * head_turn)
        hold = 0.5 - 0.5 * math.cos(w)  # satu tangan terangkat sedikit ke depan perut di separuh siklus
        rot["UpperArm.R"] = arm_raise(poser, "R", (5 + 10 * hold) * D2R, 3 * D2R)
        rot["LowerArm.R"] = euler_m(-(16 + 38 * hold) * D2R, 0, 0)
        rot["Hand.R"] = euler_m(-6 * D2R, 0, 0)
        rot["UpperArm.L"] = euler_m(-(1.2 * D2R) * math.sin(w + 1), 0, 0) @ hang_matrix(poser, "L")
        rot["LowerArm.L"] = euler_m(-(11 + 2 * breathe) * D2R, 0, 0)
        rot["Hand.L"] = euler_m(-5 * D2R, 0, 0)
        out.append((rot, (0.0, 0.0, 0.004 * breathe)))
    return out


def make_look_around(poser, lm, n):
    """Berdiri dan memandang sekeliling: menoleh ke kiri, tahan, ke kanan, tahan, kembali ke depan."""
    out = []
    for i in range(n + 1):
        t = (i % n) / n
        rot = {}
        left = bump(t, 0.10, 0.34, 0.12)
        right = bump(t, 0.46, 0.72, 0.12)
        yaw = 1.0 * left - 0.9 * right  # +kiri
        breathe = 0.5 - 0.5 * math.cos(2 * math.pi * t * 2)
        rot["Hips"] = euler_m(0.0, 0.6 * D2R * math.sin(2 * math.pi * t), 5 * D2R * yaw)
        rot["Spine"] = euler_m(0.4 * D2R * breathe, 0, 7 * D2R * yaw)
        rot["Chest"] = euler_m(1.2 * D2R * breathe, 0, 9 * D2R * yaw)
        rot["Neck"] = euler_m(0.0, 0.0, 18 * D2R * yaw)
        rot["Head"] = euler_m(-1.5 * D2R * abs(yaw), 0, 24 * D2R * yaw)
        for side in ("L", "R"):
            rot[f"UpperArm.{side}"] = euler_m(-0.8 * D2R * math.sin(2 * math.pi * t + (0 if side == "L" else 1)), 0, 0) @ hang_matrix(poser, side)
            rot[f"LowerArm.{side}"] = euler_m(-(10 + 1.5 * breathe) * D2R, 0, 0)
            rot[f"Hand.{side}"] = euler_m(-5 * D2R, 0, 0)
        out.append((rot, (0.0, 0.0, 0.004 * breathe)))
    return out


def make_talk(poser, lm, n, variant=1):
    """Bicara: gestur tangan, kepala mengangguk kecil, badan sedikit bergoyang.
    variant 1: tangan kanan aktif. variant 2: kedua tangan terbuka bergantian dengan penekanan."""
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
        if variant == 1:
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
        else:
            # Kedua tangan terbuka ke depan, bergantian menekankan kata.
            a = 0.5 - 0.5 * math.cos(2 * w)
            b = 0.5 - 0.5 * math.cos(2 * w + math.pi)
            ps = max(0.0, math.sin(2 * w)) ** 2
            pb = max(0.0, math.sin(2 * w + math.pi)) ** 2
            rot["UpperArm.R"] = arm_raise(poser, "R", (14 + 24 * a) * D2R, (10 + 12 * ps) * D2R)
            rot["LowerArm.R"] = euler_m(-(70 + 14 * ps - 14 * a) * D2R, 0, 0)
            rot["Hand.R"] = euler_m(-(10 + 12 * ps) * D2R, 0, 22 * D2R * math.sin(2 * w + 0.5))
            rot["UpperArm.L"] = arm_raise(poser, "L", (14 + 24 * b) * D2R, (10 + 12 * pb) * D2R)
            rot["LowerArm.L"] = euler_m(-(70 + 14 * pb - 14 * b) * D2R, 0, 0)
            rot["Hand.L"] = euler_m(-(10 + 12 * pb) * D2R, 0, -22 * D2R * math.sin(2 * w + 2.0))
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


# ---------------------------------------------------------------- 5. pemeriksaan dan pratinjau
def foot_report(arm, poser, ik, name, frames, side="L"):
    """Mengukur: (a) seberapa jauh pergelangan meleset dari target IK, (b) telapak yang menapak bergeser di dunia.
    Dipakai hanya untuk log; angka kecil berarti kaki tidak meluncur."""
    bone = arm.pose.bones[f"Foot.{side}"]
    zs, ys, xs = [], [], []
    for i, (rot, loc) in enumerate(frames):
        poser.apply(rot, loc)
        bpy.context.view_layer.update()
        head = arm.matrix_world @ bone.head
        zs.append(head.z - ik.floor)
        ys.append(head.y)
        xs.append(head.x)
    return dict(min_ankle_h=min(zs), max_ankle_h=max(zs), y_range=max(ys) - min(ys), x_range=max(xs) - min(xs))


def preview_clips(arm, out_dir, tag):
    """Render tiap klip (sisi dan depan, 8 frame) dengan Workbench, lalu susun jadi satu gambar per klip."""
    import numpy as np

    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 260, 430
    sc.render.film_transparent = False
    shading = sc.display.shading
    shading.light = "STUDIO"
    shading.color_type = "TEXTURE"
    shading.show_shadows = False
    sc.world = sc.world or bpy.data.worlds.new("W")
    sc.world.color = (0.82, 0.86, 0.9)
    H = arm["agora_height"]
    cams = {}
    for nm, loc, rot in (("side", (4, 0, H * 0.52), (math.radians(90), 0, math.radians(90))),
                         ("front", (0, -4, H * 0.52), (math.radians(90), 0, 0))):
        cam = bpy.data.objects.new("cam_" + nm, bpy.data.cameras.new("cam_" + nm))
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = H * 1.18
        cam.location = loc
        cam.rotation_euler = rot
        sc.collection.objects.link(cam)
        cams[nm] = cam
    for track in arm.animation_data.nla_tracks:
        track.mute = True
    tmp = os.path.join(out_dir, "_tmp.png")
    for track in list(arm.animation_data.nla_tracks):
        clip = track.name
        act = track.strips[0].action
        arm.animation_data.action = act
        n = int(act.frame_range[1] - act.frame_range[0])
        picks = [int(round(k * n / 8)) for k in range(8)]
        rows = []
        for nm in ("side", "front"):
            sc.camera = cams[nm]
            tiles = []
            for fr in picks:
                sc.frame_set(fr)
                sc.render.filepath = tmp
                bpy.ops.render.render(write_still=True)
                img = bpy.data.images.load(tmp, check_existing=False)
                w, h = img.size
                px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
                tiles.append(px)
                bpy.data.images.remove(img)
            rows.append(np.concatenate(tiles, axis=1))
        sheet = np.concatenate(rows, axis=0)
        out = bpy.data.images.new(f"sheet_{clip}", sheet.shape[1], sheet.shape[0])
        out.pixels = sheet.reshape(-1).tolist()
        path = os.path.join(out_dir, f"{tag}_{clip}.png")
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
        print("pratinjau:", path)
    arm.animation_data.action = None
    for track in arm.animation_data.nla_tracks:
        track.mute = False
    if os.path.exists(tmp):
        os.remove(tmp)


# ---------------------------------------------------------------- 6. ekspor
def arg_value(flag, default=None):
    argv = sys.argv[sys.argv.index("--") + 1 :]
    if flag in argv and argv.index(flag) + 1 < len(argv):
        return argv[argv.index(flag) + 1]
    return default


def prepare(src):
    """Impor model statis, hitung landmark, pasang rangka lengkap (termasuk bahu, jari, mata), bobot kulit, dan
    shape key wajah. Dipakai main() dan skrip pemeriksaan (gesture_lab.py)."""
    meshes = import_model(src)
    lm = find_landmarks(meshes)
    body = next(m for m in meshes if m.name.split(".", 1)[-1].lower() == "body")
    hands = {side: anatomy.hand_landmarks(body, lm, side) for side in ("L", "R")}
    face = anatomy.face_landmarks(meshes)
    arm = build_armature(lm, hands, face)
    skin_meshes(meshes, arm, lm, face)
    expressive.skin_extras(meshes, arm, lm, hands, face)
    print("MOUTH_SLIT faces dihapus:", expressive.open_mouth_slit(meshes, face))
    expressive.face_keys(meshes, face, lm)
    return meshes, lm, arm, hands, face


def main():
    src, dst = sys.argv[sys.argv.index("--") + 1 :][:2]
    # Seed gaya gerak: nomor karakter dari nama folder (.../personN/...), atau --seed.
    import re

    m = re.search(r"person(\d+)", src.replace("\\", "/"))
    seed = int(arg_value("--seed", m.group(1) if m else 1))
    meshes, lm, arm, hands, face = prepare(src)
    st_walk = make_style(seed, "walk")
    st_stroll = make_style(seed, "stroll")
    g_walk = gait_params(lm, st_walk)
    g_stroll = gait_params(lm, st_stroll)
    print("LANDMARK", {k: (np.round(v, 3).tolist() if isinstance(v, (np.ndarray, Vector)) else round(v, 3)) for k, v in lm.items()})
    print("GAIT walk", {k: round(v, 3) for k, v in g_walk.items()})
    print("GAIT stroll", {k: round(v, 3) for k, v in g_stroll.items()})

    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    poser = Poser(arm)
    ik = LegIK(lm, poser)
    clips = [
        ("Walk", make_walk(poser, ik, lm, g_walk, round(g_walk["T"] * FPS), st_walk)),
        ("Stroll", make_walk(poser, ik, lm, g_stroll, round(g_stroll["T"] * FPS), st_stroll)),
        ("TurnStep", make_turn_step(poser, ik, lm, round(0.9 * FPS))),
        ("Idle", plant_feet(ik, make_idle(poser, lm, 4 * FPS), shift_amp=0.004, shift_cycles=1.0)),
        ("IdleShift", plant_feet(ik, make_idle_shift(poser, lm, 6 * FPS), shift_amp=0.03, shift_cycles=1.0, shift_phase=0.0)),
        ("LookAround", plant_feet(ik, make_look_around(poser, lm, 6 * FPS), shift_amp=0.006, shift_cycles=1.0)),
        ("Talk", plant_feet(ik, make_talk(poser, lm, round(3.2 * FPS), 1), shift_amp=0.012, shift_cycles=1.0, shift_phase=0.8)),
        ("Talk2", plant_feet(ik, make_talk(poser, lm, round(3.6 * FPS), 2), shift_amp=0.014, shift_cycles=1.0, shift_phase=2.0)),
        ("Listen", plant_feet(ik, make_listen(poser, lm, 4 * FPS), shift_amp=0.012, shift_cycles=1.0, shift_phase=1.5)),
        ("Think", plant_feet(ik, make_think(poser, lm, 4 * FPS), shift_amp=0.008, shift_cycles=1.0)),
    ]
    walk_speed, walk_cycle = float(g_walk["v"]), float(g_walk["T"])
    stroll_speed, stroll_cycle = float(g_stroll["v"]), float(g_stroll["T"])
    walk_src = arg_value("--walk-src")
    walk_mocap = arg_value("--walk-mocap")
    if walk_mocap:
        # Jalan dari rekaman manusia (CMU mocap, BVH), mode natural: gerak disalin apa adanya, foot locking + IK tetap.
        # Tiap karakter memakai siklus berbeda dari walk-set.json (berdasarkan nomor karakter) agar kerumunan tidak seragam.
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from retarget_walk import retarget

        ws = json.load(open(walk_mocap, encoding="utf8"))
        base = os.path.dirname(os.path.abspath(walk_mocap))

        def pick(items, k):
            e = items[k % len(items)]
            return dict(path=os.path.join(base, e["file"]), t0=e["t0"], length=e["length"]), e["name"]

        wm, wname = pick(ws["walk"], seed)
        sm, sname = pick(ws["stroll"], seed // 2)
        walk_frames, info = retarget(None, None, arm, poser, lm, arm_raise, ik, FPS, mocap=wm, contact_tol=0.015)
        print("RETARGET Walk", wname, info)
        stroll_frames, sinfo = retarget(None, None, arm, poser, lm, arm_raise, ik, FPS, mocap=sm, contact_tol=0.015)
        print("RETARGET Stroll", sname, sinfo)
        clips = [c for c in clips if c[0] not in ("Walk", "Stroll")] + [("Walk", walk_frames), ("Stroll", stroll_frames)]
        walk_speed, walk_cycle = float(info["speed"]), float(info["duration"])
        stroll_speed, stroll_cycle = float(sinfo["speed"]), float(sinfo["duration"])
        arm["agora_walk_clip"], arm["agora_stroll_clip"] = wname, sname
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="POSE")
    elif walk_src:
        # Jalan dari animasi Quaternius (retarget), bukan rumus. Stroll dibuang: frontend memutar Walk lebih pelan.
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from retarget_walk import retarget

        # Walk: langkah sedikit lebih pendek dari sumber kartun. Stroll: langkah lebih pendek, irama lebih lambat, ayun
        # lengan lebih kecil (orang yang berjalan santai memperpendek langkah, bukan hanya melambat).
        walk_frames, info = retarget(walk_src, "Walk", arm, poser, lm, arm_raise, ik, FPS, stride=0.85, stretch=0.93)
        print("RETARGET Walk", info)
        stroll_frames, sinfo = retarget(walk_src, "Walk", arm, poser, lm, arm_raise, ik, FPS, stride=0.7, arm_gain=0.65, stretch=1.12)
        print("RETARGET Stroll", sinfo)
        clips = [c for c in clips if c[0] not in ("Walk", "Stroll")] + [("Walk", walk_frames), ("Stroll", stroll_frames)]
        walk_speed, walk_cycle = float(info["speed"]), float(info["duration"])  # duration sudah memuat stretch
        stroll_speed, stroll_cycle = float(sinfo["speed"]), float(sinfo["duration"])
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="POSE")
    # MS-1: jari tidak lagi lurus kaku di klip lama (jalan: genggaman sedikit lebih rapat), lalu klip gestur
    # ekspresif (lihat gestures.py) ditambahkan beserta metadata sinkronisasi wajah.
    import expressive as ex
    import gestures

    body = ex.Body(arm, lm, hands, face, meshes)
    for name, frames in clips:
        pose = "walk" if name in ("Walk", "Stroll", "TurnStep") else "relaxed"
        for rot, _loc in frames:
            for side in ("L", "R"):
                ex.pose_hand(body, rot, side, pose)
    if "--no-gestures" not in sys.argv:
        g_clips, g_meta = gestures.build_all(body, poser, sys.modules[__name__], ik, seed)
        clips += g_clips
        arm["agora_gestures"] = json.dumps(g_meta)
        print("GESTURES", json.dumps(g_meta["_style"]), [n for n, _ in g_clips])
    arm["agora_expressions"] = json.dumps(ex.EXPRESSIONS)
    arm["agora_face_keys"] = json.dumps(list(ex.FACE_KEYS))
    for name, frames in clips:
        bake_clip(arm, poser, name, frames)
    poser.apply({})
    bpy.ops.object.mode_set(mode="OBJECT")

    arm["agora_walk_speed"] = walk_speed
    arm["agora_walk_cycle"] = walk_cycle
    arm["agora_stroll_speed"] = stroll_speed
    arm["agora_stroll_cycle"] = stroll_cycle
    arm["agora_height"] = float(lm["H"])

    if "--check" in sys.argv:
        bpy.ops.object.mode_set(mode="POSE")
        for name, frames in clips:
            r = foot_report(arm, poser, ik, name, frames)
            print("CEK", name, {k: round(v, 4) for k, v in r.items()})
        poser.apply({})
        bpy.ops.object.mode_set(mode="OBJECT")
    preview_dir = arg_value("--preview")
    if preview_dir:
        preview_clips(arm, preview_dir, f"p{seed}")

    blend_out = arg_value("--save-blend")
    if blend_out:
        # sumber .blend (rangka, bobot, shape key wajah, semua klip sebagai NLA track) untuk dibuka/diubah di Blender
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(blend_out), compress=True)
        print("BLEND", blend_out)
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
        # shape key wajah (ekspresi) ikut diekspor; normal morph dibuang dan akses sparse agar ukuran file kecil
        export_morph=True,
        export_morph_normal=False,
        export_try_sparse_sk=True,
        export_morph_animation=False,
    )
    print("OK", dst)


if __name__ == "__main__" and "--no-main" not in sys.argv:
    main()
