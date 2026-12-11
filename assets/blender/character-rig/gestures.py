"""Klip gestur AGORA (MS-1), dibangun per karakter dengan FK/IK dari expressive.py.

Setiap klip: pose awal = berdiri santai (sama dengan Idle) -> antisipasi -> aksi utama -> tahan -> pemulihan ->
kembali ke berdiri santai. Awal dan akhir identik dengan pose berdiri, sehingga browser bisa memudarkan klip ini
masuk dan keluar dari klip Idle mana pun tanpa lompatan.

Gerak lengan memakai IK dua tulang. Untuk kontak (tangan di kepala, tangan di dagu, tepuk tangan) target dihitung
TIAP FRAME dari pose kepala/badan saat itu, jadi tangan tetap menempel walau kepala bergerak.
Tumpang-tindih gerak (overlapping action): bahu memimpin, siku menyusul, telapak dan jari paling akhir.

Variasi per karakter (seed = nomor karakter): tempo, besar gerak, tangan dominan (sebagian kidal), arah miring
kepala, jumlah anggukan. Metadata waktu (kapan ekspresi wajah naik, puncak, dan turun) ditulis ke extras armature
`agora_gestures` agar wajah di browser sinkron dengan badan.
"""

import math
import random

from mathutils import Euler, Matrix, Quaternion, Vector

import expressive as ex

D2R = math.pi / 180.0
FPS = 30


def E(rx=0.0, ry=0.0, rz=0.0):
    """Rotasi sumbu dunia dalam derajat (konvensi Poser: rx>0 condong ke depan untuk tulang tegak)."""
    return Euler((rx * D2R, ry * D2R, rz * D2R), "XYZ").to_matrix()


def smoothstep_s(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def mj(t):
    t = min(1.0, max(0.0, t))
    return t**3 * (10 - 15 * t + 6 * t * t)


def env(t, a0, a1, b0=None, b1=None):
    """Naik halus a0..a1 ke 1, tahan, turun halus b0..b1 ke 0 (minimum-jerk)."""
    up = mj((t - a0) / max(a1 - a0, 1e-6))
    if b0 is None:
        return up
    return up * (1 - mj((t - b0) / max(b1 - b0, 1e-6)))


def settle(t, t0, freq=3.0, decay=5.0):
    """Ayunan teredam setelah t0 (untuk sentakan, overshoot kecil lalu diam)."""
    if t < t0:
        return 0.0
    x = t - t0
    return math.exp(-decay * x) * math.sin(2 * math.pi * freq * x)


def slerp_m(a, b, w):
    if w <= 0:
        return a.copy()
    if w >= 1:
        return b.copy()
    qa, qb = a.to_quaternion(), b.to_quaternion()
    if qa.dot(qb) < 0:
        qb.negate()
    return qa.slerp(qb, w).to_matrix()


def mul(rot, name, m):
    """Tambah rotasi dunia m di atas rot[name] (m diterapkan setelahnya)."""
    cur = rot.get(name)
    rot[name] = m @ (cur if isinstance(cur, Matrix) else Matrix.Identity(3))


class Style:
    def __init__(self, seed):
        rnd = random.Random(seed * 104729 + 11)
        self.speed = 0.9 + 0.22 * rnd.random()
        self.amp = 0.86 + 0.24 * rnd.random()
        self.hand = "L" if rnd.random() < 0.14 else "R"  # sebagian orang kidal
        self.tilt = -1.0 if rnd.random() < 0.5 else 1.0
        self.nods = 2 if rnd.random() < 0.65 else 3
        self.wave_rate = 2.3 + 0.7 * rnd.random()
        self.lean = rnd.uniform(-1.0, 1.0)
        self.rnd = rnd


class Builder:
    """Kerangka bersama: pose berdiri dasar, IK lengan, campuran bertahap per tulang."""

    def __init__(self, body, poser, rc, style):
        self.b = body
        self.poser = poser
        self.rc = rc
        self.st = style
        lm = body.lm
        self.lm = lm
        k = body.k
        self.k = k
        # Pose lengan dasar (= Idle frame 0)
        base = self.base(0.0)
        D, P = body.fk(base)
        self.rest_P = P
        self.rest_D = D
        front = ex.anatomy.torso_front
        self.chest_front = front(body.meshes, lm, float(lm["S"][2]) - 0.15 * k)
        self.belly_front = front(body.meshes, lm, float(lm["hip_z"]) + 0.12 * k)

    def base(self, t):
        """Berdiri santai: napas pelan, lengan menggantung, tangan rileks (sama dengan Idle saat t=0)."""
        poser = self.poser
        w = 2 * math.pi * t / 4.0
        breathe = 0.5 - 0.5 * math.cos(w)
        rot = {}
        rot["Hips"] = E(0, 1.0 * math.sin(w), 0.8 * math.sin(w))
        rot["Spine"] = E(0.6 * breathe, -0.8 * math.sin(w), -0.5 * math.sin(w))
        rot["Chest"] = E(1.6 * breathe, 0, 0)
        rot["Neck"] = E(-0.6 * breathe, 0, 0)
        rot["Head"] = E(0.8 * math.sin(2 * w), 0, 1.0 * math.sin(w))
        for side in ("L", "R"):
            sgn = 1 if side == "L" else -1
            drift = math.sin(w + (0 if side == "L" else 1.2))
            rot[f"UpperArm.{side}"] = E(-1.4 * drift) @ self.rc.hang_matrix(poser, side)
            rot[f"LowerArm.{side}"] = E(-(10 + 2 * breathe + 1.5 * drift))
            rot[f"Hand.{side}"] = E(-5, 0, sgn * 2 * drift)
            ex.pose_hand(self.b, rot, side, "relaxed")
        return rot

    def arm_to(self, rot, side, wrist, pole, hand_D, weights, twist=0.6, ctrl=None, bow=(0.1, -0.12, 0.0), pole_low=None):
        """Menjangkau: pergelangan bergerak di lintasan melengkung (Bezier kuadrat, menjauh dari badan) dari posisi
        diamnya ke target, orientasi telapak menyusul sedikit terlambat, lalu IK menghitung lengan TIAP FRAME.
        Di awal gerak, pose FK diam dicampur ke hasil IK supaya puntiran lengan tidak melompat.
        weights = (kemajuan posisi, -, kemajuan orientasi) dari stagger()."""
        wp, _, wr = weights
        if wp <= 1e-4 and wr <= 1e-4:
            return
        b = self.b
        D, P = b.fk(rot)
        sx = 1.0 if side == "L" else -1.0
        S = P[f"UpperArm.{side}"]
        W0 = P[f"Hand.{side}"]
        E0 = P[f"LowerArm.{side}"]
        D0 = D[f"Hand.{side}"]
        T = Vector(wrist)
        if ctrl is None:
            mid = (W0 + T) * 0.5
            # bow = lengkung lintasan (x dicerminkan per sisi): menjauh dari badan agar tidak menembus/terlipat
            ctrl = mid + Vector((sx * bow[0], bow[1], bow[2])) * self.k
        u = wp
        pos = W0 * (1 - u) ** 2 + ctrl * (2 * (1 - u) * u) + T * (u * u)
        la = f"LowerArm.{side}"
        # Siku selalu condong ke arah kutub target (ke luar-bawah), jadi tidak pernah melintas ke depan dada.
        pl = Vector(pole)
        if pole_low is not None:
            # dekat badan siku mengarah ke belakang-bawah; makin jauh ke target, makin ke kutub gestur
            pl = Vector(pole_low).lerp(pl, smoothstep_s(0.2, 0.65, wp))
        tgt = dict(rot)
        hD = None
        if hand_D is not None:
            # Orientasi telapak diinterpolasi RELATIF terhadap lengan bawah (seperti pergelangan sungguhan):
            # sebagian besar putaran telapak dibawa oleh bahu dan siku, pergelangan hanya menyesuaikan sisanya.
            tT = dict(rot)
            ex.solve_arm(b, tT, side, T, pl, None)
            m1 = b.fk(tT)[0][la].inverted() @ hand_D
            m0 = D[la].inverted() @ D0
            ex.solve_arm(b, tgt, side, pos, pl, None)
            hD = b.fk(tgt)[0][la] @ slerp_m(m0, m1, wr)
        ex.solve_arm(b, tgt, side, pos, pl, hD, twist_share=twist)
        blend = mj(min(1.0, max(wp, wr) / 0.12))
        for nm in (f"UpperArm.{side}", f"LowerArm.{side}", f"Hand.{side}"):
            rot[nm] = slerp_m(rot[nm], tgt[nm], blend)

    def hand(self, rot, side, pose, w, base="relaxed"):
        ex.pose_hand(self.b, rot, side, pose, amount=w, base=base)

    def eyes(self, rot, pitch=0.0, yaw=0.0):
        for s in ("L", "R"):
            rot[f"Eye.{s}"] = E(pitch, 0, yaw)

    def head_frame(self, rot):
        D, P = self.b.fk(rot)
        return D, P

    def on_head(self, rot, rest_point, rest_normal):
        """Titik permukaan kepala (ruang diam) -> posisi dan normal dunia pada pose rot saat ini."""
        D, P = self.b.fk(rot)
        h0 = self.b.head["Head"]
        p = P["Head"] + D["Head"] @ (Vector(rest_point) - h0)
        n = (D["Head"] @ Vector(rest_normal)).normalized()
        return p, n, D, P


def stagger(env_fn, t, lead=0.0, d1=0.035, d2=0.06):
    """Kemajuan posisi pergelangan, (cadangan), dan orientasi telapak (sedikit tertinggal)."""
    return env_fn(t - lead), env_fn(t - lead - d1), env_fn(t - lead - d2)


# ================================================================ gestur
def g_surprised(B, n):
    """Kaget: menyentak mundur, kedua tangan memegang sisi kepala, kepala menggeleng kecil tak percaya."""
    b, st = B.b, B.st
    amp = st.amp
    T = 3.3
    out = []
    # Titik kontak di sisi kepala (di atas telinga, sedikit ke belakang): dihitung sekali di ruang diam.
    contacts = {}
    for side, sx in (("L", 1.0), ("R", -1.0)):
        d = Vector((sx * 1.0, 0.12, 0.22))
        p = b.head_point(d, lift=0.004 * B.k)
        nrm = b.surface_normal(p)
        contacts[side] = (p, nrm)
    for i in range(n + 1):
        t = i / n * T
        rot = B.base(t)
        ant = env(t, 0.0, 0.16, 0.16, 0.34)  # antisipasi: sedikit merunduk
        rec = env(t, 0.16, 0.5, 2.15, 3.05)  # sentak mundur lalu pulih
        hold = env(t, 0.42, 0.6, 2.05, 2.3)
        mul(rot, "Spine", E(2.5 * ant - 3.0 * rec * amp))
        mul(rot, "Chest", E(2.0 * ant - 5.5 * rec * amp + 1.2 * settle(t, 0.5, 2.2, 4)))
        mul(rot, "Neck", E(2.0 * ant - 3.0 * rec))
        shake = 5.5 * math.sin(2 * math.pi * 2.1 * (t - 0.85)) * env(t, 0.85, 1.05, 1.75, 2.0) * amp
        mul(rot, "Head", E(2.5 * ant - 7.0 * rec * amp + 2.0 * settle(t, 0.48, 2.5, 5), 0, shake))
        # Mata tetap menatap ke depan (sumber kaget) walau kepala dan badan menengadah ~18 derajat.
        B.eyes(rot, 0.6 * (3.0 + 5.5 + 3.0 + 7.0) * rec * amp - 2.5 * ant, 0)
        # Lengan di atas bahu: klavikula/belikat ikut naik (ritme skapulohumeral), jadi sendi bahu tidak menekuk
        # berlebihan dan kain baju di bahu tidak terlipat.
        lift = env(t, 0.22, 0.56, 2.15, 2.95)
        for side in ("L", "R"):
            mul(rot, f"Shoulder.{side}", E(0, (-1 if side == "L" else 1) * (6 * rec * amp + 14 * lift), 0))
        # kedua tangan menuju sisi kepala: target dihitung dari pose kepala frame ini
        for side, sx in (("L", 1.0), ("R", -1.0)):
            p, nrm, D, P = B.on_head(rot, *contacts[side])
            up_back = (D["Head"] @ Vector((0, 0.45, 1.0))).normalized()
            fd = (up_back - nrm * nrm.dot(up_back)).normalized()
            hD = ex.hand_orientation(b, side, fd, -nrm)
            wrist = ex.wrist_for_contact(b, side, hD, p)
            lag = 0.0 if side == st.hand else 0.035
            reach = lambda x: env(x, 0.2 + lag, 0.56 + lag, 2.15 + lag, 2.95 + lag)
            # Kutub siku ikut berubah: keluar-depan saat tangan di kepala, belakang-bawah saat tangan dekat badan
            # (kutub tetap membuat siku menyamping dan tangan sempat "bertolak pinggang" saat turun).
            wts = stagger(reach, t)
            B.arm_to(rot, side, wrist, Vector((sx * 0.55, -0.3, -1.0)), hD, wts, bow=(-0.06, -0.3, -0.06),
                     pole_low=(sx * 0.25, 0.55, -1.0))
            B.hand(rot, side, "cup", env(t, 0.24, 0.5, 2.2, 2.8))
        out.append((rot, (0.0, 0.0, -0.004 * ant + 0.003 * rec)))
    meta = dict(face="surprised", attack=0.12, full=0.45, release=2.1, end=2.95, expression_hold=True)
    return out, T, meta


def g_thumbs_up(B, n):
    """Jempol: tangan dominan naik ke depan dada, mengepal dengan ibu jari tegak, sedikit didorong, angguk kecil."""
    b, st = B.b, B.st
    h = st.hand
    sx = 1.0 if h == "L" else -1.0
    T = 2.9
    thumb = ex.thumb_direction(b, h, "thumbs_up")
    hr = b.hand_rest[h]
    out = []
    for i in range(n + 1):
        t = i / n * T
        rot = B.base(t)
        up = env(t, 0.16, 0.66, 1.95, 2.75)
        pop = 0.03 * B.k * st.amp * env(t, 0.6, 0.72, 0.74, 0.95)
        nod = 7.0 * st.amp * env(t, 0.74, 0.92, 0.92, 1.25)
        mul(rot, "Chest", E(-1.5 * up, 0, sx * -4.0 * up))
        mul(rot, "Spine", E(0, 0, sx * -2.0 * up))
        mul(rot, "Neck", E(0.4 * nod))
        mul(rot, "Head", E(0.6 * nod + 1.0 * up, sx * 3.0 * up, sx * -3.0 * up))
        mul(rot, f"Shoulder.{h}", E(0, sx * 2.0 * up, 0))
        D, P = B.b.fk(rot)
        S = P[f"UpperArm.{h}"]
        # jempol ke atas (sedikit condong ke dalam), buku jari menghadap ke depan
        tup = Vector((-sx * 0.12, -0.08, 1.0))
        hD = ex.align2(thumb, hr["fd"], tup, Vector((-sx * 0.25, -1.0, 0.1)))
        wrist = Vector((S.x - sx * 0.01 * B.k, B.chest_front - 0.24 * B.k - pop, S.z - 0.2 * B.k + 0.02 * up))
        B.arm_to(rot, h, wrist, Vector((sx * 0.3, 0.35, -1.0)), hD, stagger(lambda x: env(x, 0.16, 0.66, 1.95, 2.75), t))
        B.hand(rot, h, "thumbs_up", env(t, 0.3, 0.6, 1.95, 2.45))
        out.append((rot, (0.0, 0.0, 0.0)))
    meta = dict(face="approval", attack=0.2, full=0.65, release=1.95, end=2.7)
    return out, T, meta


def g_wave(B, n):
    """Menyapa: tangan naik di samping kepala, telapak menghadap depan, melambai dari siku dengan pergelangan menyusul."""
    b, st = B.b, B.st
    h = st.hand
    sx = 1.0 if h == "L" else -1.0
    T = 3.2
    out = []
    for i in range(n + 1):
        t = i / n * T
        rot = B.base(t)
        up = env(t, 0.1, 0.62, 2.25, 3.1)
        wave_on = env(t, 0.55, 0.75, 1.95, 2.25)
        ph = 2 * math.pi * st.wave_rate * (t - 0.6)
        sway = math.sin(ph) * wave_on
        lagw = math.sin(ph - 0.9) * wave_on  # pergelangan tertinggal dari lengan bawah
        mul(rot, "Chest", E(-1.0 * up, sx * 2.0 * up, sx * -3.0 * up))
        mul(rot, "Head", E(-2.0 * up, sx * -5.0 * up * st.amp, sx * -4.0 * up))
        mul(rot, f"Shoulder.{h}", E(0, sx * -6.0 * up, 0))
        D, P = B.b.fk(rot)
        S = P[f"UpperArm.{h}"]
        k = B.k
        # pergelangan di samping kepala; lambaian menggeser ke samping mengikuti busur di sekitar siku
        wrist = Vector((S.x + sx * (0.16 + 0.07 * sway) * k, S.y - 0.13 * k, S.z + (0.27 - 0.025 * abs(sway)) * k))
        fd = Vector((sx * (0.15 + 0.55 * lagw), -0.12, 1.0))
        pn = Vector((-sx * 0.15 * lagw, -1.0, 0.0))
        hD = ex.hand_orientation(b, h, fd, pn)
        B.arm_to(rot, h, wrist, Vector((sx * 0.9, 0.3, -0.75)), hD, stagger(lambda x: env(x, 0.1, 0.62, 2.25, 3.1), t), twist=0.7)
        B.hand(rot, h, "open", env(t, 0.3, 0.55, 2.3, 2.8))
        out.append((rot, (0.0, 0.0, 0.0)))
    meta = dict(face="happy", attack=0.1, full=0.5, release=2.3, end=3.0, intensity=0.7)
    return out, T, meta


def g_nod(B, n):
    """Mengangguk: dua atau tiga anggukan menurun, dagu memimpin, dada ikut sedikit."""
    st = B.st
    T = 1.5 + 0.35 * st.nods
    out = []
    for i in range(n + 1):
        t = i / n * T
        rot = B.base(t)
        a = 0.0
        for j in range(st.nods):
            t0 = 0.2 + 0.42 * j
            a += (13.0 - 4.0 * j) * st.amp * env(t, t0, t0 + 0.17, t0 + 0.17, t0 + 0.4)
        lift = env(t, 0.0, 0.18, 0.18, 0.35) * 2.5  # antisipasi: dagu naik sedikit
        mul(rot, "Chest", E(0.12 * a))
        mul(rot, "Neck", E(0.35 * a - 0.4 * lift))
        mul(rot, "Head", E(0.65 * a - lift))
        B.eyes(rot, -0.25 * a, 0)  # mata tetap menatap lawan bicara saat kepala turun
        out.append((rot, (0.0, 0.0, 0.0)))
    meta = dict(face="approval", attack=0.05, full=0.3, release=T - 0.5, end=T - 0.05, intensity=0.6)
    return out, T, meta


def g_point(B, n):
    """Menunjuk: badan sedikit berputar, lengan lurus (siku sedikit menekuk) ke depan-samping, telunjuk lurus."""
    b, st = B.b, B.st
    h = st.hand
    sx = 1.0 if h == "L" else -1.0
    T = 3.0
    direction = Vector((sx * 0.42, -1.0, 0.16)).normalized()
    out = []
    for i in range(n + 1):
        t = i / n * T
        rot = B.base(t)
        up = env(t, 0.18, 0.68, 2.05, 2.9)
        ant = env(t, 0.0, 0.18, 0.18, 0.36)
        jab = settle(t, 0.66, 2.6, 6.0) * 0.012 * B.k
        mul(rot, "Spine", E(0, 0, sx * 4.0 * up))
        mul(rot, "Chest", E(1.5 * up - 1.0 * ant, 0, sx * 6.0 * up - sx * 2.0 * ant))
        mul(rot, "Neck", E(0, 0, sx * 6.0 * up))
        mul(rot, "Head", E(1.0 * up, 0, sx * 8.0 * up))
        mul(rot, f"Shoulder.{h}", E(-4.0 * up, sx * -3.0 * up, 0))
        D, P = B.b.fk(rot)
        S = P[f"UpperArm.{h}"]
        L = (b.head[f"LowerArm.{h}"] - b.head[f"UpperArm.{h}"]).length + (b.head[f"Hand.{h}"] - b.head[f"LowerArm.{h}"]).length
        wrist = S + direction * (L * 0.95) + direction * jab
        pn = Vector((-sx * 0.35, 0.0, -1.0))
        hD = ex.hand_orientation(b, h, direction, pn)
        # telunjuk sejajar arah tunjuk: koreksi kecil agar ujung telunjuk (bukan jari tengah) yang searah
        B.arm_to(rot, h, wrist, Vector((sx * 0.6, 0.2, -1.0)), hD, stagger(lambda x: env(x, 0.18, 0.68, 2.05, 2.9), t))
        B.hand(rot, h, "point", env(t, 0.28, 0.6, 2.05, 2.6))
        B.eyes(rot, -2.0 * up, sx * 10.0 * up)
        out.append((rot, (0.0, 0.0, 0.0)))
    meta = dict(face="neutral_focus", attack=0.2, full=0.6, release=2.05, end=2.9, point_dir=[direction.x, direction.y, direction.z])
    return out, T, meta


def g_think(B, n):
    """Berpikir: tangan dominan ke dagu, tangan lain menyilang menopang siku, kepala miring, mata melirik ke atas."""
    b, st = B.b, B.st
    h = st.hand
    o = "R" if h == "L" else "L"
    sx = 1.0 if h == "L" else -1.0
    T = 4.4
    chin = Vector(b.face["chin"])
    chin_n = Vector((0.0, -0.55, -0.83)).normalized()
    out = []
    for i in range(n + 1):
        t = i / n * T
        rot = B.base(t)
        up = env(t, 0.15, 0.8, 3.2, 4.25)
        tilt = st.tilt
        drift = math.sin(2 * math.pi * (t - 1.0) / 2.6) * env(t, 1.0, 1.4, 2.9, 3.2)
        mul(rot, "Spine", E(1.0 * up))
        mul(rot, "Chest", E(2.0 * up, 0, sx * 3.0 * up))
        mul(rot, "Neck", E(3.0 * up))
        mul(rot, "Head", E(4.0 * up + 1.5 * drift, tilt * 7.0 * up, -sx * 3.0 * up + 3.0 * drift))
        # tangan ke dagu: telapak menghadap dagu dari bawah-depan, jari terlipat longgar
        p, nrm, D, P = B.on_head(rot, chin + chin_n * 0.006 * B.k, chin_n)
        fd = (D["Head"] @ Vector((-sx * 0.35, -0.25, 1.0))).normalized()
        pn = (D["Head"] @ Vector((-sx * 0.25, 0.55, 0.8))).normalized()
        hD = ex.hand_orientation(b, h, fd, pn)
        # kontak memakai punggung jari yang terlipat: titik telapak digeser ke arah jari
        # buku jari telunjuk menopang bawah dagu (bukan menutup bibir)
        target = p + (D["Head"] @ Vector((0, -0.004, -0.05))) * B.k
        wrist = ex.wrist_for_contact(b, h, hD, target)
        B.arm_to(rot, h, wrist, Vector((sx * 0.35, -0.2, -1.0)), hD, stagger(lambda x: env(x, 0.15, 0.8, 3.2, 4.25), t), twist=0.55)
        B.hand(rot, h, "chin", env(t, 0.35, 0.75, 3.2, 3.9))
        # lengan lain menyilang di depan perut menopang siku
        D, P = B.b.fk(rot)
        elbow = P[f"LowerArm.{h}"]
        so = 1.0 if o == "L" else -1.0
        support = Vector((elbow.x + so * 0.03 * B.k, min(elbow.y, B.belly_front) - 0.045 * B.k, elbow.z - 0.045 * B.k))
        hDo = ex.hand_orientation(b, o, Vector((-so * 1.0, -0.15, 0.1)), Vector((0.0, 0.25, 1.0)))
        B.arm_to(rot, o, support, Vector((so * 0.8, 0.4, -0.6)), hDo, stagger(lambda x: env(x, 0.3, 0.95, 3.05, 4.1), t))
        B.hand(rot, o, "cup", env(t, 0.5, 0.9, 3.1, 3.8))
        B.eyes(rot, -9.0 * up, -sx * 9.0 * up)
        out.append((rot, (0.0, 0.0, 0.0)))
    meta = dict(face="thinking", attack=0.3, full=0.9, release=3.2, end=4.2)
    return out, T, meta


def g_confused(B, n):
    """Bingung: bahu terangkat, kedua lengan bawah membuka dengan telapak ke atas, kepala miring."""
    b, st = B.b, B.st
    T = 3.0
    out = []
    for i in range(n + 1):
        t = i / n * T
        rot = B.base(t)
        sh = env(t, 0.25, 0.65, 1.6, 2.3)
        arms = env(t, 0.15, 0.62, 1.75, 2.8)
        tilt = st.tilt * 11.0 * st.amp * env(t, 0.3, 0.8, 2.0, 2.7)
        mul(rot, "Chest", E(-1.0 * sh))
        mul(rot, "Neck", E(-2.0 * sh, 0.4 * tilt, 0))
        mul(rot, "Head", E(-3.0 * sh, tilt, st.tilt * -3.0 * sh))
        for side, sx in (("L", 1.0), ("R", -1.0)):
            mul(rot, f"Shoulder.{side}", E(-3.0 * sh, -sx * 13.0 * sh * st.amp, 0))
            D, P = B.b.fk(rot)
            S = P[f"UpperArm.{side}"]
            wrist = Vector((S.x + sx * 0.17 * B.k, S.y - 0.24 * B.k, S.z - 0.37 * B.k))
            hD = ex.hand_orientation(b, side, Vector((sx * 0.55, -1.0, 0.1)), Vector((sx * 0.15, 0.0, 1.0)))
            lag = 0.0 if side == st.hand else 0.05
            B.arm_to(rot, side, wrist, Vector((sx * 0.7, 0.6, -0.4)), hD, stagger(lambda x: env(x, 0.15 + lag, 0.62 + lag, 1.75 + lag, 2.8), t), twist=0.65)
            B.hand(rot, side, "palm_up", env(t, 0.3, 0.6, 1.8, 2.5))
        out.append((rot, (0.0, 0.0, 0.004 * sh)))
    meta = dict(face="confused", attack=0.2, full=0.6, release=2.0, end=2.8)
    return out, T, meta


def g_scratch(B, n):
    """Bingung (variasi): menggaruk sisi belakang kepala, kepala sedikit menunduk dan miring ke arah tangan."""
    b, st = B.b, B.st
    h = st.hand
    sx = 1.0 if h == "L" else -1.0
    T = 3.4
    p0 = b.head_point(Vector((sx * 0.75, 0.55, 0.38)), lift=0.003 * B.k)
    n0 = b.surface_normal(p0)
    out = []
    for i in range(n + 1):
        t = i / n * T
        rot = B.base(t)
        up = env(t, 0.15, 0.7, 2.45, 3.3)
        scr = math.sin(2 * math.pi * 3.6 * (t - 0.8)) * env(t, 0.8, 0.95, 2.1, 2.35)
        mul(rot, "Chest", E(1.5 * up, 0, -sx * 3.0 * up))
        mul(rot, "Neck", E(3.0 * up, sx * 2.0 * up))
        mul(rot, "Head", E(4.0 * up, sx * 8.0 * up * st.amp, -sx * 4.0 * up))
        mul(rot, f"Shoulder.{h}", E(0, -sx * 8.0 * up, 0))
        p, nrm, D, P = B.on_head(rot, p0, n0)
        p = p + (D["Head"] @ Vector((0, 0, 1))) * (0.008 * B.k * scr)
        fd = (D["Head"] @ Vector((-sx * 0.1, 0.25, 1.0)))
        fd = (fd - nrm * nrm.dot(fd)).normalized()
        hD = ex.hand_orientation(b, h, fd, -nrm)
        wrist = ex.wrist_for_contact(b, h, hD, p)
        B.arm_to(rot, h, wrist, Vector((sx * 0.7, -0.35, -1.0)), hD, stagger(lambda x: env(x, 0.15, 0.7, 2.45, 3.3), t),
                 bow=(0.1, -0.26, -0.1))
        B.hand(rot, h, "scratch", env(t, 0.4, 0.7, 2.4, 3.0))
        B.eyes(rot, 3.0 * up, -sx * 6.0 * up)
        out.append((rot, (0.0, 0.0, 0.0)))
    meta = dict(face="confused", attack=0.2, full=0.7, release=2.4, end=3.2)
    return out, T, meta


def g_clap(B, n):
    """Senang: bertepuk tangan tiga kali di depan dada sambil tersenyum lebar, badan sedikit memantul."""
    b, st = B.b, B.st
    T = 3.0
    claps = [0.75, 1.13, 1.51]
    out = []
    for i in range(n + 1):
        t = i / n * T
        rot = B.base(t)
        up = env(t, 0.1, 0.55, 2.1, 2.9)
        gap = 0.13 * B.k
        for c in claps:
            gap -= (0.13 * B.k - 0.0) * env(t, c - 0.16, c, c, c + 0.17)
        bounce = sum(env(t, c - 0.05, c + 0.06, c + 0.06, c + 0.25) for c in claps)
        mul(rot, "Spine", E(1.0 * bounce))
        mul(rot, "Chest", E(-2.0 * up + 1.2 * bounce))
        mul(rot, "Head", E(-3.0 * up + 1.5 * bounce))
        D, P = B.b.fk(rot)
        center = Vector((0.0, B.chest_front - 0.2 * B.k, (P["UpperArm.L"].z + P["UpperArm.R"].z) / 2 - 0.23 * B.k))
        for side, sx in (("L", 1.0), ("R", -1.0)):
            hD = ex.hand_orientation(b, side, Vector((-sx * 0.2, -0.75, 0.65)), Vector((-sx * 1.0, -0.05, 0.0)))
            contact = center + Vector((sx * gap / 2, 0, 0))
            wrist = ex.wrist_for_contact(b, side, hD, contact)
            B.arm_to(rot, side, wrist, Vector((sx * 0.8, 0.4, -0.6)), hD, stagger(lambda x: env(x, 0.1, 0.55, 2.1, 2.9), t), twist=0.6,
                     pole_low=(sx * 0.25, 0.55, -1.0))
            B.hand(rot, side, "flat", env(t, 0.3, 0.55, 2.1, 2.6))
        out.append((rot, (0.0, 0.0, -0.006 * bounce)))
    meta = dict(face="happy", attack=0.15, full=0.55, release=2.1, end=2.9)
    return out, T, meta


def g_fist_pump(B, n):
    """Senang (variasi): kepalan diangkat lalu ditarik turun dengan siku ke belakang ('yes!')."""
    b, st = B.b, B.st
    h = st.hand
    sx = 1.0 if h == "L" else -1.0
    T = 2.5
    out = []
    for i in range(n + 1):
        t = i / n * T
        rot = B.base(t)
        up = env(t, 0.1, 0.45, 1.75, 2.4)
        pull = env(t, 0.5, 0.68, 1.3, 1.75)
        mul(rot, "Spine", E(3.0 * pull))
        mul(rot, "Chest", E(-2.0 * up + 4.0 * pull, 0, sx * 4.0 * pull))
        mul(rot, "Head", E(-4.0 * up + 3.0 * pull + 1.5 * settle(t, 0.68, 2.5, 6)))
        D, P = B.b.fk(rot)
        S = P[f"UpperArm.{h}"]
        hi = Vector((S.x - sx * 0.02 * B.k, S.y - 0.2 * B.k, S.z - 0.02 * B.k))
        lo = Vector((S.x - sx * 0.02 * B.k, S.y - 0.1 * B.k, S.z - 0.3 * B.k))
        wrist = hi.lerp(lo, pull)
        hD = ex.hand_orientation(b, h, Vector((-sx * 0.35, -0.55, 0.8)).lerp(Vector((-sx * 0.3, -1.0, 0.25)), pull), Vector((-sx * 1.0, 0.25, 0.0)))
        B.arm_to(rot, h, wrist, Vector((sx * 0.6, 0.7, -0.4)), hD, stagger(lambda x: env(x, 0.1, 0.45, 1.75, 2.4), t))
        B.hand(rot, h, "fist", env(t, 0.15, 0.4, 1.8, 2.2))
        out.append((rot, (0.0, 0.0, -0.008 * pull)))
    meta = dict(face="happy", attack=0.1, full=0.45, release=1.7, end=2.4)
    return out, T, meta


def g_sad(B, n):
    """Sedih: menghela napas, bahu turun dan maju, kepala menunduk dan menggeleng pelan, lengan menggantung berat."""
    st = B.st
    T = 4.4
    out = []
    for i in range(n + 1):
        t = i / n * T
        rot = B.base(t)
        sigh_in = env(t, 0.1, 0.65, 0.65, 1.2)
        slump = env(t, 0.7, 1.5, 3.2, 4.3)
        shake = 4.0 * math.sin(2 * math.pi * 0.9 * (t - 1.6)) * env(t, 1.6, 1.9, 2.7, 3.1)
        mul(rot, "Spine", E(4.0 * slump - 1.5 * sigh_in))
        mul(rot, "Chest", E(7.0 * slump * st.amp - 3.0 * sigh_in))
        mul(rot, "Neck", E(7.0 * slump - 1.5 * sigh_in))
        mul(rot, "Head", E(12.0 * slump * st.amp - 2.5 * sigh_in, 0, shake))
        for side, sx in (("L", 1.0), ("R", -1.0)):
            mul(rot, f"Shoulder.{side}", E(-7.0 * slump, sx * 5.0 * slump - sx * 4.0 * sigh_in * -1, 0))
            rot[f"LowerArm.{side}"] = slerp_m(rot[f"LowerArm.{side}"], E(-5.0), slump)
            B.hand(rot, side, "walk", slump)
        B.eyes(rot, 6.0 * slump, 0)
        out.append((rot, (0.0, 0.0, 0.004 * sigh_in - 0.008 * slump)))
    meta = dict(face="sad", attack=0.5, full=1.4, release=3.2, end=4.3)
    return out, T, meta


def g_explain(B, n):
    """Menjelaskan: kedua tangan di depan badan, telapak terbuka ke atas-dalam, ketukan penekanan, lalu membuka."""
    b, st = B.b, B.st
    T = 4.3
    beats = [0.95, 1.55, 2.15]
    out = []
    for i in range(n + 1):
        t = i / n * T
        rot = B.base(t)
        up = env(t, 0.15, 0.7, 3.25, 4.2)
        open_ = env(t, 2.45, 2.9, 3.2, 3.9)
        beat = sum(env(t, c - 0.14, c, c, c + 0.22) for c in beats)
        mul(rot, "Chest", E(-1.0 * up + 1.2 * beat))
        mul(rot, "Neck", E(1.5 * beat))
        mul(rot, "Head", E(2.5 * beat - 1.5 * open_, st.tilt * 3.0 * open_, 0))
        D, P = B.b.fk(rot)
        for side, sx in (("L", 1.0), ("R", -1.0)):
            S = P[f"UpperArm.{side}"]
            lead = 1.0 if side == st.hand else 0.55
            wrist = Vector((
                S.x - sx * (0.06 - 0.12 * open_) * B.k,
                B.chest_front - (0.24 + 0.03 * open_) * B.k,
                S.z - (0.33 + 0.045 * beat * lead) * B.k,
            ))
            fd = Vector((-sx * (0.35 - 0.6 * open_), -1.0, 0.15))
            pn = Vector((-sx * (0.55 - 0.4 * open_), 0.1, 0.85))
            hD = ex.hand_orientation(b, side, fd, pn)
            lag = 0.0 if side == st.hand else 0.07
            B.arm_to(rot, side, wrist, Vector((sx * 0.8, 0.5, -0.5)), hD, stagger(lambda x: env(x, 0.15 + lag, 0.7 + lag, 3.25, 4.2), t), twist=0.6)
            B.hand(rot, side, "palm_up", env(t, 0.3, 0.7, 3.2, 3.9))
        out.append((rot, (0.0, 0.0, 0.0)))
    meta = dict(face="engaged", attack=0.4, full=0.9, release=3.2, end=4.1, intensity=0.8)
    return out, T, meta


GESTURES = {
    "G_Surprised": (g_surprised, 0.004),
    "G_ThumbsUp": (g_thumbs_up, 0.006),
    "G_Wave": (g_wave, 0.006),
    "G_Nod": (g_nod, 0.004),
    "G_Point": (g_point, 0.008),
    "G_Think": (g_think, 0.005),
    "G_Confused": (g_confused, 0.006),
    "G_Scratch": (g_scratch, 0.005),
    "G_Clap": (g_clap, 0.005),
    "G_FistPump": (g_fist_pump, 0.006),
    "G_Sad": (g_sad, 0.008),
    "G_Explain": (g_explain, 0.008),
}


def build_all(body, poser, rc, ik, seed, only=None):
    """Mengembalikan [(nama, frames)] dan metadata per klip (detik nyata, sudah termasuk tempo karakter)."""
    st = Style(seed)
    B = Builder(body, poser, rc, st)
    clips = []
    meta = {"_style": dict(hand=st.hand, speed=round(st.speed, 3), amp=round(st.amp, 3))}
    for name, (fn, shift) in GESTURES.items():
        if only and name not in only:
            continue
        # tempo per karakter: klip dirancang dalam detik "desain", diputar ulang lebih cepat/lambat
        probe, T, m = fn(B, 4)
        n = max(8, round(T / st.speed * FPS))
        frames, T, m = fn(B, n)
        frames = rc.plant_feet(ik, frames, shift_amp=shift, shift_cycles=0.5, shift_phase=0.0)
        clips.append((name, frames))
        scale = 1.0 / st.speed
        mm = {k: (round(v * scale, 3) if isinstance(v, float) and k in ("attack", "full", "release", "end") else v) for k, v in m.items()}
        mm["duration"] = round(n / FPS, 3)
        mm["hand"] = st.hand
        meta[name] = mm
    return clips, meta
