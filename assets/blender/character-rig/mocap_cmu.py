"""Pembaca klip mocap CMU (BVH) untuk retarget jalan, plus pencari satu siklus langkah yang bisa diulang (loop).

Sumber data: CMU Graphics Lab Motion Capture Database (mocap.cs.cmu.edu), konversi BVH oleh Bruce Hahne (cgspeed).
Lisensi CMU: "free for use in research and commercial projects worldwide" (lihat assets/animation/cmu/README.md).

Dipakai oleh analyze_cmu_walk.py (memilih siklus) dan retarget_walk.py (mode natural). Berjalan di dalam Blender.

Konvensi: BVH diimpor dengan forward = -Z dan up = Y, sehingga T-pose pada frame pertama menghadap -Y Blender dan sisi kiri
karakter di +X, sama dengan rangka target AGORA. Frame pertama BVH konversi cgspeed adalah T-pose; frame itu dipakai
sebagai pose diam sumber (bukan pose rotasi nol milik file).
"""

import math
import re

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

SCALE = 0.0564  # satuan CMU -> meter (skala impor BVH; perkiraan, rasio ke karakter dihitung dari panjang kaki)

# tulang target AGORA <- sendi BVH
BVH_MAP = {
    "Hips": "Hips", "Spine": "Spine", "Chest": "Spine1", "Neck": "Neck", "Head": "Head",
    "UpperArm.L": "LeftArm", "LowerArm.L": "LeftForeArm", "Hand.L": "LeftHand",
    "UpperArm.R": "RightArm", "LowerArm.R": "RightForeArm", "Hand.R": "RightHand",
    "UpperLeg.L": "LeftUpLeg", "LowerLeg.L": "LeftLeg", "Foot.L": "LeftFoot",
    "UpperLeg.R": "RightUpLeg", "LowerLeg.R": "RightLeg", "Foot.R": "RightFoot",
}
SRC_CHILD = {"LeftArm": "LeftForeArm", "LeftForeArm": "LeftHand", "RightArm": "RightForeArm", "RightForeArm": "RightHand"}
POS_JOINTS = [
    "Hips", "LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase",
    "LeftArm", "RightArm", "LeftForeArm", "RightForeArm", "LeftHand", "RightHand", "Neck", "Head",
]
FEATURE_JOINTS = [
    "LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase",
    "LeftForeArm", "RightForeArm", "LeftHand", "RightHand", "Head",
]


def frame_time(path):
    with open(path, encoding="utf8", errors="ignore") as f:
        for line in f:
            m = re.match(r"\s*Frame Time:\s*([0-9.eE+-]+)", line)
            if m:
                return float(m.group(1))
    raise RuntimeError(f"{path}: Frame Time tidak ditemukan")


def _quat(m):
    return m.to_3x3().normalized().to_quaternion()


def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


class MocapClip:
    """Seluruh frame sebuah BVH: rotasi dunia sendi yang dipetakan dan posisi dunia sendi penting."""

    def __init__(self, path):
        self.path = path
        self.fps = 1.0 / frame_time(path)
        if not hasattr(bpy.ops.import_anim, "bvh"):
            import addon_utils

            addon_utils.enable("io_anim_bvh")
        scene = bpy.context.scene
        before = set(bpy.data.objects)
        bpy.ops.import_anim.bvh(
            filepath=path, axis_forward="-Z", axis_up="Y", global_scale=SCALE, rotate_mode="NATIVE",
            use_fps_scale=False, update_scene_fps=False, update_scene_duration=False,
        )
        new = [o for o in bpy.data.objects if o not in before]
        arm = next(o for o in new if o.type == "ARMATURE")
        act = arm.animation_data.action
        f0, f1 = (int(round(x)) for x in act.frame_range)
        self.n = f1 - f0 + 1
        mw = arm.matrix_world
        self.rot = []
        self.pos = {nm: np.zeros((self.n, 3)) for nm in POS_JOINTS}
        for k in range(self.n):
            scene.frame_set(f0 + k)
            pb = arm.pose.bones
            self.rot.append({nm: _quat(mw @ pb[nm].matrix) for nm in BVH_MAP.values()})
            for nm in POS_JOINTS:
                self.pos[nm][k] = tuple(mw @ pb[nm].head)
        # Hapus dari scene agar tidak ikut diekspor bersama karakter.
        bpy.data.objects.remove(arm, do_unlink=True)
        if act.users == 0:
            bpy.data.actions.remove(act)
        self.leg_len = float(self.pos["Hips"][0, 2] - self.pos["LeftFoot"][0, 2])  # T-pose: kaki lurus
        self._heading()

    # ---------------------------------------------------------------- arah jalan
    def _heading(self, half=0.55):
        """Arah gerak badan (rad, tak terputus) dari perpindahan pinggul +-half detik; frame 0 (T-pose) dilewati.

        half sekitar setengah periode siklus (satu siklus ~1,1 detik): pinggul bergoyang ke samping sekali per siklus, jadi
        rata-rata selama satu siklus penuh meniadakan goyangan itu. Dengan jendela lebih pendek, arah ikut berosilasi dan
        putaran pinggul yang terukur membengkak (22 derajat, padahal sekitar 10)."""
        hp = self.pos["Hips"][:, :2]
        h = max(1, int(half * self.fps))
        ang = np.zeros(self.n)
        for i in range(1, self.n):
            a, b = max(1, i - h), min(self.n - 1, i + h)
            d = hp[b] - hp[a]
            ang[i] = math.atan2(d[1], d[0]) if np.hypot(*d) > 1e-6 else (ang[i - 1] if i > 1 else 0.0)
        ang[0] = ang[1]
        self.phi = np.unwrap(ang)

    def phi_at(self, f):
        f = min(max(f, 1.0), self.n - 1.0)
        i = min(int(math.floor(f)), self.n - 2)
        a = f - i
        return float(self.phi[i] * (1 - a) + self.phi[i + 1] * a)

    # ---------------------------------------------------------------- pose pada frame pecahan
    def quats_at(self, f):
        f = min(max(f, 1.0), self.n - 1.0)
        i = min(int(math.floor(f)), self.n - 2)
        a = f - i
        r0, r1 = self.rot[i], self.rot[i + 1]
        return {nm: r0[nm].slerp(r1[nm], a) for nm in r0}

    def hips_at(self, f):
        f = min(max(f, 1.0), self.n - 1.0)
        i = min(int(math.floor(f)), self.n - 2)
        a = f - i
        p = self.pos["Hips"]
        return Vector(tuple(p[i] * (1 - a) + p[i + 1] * a))

    # ---------------------------------------------------------------- pose diam (T-pose, frame 0)
    def rest(self):
        """(rotasi dunia diam per sendi BVH, posisi kepala sendi, posisi pinggul diam, tinggi pergelangan diam)."""
        rot = {nm: q.to_matrix() for nm, q in self.rot[0].items()}
        head = {nm: Vector(tuple(self.pos[nm][0])) for nm in POS_JOINTS}
        return rot, head, Vector(tuple(self.pos["Hips"][0])), float(self.pos["LeftFoot"][0, 2])

    # ---------------------------------------------------------------- fitur untuk mencari siklus
    def features(self):
        """Posisi sendi penting relatif pinggul dalam kerangka arah jalan (x = maju), dinormalkan panjang kaki."""
        hips = self.pos["Hips"]
        c, s = np.cos(-self.phi), np.sin(-self.phi)
        cols = []
        for nm in FEATURE_JOINTS:
            d = self.pos[nm] - hips
            cols += [c * d[:, 0] - s * d[:, 1], s * d[:, 0] + c * d[:, 1], d[:, 2]]
        cols.append(hips[:, 2] - hips[1, 2])
        return np.stack(cols, 1) / self.leg_len

    # ---------------------------------------------------------------- satu siklus yang bisa diulang
    def window(self, t0, length, n_out, fade, psi=-math.pi / 2):
        """Satu siklus langkah mulai frame t0 sepanjang `length` frame sumber, dibagi n_out frame, dibuat di tempat.

        Setiap frame: rotasi dunia sendi (dikembalikan ke arah hadap psi = -Y) dan posisi pinggul relatif frame t0.
        - Arah jalan diputar ke -Y per frame; sisa pergeseran arah sepanjang jendela dibuang secara linear.
        - Pergeseran pinggul dibuang secara linear (gerak maju konstan), sehingga telapak yang menapak bergerak mundur
          dengan kecepatan tetap, hanya naik-turun dan goyang samping alami yang tersisa.
        - `fade` frame terakhir di-crossfade ke pose sebelum jendela agar ujung bertemu pangkal (loop mulus).
        Kembalikan (daftar (dict sendi -> Matrix3, Vector pinggul), kecepatan jalan m/s)."""
        dphi = self.phi_at(t0 + length) - self.phi_at(t0)
        z0 = float(self.hips_at(t0).z - self.pos["Hips"][0, 2])  # tinggi pinggul jalan relatif T-pose (turun saat berjalan)

        def raw(f):
            """Rotasi dunia sendi dan posisi pinggul pada frame f, sudah diputar ke arah hadap psi."""
            ph = self.phi_at(f) - dphi * (f - t0) / length
            R = Matrix.Rotation(psi - ph, 3, "Z")
            q = self.quats_at(f)
            return {nm: R @ v.to_matrix() for nm, v in q.items()}, R @ (self.hips_at(f) - self.hips_at(t0))

        q_end = raw(t0 + length)[1]  # pergeseran pinggul satu siklus (maju + sedikit samping)

        def in_place(f):
            W, p = raw(f)
            return W, p - q_end * ((f - t0) / length)

        out = []
        for i in range(n_out):
            f = t0 + i * length / n_out
            W, p = in_place(f)
            if i >= n_out - fade:
                w = smoothstep((i - (n_out - fade) + 1) / (fade + 1))
                W2, p2 = in_place(f - length)
                W = {nm: W[nm].to_quaternion().slerp(W2[nm].to_quaternion(), w).to_matrix() for nm in W}
                p = p.lerp(p2, w)
            out.append((W, Vector((p.x, p.y, p.z + z0))))
        hp = self.pos["Hips"]
        speed = float(np.hypot(*(hp[int(round(t0 + length)), :2] - hp[int(round(t0)), :2]))) / (length / self.fps)
        return out, speed


def find_cycle(clip, min_period=0.7, max_period=1.7, guard=0.3):
    """Cari (t0, panjang) satu siklus langkah yang pose awal dan akhirnya paling mirip.

    Biaya = jarak pose + selisih kecepatan sendi + perubahan arah jalan selama jendela. Tepi klip (percepatan awal dan
    perlambatan akhir) dihindari lewat `guard` detik. Kembalikan dict hasil, atau None bila klip terlalu pendek."""
    F = clip.features()
    fps = clip.fps
    n = clip.n
    vel = np.zeros_like(F)
    vel[1:-1] = (F[2:] - F[:-2]) * fps / 2.0
    # periode dari autokorelasi maju-kaki-kiri
    li = FEATURE_JOINTS.index("LeftFoot") * 3
    sig = F[1:, li] - F[1:, li].mean()
    ac = np.correlate(sig, sig, "full")[len(sig) - 1:]
    lo, hi = int(min_period * fps), min(int(max_period * fps), len(sig) - 2)
    if hi <= lo + 2:
        return None
    period = lo + int(np.argmax(ac[lo:hi]))
    g = int(guard * fps)
    best = None
    for L in range(int(0.85 * period), int(1.15 * period) + 1):
        a, b = max(g, 2), n - 2 - L - g
        if b <= a:
            continue
        t = np.arange(a, b)
        d = F[t] - F[t + L]
        v = vel[t] - vel[t + L]
        dphi = np.abs(clip.phi[t + L] - clip.phi[t])
        cost = np.sqrt((d ** 2).mean(1)) + 0.1 * np.sqrt((v ** 2).mean(1)) + 1.0 * dphi
        k = int(np.argmin(cost))
        if best is None or cost[k] < best["cost"]:
            best = dict(t0=int(t[k]), length=int(L), cost=float(cost[k]), dphi=float(dphi[k]))
    if best is None:
        return None
    t0, L = best["t0"], best["length"]
    hp = clip.pos["Hips"]
    best["period"] = period
    best["duration"] = L / fps
    best["speed_mps"] = float(np.hypot(*(hp[t0 + L, :2] - hp[t0, :2])) / (L / fps))  # posisi sudah dalam meter (SCALE saat impor)
    best["dphi_deg"] = math.degrees(best["dphi"])
    # selisih rotasi sendi antara awal dan akhir jendela (derajat), setelah arah jalan disamakan
    errs = []
    for nm in set(BVH_MAP.values()):
        Ra = Matrix.Rotation(-math.pi / 2 - clip.phi[t0], 3, "Z") @ clip.rot[t0][nm].to_matrix()
        Rb = Matrix.Rotation(-math.pi / 2 - clip.phi[t0 + L], 3, "Z") @ clip.rot[t0 + L][nm].to_matrix()
        ang = Ra.to_quaternion().rotation_difference(Rb.to_quaternion()).angle
        errs.append(math.degrees(min(ang, 2 * math.pi - ang)))  # q dan -q sama: ambil sudut terpendek
    # ayunan lengan atas maju-mundur (puncak ke puncak, derajat) selama siklus: lengan "terkunci" bila terlalu kecil
    c, sn = np.cos(-clip.phi[t0:t0 + L + 1]), np.sin(-clip.phi[t0:t0 + L + 1])
    swing = {}
    for side in ("Left", "Right"):
        v = clip.pos[side + "ForeArm"][t0:t0 + L + 1] - clip.pos[side + "Arm"][t0:t0 + L + 1]
        fwd = c * v[:, 0] - sn * v[:, 1]
        swing[side] = float(np.degrees(np.ptp(np.arctan2(fwd, -v[:, 2]))))
    best["arm_swing_deg"] = float(np.mean(list(swing.values())))
    best["loop_err_mean_deg"] = float(np.mean(errs))
    best["loop_err_max_deg"] = float(np.max(errs))
    return best
