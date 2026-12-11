"""Rig ekspresif AGORA (MS-1): tulang bahu, jari, mata; bobot kulitnya; shape key wajah; FK + IK lengan; pose tangan.

Dipanggil dari rig_character.py. Konvensi rotasi sama dengan Poser di sana: rot[nama] = matriks 3x3 sumbu dunia
(ruang armature, tubuh menghadap -Y, kiri karakter = +X, atas = +Z) RELATIF terhadap induknya, sehingga rotasi
dunia tulang D_anak = D_induk @ rot[anak]. Tulang yang tidak disebut di rot = identitas.

Tulang baru (semua deform):
  Shoulder.L/R        klavikula: pangkal leher -> sendi bahu. UpperArm kini anak Shoulder (klip lama tidak berubah
                      karena Shoulder identitas di sana).
  Thumb1..3.L/R       ibu jari: metakarpal (CMC), proksimal (MCP), distal (IP)
  Index/Middle/Ring/Pinky1..3.L/R   jari: proksimal (MCP), tengah (PIP), distal (DIP)
  Eye.L/R             bola mata (arah pandang)

Shape key wajah (FACS ringkas, bisa digabung di browser): BrowUp_L, BrowUp_R, BrowInnerUp, BrowDown, EyeWide,
Blink, Squint, Smile_L, Smile_R, Frown, JawOpen. Dibuat dari medan perpindahan halus di sekitar landmark wajah,
diterapkan sama pada kulit, alis, bulu mata, gigi, dan lidah supaya semua bergerak bersama.
"""

import math

import numpy as np
from mathutils import Matrix, Quaternion, Vector

import anatomy

D2R = math.pi / 180.0
FINGERS = anatomy.FINGERS
# Preset ekspresi wajah = campuran shape key. Diekspor ke extras armature (agora_expressions) sehingga browser
# memakai angka yang sama dengan yang diperiksa di Blender (gesture_lab.py).
EXPRESSIONS = {
    "neutral": {},
    "surprised": {"BrowUp_L": 1.0, "BrowUp_R": 1.0, "EyeWide": 1.0, "JawOpen": 0.5},
    "happy": {"Smile_L": 0.9, "Smile_R": 0.9, "Squint": 0.55, "JawOpen": 0.14, "BrowUp_L": 0.12, "BrowUp_R": 0.12},
    "sad": {"BrowInnerUp": 1.0, "Frown": 0.85, "Blink": 0.22, "BrowDown": 0.1},
    "confused": {"BrowUp_L": 0.85, "BrowDown": 0.3, "Smile_R": 0.25, "Frown": 0.25, "Squint": 0.12},
    "approval": {"Smile_L": 0.62, "Smile_R": 0.62, "Squint": 0.3, "BrowUp_L": 0.18, "BrowUp_R": 0.18},
    "thinking": {"BrowDown": 0.4, "Frown": 0.18, "Squint": 0.15, "BrowUp_R": 0.2},
    "engaged": {"BrowUp_L": 0.3, "BrowUp_R": 0.3, "Smile_L": 0.2, "Smile_R": 0.2},
    "neutral_focus": {"BrowDown": 0.15, "BrowUp_L": 0.15, "BrowUp_R": 0.15},
}
FACE_KEYS = ("BrowUp_L", "BrowUp_R", "BrowInnerUp", "BrowDown", "EyeWide", "Blink", "Squint", "Smile_L", "Smile_R", "Frown", "JawOpen")


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, dtype=np.float64) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def V(p):
    return Vector((float(p[0]), float(p[1]), float(p[2])))


def frame(a, b):
    """Matriks ortonormal: kolom [a, b_tegak_lurus_a, a x b]."""
    a = Vector(a).normalized()
    b = Vector(b)
    b = (b - a * a.dot(b)).normalized()
    c = a.cross(b)
    return Matrix(((a.x, b.x, c.x), (a.y, b.y, c.y), (a.z, b.z, c.z)))


def align2(src_a, src_b, dst_a, dst_b):
    """Rotasi yang memetakan src_a -> dst_a tepat dan src_b sedekat mungkin ke dst_b."""
    return frame(dst_a, dst_b) @ frame(src_a, src_b).transposed()


def rot_axis(axis, angle):
    return Matrix.Rotation(angle, 3, Vector(axis).normalized())


# ================================================================ 1. tulang
def add_bones(arm, lm, hands, face):
    """Dipanggil saat armature masih di EDIT mode (setelah build_armature membuat tulang dasar)."""
    eb = arm.data.edit_bones
    k = lm["H"] / 1.75

    def add(name, head, tail, parent, connect=False):
        b = eb.new(name)
        b.head, b.tail = V(head), V(tail)
        b.align_roll((1, 0, 0))
        b.parent = eb[parent]
        b.use_connect = connect
        return b

    for side, sx in (("L", 1.0), ("R", -1.0)):
        S = eb[f"UpperArm.{side}"].head.copy()
        # Sendi sternoklavikula: dekat garis tengah, sedikit di depan dan di bawah sendi bahu.
        sc = Vector((sx * 0.025 * k, S.y - 0.025 * k, S.z - 0.015 * k))
        add(f"Shoulder.{side}", sc, S, "Chest")
        eb[f"UpperArm.{side}"].parent = eb[f"Shoulder.{side}"]
        eb[f"UpperArm.{side}"].use_connect = False
        h = hands[side]
        for fname in FINGERS:
            pts = h["fingers"][fname]
            parent = f"Hand.{side}"
            for i in range(3):
                nm = f"{fname}{i + 1}.{side}"
                add(nm, pts[i], pts[i + 1], parent, connect=i > 0)
                parent = nm
        e = face["eyes"][side]
        c = e["c"]
        add(f"Eye.{side}", c, (c[0], c[1] - 1.6 * e["r"], c[2]), "Head")


EXTRA_PREFIX = tuple(FINGERS) + ("Eye",)


def is_extra(name):
    return name.startswith(EXTRA_PREFIX)


# ================================================================ 2. bobot kulit tambahan
def skin_extras(meshes, arm, lm, hands, face):
    """Setelah skin_meshes: bobot Hand.* dibagi ke tulang jari, bola mata ke Eye.*."""
    bones = arm.data.bones
    for obj in meshes:
        short = obj.name.split(".", 1)[-1].lower()
        if short.startswith("low-poly"):
            n = len(obj.data.vertices)
            co = anatomy._world(obj)
            for side, sx in (("L", 1.0), ("R", -1.0)):
                idx = [i for i in range(n) if co[i, 0] * sx > 0]
                obj.vertex_groups["Head"].remove(idx)
                obj.vertex_groups[f"Eye.{side}"].add(idx, 1.0, "REPLACE")
            continue
        if short != "body":
            continue
        co = anatomy._world(obj)
        for side in ("L", "R"):
            _split_hand(obj, co, bones, hands[side], side)


def _seg_param(p, a, b):
    ab = b - a
    L2 = float(ab @ ab)
    t = ((p - a) @ ab) / max(L2, 1e-12)
    return t, np.linalg.norm(p - (a + np.outer(np.clip(t, 0, 1), ab)), axis=1)


def _split_hand(obj, co, bones, h, side):
    hand_vg = obj.vertex_groups[f"Hand.{side}"]
    idx = np.array(sorted(h["member"].keys()))
    if len(idx) == 0:
        return
    # bobot Hand saat ini
    wh = np.zeros(len(idx))
    for j, vi in enumerate(idx):
        for g in obj.data.vertices[int(vi)].groups:
            if g.group == hand_vg.index:
                wh[j] = g.weight
    P = co[idx]
    member = np.array([h["member"][int(v)] for v in idx])
    k = h["k"]
    out = {f"{f}{i}.{side}": np.zeros(len(idx)) for f in FINGERS for i in (1, 2, 3)}
    keep_hand = wh.copy()
    for fname in FINGERS:
        J = [np.array(p) for p in h["fingers"][fname]]
        seg = [np.linalg.norm(J[i + 1] - J[i]) for i in range(3)]
        # posisi sepanjang rantai jari (0 = sendi pertama)
        f0 = (J[1] - J[0]) / seg[0]
        if fname == "Thumb":
            # Metakarpal ibu jari: kulit pangkal ibu jari (thenar) ikut sebagian, berdasarkan jarak ke ruasnya.
            t, dseg = _seg_param(P, J[0], J[1])
            near = np.exp(-((dseg / (0.016 * k)) ** 2)) * smoothstep(-0.25, 0.15, t)
            is_f = member == fname
            share1 = np.where(is_f, 1.0, np.minimum(0.85, near * (member == "palm")))
        else:
            is_f = member == fname
            # telapak di sekitar buku jari (MCP) ikut sebagian ke ruas proksimal jari terdekat
            t, dseg = _seg_param(P, J[0], J[1])
            spacing = 0.011 * k
            lat = np.exp(-((dseg / spacing) ** 2))
            share1 = np.where(is_f, 1.0, (member == "palm") * lat * smoothstep(-0.45, 0.05, t) * 0.9)
        # pembagian di dalam jari: sambungan antar ruas dicampur lembut (+-22% panjang ruas)
        s = np.zeros(len(idx))
        s_acc = 0.0
        cum = [0.0, seg[0], seg[0] + seg[1], seg[0] + seg[1] + seg[2]]
        # proyeksi ke polyline
        best_d = np.full(len(idx), np.inf)
        for i in range(3):
            tt, dd = _seg_param(P, J[i], J[i + 1])
            better = dd < best_d
            s = np.where(better, cum[i] + np.clip(tt, -0.6 if i == 0 else 0, 1.0 if i < 2 else 1.6) * seg[i], s)
            best_d = np.minimum(best_d, dd)
        b12 = smoothstep(cum[1] - 0.22 * seg[0], cum[1] + 0.22 * seg[1], s)
        b23 = smoothstep(cum[2] - 0.22 * seg[1], cum[2] + 0.25 * seg[2], s)
        w1 = (1 - b12)
        w2 = b12 * (1 - b23)
        w3 = b12 * b23
        if fname == "Thumb":
            # ruas 1 (metakarpal) mulai menerima bobot dari pangkal; telapak tetap sebagian di Hand
            base = smoothstep(-0.2, 0.35, s / seg[0])
            w1 = w1 * np.where(is_f, np.maximum(base, 0.55), 1.0)
        amount = keep_hand * share1
        out[f"{fname}1.{side}"] += amount * w1
        out[f"{fname}2.{side}"] += amount * w2
        out[f"{fname}3.{side}"] += amount * w3
        keep_hand = keep_hand - amount
    for j, vi in enumerate(idx):
        vi = int(vi)
        hand_vg.add([vi], float(max(0.0, keep_hand[j])), "REPLACE")
        for nm, w in out.items():
            if w[j] > 1e-4:
                obj.vertex_groups[nm].add([vi], float(w[j]), "REPLACE")


# ================================================================ 3. shape key wajah
def open_mouth_slit(meshes, face):
    """Hapus faces bibir dalam yang menjembatani bibir atas dan bawah (di depan gigi). Saat JawOpen, faces itu
    meregang menjadi "tirai" yang menutupi gigi seri sehingga hanya gigi di sudut yang terlihat (kesan taring).
    Saat mulut tertutup faces ini tersembunyi di dalam bibir. Verteks tidak dihapus: bobot dan shape key tetap."""
    import bmesh

    body = next((m for m in meshes if m.name.split(".", 1)[-1].lower() == "body"), None)
    if body is None:
        return 0
    E, M = face["eyes"], face["mouth"]
    k = abs(E["L"]["c"][0] - E["R"]["c"][0]) / 0.06
    co = anatomy._world(body)
    low = _lower_lip_mask(body, co, M, k)
    teeth_y = M.get("teeth_y")
    y_back = (teeth_y if teeth_y is not None else M["y"] + 0.012 * k) + 0.004 * k
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.faces.ensure_lookup_table()
    kill = []
    for f in bm.faces:
        vs = [v.index for v in f.verts]
        w = low[vs]
        c = co[vs].mean(0)
        if (w.max() > 0.5 and w.min() < 0.5 and abs(c[0]) < M["corner_x"] and abs(c[2] - M["z"]) < 0.012 * k
                and M["y"] + 0.0015 * k < c[1] < y_back):
            kill.append(f)
    if kill:
        bmesh.ops.delete(bm, geom=kill, context="FACES_ONLY")
        bm.to_mesh(body.data)
    bm.free()
    return len(kill)


def face_keys(meshes, face, lm):
    """Membuat shape key wajah pada semua mesh kepala (kulit, alis, bulu mata, gigi, lidah)."""
    E = face["eyes"]
    M = face["mouth"]
    k = abs(E["L"]["c"][0] - E["R"]["c"][0]) / 0.06  # skala wajah (jarak antar pupil ~6 cm)
    ec = 0.5 * (E["L"]["c"] + E["R"]["c"])
    targets = []
    for m in meshes:
        short = m.name.split(".", 1)[-1].lower()
        if short.startswith("low-poly") or short.startswith(("shoe",)):
            continue
        co = anatomy._world(m)
        if co[:, 2].max() < ec[2] - 0.16 * k:
            continue  # bukan bagian kepala
        targets.append((m, short))
    for m, short in targets:
        co = anatomy._world(m)
        nrm = _normals(m)
        kind = "skin"
        if short.startswith("eyelash"):
            kind = "lash"
        elif short.startswith("eyebrow"):
            kind = "brow"
        elif short.startswith("teeth"):
            kind = "teeth"
        elif short.startswith("tongue"):
            kind = "tongue"
        elif short != "body":
            kind = "hair"
        if not m.data.shape_keys:
            m.shape_key_add(name="Basis", from_mix=False)
        lower = _lower_lip_mask(m, co, M, k) if kind in ("skin", "teeth", "tongue") else None
        for key in FACE_KEYS:
            d = _field(key, co, nrm, kind, E, M, face, k, lower, m)
            if d is None or np.abs(d).max() < 1e-6:
                continue
            # Ekor Gaussian (<0,1 mm, tak terlihat) dinolkan dengan ramp halus: morph glTF jadi sparse, file tetap kecil.
            mag = np.linalg.norm(d, axis=1)
            eps = 1e-4
            d = d * np.clip((mag - eps) / eps, 0.0, 1.0)[:, None]
            if not np.any(mag > eps):
                continue
            sk = m.shape_key_add(name=key, from_mix=False)
            new = co + d
            sk.data.foreach_set("co", new.reshape(-1).astype(np.float32))
            sk.slider_min = 0.0
            sk.slider_max = 1.0
            sk.value = 0.0  # bobot awal morph di GLB = wajah netral


def _normals(m):
    n = len(m.data.vertices)
    out = np.empty(n * 3)
    m.data.vertices.foreach_get("normal", out)
    return out.reshape(n, 3)


def _lower_lip_mask(m, co, M, k):
    """1 untuk vertex rahang bawah (bibir bawah, dagu, gigi bawah), 0 untuk bibir atas. Tajam di dalam lebar mulut,
    landai di luar sudut mulut (pipi)."""
    x = np.abs(co[:, 0])
    cx = M["corner_x"]
    # garis celah: dari tengah (M.z) ke sudut (z_corner), parabola
    u = np.clip(x / max(cx, 1e-3), 0, 1.5)
    zl = M["z"] + (M["z_corner"] - M["z"]) * np.minimum(u, 1.0) ** 2
    soft = 0.0006 + 0.009 * smoothstep(cx * 0.75, cx * 1.4, x)
    below = 1.0 - smoothstep(zl - soft, zl + soft, co[:, 2])
    # vertex tepat di celah (bertumpuk): tentukan dari tetangga mesh
    exact = np.abs(co[:, 2] - zl) < 0.0007
    if exact.any():
        e = np.empty(len(m.data.edges) * 2, dtype=np.int32)
        m.data.edges.foreach_get("vertices", e)
        e = e.reshape(-1, 2)
        acc = np.zeros(len(co))
        cnt = np.zeros(len(co))
        dz = co[:, 2] - zl
        np.add.at(acc, e[:, 0], dz[e[:, 1]])
        np.add.at(acc, e[:, 1], dz[e[:, 0]])
        np.add.at(cnt, e[:, 0], 1)
        np.add.at(cnt, e[:, 1], 1)
        mean = acc / np.maximum(cnt, 1)
        below = np.where(exact & (x < cx * 0.9), (mean < 0).astype(float), below)
    return below


def _gauss(co, c, sx, sy, sz):
    d = (co - np.asarray(c)) / np.array([sx, sy, sz])
    return np.exp(-(d**2).sum(1))


def _tangent_up(nrm):
    up = np.array([0.0, 0.0, 1.0])
    t = up - nrm * (nrm @ up)[:, None]
    ln = np.linalg.norm(t, axis=1, keepdims=True)
    return np.where(ln > 1e-6, t / np.maximum(ln, 1e-9), up)


def _rotate_about_x(co, center, angle_per_vertex):
    """Rotasi tiap vertex di sekitar sumbu X yang melewati center (sudut berbeda per vertex)."""
    rel = co - center
    c = np.cos(angle_per_vertex)
    s = np.sin(angle_per_vertex)
    y = rel[:, 1] * c - rel[:, 2] * s
    z = rel[:, 1] * s + rel[:, 2] * c
    out = rel.copy()
    out[:, 1] = y
    out[:, 2] = z
    return out + center - co


def _lid_weights(co, e, kind, upper, k):
    c = e["c"]
    r = e["r"]
    rho = np.linalg.norm(co - c, axis=1)
    lat = 1.0 - smoothstep(0.95 * r, 1.55 * r, np.abs(co[:, 0] - c[0]))
    front = smoothstep(c[1] + 0.2 * r, c[1] - 0.4 * r, co[:, 1])
    if kind == "lash":
        radial = np.ones(len(co))
    else:
        radial = 1.0 - smoothstep(r + 0.0015 * k, r + 0.008 * k, rho)
    if upper:
        vert = smoothstep(c[2] - 0.15 * r, c[2] + 0.25 * r, co[:, 2])
    else:
        vert = 1.0 - smoothstep(c[2] - 0.25 * r, c[2] + 0.1 * r, co[:, 2])
    return radial * lat * vert * front


def _teeth_lower(m, co):
    """1 untuk gigi dan gusi rahang bawah (ikut JawOpen), 0 untuk rahang atas."""
    e = np.empty(len(m.data.edges) * 2, dtype=np.int32)
    m.data.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    n = len(co)
    parent = np.arange(n)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b in e:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    roots = np.array([find(i) for i in range(n)])
    zs = co[:, 2]
    lo, hi = zs.min(), zs.max()
    uniq = np.unique(roots)
    if len(uniq) >= 8:
        # Gigi MPFB (teeth_base): tiap gigi dan tiap gusi komponen terpisah, sama banyak di rahang atas dan bawah
        # (16 gigi + 2 gusi per rahang). Gigi atas dan bawah bertumpuk rapat saat mulut tertutup, jadi histogram
        # per vertex tidak menemukan celahnya; median pusat-komponen memisahkan kedua rahang dengan tepat.
        means = {r: zs[roots == r].mean() for r in uniq}
        z_mid = float(np.median(list(means.values())))
        return np.array([1.0 if means[r] < z_mid else 0.0 for r in roots])
    # Satu atau sedikit komponen: bidang oklusi = ketinggian dengan vertex paling jarang di tengah rentang.
    hist, edges = np.histogram(zs, bins=40, range=(lo, hi))
    a, b = 12, 29
    j = a + int(np.argmin(hist[a:b]))
    z_gap = 0.5 * (edges[j] + edges[j + 1])
    out = np.zeros(n)
    for r in np.unique(roots):
        idx = roots == r
        zc = zs[idx]
        if zc.max() - zc.min() < 0.6 * (hi - lo):
            out[idx] = 1.0 if zc.mean() < z_gap else 0.0
        else:
            out[idx] = (zc < z_gap).astype(float)  # satu komponen memuat kedua lengkung: pisah per vertex
    return out


def _field(key, co, nrm, kind, E, M, face, k, lower, m_obj=None):
    n = len(co)
    d = np.zeros((n, 3))
    x = co[:, 0]
    if kind in ("teeth", "tongue") and key != "JawOpen":
        return None
    if kind == "hair":
        return None
    side = {"L": smoothstep(-0.006 * k, 0.006 * k, x), "R": 1 - smoothstep(-0.006 * k, 0.006 * k, x)}
    B = face["brows"]
    if key in ("BrowUp_L", "BrowUp_R"):
        s = key[-1]
        b = B[s]
        c = b["c"]
        span = abs(b["outer"][0] - b["inner"][0])
        g = _gauss(co, (c[0], c[1], c[2] + 0.004 * k), 0.75 * span + 0.006 * k, 0.05, 0.016 * k)
        # di atas alis turun pelan (dahi ikut) dan habis sebelum garis rambut, di bawah alis cepat habis (kelopak atas)
        above = smoothstep(c[2] - 0.013 * k, c[2] - 0.003 * k, co[:, 2]) * (1 - smoothstep(c[2] + 0.012 * k, c[2] + 0.032 * k, co[:, 2]))
        g = g * above * side[s]
        if kind != "lash":
            amp = 0.0078 * k
            d += _tangent_up(nrm) * (amp * g)[:, None] if kind == "skin" else np.array([0, 0.0012, 1.0]) * (amp * g)[:, None]
        return d
    if key == "BrowInnerUp":
        for s in ("L", "R"):
            b = B[s]
            gi = _gauss(co, b["inner"] + np.array([0, 0, 0.003 * k]), 0.011 * k, 0.05, 0.013 * k)
            go = _gauss(co, b["outer"], 0.01 * k, 0.05, 0.01 * k)
            above = smoothstep(b["c"][2] - 0.012 * k, b["c"][2] - 0.002 * k, co[:, 2])
            amp = (0.0058 * gi - 0.0014 * go) * k * above
            if kind == "lash":
                continue
            t = _tangent_up(nrm) if kind == "skin" else np.tile([0, 0.0, 1.0], (n, 1))
            d += t * amp[:, None]
            # alis dalam sedikit mendekat ke tengah
            d[:, 0] += -np.sign(b["inner"][0]) * 0.0012 * k * gi * above
        return d
    if key == "BrowDown":
        for s in ("L", "R"):
            b = B[s]
            g = _gauss(co, 0.6 * b["inner"] + 0.4 * b["c"], 0.016 * k, 0.05, 0.012 * k)
            above = smoothstep(b["c"][2] - 0.014 * k, b["c"][2] - 0.004 * k, co[:, 2])
            g = g * above
            if kind == "lash":
                continue
            d[:, 2] += -0.0042 * k * g
            d[:, 0] += -np.sign(b["c"][0]) * 0.0026 * k * g
            d[:, 1] += -0.0008 * k * g
        return d
    if key in ("EyeWide", "Blink", "Squint"):
        if kind == "brow":
            return None
        for s in ("L", "R"):
            e = E[s]
            phi_u = math.asin(max(-0.95, min(0.95, (e["z_up"] - e["c"][2]) / e["r"])))
            phi_l = math.asin(max(-0.95, min(0.95, (e["z_lo"] - e["c"][2]) / e["r"])))
            wu = _lid_weights(co, e, kind, True, k)
            wl = _lid_weights(co, e, kind, False, k)
            if key == "EyeWide":
                d += _rotate_about_x(co, e["c"], -9.0 * D2R * wu)
            elif key == "Blink":
                meet = phi_l + 0.28 * (phi_u - phi_l)
                d += _rotate_about_x(co, e["c"], (phi_u - meet) * 1.04 * wu)
                d += _rotate_about_x(co, e["c"], -(meet - phi_l) * 1.0 * wl)
            else:  # Squint: kelopak bawah naik + pipi naik, kelopak atas sedikit turun
                d += _rotate_about_x(co, e["c"], -0.26 * (phi_u - phi_l) * wl)
                d += _rotate_about_x(co, e["c"], 0.05 * (phi_u - phi_l) * wu)
                if kind == "skin":
                    cheek = _gauss(co, e["c"] + np.array([0.004 * np.sign(e["c"][0]) * k, -0.012 * k, -0.026 * k]), 0.016 * k, 0.03, 0.013 * k)
                    d[:, 2] += 0.0022 * k * cheek
                    d[:, 1] += -0.0010 * k * cheek
        return d
    if key in ("Smile_L", "Smile_R", "Frown"):
        if kind in ("brow", "lash"):
            return None
        sides = [key[-1]] if key != "Frown" else ["L", "R"]
        for s in sides:
            sx = 1.0 if s == "L" else -1.0
            cpt = np.array([sx * M["corner_x"], M["y_corner"], M["z_corner"]])
            g = _gauss(co, cpt, 0.013 * k, 0.03, 0.011 * k)
            gw = _gauss(co, cpt + np.array([sx * 0.006 * k, 0.004, 0.012 * k]), 0.016 * k, 0.03, 0.015 * k)  # pipi
            if key != "Frown":
                g = g * (smoothstep(-0.004 * k, 0.004 * k, x * sx) if True else 1)
                d[:, 0] += sx * 0.0036 * k * g
                d[:, 1] += 0.0024 * k * g
                d[:, 2] += 0.0058 * k * g
                d[:, 2] += 0.0026 * k * gw
                d[:, 1] += -0.0014 * k * gw
                # bibir atas sedikit terangkat di dekat sudut (gigi atas tampak sedikit saat tersenyum lebar)
                gu = _gauss(co, np.array([sx * 0.55 * M["corner_x"], M["y"], M["z"] + 0.004 * k]), 0.009 * k, 0.03, 0.004 * k)
                d[:, 2] += 0.0012 * k * gu * (1 - (lower if lower is not None else 0))
            else:
                d[:, 2] += -0.0046 * k * g
                d[:, 1] += -0.0006 * k * g
                d[:, 0] += sx * 0.0008 * k * g
        if key == "Frown":
            # bibir bawah sedikit naik dan maju di tengah (cemberut), dagu mengerut
            gl = _gauss(co, np.array([0, M["y"], M["z"] - 0.008 * k]), 0.014 * k, 0.03, 0.007 * k)
            d[:, 2] += 0.0009 * k * gl
            d[:, 1] += -0.0007 * k * gl
        return d
    if key == "JawOpen":
        if kind in ("brow", "lash"):
            return None
        pivot = np.array([0.0, M["y"] + 0.08 * k, M["z"] + 0.032 * k])
        chin = face["chin"]
        w = lower.copy() if lower is not None else np.zeros(n)
        if kind == "skin":
            # Bibir bawah dekat sudut mulut ikut lebih sedikit: bukaan mulut berbentuk oval, bukan kotak.
            cx = M["corner_x"]
            u = np.clip(np.abs(x) / max(cx, 1e-3), 0, 1.3)
            zl = M["z"] + (M["z_corner"] - M["z"]) * np.minimum(u, 1.0) ** 2
            lipness = 1 - smoothstep(0.004 * k, 0.014 * k, zl - co[:, 2])
            taper = np.clip(1 - u**2, 0, 1) ** 0.6 * 0.55 + 0.45
            w = w * (1 - lipness * (1 - taper))
            # Bibir bawah melorot dan sedikit melipat keluar melewati rahang: ujung gigi seri bawah terlihat. Tanpa ini
            # gigi seri tertutup bibir dan yang tampak hanya gigi di sudut mulut (kesan "taring").
            evert = lower * lipness * np.clip(1 - u**2, 0, 1) if lower is not None else 0.0
            # Bibir atas bagian tengah sedikit terangkat: gigi seri atas terlihat, bukan hanya taring di sudut.
            up_lip = (1 - lower if lower is not None else 1.0) * (1 - smoothstep(0.003 * k, 0.013 * k, co[:, 2] - zl))
            lift = up_lip * np.clip(1 - (u / 0.85) ** 2, 0, 1)
            # rahang: lebar dibatasi, ke bawah memudar ke leher, ke belakang memudar sebelum telinga
            lat = 1.0 - smoothstep(0.045 * k, 0.07 * k, np.abs(x))
            down = smoothstep(chin[2] - 0.045 * k, chin[2] - 0.008 * k, co[:, 2])
            back = 1.0 - smoothstep(M["y"] + 0.045 * k, M["y"] + 0.085 * k, co[:, 1])
            w = w * lat * down * back
        elif kind == "tongue":
            w = np.full(n, 0.7)
        elif kind == "teeth":
            w = _teeth_lower(m_obj, co)
        # rahang berputar di sendi temporomandibular, kondilus ikut maju sedikit (bibir bawah tidak masuk ke gigi atas)
        d += _rotate_about_x(co, pivot, 11.0 * D2R * w)
        d[:, 1] += -0.0035 * k * w
        if kind == "skin":
            d[:, 2] += -0.0035 * k * evert * lat * back
            d[:, 1] += -0.0012 * k * evert * lat * back
            d[:, 2] += 0.007 * k * lift * back
        return d
    return None


# ================================================================ 4. FK dan IK
class Body:
    """Data rangka diam + FK untuk menghitung posisi sendi dari kamus rot (konvensi Poser)."""

    def __init__(self, arm, lm, hands, face, meshes):
        self.arm = arm
        self.meshes = meshes
        self.lm = lm
        self.hands = hands
        self.face = face
        self.k = lm["H"] / 1.75
        self.head = {b.name: Vector(b.head_local) for b in arm.data.bones}
        self.tail = {b.name: Vector(b.tail_local) for b in arm.data.bones}
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
        self.dir = {n: (self.tail[n] - self.head[n]).normalized() for n in self.head}
        self.order = [b.name for b in arm.data.bones]
        # rangka tangan diam: arah jari tengah, normal telapak, titik kontak telapak
        self.hand_rest = {}
        for side in ("L", "R"):
            h = hands[side]
            W = V(h["wrist"])
            mid = V(h["fingers"]["Middle"][0])
            fd = (mid - W).normalized()
            pn = V(h["palm_n"]).normalized()
            pn = (pn - fd * fd.dot(pn)).normalized()
            body = next(m for m in meshes if m.name.split(".", 1)[-1].lower() == "body")
            P = anatomy._world(body)
            pc = 0.5 * (np.array(W) + np.array(mid))
            near = P[np.linalg.norm(P - pc, axis=1) < 0.03 * self.k]
            proj = (near - pc) @ np.array(pn)
            contact = V(pc) + pn * float(proj.max() if len(proj) else 0.012 * self.k)
            back = V(pc) + pn * float(proj.min() if len(proj) else -0.012 * self.k)
            self.hand_rest[side] = dict(W=self.head[f"Hand.{side}"], fd=fd, pn=pn, contact=contact, back=back, mid=mid)
        self.head_pts = anatomy.head_surface(meshes, lm)
        hc = self.head_pts
        self.head_center = V(((hc[:, 0].max() + hc[:, 0].min()) / 2, (hc[:, 1].max() + hc[:, 1].min()) / 2, (hc[:, 2].max() + lm["head_base_z"]) / 2))

    def fk(self, rot, hips_loc=(0, 0, 0)):
        D = {}
        P = {}
        for n in self.order:
            m = rot.get(n)
            m = m if isinstance(m, Matrix) else Matrix.Identity(3)
            p = self.parent[n]
            if p is None:
                D[n] = m
                P[n] = self.head[n] + Vector(hips_loc)
            else:
                D[n] = D[p] @ m
                P[n] = P[p] + D[p] @ (self.head[n] - self.head[p])
        return D, P

    def head_point(self, direction, lift=0.0):
        """Titik permukaan kepala (kulit atau rambut, mana yang paling luar) ke arah `direction` dari pusat kepala."""
        dvec = np.array(Vector(direction).normalized())
        rel = self.head_pts - np.array(self.head_center)
        along = rel @ dvec
        perp = np.linalg.norm(rel - np.outer(along, dvec), axis=1)
        cone = along[(perp < 0.02 * self.k) & (along > 0)]
        R = float(cone.max()) if len(cone) else 0.1 * self.k
        return self.head_center + Vector(dvec) * (R + lift)

    def surface_normal(self, point, radius=0.03):
        rel = self.head_pts - np.array(point)
        m = np.linalg.norm(rel, axis=1) < radius * self.k
        pts = self.head_pts[m]
        if len(pts) < 6:
            return (Vector(point) - self.head_center).normalized()
        c = pts.mean(0)
        _, _, vt = np.linalg.svd(pts - c)
        n = Vector(vt[2])
        if n.dot(Vector(point) - self.head_center) < 0:
            n = -n
        return n.normalized()


def solve_arm(body, rot, side, wrist_target, pole, hand_D=None, twist_share=0.6, hips_loc=(0, 0, 0)):
    """IK dua tulang untuk lengan: pergelangan ke wrist_target, siku condong ke arah `pole` (vektor dunia).
    hand_D (opsional) = rotasi dunia telapak yang diinginkan (dari hand_orientation). Puntiran lengan bawah
    dibagi: twist_share ke lengan bawah, sisanya di pergelangan (supaya kulit tidak terpelintir di satu titik)."""
    ua, la, hd = f"UpperArm.{side}", f"LowerArm.{side}", f"Hand.{side}"
    for n in (ua, la, hd):
        rot.pop(n, None)
    D, P = body.fk(rot, hips_loc)
    S = P[ua]
    L1 = (body.head[la] - body.head[ua]).length
    L2 = (body.head[hd] - body.head[la]).length
    T = Vector(wrist_target)
    d = T - S
    dist = min(max(d.length, abs(L1 - L2) + 1e-4), (L1 + L2) * 0.9995)
    dh = d.normalized()
    cos_a = (L1 * L1 + dist * dist - L2 * L2) / (2 * L1 * dist)
    alpha = math.acos(max(-1.0, min(1.0, cos_a)))
    pl = Vector(pole)
    perp = pl - dh * pl.dot(dh)
    if perp.length < 1e-6:
        perp = Vector((0, 0, -1)) - dh * (-dh.z)
    perp.normalize()
    Epos = S + (dh * math.cos(alpha) + perp * math.sin(alpha)) * L1
    W2 = S + dh * dist
    u1 = (Epos - S).normalized()
    u2 = (W2 - Epos).normalized()
    axis = u1.cross(u2)
    if axis.length < 1e-4:
        axis = u1.cross(-perp)
    axis.normalize()
    rest_axis_ua = body.dir[ua].cross(Vector((0, -1, 0))).normalized()
    rest_axis_la = body.dir[la].cross(Vector((0, -1, 0))).normalized()
    Dua = align2(body.dir[ua], rest_axis_ua, u1, axis)
    Dla = align2(body.dir[la], rest_axis_la, u2, axis)
    Dpar = D[body.parent[ua]]
    rot[ua] = Dpar.inverted() @ Dua
    if hand_D is not None:
        rel = Dla.inverted() @ hand_D
        tw = _twist_angle(rel, body.dir[la])
        Dla = Dla @ rot_axis(body.dir[la], twist_share * tw)
        rot[la] = Dua.inverted() @ Dla
        rot[hd] = Dla.inverted() @ hand_D
    else:
        rot[la] = Dua.inverted() @ Dla
        rot[hd] = Matrix.Identity(3)
    return Epos, W2


def _twist_angle(R, axis):
    q = R.to_quaternion()
    a = Vector(axis).normalized()
    proj = a * Vector((q.x, q.y, q.z)).dot(a)
    tw = Quaternion((q.w, proj.x, proj.y, proj.z))
    if tw.magnitude < 1e-9:
        return 0.0
    tw.normalize()
    ang = 2 * math.atan2(Vector((tw.x, tw.y, tw.z)).dot(a), tw.w)
    return math.atan2(math.sin(ang), math.cos(ang))


def hand_orientation(body, side, finger_dir, palm_normal):
    """Rotasi dunia telapak: arah jari tengah -> finger_dir, normal telapak -> palm_normal (sedekat mungkin)."""
    hr = body.hand_rest[side]
    return align2(hr["fd"], hr["pn"], Vector(finger_dir).normalized(), Vector(palm_normal).normalized())


def wrist_for_contact(body, side, hand_D, contact_point, use="contact"):
    """Posisi pergelangan agar titik kontak telapak (sisi dalam) jatuh di contact_point."""
    hr = body.hand_rest[side]
    return Vector(contact_point) - hand_D @ (hr[use] - hr["W"])


# ================================================================ 5. pose jari
# Sudut dalam derajat. Jari: (MCP, PIP, DIP, buka-ke-samping). Ibu jari: (fleksi CMC, abduksi CMC, MCP, IP).
HAND_POSES = {
    "relaxed": {"Thumb": (8, 10, 10, 12), "Index": (10, 18, 10, 0), "Middle": (14, 24, 13, 0), "Ring": (18, 28, 15, 0), "Pinky": (22, 30, 16, 0)},
    "walk": {"Thumb": (10, 12, 12, 14), "Index": (14, 24, 14, 0), "Middle": (18, 30, 16, 0), "Ring": (22, 34, 18, 0), "Pinky": (26, 36, 18, 0)},
    "open": {"Thumb": (-4, 22, 0, 0), "Index": (2, 4, 2, -7), "Middle": (2, 4, 2, -2), "Ring": (3, 5, 3, 3), "Pinky": (4, 6, 3, 9)},
    "flat": {"Thumb": (4, 6, 2, 2), "Index": (2, 2, 1, -2), "Middle": (2, 2, 1, 0), "Ring": (2, 2, 1, 1), "Pinky": (3, 3, 1, 3)},
    "cup": {"Thumb": (6, 18, 8, 6), "Index": (16, 18, 10, -4), "Middle": (16, 18, 10, 0), "Ring": (18, 20, 11, 3), "Pinky": (20, 22, 12, 6)},
    "fist": {"Thumb": (32, -2, 38, 28), "Index": (84, 98, 60, 0), "Middle": (88, 100, 62, 0), "Ring": (90, 100, 62, 0), "Pinky": (92, 98, 60, 0)},
    "thumbs_up": {"Thumb": (-14, 24, -8, -12), "Index": (86, 100, 62, 0), "Middle": (90, 100, 62, 0), "Ring": (92, 100, 62, 0), "Pinky": (94, 98, 60, 0)},
    "point": {"Thumb": (28, 4, 34, 22), "Index": (2, 4, 4, -2), "Middle": (78, 96, 58, 0), "Ring": (86, 98, 60, 0), "Pinky": (90, 96, 58, 0)},
    "chin": {"Thumb": (-6, 26, 4, 0), "Index": (40, 62, 36, 0), "Middle": (58, 80, 46, 0), "Ring": (64, 84, 48, 0), "Pinky": (70, 84, 46, 0)},
    "scratch": {"Thumb": (10, 18, 14, 10), "Index": (30, 50, 30, -3), "Middle": (32, 52, 32, 0), "Ring": (34, 54, 32, 3), "Pinky": (36, 54, 30, 6)},
    "palm_up": {"Thumb": (-6, 26, 4, 4), "Index": (8, 12, 6, -5), "Middle": (10, 14, 7, -1), "Ring": (13, 17, 9, 3), "Pinky": (16, 20, 10, 7)},
}


def finger_axes(body, side):
    """Sumbu tekuk dan buka tiap ruas jari dalam ruang diam (dihitung sekali)."""
    h = body.hands[side]
    pn = body.hand_rest[side]["pn"]
    fd = body.hand_rest[side]["fd"]
    sx = 1.0 if side == "L" else -1.0
    axes = {}
    across = (V(h["fingers"]["Pinky"][0]) - V(h["fingers"]["Index"][0])).normalized()  # telunjuk -> kelingking
    for f in FINGERS:
        for i in (1, 2, 3):
            nm = f"{f}{i}.{side}"
            dvec = body.dir[nm]
            if f == "Thumb":
                # Ibu jari menekuk ke arah telapak dan kelingking; abduksi menjauhkannya dari telapak.
                toward = (pn * 0.75 + across * 0.65).normalized()
                curl = dvec.cross(toward).normalized()
                abd = dvec.cross(pn).normalized()
                # tanda abduksi: rotasi positif menjauhkan ujung dari telapak (ke -pn)
                if abd.cross(dvec).dot(pn) > 0:
                    abd = -abd
            else:
                curl = dvec.cross(pn).normalized()
                abd = pn.copy()
                # tanda buka: positif = menjauh dari jari tengah ke arah kelingking
                if abd.cross(dvec).dot(across) < 0:
                    abd = -abd
            # tanda tekuk: rotasi positif membawa ujung ke sisi telapak
            if curl.cross(dvec).dot(pn) < 0:
                curl = -curl
            axes[nm] = (curl, abd)
    return axes


def pose_hand(body, rot, side, pose, amount=1.0, base="relaxed", axes_cache={}):
    """Mengisi rot jari dari preset (atau campuran preset dasar -> pose dengan bobot `amount`)."""
    key = (id(body), side)
    if key not in axes_cache:
        axes_cache[key] = finger_axes(body, side)
    axes = axes_cache[key]
    p1 = HAND_POSES[pose] if isinstance(pose, str) else pose
    p0 = HAND_POSES[base] if isinstance(base, str) else base
    for f in FINGERS:
        a = [p0[f][i] + (p1[f][i] - p0[f][i]) * amount for i in range(4)]
        if f == "Thumb":
            flex, abd, mcp, ip = a
            c1, ab1 = axes[f"Thumb1.{side}"]
            rot[f"Thumb1.{side}"] = rot_axis(c1, flex * D2R) @ rot_axis(ab1, abd * D2R)
            rot[f"Thumb2.{side}"] = rot_axis(axes[f"Thumb2.{side}"][0], mcp * D2R)
            rot[f"Thumb3.{side}"] = rot_axis(axes[f"Thumb3.{side}"][0], ip * D2R)
        else:
            mcp, pip, dip, spread = a
            c1, ab1 = axes[f"{f}1.{side}"]
            rot[f"{f}1.{side}"] = rot_axis(c1, mcp * D2R) @ rot_axis(ab1, spread * D2R)
            rot[f"{f}2.{side}"] = rot_axis(axes[f"{f}2.{side}"][0], pip * D2R)
            rot[f"{f}3.{side}"] = rot_axis(axes[f"{f}3.{side}"][0], dip * D2R)


def thumb_direction(body, side, pose="thumbs_up"):
    """Arah ibu jari (ruang telapak diam) setelah pose diterapkan: dipakai untuk mengarahkan jempol ke atas."""
    rot = {}
    pose_hand(body, rot, side, pose)
    m1 = rot[f"Thumb1.{side}"]
    m2 = m1 @ rot[f"Thumb2.{side}"]
    m3 = m2 @ rot[f"Thumb3.{side}"]
    return (m1 @ body.dir[f"Thumb1.{side}"] * 0.2 + m2 @ body.dir[f"Thumb2.{side}"] * 0.4 + m3 @ body.dir[f"Thumb3.{side}"] * 0.4).normalized()

