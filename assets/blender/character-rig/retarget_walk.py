"""Memindahkan (retarget) klip jalan dari rangka Quaternius ke rangka MPFB AGORA.

Dipakai oleh rig_character.py lewat opsi --walk-src <file.gltf|glb>. Sumber: karakter Quaternius
"Ultimate Animated Character Pack" (CC0) yang punya klip `Walk` (lihat README di folder ini).

Cara kerja per frame:
  1. Rotasi dunia tiap tulang sumber dibandingkan dengan pose diamnya: D = pose * diam^-1.
  2. Tulang target yang sepadan diberi rotasi dunia yang sama. Kaki dan badan memakai D langsung (pose diam keduanya
     sama-sama berdiri tegak); lengan dikoreksi dulu karena pose diam sumber dan target berbeda (T-pose vs A-pose).
  3. Diubah ke format Poser (rotasi relatif induk, sumbu dunia): M = D_induk^-1 * D.
  4. Gerak pinggul diskalakan dengan rasio tinggi pinggul, lalu pinggul digeser naik/turun per frame agar telapak
     terendah tepat di lantai (tidak melayang, tidak menembus).
"""

import math

import bpy
from mathutils import Matrix, Quaternion, Vector

# target (rangka MPFB AGORA) <- sumber (Quaternius)
BONE_MAP = {
    "Hips": "Hips", "Spine": "Abdomen", "Chest": "Torso", "Neck": "Neck", "Head": "Head",
    "UpperArm.L": "UpperArm.L", "LowerArm.L": "LowerArm.L", "Hand.L": "Fist.L",
    "UpperArm.R": "UpperArm.R", "LowerArm.R": "LowerArm.R", "Hand.R": "Fist.R",
    "UpperLeg.L": "UpperLeg.L", "LowerLeg.L": "LowerLeg.L", "Foot.L": "Foot.L",
    "UpperLeg.R": "UpperLeg.R", "LowerLeg.R": "LowerLeg.R", "Foot.R": "Foot.R",
}
PARENT = {
    "Hips": None, "Spine": "Hips", "Chest": "Spine", "Neck": "Chest", "Head": "Neck",
    "UpperArm.L": "Chest", "LowerArm.L": "UpperArm.L", "Hand.L": "LowerArm.L",
    "UpperArm.R": "Chest", "LowerArm.R": "UpperArm.R", "Hand.R": "LowerArm.R",
    "UpperLeg.L": "Hips", "LowerLeg.L": "UpperLeg.L", "Foot.L": "LowerLeg.L",
    "UpperLeg.R": "Hips", "LowerLeg.R": "UpperLeg.R", "Foot.R": "LowerLeg.R",
}
# Arah tulang sumber diukur dari kepala tulang ke kepala tulang anaknya (ujung tulang hasil impor glTF hanya tebakan).
SWING_GAIN = 0.75  # besar ayunan lengan relatif terhadap sumber
ELBOW_MIN_DEG, ELBOW_MAX_DEG = 12.0, 35.0  # tekuk siku saat lengan paling belakang / paling depan
WRIST_MIN_DEG, WRIST_MAX_DEG = 3.0, 14.0  # tekuk pergelangan ke depan
ELBOW_LAG, WRIST_LAG = 0.05, 0.10  # keterlambatan siku dan pergelangan (bagian dari satu siklus): lengan terasa lentur
ARC_OUT_DEG = 5.0  # lengan sedikit keluar saat di belakang, masuk saat di depan
STEP_WIDTH_GAIN = 0.55  # posisi samping telapak relatif sumber (mengurangi kesan mengangkang)
BOB_GAIN = 0.75  # sisa naik-turun pinggul relatif pendulum kaki lurus
STANCE_REACH = 0.995  # kaki penumpu hampir lurus (lutut sekitar 10 derajat)
CONTACT_TOL = 0.012  # pergelangan <= 1,2 cm di atas tinggi berdiri dianggap telapak menapak
PELVIS_YAW_DEG = 5.0  # putaran pinggul ke tiap sisi (manusia: sekitar 4-5 derajat)
CHEST_YAW_GAIN = 0.6  # putaran dada relatif sumber kartun (berlawanan dengan pinggul)
# Tulang yang geraknya diperkecil oleh `stride` (lengan dibentuk terpisah).
STRIDE_BONES = ("Hips", "Spine", "Chest", "UpperLeg.L", "LowerLeg.L", "Foot.L", "UpperLeg.R", "LowerLeg.R", "Foot.R")
SRC_CHILD = {"UpperArm.L": "LowerArm.L", "LowerArm.L": "Fist.L", "UpperArm.R": "LowerArm.R", "LowerArm.R": "Fist.R"}


def rot_only(m):
    """Matriks rotasi 3x3 tanpa skala (armature hasil impor glTF sering berskala)."""
    return m.to_quaternion().to_matrix()


def rotation_between(a, b):
    return a.normalized().rotation_difference(b.normalized()).to_matrix()


def import_source(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    src = next(o for o in new if o.type == "ARMATURE")
    floor = min((o.matrix_world @ Vector(c)).z for o in new if o.type == "MESH" for c in o.bound_box)
    for o in new:
        if o is not src:
            bpy.data.objects.remove(o, do_unlink=True)
    return src, floor


def find_action(name):
    for act in bpy.data.actions:
        if act.name == name or act.name.split("_")[0] == name or act.name.startswith(name + "_"):
            return act
    raise RuntimeError(f"klip {name} tidak ada; tersedia: {[a.name for a in bpy.data.actions]}")


def yaw_of(m):
    x = m @ Vector((1.0, 0.0, 0.0))
    return math.atan2(x.y, x.x)


def correlation(a, b):
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) or 1e-9
    return num / den


def retarget(path, clip, arm, poser, lm, arm_raise, ik, fps=30, stride=1.0, arm_gain=1.0, stretch=1.0, mocap=None,
             contact_tol=None):
    """Pindahkan klip `clip` dari sumber ke rangka target.

    arm_raise: fungsi pose lengan dari rig_character.py. ik: LegIK dari rig_character.py (foot locking).
    stride: besar gerak kaki, pinggul, dan badan relatif sumber (1 = sama). Manusia yang berjalan pelan memperpendek
            langkah, bukan hanya melambatkan irama; memutar satu klip lebih pelan terlihat seperti gerak lambat.
    arm_gain: besar ayunan lengan relatif SWING_GAIN. stretch: perlambatan irama (1,12 = siklus 12% lebih lama).
    mocap: dict(path=file .bvh, t0=frame awal, length=jumlah frame satu siklus) -> MODE NATURAL: sumbernya rekaman manusia
           (CMU), jadi koreksi khusus kartun dimatikan (lengan, putaran pinggul/dada, lebar langkah, tinggi pinggul) dan
           gerak disalin apa adanya. Foot locking dan IK tetap dipakai, kontak lantai dihitung dari tumit dan ujung kaki.
           Dalam mode ini `path` dan `clip` diabaikan.
    Kembalikan (frames, info). frames: daftar (rot, hips_loc) untuk bake_clip; info: kecepatan, cek kaki, koordinasi.
    """
    natural = mocap is not None
    scene = bpy.context.scene
    mode = bpy.context.object.mode if bpy.context.object else "OBJECT"
    if mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bone_map, src_child = BONE_MAP, SRC_CHILD
    if natural:
        import mocap_cmu as mc

        bone_map, src_child = mc.BVH_MAP, mc.SRC_CHILD
        mclip = mc.MocapClip(mocap["path"])
        rest_rot, src_head, hips0, ankle0 = mclip.rest()
        src_rest = {s: rest_rot[s] for s in set(bone_map.values())}
        duration = mocap["length"] / mclip.fps
        n = max(2, round(duration * stretch * fps))
        window, src_mps = mclip.window(mocap["t0"], mocap["length"], n, max(3, round(0.15 * n)))
        # Rasio ukuran: panjang kaki target (pinggul ke pergelangan) dibagi panjang kaki sumber pada T-pose.
        ratio = (lm["hip_z"] - lm["ankle_z"]) / max(hips0.z - ankle0, 1e-6)
        src = act = None
    else:
        src, src_floor = import_source(path)
        act = find_action(clip)
        src.animation_data_create()
        for tr in src.animation_data.nla_tracks:
            tr.mute = True
        src.animation_data.action = act
        scene_fps = scene.render.fps / scene.render.fps_base
        f0, f1 = act.frame_range
        duration = (f1 - f0) / scene_fps
        n = max(2, round(duration * stretch * fps))

        mw = src.matrix_world
        sb = src.data.bones
        src_rest = {s: rot_only(mw @ sb[s].matrix_local) for s in set(BONE_MAP.values())}
        src_head = {b.name: mw @ b.head_local for b in sb}
        hips0 = src_head["Hips"]
        ratio = (lm["hip_z"] - lm["z_feet"]) / max(hips0.z - src_floor, 1e-6)

    # Koreksi lengan: putar arah diam target ke arah diam sumber.
    align = {t: Matrix.Identity(3) for t in bone_map}
    for t, s in bone_map.items():
        if s in src_child:
            src_dir = src_head[src_child[s]] - src_head[s]
            align[t] = rotation_between(poser.dir[t], src_dir)
    for side in ("L", "R"):
        align[f"Hand.{side}"] = align[f"LowerArm.{side}"]

    samples = []
    if natural:
        for W, hp in window:
            D = {t: W[s] @ src_rest[s].inverted() @ align[t] for t, s in bone_map.items()}
            samples.append((D, hips0 + hp))
    else:
        for i in range(n):
            frame = f0 + i * duration / n * scene_fps
            scene.frame_set(int(math.floor(frame)), subframe=frame - math.floor(frame))
            pb = src.pose.bones
            D = {t: rot_only(mw @ pb[s].matrix) @ src_rest[s].inverted() @ align[t] for t, s in bone_map.items()}
            samples.append((D, mw @ pb["Hips"].head))

    # Lengan: badan Quaternius lebar (kartun), jadi arah lengannya tidak bisa disalin apa adanya ke badan manusia
    # (siku membuka, tangan ke pinggul). Dari sumber hanya diambil dua angka per frame: sudut ayun lengan atas
    # maju-mundur (relatif rata-ratanya) dan sudut tekuk siku. Keduanya diterapkan pada pose lengan menggantung
    # milik rig ini (arm_raise), dan siku selalu menekuk ke depan.
    # Siku sumber (kartun) menekuk hampir tetap sepanjang langkah sehingga lengan tampak terkunci. Siku, pergelangan,
    # dan lengkung ayunan karena itu dibentuk ulang dari sudut ayun: siku menekuk lebih banyak saat lengan di depan,
    # lengan bawah dan tangan tertinggal sedikit (lentur), dan lengan sedikit masuk ke badan saat di depan.
    n = len(samples)
    arm_info, arm_rel = {}, {}
    # Koordinasi dari sumber (sebelum lengan dibentuk ulang): ayun paha dan putaran pinggul/dada.
    leg_swing = {sd: [] for sd in ("L", "R")}
    hips_yaw, chest_yaw = [], []
    for D, _ in samples:
        for sd in ("L", "R"):
            v = D[f"UpperLeg.{sd}"] @ poser.dir[f"UpperLeg.{sd}"]
            leg_swing[sd].append(math.atan2(-v.y, -v.z))
        hips_yaw.append(yaw_of(D["Hips"]))
        chest_yaw.append(yaw_of(D["Chest"]))

    if not natural:
        # Rotasi pinggul dan bahu (counter-rotation). Sumber kartun hampir tidak memutar pinggul (< 1 derajat) dan memutar dada
        # berlebihan. Pinggul diputar mengikuti paha (sisi kaki yang maju ikut maju), dada dikurangi ke CHEST_YAW_GAIN dan
        # tetap berlawanan arah. Hanya tulang itu sendiri yang berubah: arah dunia kaki, leher, dan kepala tetap.
        leg_amp = max(1e-3, max(abs(v) for v in leg_swing["L"]))
        leg_mid = sum(leg_swing["L"]) / n
        chest_mid = sum(chest_yaw) / n
        for i, (D, _) in enumerate(samples):
            kl = (leg_swing["L"][i] - leg_mid) / leg_amp  # +1 = paha kiri paling depan
            # sisi kiri (+X) maju ke depan (-Y) = putar negatif di sumbu Z
            D["Hips"] = Matrix.Rotation(-math.radians(PELVIS_YAW_DEG) * kl, 3, "Z") @ D["Hips"]
            D["Chest"] = Matrix.Rotation(-(1.0 - CHEST_YAW_GAIN) * (chest_yaw[i] - chest_mid), 3, "Z") @ D["Chest"]
        for side in ("L", "R"):
            up, low, hand = f"UpperArm.{side}", f"LowerArm.{side}", f"Hand.{side}"
            swing, src_flex = [], []
            for D, _ in samples:
                u = D[up] @ poser.dir[up]
                swing.append(math.atan2(-u.y, -u.z))  # + = lengan ke depan (badan menghadap -Y)
                src_flex.append(u.angle(D[low] @ poser.dir[low]))
            mid = sum(swing) / n
            rel = [(s - mid) * SWING_GAIN * arm_gain for s in swing]
            amp = max(1e-3, max(abs(r) for r in rel))
            lag1, lag2 = round(ELBOW_LAG * n), round(WRIST_LAG * n)
            flex_out = []
            for i, (D, _) in enumerate(samples):
                k = rel[i] / amp  # -1 = lengan paling belakang, +1 = paling depan
                out = math.radians(ARC_OUT_DEG) * (1.0 - k) * 0.5  # lebih ke luar saat di belakang
                # lengan menempel di dada: ikut putaran bahu
                D[up] = Matrix.Rotation(yaw_of(D["Chest"]) - chest_mid * CHEST_YAW_GAIN, 3, "Z") @ arm_raise(poser, side, rel[i], out)
                # siku dan pergelangan mengikuti ayunan yang tertunda sedikit
                ke = rel[(i - lag1) % n] / amp
                kw = rel[(i - lag2) % n] / amp
                flex = math.radians(ELBOW_MIN_DEG + (ELBOW_MAX_DEG - ELBOW_MIN_DEG) * (ke + 1.0) * 0.5)
                wrist = math.radians(WRIST_MIN_DEG + (WRIST_MAX_DEG - WRIST_MIN_DEG) * (kw + 1.0) * 0.5)
                flex_out.append(math.degrees(flex))
                u = (D[up] @ poser.dir[up]).normalized()
                axis = u.cross(Vector((0.0, -1.0, 0.0)))
                axis = axis.normalized() if axis.length > 1e-6 else Vector((1.0, 0.0, 0.0))
                D[low] = Matrix.Rotation(flex, 3, axis) @ D[up]
                D[hand] = Matrix.Rotation(wrist, 3, axis) @ D[low]
            arm_rel[side] = rel
            arm_info[side] = dict(
                swing_deg=round(math.degrees(2 * amp), 1),
                src_flex_deg=(round(math.degrees(min(src_flex)), 1), round(math.degrees(max(src_flex)), 1)),
                flex_deg=(round(min(flex_out), 1), round(max(flex_out), 1)),
            )

    else:
        # Mode natural: lengan, pinggul, dan dada disalin dari rekaman. Hanya statistik ayun lengan yang dihitung.
        for side in ("L", "R"):
            up = f"UpperArm.{side}"
            sw = []
            for D, _ in samples:
                u = D[up] @ poser.dir[up]
                sw.append(math.atan2(-u.y, -u.z))
            m0 = sum(sw) / n
            arm_rel[side] = [v - m0 for v in sw]
            arm_info[side] = dict(swing_deg=round(math.degrees(max(sw) - min(sw)), 1))

    out_hips = [yaw_of(D["Hips"]) for D, _ in samples]
    out_chest = [yaw_of(D["Chest"]) for D, _ in samples]
    raw = []
    ident = Quaternion()
    for D, hips in samples:
        rot = {t: (D[PARENT[t]].inverted() @ D[t] if PARENT[t] else D[t]) for t in bone_map}
        if stride != 1.0:
            # Perkecil gerak kaki, pinggul, dan badan menuju pose berdiri (slerp dari identitas).
            for t in STRIDE_BONES:
                rot[t] = ident.slerp(rot[t].to_quaternion(), stride).to_matrix()
        raw.append((rot, Vector((hips - hips0) * ratio * stride)))

    # Kunci telapak ke lantai: geser pinggul agar pergelangan terendah = tinggi pergelangan saat berdiri.
    if bpy.context.view_layer.objects.active is not arm:
        bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    feet = [arm.pose.bones["Foot.L"], arm.pose.bones["Foot.R"]]

    def fk_ankles(rot, loc):
        poser.apply(rot, tuple(loc))
        bpy.context.view_layer.update()
        return [arm.matrix_world @ f.head for f in feet]

    def sole_min_z():
        """Titik terendah telapak (tumit atau ujung kaki) setelah pose diterapkan. Pergelangan saja tidak cukup untuk
        rekaman manusia: saat tumit menapak lebih dulu, pergelangan lebih tinggi dari saat telapak rata."""
        zs = []
        for sx, pb in ((1.0, feet[0]), (-1.0, feet[1])):
            rest = pb.bone.matrix_local.to_3x3()
            delta = pb.matrix.to_3x3() @ rest.inverted()
            ank = arm.matrix_world @ pb.head
            for yy in (lm["heel_y"], lm["toe_y"]):
                pt = Vector((sx * lm["leg_x"], yy, lm["z_feet"]))
                zs.append((ank + delta @ (pt - pb.bone.head_local)).z)
        return min(zs)

    corr, ankles = [], []
    for rot, loc in raw:
        a = fk_ankles(rot, loc)
        ankles.append(a)
        corr.append(lm["z_feet"] - sole_min_z() if natural else lm["ankle_z"] - min(a[0].z, a[1].z))
    # haluskan melingkar supaya tidak ada sentakan
    sm = [(corr[i - 1] + 2 * corr[i] + corr[(i + 1) % n]) / 4 for i in range(n)]
    frames = [(rot, Vector((loc.x, loc.y, loc.z + sm[i]))) for i, (rot, loc) in enumerate(raw)]
    ankles = [[Vector((a.x, a.y, a.z + sm[i])) for a in pair] for i, pair in enumerate(ankles)]

    # Foot locking. Pada klip sumber, telapak yang menapak mundur relatif badan dengan kecepatan berbentuk sinus
    # (0 -> 2,5 -> 0 m/s): keyframe dihaluskan, bukan langkah fisik. Karena badan di game bergerak dengan kecepatan
    # tetap, telapak akan terseret. Selama menapak, pergelangan dipaksa bergerak lurus dengan kecepatan tetap dari titik
    # sentuh ke titik angkat (keduanya sama dengan sumber, jadi tetap bersambung dengan fase ayun), di ketinggian lantai.
    # Paha dan lutut lalu dihitung ulang dengan IK dua-tulang; orientasi telapak tetap dari sumber.
    floor_a = lm["ankle_z"]
    # Lebar langkah: badan kartun yang lebar membuat telapak menapak jauh dari garis tengah (mengangkang). Manusia
    # melangkah hampir segaris (jarak antar telapak ~8-12 cm), jadi posisi samping telapak dipersempit.
    step_width = 1.0 if natural else STEP_WIDTH_GAIN
    tol = contact_tol if contact_tol is not None else CONTACT_TOL
    for pair in ankles:
        for a in pair:
            a.x *= step_width
    targets = [[a.copy() for a in pair] for pair in ankles]
    stance_frames = [[False] * n, [False] * n]
    intervals = [[], []]  # per kaki: (awal, panjang)
    for k in (0, 1):
        down = [ankles[i][k].z <= floor_a + tol for i in range(n)]
        if all(down) or not any(down):
            continue
        for s0 in range(n):
            if down[s0] and not down[s0 - 1]:
                length = 0
                while down[(s0 + length) % n] and length < n:
                    length += 1
                if length >= 3:
                    intervals[k].append((s0, length))
    # Kecepatan mundur sumber per pijakan (kiri dan kanan bisa berbeda); badan di game hanya punya satu kecepatan,
    # jadi semua pijakan memakai rata-ratanya, berpusat di tengah pijakan.
    src_speed = [(ankles[(s0 + L - 1) % n][k].y - ankles[s0][k].y) * fps / (L - 1) for k in (0, 1) for s0, L in intervals[k]]
    speed = sum(src_speed) / len(src_speed) if src_speed else 0.0
    for k in (0, 1):
        errs = []  # (awal, panjang, galat di awal, galat di akhir)
        for s0, L in intervals[k]:
            a0, a1 = ankles[s0][k], ankles[(s0 + L - 1) % n][k]
            mid = (a0 + a1) * 0.5
            half = (L - 1) / 2
            for m in range(L):
                idx = (s0 + m) % n
                f = m / (L - 1)
                y = mid.y + speed * (m - half) / fps
                targets[idx][k] = Vector((a0.x + (a1.x - a0.x) * f, y, floor_a))
                stance_frames[k][idx] = True
            e0 = targets[s0][k] - ankles[s0][k]
            e1 = targets[(s0 + L - 1) % n][k] - ankles[(s0 + L - 1) % n][k]
            errs.append((s0, L, Vector((e0.x, e0.y, 0.0)), Vector((e1.x, e1.y, 0.0))))
        # Fase ayun di antara dua pijakan menerima koreksi yang berpindah halus dari galat akhir pijakan sebelumnya ke
        # galat awal pijakan berikutnya, sehingga lintasan telapak tetap bersambung.
        for q, (s0, L, _, e_end) in enumerate(errs):
            ns0, _, e_next, _ = errs[(q + 1) % len(errs)]
            gap_start = (s0 + L) % n
            gap = (ns0 - gap_start) % n
            for m in range(gap):
                f = (m + 1) / (gap + 1)
                idx = (gap_start + m) % n
                targets[idx][k] = ankles[idx][k] + e_end.lerp(e_next, f)
    stance_speed = src_speed

    # Tinggi pinggul dari kaki penumpu, bukan dari sumber. Kaki sumber (kartun) bengkok sepanjang langkah sehingga
    # pinggul ikut rendah dan orang tampak berjalan setengah jongkok. Pada manusia, lutut kaki penumpu hampir lurus:
    # pinggul diangkat setinggi mungkin selama kaki yang menapak masih sampai ke telapaknya (STANCE_REACH x panjang
    # kaki). Hasilnya juga memberi naik-turun pinggul alami: tertinggi di tengah pijakan, terendah saat dua kaki menapak.
    if not natural:
        hz = []
        for i, (rot, loc) in enumerate(frames):
            cands = [ik.min_height(side, (loc.x, loc.y), rot["Hips"], targets[i][k], STANCE_REACH)
                     for k, side in enumerate(("L", "R")) if stance_frames[k][i]]
            hz.append(min(cands) if cands else None)
        known = [v for v in hz if v is not None]
        for i in range(n):
            if hz[i] is None:
                hz[i] = known[0] if known else frames[i][1].z
        hz = [(hz[i - 1] + 2 * hz[i] + hz[(i + 1) % n]) / 4 for i in range(n)]
        # Pendulum kaki lurus naik-turun terlalu banyak (~10 cm); manusia meredamnya dengan sedikit tekuk lutut di tengah
        # pijakan dan kemiringan panggul (~4-5 cm). Puncak diturunkan (lutut sedikit menekuk); titik terendah tetap, jadi
        # kaki tidak pernah terentang melebihi STANCE_REACH.
        low_z = min(hz)
        hz = [low_z + (v - low_z) * BOB_GAIN for v in hz]
        hips_bob = max(hz) - min(hz)
        frames = [(rot, Vector((loc.x, loc.y, hz[i]))) for i, (rot, loc) in enumerate(frames)]
    else:
        zs = [loc.z for _, loc in frames]
        hips_bob = max(zs) - min(zs)
    for i, (rot, loc) in enumerate(frames):
        Dh = rot["Hips"]
        for k, side in enumerate(("L", "R")):
            up, low, foot = f"UpperLeg.{side}", f"LowerLeg.{side}", f"Foot.{side}"
            w_foot = Dh @ rot[up] @ rot[low] @ rot[foot]  # orientasi dunia telapak dari sumber
            ik.pose(rot, side, loc, Dh, targets[i][k], 0.0)
            rot[foot] = (Dh @ rot[up] @ rot[low]).inverted() @ w_foot

    # Tekuk lutut kaki penumpu (derajat) setelah IK, untuk dibandingkan dengan patokan manusia.
    knees = []
    for i, (rot, loc) in enumerate(frames):
        for k, side in enumerate(("L", "R")):
            if stance_frames[k][i]:
                knees.append(math.degrees(rot[f"LowerLeg.{side}"].to_quaternion().angle))
    knee_stance = (round(min(knees), 1), round(sum(knees) / len(knees), 1), round(max(knees), 1)) if knees else None
    # Ukur ulang setelah IK: luncuran = selisih kecepatan mundur telapak yang menapak dari kecepatan rancangan.
    after = [fk_ankles(rot, loc) for rot, loc in frames]
    flat = []
    for i in range(n):
        j = (i + 1) % n
        for k in (0, 1):
            if stance_frames[k][i] and stance_frames[k][j]:
                flat.append(abs((after[j][k].y - after[i][k].y) * fps - speed))
    slip = sum(flat) / len(flat) if flat else float("nan")
    slip_before = []
    for i in range(n):
        j = (i + 1) % n
        for k in (0, 1):
            if stance_frames[k][i] and stance_frames[k][j]:
                slip_before.append(abs((ankles[j][k].y - ankles[i][k].y) * fps - speed))
    slip_src = sum(slip_before) / len(slip_before) if slip_before else float("nan")

    # Buang sumber agar tidak ikut diekspor.
    bpy.ops.object.mode_set(mode="OBJECT")
    if src is not None:
        src_actions = {act} | {s.action for t in src.animation_data.nla_tracks for s in t.strips if s.action}
        bpy.data.objects.remove(src, do_unlink=True)
        for a in src_actions:
            if a.users == 0:
                bpy.data.actions.remove(a)
    # Kemulusan sambungan loop: lompatan pose dari frame terakhir ke pertama dibanding lompatan antar frame biasa (median).
    # Sekitar 1 = tidak terlihat; jauh di atas 1 = ada sentakan tiap siklus.
    def pose_jump(i, j):
        tot = 0.0
        for t in bone_map:
            ang = frames[i][0][t].to_quaternion().rotation_difference(frames[j][0][t].to_quaternion()).angle
            tot += min(ang, 2 * math.pi - ang)
        return math.degrees(tot / len(bone_map))

    jumps = [pose_jump(i, i + 1) for i in range(n - 1)]
    seam = pose_jump(n - 1, 0)
    typical = sorted(jumps)[len(jumps) // 2]
    seam_ratio = seam / max(typical, 1e-6)
    info = dict(frames=n, duration=round(n / fps, 3), natural=natural,
                loop_seam_ratio=round(seam_ratio, 2), loop_seam_deg=round(seam, 2), ratio=round(ratio, 3), speed=round(speed, 3),
                corr_min=round(min(corr), 4), corr_max=round(max(corr), 4), arms=arm_info,
                hips_bob_cm=round(hips_bob * 100, 1), knee_stance_deg=knee_stance, slip_src_mps=round(slip_src, 3), slip_mps=round(slip, 3), stance_speeds=[round(v, 3) for v in stance_speed],
                # < 0: lengan kiri ke depan saat paha kiri ke belakang (ayunan berlawanan, benar)
                arm_leg_corr=round(correlation(arm_rel["L"], leg_swing["L"]), 2),
                # < 0: dada berputar berlawanan dengan pinggul (counter-rotation bahu)
                chest_hips_yaw_corr=round(correlation(chest_yaw, hips_yaw), 2),
                src_hips_yaw_deg=round(math.degrees(max(hips_yaw) - min(hips_yaw)), 1),
                src_chest_yaw_deg=round(math.degrees(max(chest_yaw) - min(chest_yaw)), 1),
                hips_yaw_deg=round(math.degrees(max(out_hips) - min(out_hips)), 1),
                chest_yaw_deg=round(math.degrees(max(out_chest) - min(out_chest)), 1),
                out_chest_hips_corr=round(correlation(out_chest, out_hips), 2))
    return frames, info
