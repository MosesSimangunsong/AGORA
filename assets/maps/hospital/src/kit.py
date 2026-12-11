"""Kit bersama map hospital (pola dari map sekolah/city): palet RS, material bertekstur tileable (numpy),
UV box berskala dunia, rakit & ekspor GLB, helper render QC.

Semua aset hospital memakai NAMA material yang sama (prefix HSP_) supaya polish.py dapat menggabungkan
salinan hasil impor (HSP_PaintWhite.001 -> HSP_PaintWhite) -> satu material + satu set gambar per jenis
permukaan di map.glb (draw call & byte hemat).

Tekstur dibuat prosedural (seamless/periodik) lalu dipetakan dengan UV box-projection berskala dunia
(texel density konsisten antar aset). Normal map dari peta tinggi yang sama (OpenGL, +Y).
Roughness/metallic konstan per bahan (faktor glTF) -- disengaja, didokumentasikan di QA.
"""
import math
import os
import sys
import zlib
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

for _p in Path(__file__).resolve().parents:
    _cand = _p / ".claude" / "skills" / "blender-3d-artist" / "scripts"
    if _cand.exists():
        sys.path.insert(0, str(_cand))
        break

from bkit import arch, core, shapes  # noqa: E402,F401

RES = 512
TEXT_RES = 2


def _text_via_font(name, body, size=0.02, depth=0.001, coll=None, mat=None, loc=(0, 0, 0), rot=None,
                   align="CENTER", bevel=0.0):
    """Salinan shapes.text dengan resolution_u rendah (signage web: kurva font 2 cukup, hemat tris)."""
    cu = bpy.data.curves.new(name + "_txt", "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = depth / 2
    cu.bevel_depth = bevel
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.resolution_u = TEXT_RES
    ob = bpy.data.objects.new(name, cu)
    core.link(ob, coll)
    core.place(ob, loc, rot)
    ob = core.apply_modifiers(ob)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.to_mesh(ob.data)
    bm.free()
    if mat is not None:
        core.set_material(ob, mat)
    return core.flat(ob)


shapes.text = _text_via_font
RNG = np.random.default_rng(20261209)

# ------------------------------------------------------------------ palet RS (hex sRGB)
PAL = dict(
    white="#F1F0EA",       # cat dinding RS putih tulang
    mint="#CFE6DA",        # hijau pastel (dinding bangsal, fasad)
    sage="#9CC7B2",        # dado / aksen hijau
    teal="#1F8A7E",        # hijau-toska identitas RSUD
    teal_dark="#16645C",
    sky="#D6E6F2",         # biru pastel (poli anak, farmasi)
    blue="#2F6DB5",        # aksen biru signage
    red="#D2232A",         # palang merah / IGD
    yellow="#F2C230",
    vinyl="#D9DED7",       # lantai vinil abu-mint berbintik
    terrazzo="#E2DED4",
    concrete="#A8A6A0",
    concrete_dark="#6E6D69",
    granite="#4F5452",
    wood="#B9895A",        # HPL kayu terang (pintu, meja)
    glass="#9FC3D2",
    trim="#F7F7F4",
    charcoal="#2D3134",
    steel="#C3C8CC",
    leaf="#4D7D36",
    bark="#5B4737",
    curtain="#8FC3D4",
    curtain2="#B7D9B0",
    blanket="#E9EEF2",
)


def lin(hexstr):
    return core.hex_rgb(hexstr)


def rgb01(hexstr):
    h = hexstr.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


# ------------------------------------------------------------------ noise periodik
def blur(a, r):
    if r <= 0:
        return a
    for ax in (0, 1):
        a = sum(np.roll(a, s, axis=ax) for s in range(-r, r + 1)) / (2 * r + 1)
    return a


def noise(n, r, amp, rng=RNG):
    a = blur(rng.standard_normal((n, n)), r)
    return a / (np.abs(a).max() + 1e-9) * amp


def normal_from_height(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    n = np.stack([-dx, -dy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def _image(name, rgb, noncolor=False):
    old = bpy.data.images.get(name)
    if old is not None:
        bpy.data.images.remove(old)
    n = rgb.shape[0]
    im = bpy.data.images.new(name, rgb.shape[1], n, alpha=False)
    im.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
    px = np.concatenate([np.clip(rgb, 0, 1), np.ones((n, rgb.shape[1], 1), np.float32)], axis=2)
    im.pixels.foreach_set(px.astype(np.float32).ravel())
    im.update()
    im.pack()
    return im


# ------------------------------------------------------------------ generator tekstur (rgb, height, tile m)
# Konvensi gambar: baris 0 = bawah (v=0), sesuai Blender image.pixels.
def gen_paint(base, grime=True):
    """Cat dinding emulsi: tekstur roller halus + sedikit kusam di kaki dinding (tile 3 m)."""
    n = RES
    c = rgb01(base)
    t = noise(n, 30, 0.025) + noise(n, 3, 0.012) + noise(n, 0, 0.008)
    rgb = c[None, None, :] * (1 + t[..., None])
    if grime:
        yy = np.mgrid[0:n, 0:n][0] / n
        rgb *= (1 - np.clip(0.12 - yy, 0, 1) * 0.4)[..., None]
    h = noise(n, 1, 1.0) * 0.5 + noise(n, 3, 1.0) * 0.5
    return rgb, h, 3.0


def gen_concrete(base=None):
    n = RES
    c = rgb01(base or PAL["concrete"])
    t = noise(n, 30, 0.06) + noise(n, 3, 0.04) + noise(n, 0, 0.03)
    rgb = c[None, None, :] * (1 + t[..., None])
    spots = RNG.random((n, n)) > 0.997
    rgb[spots] *= 0.8
    h = noise(n, 1, 1.0) + noise(n, 6, 0.5)
    return rgb, h, 2.0


def gen_granite(base):
    n = RES
    c = rgb01(base)
    yy, xx = np.mgrid[0:n, 0:n]
    rgb = c[None, None, :] * (1 + noise(n, 0, 0.18)[..., None] + noise(n, 8, 0.05)[..., None])
    speck = RNG.random((n, n)) > 0.985
    rgb[speck] = rgb[speck] * 1.6
    ph, pw = n // 2, n
    g = ((yy % ph) < 2) | ((xx % pw) < 2)
    rgb[g] *= 0.6
    return rgb, np.where(g, 0.0, 1.0), 1.2


def gen_vinyl(base):
    """Vinil lembaran RS: butiran chip warna + sambungan las tipis tiap 2 m (tile 2 m)."""
    n = RES
    c = rgb01(base)
    rgb = c[None, None, :] * (1 + noise(n, 20, 0.03)[..., None] + noise(n, 0, 0.02)[..., None])
    for col, p in (("#9FB3A8", 0.985), ("#F4F4F0", 0.985), ("#7E8A84", 0.993)):
        m = RNG.random((n, n)) > p
        rgb[m] = rgb[m] * 0.4 + rgb01(col) * 0.6
    yy, xx = np.mgrid[0:n, 0:n]
    seam = (xx % n) < 2
    rgb[seam] *= 0.9
    h = noise(n, 0, 0.3) + np.where(seam, -1.0, 0.0)
    return rgb, h, 2.0


def gen_tile(base="#E4E2DC", grout="#B9B6AE", k=2, tile=1.2):
    """Keramik k x k per tile (60 x 60 cm untuk tile 1,2 m, k 2)."""
    n = RES
    c = rgb01(base)
    rgb = np.tile(c, (n, n, 1)) + noise(n, 1, 0.02)[..., None] + noise(n, 12, 0.02)[..., None]
    ph = n // k
    for i in range(k):
        for j in range(k):
            rgb[i * ph:(i + 1) * ph, j * ph:(j + 1) * ph] *= 1 + RNG.uniform(-0.03, 0.03)
    yy, xx = np.mgrid[0:n, 0:n]
    g = ((yy % ph) < 3) | ((xx % ph) < 3)
    rgb[g] = rgb01(grout)
    h = np.where(g, 0.0, 1.0)
    return rgb, blur(h.astype(np.float32), 1), tile


def gen_wood(base):
    n = RES
    c = rgb01(base)
    yy, xx = np.mgrid[0:n, 0:n] / n
    warp = noise(n, 24, 1.0)
    ring = np.sin((yy * 22 + warp * 1.6) * 2 * math.pi)
    fine = noise(n, 0, 1.0)
    fine = (fine + np.roll(fine, 1, 1) + np.roll(fine, 2, 1) + np.roll(fine, 3, 1)) / 4
    tone = 1 + ring * 0.06 + fine * 0.05 + noise(n, 40, 0.05)
    rgb = c[None, None, :] * tone[..., None]
    return rgb, ring * 0.3 + fine * 0.7, 1.0


def gen_facade(base, spandrel, floor_h=3.6):
    """Fasad gedung rawat inap: tile 3,0 m x 1 lantai. Jendela pita berkusen aluminium, kaca pantul
    langit, tirai/gorden pasien setengah tertutup (variasi per jendela), spandrel pastel."""
    n = RES
    yy, xx = np.mgrid[0:n, 0:n] / n
    c = rgb01(base)
    rgb = c[None, None, :] * (1 + noise(n, 20, 0.03)[..., None] + noise(n, 1, 0.015)[..., None])
    rgb *= (1 - (1 - yy) ** 4 * 0.06)[..., None]
    win = (xx > 0.08) & (xx < 0.92) & (yy > 0.30) & (yy < 0.80)
    frame = (xx > 0.065) & (xx < 0.935) & (yy > 0.285) & (yy < 0.815) & ~win
    gt = np.clip((yy - 0.30) / 0.5, 0, 1)
    gl = rgb01("#3F5E6E") * (1 - gt[..., None] * 0.35) + rgb01("#A9C7D6") * (gt[..., None] * 0.35)
    rgb[win] = gl[win]
    blind = win & (yy > 0.62)
    rgb[blind] = rgb01("#E9E6DD") * (1 + noise(n, 0, 0.02)[blind][..., None])
    cur = win & (xx < 0.22)
    rgb[cur] = rgb01("#9CC9D6")
    mull = win & ((np.abs(xx - 0.5) < 0.006) | (np.abs(xx - 0.36) < 0.004) | (np.abs(xx - 0.64) < 0.004))
    rgb[frame | mull] = rgb01("#E8ECEE")
    sp = (yy < 0.22) & (yy > 0.02)
    rgb[sp] = rgb01(spandrel) * (1 + noise(n, 6, 0.03)[sp][..., None])
    band = (yy <= 0.02) | ((yy >= 0.22) & (yy < 0.24))
    rgb[band] = rgb01("#F4F4F0")
    h = np.where(win, 0.0, 1.0) + np.where(sp, 0.2, 0.0)
    return rgb, blur(h.astype(np.float32), 1), floor_h


def gen_curtain(base):
    """Tirai privasi bangsal: kain bermotif kotak kecil + bayangan lipatan vertikal (tile 1 m)."""
    n = RES
    yy, xx = np.mgrid[0:n, 0:n] / n
    c = rgb01(base)
    fold = 0.86 + 0.14 * (np.sin(xx * 2 * math.pi * 8) * 0.5 + 0.5)
    rgb = c[None, None, :] * fold[..., None] * (1 + noise(n, 0, 0.02)[..., None])
    motif = ((np.floor(xx * 16) + np.floor(yy * 16)) % 2 == 0) & ((xx * 16 % 1) < 0.3) & ((yy * 16 % 1) < 0.3)
    rgb[motif] *= 0.85
    top = yy > 0.94                       # pita jaring atas tirai (ventilasi)
    rgb[top] = rgb01("#F2F2EE") * (0.8 + 0.2 * ((xx[top] * 80) % 1 > 0.5))[..., None]
    return rgb, fold - 0.86, 1.0


def gen_blanket(base, stripe):
    """Selimut RS: putih dengan dua pita warna + tenunan halus (tile 1 m)."""
    n = RES
    yy, xx = np.mgrid[0:n, 0:n] / n
    c = rgb01(base)
    weave = (np.sin(xx * 2 * math.pi * 120) * np.sin(yy * 2 * math.pi * 120)) * 0.02
    rgb = c[None, None, :] * (1 + weave[..., None] + noise(n, 3, 0.03)[..., None])
    s = (np.abs(yy - 0.18) < 0.035) | (np.abs(yy - 0.28) < 0.012)
    rgb[s] = rgb01(stripe) * (1 + weave[s][..., None])
    return rgb, weave * 10 + noise(n, 2, 0.4), 1.0


def gen_medshelf():
    """Rak obat farmasi: 4 tingkat rak per 1 m, deret kotak obat beragam warna/lebar (tile 1 m)."""
    n = RES
    rgb = np.tile(rgb01("#E8E8E2"), (n, n, 1))
    h = np.zeros((n, n), np.float32)
    rows = 4
    ph = n // rows
    cols = ["#E85C4A", "#F2C230", "#2F6DB5", "#F4F4F0", "#1F8A7E", "#9B6BB3", "#F08A3C", "#6CB04A", "#D9D4C7"]
    for r in range(rows):
        y0 = r * ph + 10
        x = 0
        while x < n:
            w = int(RNG.integers(14, 40))
            hh = int(RNG.integers(int(ph * 0.45), int(ph * 0.85)))
            col = rgb01(cols[int(RNG.integers(0, len(cols)))])
            x1 = min(n, x + w - 3)
            rgb[y0:y0 + hh, x:x1] = col * (0.92 + 0.08 * RNG.random())
            rgb[y0 + hh - 6:y0 + hh - 2, x:x1] = col * 0.75
            lab = slice(y0 + int(hh * 0.35), y0 + int(hh * 0.55))
            rgb[lab, x + 3:max(x + 4, x1 - 3)] = rgb01("#FAFAF6")
            h[y0:y0 + hh, x:x1] = 1.0
            x += w
        rgb[r * ph:r * ph + 10, :] = rgb01("#B7BCC0")   # papan rak
        h[r * ph:r * ph + 10, :] = 0.6
    return rgb, blur(h, 1), 1.0


def gen_files():
    """Rak rekam medis: map berwarna (kode warna) berdiri rapat (tile 1 m, 4 tingkat)."""
    n = RES
    rgb = np.tile(rgb01("#D8D6CF"), (n, n, 1))
    h = np.zeros((n, n), np.float32)
    ph = n // 4
    cols = ["#E85C4A", "#F2C230", "#2F6DB5", "#1F8A7E", "#F08A3C", "#6CB04A", "#E7E2D2"]
    for r in range(4):
        y0 = r * ph + 8
        x = 0
        while x < n:
            w = int(RNG.integers(5, 10))
            hh = int(RNG.integers(int(ph * 0.7), int(ph * 0.9)))
            col = rgb01(cols[int(RNG.integers(0, len(cols)))])
            rgb[y0:y0 + hh, x:x + w - 1] = col * (0.85 + 0.15 * RNG.random())
            rgb[y0 + hh - 14:y0 + hh - 8, x:x + w - 1] = rgb01("#FAFAF6")
            h[y0:y0 + hh, x:x + w - 1] = 1.0
            x += w
        rgb[r * ph:r * ph + 8, :] = rgb01("#8F9498")
    return rgb, blur(h, 1), 1.0


def gen_leaf():
    n = RES
    c = rgb01(PAL["leaf"])
    blobs = noise(n, 3, 1.0) + noise(n, 8, 0.6)
    tone = 0.75 + 0.45 * (blobs - blobs.min()) / (np.ptp(blobs) + 1e-9)
    rgb = c[None, None, :] * tone[..., None]
    yellow = rgb01("#8FA64A")
    m = noise(n, 2, 1.0) > 0.55
    rgb[m] = rgb[m] * 0.6 + yellow * 0.4
    return rgb, blobs, 1.5


def gen_bark():
    n = RES
    c = rgb01(PAL["bark"])
    yy, xx = np.mgrid[0:n, 0:n] / n
    grooves = np.abs(np.sin((xx * 9 + noise(n, 20, 0.4)) * math.pi))
    rgb = c[None, None, :] * (0.7 + 0.45 * grooves)[..., None] * (1 + noise(n, 1, 0.08)[..., None])
    return rgb, grooves, 1.0


def gen_roof_tile(base):
    """Genteng metal/beton gazebo (tile 1,2 m, 4 baris)."""
    n = RES
    c = rgb01(base)
    yy, xx = np.mgrid[0:n, 0:n]
    ph = n // 4
    v = (yy % ph) / ph
    wave = np.cos((xx % (n // 6)) / (n // 6) * 2 * math.pi) * 0.5 + 0.5
    shade = 0.8 + 0.2 * v ** 0.6 + (wave - 0.5) * 0.1
    rgb = c[None, None, :] * shade[..., None] * (1 + noise(n, 2, 0.04)[..., None])
    lip = v < 0.06
    rgb[lip] *= 0.6
    return rgb, v * 0.6 + wave * 0.4, 1.2


GENERATORS = {
    "HSP_PaintWhite": (lambda: gen_paint(PAL["white"]), 0.8, 0.0, 1.0),
    "HSP_PaintMint": (lambda: gen_paint(PAL["mint"]), 0.8, 0.0, 1.0),
    "HSP_PaintSage": (lambda: gen_paint(PAL["sage"], False), 0.7, 0.0, 1.0),
    "HSP_PaintSky": (lambda: gen_paint(PAL["sky"]), 0.8, 0.0, 1.0),
    "HSP_Vinyl": (lambda: gen_vinyl(PAL["vinyl"]), 0.45, 0.0, 1.0),
    "HSP_VinylBlue": (lambda: gen_vinyl("#C9D8E2"), 0.45, 0.0, 1.0),
    "HSP_Tile": (lambda: gen_tile(), 0.3, 0.0, 2.0),
    "HSP_Concrete": (gen_concrete, 0.9, 0.0, 2.0),
    "HSP_ConcreteDark": (lambda: gen_concrete(PAL["concrete_dark"]), 0.9, 0.0, 2.0),
    "HSP_Granite": (lambda: gen_granite(PAL["granite"]), 0.35, 0.0, 2.0),
    "HSP_Wood": (lambda: gen_wood(PAL["wood"]), 0.5, 0.0, 1.2),
    "HSP_WoodDark": (lambda: gen_wood("#7A5434"), 0.55, 0.0, 1.5),
    "HSP_Facade": (lambda: gen_facade("#F1F0EA", "#9CC7B2"), 0.55, 0.0, 1.5),
    "HSP_FacadeBlue": (lambda: gen_facade("#EEF1F2", "#8FB3D3"), 0.55, 0.0, 1.5),
    "HSP_Curtain": (lambda: gen_curtain(PAL["curtain"]), 0.85, 0.0, 1.5),
    "HSP_CurtainGreen": (lambda: gen_curtain(PAL["curtain2"]), 0.85, 0.0, 1.5),
    "HSP_Blanket": (lambda: gen_blanket(PAL["blanket"], "#2F6DB5"), 0.9, 0.0, 1.0),
    "HSP_BlanketGreen": (lambda: gen_blanket("#E6EFE8", "#1F8A7E"), 0.9, 0.0, 1.0),
    "HSP_MedShelf": (gen_medshelf, 0.6, 0.0, 1.5),
    "HSP_Files": (gen_files, 0.7, 0.0, 1.5),
    "HSP_Leaf": (gen_leaf, 0.8, 0.0, 3.0),
    "HSP_Bark": (gen_bark, 0.9, 0.0, 4.0),
    "HSP_RoofTile": (lambda: gen_roof_tile("#2E6F69"), 0.6, 0.1, 3.0),
}

# bahan konstan: (hex, roughness, metallic, extra). Logam dibatasi <= 0,5 (logam penuh hitam di Three tanpa env map).
CONST = {
    "HSP_Trim": (PAL["trim"], 0.45, 0.0, {}),
    "HSP_Teal": (PAL["teal"], 0.45, 0.0, {}),
    "HSP_TealDark": (PAL["teal_dark"], 0.5, 0.0, {}),
    "HSP_Charcoal": (PAL["charcoal"], 0.55, 0.0, {}),
    "HSP_Glass": (PAL["glass"], 0.05, 0.1, {"alpha": 0.4}),
    "HSP_GlassDark": ("#2E4350", 0.08, 0.2, {}),
    "HSP_GlassFrost": ("#DDE9EE", 0.3, 0.0, {"alpha": 0.75}),
    "HSP_Stainless": (PAL["steel"], 0.3, 0.45, {}),
    "HSP_Steel": ("#8A9095", 0.45, 0.4, {}),
    "HSP_Alu": ("#CDD2D5", 0.35, 0.3, {}),
    "HSP_Chrome": ("#D5D8DB", 0.2, 0.5, {}),
    "HSP_Black": ("#1C1D1F", 0.6, 0.0, {}),
    "HSP_Rubber": ("#1A1A1B", 0.85, 0.0, {}),
    "HSP_Lamp": ("#FFF6E0", 0.3, 0.0, {"emission": 4.0}),
    "HSP_Screen": ("#1E3B57", 0.2, 0.0, {"emission": 0.6}),
    "HSP_ScreenGreen": ("#1D6B4A", 0.2, 0.0, {"emission": 0.8}),
    "HSP_LedRed": ("#FF3A2E", 0.3, 0.0, {"emission": 3.0}),
    "HSP_Red": (PAL["red"], 0.45, 0.0, {}),
    "HSP_RedGlow": (PAL["red"], 0.4, 0.0, {"emission": 1.5}),
    "HSP_Blue": (PAL["blue"], 0.45, 0.0, {}),
    "HSP_Navy": ("#1F3A5F", 0.5, 0.0, {}),
    "HSP_Yellow": (PAL["yellow"], 0.5, 0.0, {}),
    "HSP_Orange": ("#E8772E", 0.5, 0.0, {}),
    "HSP_Green": ("#2E9B57", 0.5, 0.0, {}),
    "HSP_SignGreen": ("#1B7F4B", 0.45, 0.0, {}),
    "HSP_White": ("#F7F7F4", 0.45, 0.0, {}),
    "HSP_SignText": ("#FAFAF7", 0.4, 0.0, {}),
    "HSP_Mattress": ("#AFC6D3", 0.6, 0.0, {}),
    "HSP_Sheet": ("#F5F6F4", 0.8, 0.0, {}),
    "HSP_BedPanel": ("#8CC3B0", 0.4, 0.0, {}),
    "HSP_BedFrame": ("#D4D8DA", 0.4, 0.2, {}),
    "HSP_Vinyl_Teal": ("#2F8F86", 0.5, 0.0, {}),       # jok kursi/couch vinil
    "HSP_Vinyl_Navy": ("#2B4A6F", 0.5, 0.0, {}),
    "HSP_PlasticGrey": ("#B5BABD", 0.5, 0.0, {}),
    "HSP_PlasticWhite": ("#EDEEEA", 0.45, 0.0, {}),
    "HSP_IVBag": ("#E3F1F4", 0.15, 0.0, {"alpha": 0.7}),
    "HSP_Paper": ("#F3EFE4", 0.7, 0.0, {}),
    "HSP_Plant": ("#3F7A3A", 0.75, 0.0, {}),
    "HSP_Soil": ("#4E3A2C", 0.95, 0.0, {}),
    "HSP_Water": ("#5C93B0", 0.05, 0.0, {}),
    "HSP_Pink": ("#E58FA6", 0.6, 0.0, {}),
    "HSP_Purple": ("#8A62B0", 0.55, 0.0, {}),
    "HSP_CarWhite": ("#E9EBEC", 0.25, 0.1, {}),
    "HSP_CarSilver": ("#A7ADB2", 0.25, 0.35, {}),
    "HSP_CarBlack": ("#26292D", 0.25, 0.2, {}),
    "HSP_Headlight": ("#F4F1E6", 0.1, 0.0, {"emission": 1.2}),
    "HSP_Taillight": ("#B3121B", 0.2, 0.0, {"emission": 1.0}),
    "HSP_BeaconRed": ("#FF2A2A", 0.2, 0.0, {"emission": 2.5}),
    "HSP_BeaconBlue": ("#2A6BFF", 0.2, 0.0, {"emission": 2.5}),
    "HSP_Flag": ("#C8102E", 0.6, 0.0, {}),
    "HSP_Gold": ("#D4AF5A", 0.35, 0.4, {}),
    "HSP_Cork": ("#B88A5A", 0.85, 0.0, {}),
    "HSP_Whiteboard": ("#F6F7F5", 0.2, 0.0, {}),
    "HSP_Lightbox": ("#EAF4FA", 0.3, 0.0, {"emission": 1.5}),
}


TILE = {}


def material(name):
    """Material bernama tetap (dibuat sekali per sesi Blender)."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    if name in GENERATORS:
        fn, rough, metal, nstr = GENERATORS[name]
        # seed per nama material -> tekstur identik apa pun urutan/subset aset yang dibangun
        RNG.bit_generator.state = np.random.default_rng(zlib.crc32(name.encode())).bit_generator.state
        rgb, h, tile = fn()
        col = _image(name + "_col", rgb.astype(np.float32))
        nrm = _image(name + "_nrm", normal_from_height(h.astype(np.float32), nstr).astype(np.float32), True)
        uvn = nt.nodes.new("ShaderNodeUVMap")
        uvn.uv_map = "UVMap"
        tc = nt.nodes.new("ShaderNodeTexImage")
        tc.image = col
        nt.links.new(uvn.outputs["UV"], tc.inputs["Vector"])
        nt.links.new(tc.outputs["Color"], b.inputs["Base Color"])
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = nrm
        nt.links.new(uvn.outputs["UV"], tn.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.uv_map = "UVMap"
        nm.inputs["Strength"].default_value = 1.0
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        TILE[name] = tile
        m.diffuse_color = (*lin(PAL["white"]), 1)
    else:
        hexc, rough, metal, extra = CONST[name]
        b.inputs["Base Color"].default_value = (*lin(hexc), 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if "alpha" in extra:
            b.inputs["Alpha"].default_value = extra["alpha"]
            try:
                m.surface_render_method = "BLENDED"
            except Exception:
                pass
        if "emission" in extra:
            b.inputs["Emission Color"].default_value = (*lin(hexc), 1)
            b.inputs["Emission Strength"].default_value = extra["emission"]
        m.diffuse_color = (*lin(hexc), 1)
        TILE[name] = 1.0
    return m


# ------------------------------------------------------------------ geometri helper
class Asset:
    """Pengumpul bagian satu aset. Semua koordinat lokal Blender: X kanan, -Y depan, Z atas."""

    def __init__(self, name):
        self.name = name
        self.coll = core.collection(name)
        self.parts = []

    def add(self, o):
        self.parts.append(o)
        return o

    def box(self, x0, x1, y0, y1, z0, z1, mat, bevel=0.006, rot=None):
        o = shapes.box(f"{self.name}_b{len(self.parts)}", (x1 - x0, y1 - y0, z1 - z0), self.coll,
                       material(mat), loc=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                       bevel=bevel, segments=1)
        if rot is not None:
            o.rotation_euler = [math.radians(a) for a in rot]
        return self.add(o)

    def cbox(self, cx, cy, cz, sx, sy, sz, mat, bevel=0.006):
        return self.box(cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, cz - sz / 2, cz + sz / 2,
                        mat, bevel)

    def cyl(self, x, y, z0, r, h, mat, verts=12, r_top=None, rot=None):
        o = shapes.cylinder(f"{self.name}_c{len(self.parts)}", r, h, verts, self.coll, material(mat),
                            loc=(x, y, z0), base=True, bevel=0, radius_top=r_top)
        if rot is not None:
            o.rotation_euler = [math.radians(a) for a in rot]
        return self.add(o)

    def text(self, body, x, y, z, size, mat="HSP_SignText", facing="-Y", depth=0.006, max_w=None,
             align="CENTER"):
        """Teks timbul berdiri. facing: -Y (depan), +Y, +X, -X, atau 'up' (rebah menghadap +Z)."""
        o = shapes.text(f"{self.name}_t{len(self.parts)}", body, size=size, depth=depth, coll=self.coll,
                        mat=material(mat), align=align)
        xs = [v.co.x for v in o.data.vertices]
        if max_w and xs and max(xs) - min(xs) > max_w:
            o.data.transform(Matrix.Scale(max_w / (max(xs) - min(xs)), 4))
        if facing != "up":
            m = Matrix.Rotation(math.radians(90), 4, "X")
            spin = {"-Y": 0, "+X": 90, "+Y": 180, "-X": -90}[facing]
            m = Matrix.Rotation(math.radians(spin), 4, "Z") @ m
            o.data.transform(m)
        o.location = (x, y, z)
        return self.add(o)

    def link(self, src, loc, rot_z=0.0):
        """Salinan linked (modul berulang, mis. tempat tidur) -- dijoin saat finalize."""
        d = src.copy()
        self.coll.objects.link(d)
        d.location = loc
        d.rotation_euler = (0, 0, math.radians(rot_z))
        return self.add(d)


def module(name, builder):
    """Bangun modul berulang sebagai satu objek mesh tersembunyi dengan origin (0,0,0)."""
    sub = Asset(name)
    builder(sub)
    obj = join_parts(sub.parts, name)
    core.sync()
    obj.data.transform(obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)
    obj.hide_render = True
    return obj


def apply_all(objs):
    """Terapkan modifier (bevel/boolean/weighted normal) lewat operator convert: normal kustom tetap."""
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    keep = []
    for c in bpy.data.objects:
        if c.get("bkit_cutter") and c.name in vl.objects:
            c.hide_set(False)
            c.hide_render = True
    core.sync()
    for o in objs:
        if o.get("bkit_cutter"):
            continue
        o.hide_set(False)
        o.select_set(True)
        keep.append(o)
    if not keep:
        return []
    for o in keep:
        for md in o.modifiers:
            if md.type == "BEVEL":
                md.segments = 1
                if "_G" in o.name and o.dimensions.y < 0.03:
                    md.width = 0.0
    vl.objects.active = keep[0]
    bpy.ops.object.convert(target="MESH")
    return [o for o in bpy.context.selected_objects]


def join_parts(parts, name):
    objs = []
    for p in parts:
        objs.append(p)
        objs.extend(c for c in core.children_recursive(p))
    cutters = [o for o in objs if o.get("bkit_cutter")]
    objs = [o for o in objs if o.type in {"MESH", "FONT", "CURVE"} and not o.get("bkit_cutter")]
    core.sync()
    for o in objs:
        if o.parent is not None:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
    for o in objs:
        if o.data is not None and o.data.users > 1:
            o.data = o.data.copy()
    objs = apply_all(objs)
    if os.environ.get("HSP_DEBUG_TRIS"):
        import re as _re
        groups = {}
        for o in objs:
            o.data.calc_loop_triangles()
            key = _re.sub(r"[0-9.]+$", "", o.name.split("_")[-1] if "_" in o.name else o.name)
            key = _re.sub(r"[0-9]+", "", key)
            groups[key] = groups.get(key, 0) + len(o.data.loop_triangles)
        print(f"[tris] {name}: {sorted(groups.items(), key=lambda kv: -kv[1])[:14]}")
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    vl.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    out = vl.objects.active
    out.name = name
    out.data.name = name
    for o in cutters:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    return out


def clean(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges)
    bad = [f for f in bm.faces if f.calc_area() < 1e-9]
    if bad:
        bmesh.ops.delete(bm, geom=bad, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def box_uv(obj, off=(0.0, 0.0, 0.0)):
    """UV box-projection berskala dunia per material (tile meter dari generator).
    off = geser origin finalize: UV dihitung dalam koordinat builder (co + off) supaya pola fasad
    (jendela per 3,6 m) tetap sejajar dengan sudut bangunan walau bbox aset tidak simetris."""
    me = obj.data
    ox, oy, oz = off
    me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    for l in list(me.uv_layers):
        if l.name != "UVMap":
            me.uv_layers.remove(l)
    me.uv_layers.active = me.uv_layers["UVMap"]
    uvd = me.uv_layers["UVMap"].data
    verts = me.vertices
    for p in me.polygons:
        m = me.materials[p.material_index] if p.material_index < len(me.materials) else None
        base = m.name.split(".")[0] if m else ""
        t = TILE.get(base, 1.0)
        n = p.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            c0 = verts[me.loops[li].vertex_index].co
            co = Vector((c0.x + ox, c0.y + oy, c0.z + oz))
            if ax == 2:
                u, v = co.x * (1 if n.z > 0 else -1), co.y
            elif ax == 1:
                u, v = co.x * (-1 if n.y > 0 else 1), co.z
            else:
                u, v = co.y * (1 if n.x > 0 else -1), co.z
            uvd[li].uv = (u / t, v / t)
    return obj


def finalize(asset, name=None):
    """Join semua bagian -> satu mesh, bersihkan, UV, origin dasar-tengah. Kembalikan objek."""
    name = name or asset.name
    obj = join_parts(asset.parts, name)
    clean(obj)
    core.sync()
    obj.data.transform(obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)
    vs = [v.co for v in obj.data.vertices]
    lo = Vector([min(v[i] for v in vs) for i in range(3)])
    hi = Vector([max(v[i] for v in vs) for i in range(3)])
    off = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    obj.data.transform(Matrix.Translation(off * -1))
    obj["hsp_offset"] = [round(off.x, 5), round(off.y, 5), round(off.z, 5)]
    normalize_slots(obj)
    box_uv(obj, tuple(off))
    obj.data.update()
    return obj


def normalize_slots(obj):
    """Slot kosong (muka potongan boolean mewarisi cutter tanpa material) -> HSP_PaintWhite;
    material non-HSP (gagang pintu bkit 'steel_satin') -> HSP_Stainless; gabungkan slot ganda."""
    me = obj.data
    target = []
    for m in me.materials:
        if m is None:
            target.append(material("HSP_PaintWhite"))
        elif not m.name.startswith("HSP_"):
            target.append(material("HSP_Stainless"))
        else:
            target.append(m)
    uniq = []
    for m in target:
        if m not in uniq:
            uniq.append(m)
    remap = [uniq.index(m) for m in target]
    idx = [0] * len(me.polygons)
    me.polygons.foreach_get("material_index", idx)
    me.materials.clear()
    for m in uniq:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", [remap[i] if i < len(remap) else 0 for i in idx])
    me.update()


def dims(obj):
    vs = [v.co for v in obj.data.vertices]
    lo = [min(v[i] for v in vs) for i in range(3)]
    hi = [max(v[i] for v in vs) for i in range(3)]
    return [hi[i] - lo[i] for i in range(3)], lo, hi


def tris(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def export(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    obj.hide_set(False)
    obj.hide_render = False
    obj.select_set(True)
    vl.objects.active = obj
    kw = dict(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
              export_yup=True, export_texcoords=True, export_normals=True, export_materials="EXPORT",
              export_cameras=False, export_lights=False, export_animations=False,
              export_image_format="JPEG", export_jpeg_quality=85, export_extras=False)
    props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
    bpy.ops.export_scene.gltf(**{k: v for k, v in kw.items() if k in props or k == "filepath"})
    return path


# ------------------------------------------------------------------ render QC
def sky_and_sun(strength=1.0, sun_rot=(52, 0, 35)):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("HSP_Sky")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.5
    ramp.color_ramp.elements[0].color = (0.62, 0.6, 0.56, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.42, 0.58, 0.85, 1)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.55 * strength
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    ld = bpy.data.lights.new("HSP_Sun", "SUN")
    ld.energy = 3.2 * strength
    ld.angle = math.radians(2.5)
    ld.color = (1.0, 0.96, 0.9)
    so = bpy.data.objects.new("HSP_Sun", ld)
    sc.collection.objects.link(so)
    so.rotation_euler = [math.radians(a) for a in sun_rot]
    return so


def render_setup(res=(1200, 800), samples=48):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    from bkit import render as brender
    brender.use_gpu()
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    try:
        sc.view_settings.view_transform = "AgX"
    except TypeError:
        sc.view_settings.view_transform = "Filmic"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look
            break
        except TypeError:
            continue
    sc.view_settings.exposure = 0.0
    return sc


def shoot(path, target, direction, dist, lens=40, ortho=None):
    sc = bpy.context.scene
    cam = sc.camera
    if cam is None:
        cd = bpy.data.cameras.new("HSP_Cam")
        cam = bpy.data.objects.new("HSP_Cam", cd)
        sc.collection.objects.link(cam)
        sc.camera = cam
    cam.data.clip_end = 2000
    cam.data.lens = lens
    if ortho:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = ortho
    else:
        cam.data.type = "PERSP"
    t = Vector(target)
    d = Vector(direction).normalized()
    cam.location = t + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    if abs(d.z) > 0.999:
        cam.rotation_euler = (0, 0, 0)  # tampak atas: utara (+Y Blender = -Z Three) di atas gambar
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return path
