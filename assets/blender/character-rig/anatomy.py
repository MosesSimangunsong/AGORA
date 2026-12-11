"""Landmark anatomi halus untuk rig ekspresif AGORA (MS-1): jari, bahu, mata, alis, mulut.

Dipakai oleh rig_character.py. Semua landmark dibaca dari bentuk mesh MPFB (A-pose, menghadap -Y, atas +Z),
jadi berlaku untuk ke-50 karakter dengan proporsi berbeda tanpa angka tetap per karakter.

Jari: graf Reeb dari jarak geodesik (diukur dari pergelangan menyusuri permukaan kulit). Ujung jari adalah
puncak jarak geodesik; mengikuti potongan sejajar (level set) dari ujung ke pangkal memberi sumbu tengah tiap
jari sampai titik ia menyatu dengan telapak (sela jari). Dari situ sendi MCP, PIP, DIP diperkirakan dengan
perbandingan ruas jari manusia (proksimal : tengah : distal = 1 : 0,56 : 0,40).

Wajah: pusat dan jari-jari bola mata dari sphere fit mesh `low-poly`; alis dari mesh eyebrow; celah bibir dan
sudut mulut dari rongga mulut di belakang bibir (titik-titik yang lebih dalam dari permukaan depan).
"""

import heapq
from collections import defaultdict

import numpy as np

FINGERS = ("Thumb", "Index", "Middle", "Ring", "Pinky")


def _world(obj):
    n = len(obj.data.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", co)
    return co.reshape(n, 3)


def _edges(obj):
    e = np.empty(len(obj.data.edges) * 2, dtype=np.int32)
    obj.data.edges.foreach_get("vertices", e)
    return e.reshape(-1, 2)


def _weld(points, tol=1e-5):
    """Indeks gabungan untuk titik yang sama posisinya (glTF memecah vertex di sambungan UV)."""
    keys = np.round(points / tol).astype(np.int64)
    _, inv = np.unique(keys, axis=0, return_inverse=True)
    return inv.reshape(-1)


def _components(nodes, adj):
    nodes = set(nodes)
    out = []
    seen = set()
    for s in nodes:
        if s in seen:
            continue
        comp = []
        st = [s]
        seen.add(s)
        while st:
            x = st.pop()
            comp.append(x)
            for y in adj[x]:
                if y in nodes and y not in seen:
                    seen.add(y)
                    st.append(y)
        out.append(comp)
    return out


# ---------------------------------------------------------------- tangan
def hand_landmarks(body, lm, side):
    """Sendi jari satu tangan (sisi 'L' = +X). Mengembalikan dict:
    fingers[name] = [p0, p1, p2, p3] (kepala tulang 1..3 dan ujung), palm_n (normal telapak, menunjuk ke sisi
    telapak), mask (indeks vertex body yang termasuk tangan), member (indeks vertex -> nama jari atau 'palm'),
    s (posisi vertex sepanjang sumbu jarinya, dalam satuan panjang)."""
    sx = 1.0 if side == "L" else -1.0
    P = _world(body)
    E = _edges(body)
    W = np.array(lm["W"]) * np.array([sx, 1, 1])
    d = np.array(lm["arm_dir"]) * np.array([sx, 1, 1])
    k = lm["H"] / 1.75
    t = (P - W) @ d
    # Tangan: di luar pergelangan (sedikit ke lengan bawah sebagai benih), di sisi ini, dekat garis lengan.
    radial = np.linalg.norm((P - W) - np.outer(t, d), axis=1)
    hand = np.where((t > -0.045 * k) & (P[:, 0] * sx > 0.12 * k) & (radial < 0.14 * k))[0]
    weld = _weld(P[hand])
    nW = weld.max() + 1
    pos = np.zeros((nW, 3))
    pos[weld] = P[hand]
    local = -np.ones(len(P), dtype=np.int64)
    local[hand] = weld
    adj = defaultdict(set)
    for a, b in E:
        la, lb = local[a], local[b]
        if la >= 0 and lb >= 0 and la != lb:
            adj[la].add(lb)
            adj[lb].add(la)
    # Komponen terbesar = tangan (buang potongan lengan baju dsb.)
    comps = _components(range(nW), adj)
    main = max(comps, key=len)
    keep = set(main)
    tw = (pos - W) @ d
    # Benih = pita paling dekat lengan. Kulit lengan di balik lengan baju panjang dihapus MPFB, jadi mesh bisa baru
    # mulai tepat di pergelangan: ambang ikut naik ke ujung terdekat yang benar-benar ada.
    thr = max(-0.03 * k, min(tw[i] for i in main) + 0.012 * k)
    seeds = [i for i in main if tw[i] < thr]
    # Dijkstra geodesik dari pangkal (lengan bawah).
    dist = np.full(nW, np.inf)
    pq = []
    for s in seeds:
        dist[s] = 0.0
        pq.append((0.0, s))
    heapq.heapify(pq)
    while pq:
        dd, x = heapq.heappop(pq)
        if dd > dist[x]:
            continue
        for y in adj[x]:
            if y not in keep:
                continue
            nd = dd + float(np.linalg.norm(pos[x] - pos[y]))
            if nd < dist[y]:
                dist[y] = nd
                heapq.heappush(pq, (nd, y))
    # Merge tree superlevel-set: vertex dimasukkan dari jarak geodesik terbesar ke terkecil (union-find).
    # Tiap puncak lokal (ujung jari, tonjolan kecil) memulai komponen; persistensi = tinggi puncak - tinggi saat
    # komponennya menyatu dengan komponen berpuncak lebih tinggi. Lima puncak paling persisten = lima jari.
    nodes = [i for i in main if np.isfinite(dist[i])]
    order_desc = sorted(nodes, key=lambda i: -dist[i])

    def run_union(track=None):
        parent = {}
        peak = {}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        death = {}
        sig = {}  # akar -> set puncak penting di komponen ini
        web = {}
        for v in order_desc:
            parent[v] = v
            peak[v] = v
            sig[v] = {v} if track and v in track else set()
            for y in adj[v]:
                if y not in parent:
                    continue
                a, b = find(v), find(y)
                if a == b:
                    continue
                # elder rule: puncak lebih rendah mati di sini
                pa, pb = peak[a], peak[b]
                hi, lo = (a, b) if dist[pa] >= dist[pb] else (b, a)
                if track is None:
                    if peak[lo] != v:
                        death[peak[lo]] = dist[v]
                else:
                    if sig[a] and sig[b]:
                        for tip in sig[a] | sig[b]:
                            web.setdefault(tip, dist[v])
                    sig[hi] = sig[hi] | sig[lo]
                parent[lo] = hi
        return death, web

    death, _ = run_union()
    gmax_node = order_desc[0]
    pers = {p: dist[p] - dv for p, dv in death.items()}
    pers[gmax_node] = dist[gmax_node]
    tips = sorted(pers, key=lambda p: -pers[p])[:5]
    if len(tips) < 5 or pers[tips[-1]] < 0.01 * k:
        raise RuntimeError(f"tangan {side}: jari tidak terdeteksi lengkap ({[round(pers[p], 3) for p in tips]})")
    _, web = run_union(set(tips))

    def region(tip):
        """Wilayah jari: komponen {dist > web(tip)} yang memuat ujungnya."""
        g0 = web[tip]
        seen = {tip}
        st = [tip]
        while st:
            x = st.pop()
            for y in adj[x]:
                if y not in seen and dist[y] > g0:
                    seen.add(y)
                    st.append(y)
        return seen

    regions = {p: region(p) for p in tips}

    def axis_of(p):
        reg = np.array(sorted(regions[p]))
        g = dist[reg]
        g0 = web[p]
        bins = np.linspace(g0, dist[p], 7)
        pts = []
        for a, b in zip(bins[:-1], bins[1:]):
            m = (g >= a) & (g < b)
            if m.sum():
                pts.append(pos[reg[m]].mean(0))
        return np.array(pts), pos[p]

    # Ibu jari: menyatu paling dekat ke pergelangan (sela ibu jari paling dalam).
    thumb = min(tips, key=lambda p: web[p])
    others = [p for p in tips if p != thumb]
    branches = {p: dict(nodes=regions[p]) for p in tips}

    # Lebar tangan: urutkan 4 jari menurut jarak dari ibu jari (telunjuk paling dekat).
    th_pts, th_tip = axis_of(thumb)
    base_t = th_pts[0]
    others = sorted(others, key=lambda i: np.linalg.norm(axis_of(i)[0][0] - base_t))
    order = [thumb] + others
    fingers = {}
    for name, i in zip(FINGERS, order):
        pts, tip = axis_of(i)
        w0 = pts[0]
        # arah jari: dari sela ke ujung (rata-rata sumbu tengah)
        f = tip - w0
        Lv = float(np.linalg.norm(f))
        f = f / Lv
        if name == "Thumb":
            # Ibu jari: metakarpal (CMC -> MCP), proksimal (MCP -> IP), distal (IP -> ujung).
            mcp = w0 + f * 0.08 * Lv
            ip = w0 + f * 0.56 * Lv
            meta = 1.25 * float(np.linalg.norm(ip - mcp))
            cmc = mcp - f * meta
            # CMC menempel di pangkal telapak: tarik sedikit ke arah pergelangan dan ke tengah tangan
            cmc = cmc + (W - cmc) * 0.25
            fingers[name] = [cmc, mcp, ip, tip]
        else:
            Pp = Lv / 1.46
            mcp = w0 - f * 0.5 * Pp
            pip = mcp + f * Pp
            dip = pip + f * 0.56 * Pp
            fingers[name] = [mcp, pip, dip, tip]
    # Normal telapak: bidang MCP keempat jari + pergelangan; tanda: ibu jari berada di sisi telapak.
    mcps = np.array([fingers[n][0] for n in FINGERS[1:]])
    across = mcps[-1] - mcps[0]
    along = mcps.mean(0) - W
    n = np.cross(along, across)
    n /= np.linalg.norm(n)
    # Pada A-pose MPFB telapak menghadap ke badan dan sedikit ke belakang: arah -X (untuk tangan kiri).
    if n[0] * sx > 0:
        n = -n
    # Keanggotaan vertex: cabang jari -> nama jari; selain itu telapak.
    member = {}
    for name, i in zip(FINGERS, order):
        for node in branches[i]["nodes"]:
            member[node] = name
    vmember = {}
    for vi, li in zip(hand, weld):
        if li in keep:
            vmember[int(vi)] = member.get(li, "palm")
    return dict(fingers=fingers, palm_n=n, wrist=W, hand_dir=d, member=vmember, k=k)


# ---------------------------------------------------------------- wajah
def face_landmarks(meshes):
    by = {}
    for m in meshes:
        short = m.name.split(".", 1)[-1].lower()
        by[short] = m
    body = next(m for k, m in by.items() if k == "body")
    eye = next(m for k, m in by.items() if k.startswith("low-poly"))
    brow = next((m for k, m in by.items() if k.startswith("eyebrow")), None)
    teeth = next((m for k, m in by.items() if k.startswith("teeth")), None)
    P = _world(body)
    E = _world(eye)
    eyes = {}
    for side, sx in (("L", 1.0), ("R", -1.0)):
        e = E[E[:, 0] * sx > 0]
        A = np.c_[2 * e, np.ones(len(e))]
        f = (e**2).sum(1)
        c, *_ = np.linalg.lstsq(A, f, rcond=None)
        cen = c[:3]
        r = float(np.sqrt(c[3] + cen @ cen))
        # Celah kelopak: vertex badan yang menempel pada bola mata di depan; batas atas dan bawah di tengah mata.
        dd = np.linalg.norm(P - cen, axis=1)
        near = P[(dd < r + 0.004) & (P[:, 1] < cen[1] - 0.3 * r)]
        mid = near[np.abs(near[:, 0] - cen[0]) < 0.25 * r]
        if len(mid) < 4:
            mid = near
        z_up = float(np.percentile(mid[:, 2], 85))
        z_lo = float(np.percentile(mid[:, 2], 15))
        eyes[side] = dict(c=cen, r=r, z_up=z_up, z_lo=z_lo, near=near)
    brows = {}
    if brow is not None:
        B = _world(brow)
        for side, sx in (("L", 1.0), ("R", -1.0)):
            b = B[B[:, 0] * sx > 0]
            inner = b[np.argmin(np.abs(b[:, 0]))]
            outer = b[np.argmax(np.abs(b[:, 0]))]
            brows[side] = dict(c=b.mean(0), inner=inner, outer=outer)
    else:
        for side in ("L", "R"):
            c = eyes[side]["c"] + np.array([0, -0.004, 0.018])
            brows[side] = dict(c=c, inner=c - np.array([0.015 * (1 if side == "L" else -1), 0, 0]), outer=c)
    # Mulut: celah bibir di garis tengah dan sudut mulut dari rongga di belakang bibir.
    if teeth is not None:
        T = _world(teeth)
        tz0, tz1, ty = float(T[:, 2].min()), float(T[:, 2].max()), float(T[:, 1].min())
    else:
        ec = 0.5 * (eyes["L"]["c"] + eyes["R"]["c"])
        tz0, tz1, ty = ec[2] - 0.11, ec[2] - 0.055, ec[1] - 0.02
    zone = P[(P[:, 2] > tz0) & (P[:, 2] < tz1) & (P[:, 1] < ty + 0.004)]
    corner_x = 0.0
    slit = []
    for x0 in np.arange(0.0, 0.045, 0.002):
        m = zone[np.abs(zone[:, 0] - x0) < 0.001]
        if len(m) == 0:
            continue
        front = m[:, 1].min()
        inner = m[m[:, 1] > front + 0.003]
        if len(inner) >= 3:
            corner_x = x0
            # celah: titik dalam yang bertumpuk paling rapat (bibir atas dan bawah bertemu)
            zs = np.sort(inner[:, 2])
            gaps = np.diff(zs)
            j = int(np.argmin(gaps[: max(1, len(gaps))])) if len(gaps) else 0
            slit.append((x0, float(zs[j]), float(front)))
    corner_x += 0.0015
    mid = zone[np.abs(zone[:, 0]) < 0.0025]
    # celah di tengah: z dengan titik dalam paling banyak bertumpuk
    zc = np.round(mid[:, 2], 3)
    vals, cnt = np.unique(zc, return_counts=True)
    z_slit = float(vals[np.argmax(cnt)]) if len(vals) else 0.5 * (tz0 + tz1)
    near_corner = [s for s in slit if s[0] > corner_x - 0.006]
    z_corner = float(np.mean([s[1] for s in near_corner])) if near_corner else z_slit
    y_front = float(mid[:, 1].min()) if len(mid) else ty - 0.01
    y_corner = float(np.mean([s[2] for s in near_corner])) if near_corner else y_front + 0.01
    mouth = dict(z=z_slit, y=y_front, corner_x=corner_x, z_corner=z_corner, y_corner=y_corner, teeth_z=(tz0, tz1), teeth_y=ty)
    head_top = float(P[:, 2].max())
    chin = P[(np.abs(P[:, 0]) < 0.01) & (P[:, 2] < z_slit) & (P[:, 2] > z_slit - 0.09)]
    chin_pt = chin[np.argmin(chin[:, 1])] if len(chin) else np.array([0, y_front + 0.01, z_slit - 0.05])
    return dict(eyes=eyes, brows=brows, mouth=mouth, head_top=head_top, chin=chin_pt)


def head_surface(meshes, lm):
    """Titik permukaan kepala (kulit + rambut) untuk menaruh tangan tepat menyentuh kepala tanpa menembus."""
    pts = []
    for m in meshes:
        short = m.name.split(".", 1)[-1].lower()
        if short.startswith(("teeth", "tongue", "low-poly", "eyelash")):
            continue
        p = _world(m)
        pts.append(p[p[:, 2] > lm["head_base_z"] - 0.02])
    return np.vstack(pts)


def torso_front(meshes, lm, z):
    """Permukaan depan badan (y terkecil) di ketinggian z, dari semua mesh pakaian dan kulit."""
    pts = []
    for m in meshes:
        short = m.name.split(".", 1)[-1].lower()
        if short.startswith(("teeth", "tongue", "low-poly", "eyelash", "eyebrow")):
            continue
        p = _world(m)
        sel = p[(np.abs(p[:, 2] - z) < 0.03) & (np.abs(p[:, 0]) < 0.12)]
        if len(sel):
            pts.append(sel)
    if not pts:
        return lm["leg_y"] - 0.12
    return float(np.vstack(pts)[:, 1].min())
