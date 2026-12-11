"""Proyek uji bkit: mesin espresso semi-profesional satu group (gaya E61 generik, tanpa merek).

== 1. Analisis referensi (bentuk umum mesin prosumer E61) ==
- Badan kotak stainless brushed ~30 x 42 x 40 cm, sudut vertikal membulat, garis panel horizontal.
- Group head krom menonjol dari panel depan: leher horizontal -> silinder vertikal bercincin -> tutup
  "jamur" + tuas cam dengan bola hitam.
- Portafilter: keranjang krom, dua cerat, gagang kayu dengan ferrule krom, menunjuk ke depan-bawah.
- Steam wand kiri dan hot water wand kanan (pipa krom dengan ball joint) di bawah knob bergerigi.
- Manometer bulat (bezel krom, kaca kubah, dial berskala bar) dan saklar + lampu indikator.
- Drip tray di ceruk bawah depan dengan grille berlubang slot; kaki karet/krom; rail cangkir di atas.
- Detail pendukung: logo timbul, cangkir keramik terbalik di atas, cangkir berisi crema di grille.

== 2. Rencana modeling (komponen -> teknik) ==
Body           extrude_profile rounded rect + bevel; boolean: ceruk drip tray, alur panel, ceruk cup tray
GroupHead      lathe (profil bercincin) + leher cylinder sumbu Y; tuas = sweep + sphere
Portafilter    lathe keranjang + cerat cylinder; gagang lathe (kayu) diputar ke -Y
Wands          sweep pipa + sphere joint + tip lathe
Knobs          lathe + rib radial (digabung jadi satu mesh grip)
Gauge          bezel lathe, muka dial = cylinder + tekstur canvas() (skala & zona), angka = teks 3D,
               jarum = box, kaca = lathe kubah (material transmisi, tidak di-bake)
DripTray       box + grille (boolean slot dengan cutter ber-Array)
Rail           sweep loop tertutup + tiang cylinder
Cups           lathe profil tebal (luar->bibir->dalam) + gagang sweep; crema disc

Anggaran: <= 90k tris (hero prop, tampil dekat), atlas 2048. Origin: dasar-tengah, depan -Y.
"""
import math
import sys
from pathlib import Path

for p in Path(__file__).resolve().parents:
    if (p / "scripts" / "bkit").exists():
        sys.path.insert(0, str(p / "scripts"))
        break

import bpy  # noqa: E402

from bkit import core, mats, shapes, uv  # noqa: E402

META = {
    "name": "Espresso",
    "category": "appliance",
    # X: lebar badan; Y: gagang portafilter depan s/d steker kabel di belakang; Z: kaki s/d bola tuas
    "size": [0.30, 0.855, 0.48],
    "tris_budget": 90000,
    "texture": 2048,
    # close-up QA: (label, [substring nama objek], arah pandang)
    "closeups": [
        ("gauge", ["Gauge"], (0.0, -1.0, 0.05)),
        ("group", ["GroupHead", "Portafilter", "GroupLever", "ShotCup"], (0.6, -1.0, 0.25)),
        ("knob_wand", ["SteamKnob", "SteamWand"], (-0.5, -1.0, 0.2)),
        ("drip_logo", ["DripTray", "Logo"], (0.25, -1.0, 0.45)),
        ("back", ["Body", "PowerInlet", "PowerCord", "Screw"], (0.4, 1.0, 0.3)),
        ("cord", ["PowerCord", "PowerInlet"], (0.7, 1.0, 0.45)),
        ("lid", ["ReservoirLid", "CupRail", "TopCup"], (0.3, -0.5, 1.0)),
    ],
}

# ---------------------------------------------------------------- parameter desain (meter)
W, D = 0.30, 0.42                # badan
FOOT = 0.012                     # tinggi kaki
TOP = 0.40                       # atas badan
FY = -D / 2                      # bidang panel depan
CORNER = 0.016
GX, GY = 0.0, -0.29              # sumbu group head
G_BOT, G_TOP = 0.215, 0.385
NECK_Z = 0.32
TRAY_TOP = 0.066                 # permukaan grille drip tray
KNOB_X, KNOB_Z = 0.112, 0.255
GAUGE = (0.092, 0.335)           # x, z
SWITCH = (-0.092, 0.335)
GROUP_SCALE = 1.2                # pelebar jari-jari profil group head
TRAY_D = 0.14                    # kedalaman drip tray
TRAY_Y = FY - 0.03               # pusat drip tray (depan tray di y = -0.31)
CORD_R = 0.0032                  # jari-jari kabel daya


def build():
    name = META["name"]
    C = core.collection(name)
    root = core.empty(name, C)

    def own(o):
        core.parent(o, root)
        return o

    # ---------------------------------------------------------------- material
    steel = mats.preset("steel_brushed", f"{name}_Steel", brushed="X", dirt=0.25, rough_var=0.05,
                         brush_scale=1800.0)
    chrome = mats.preset("chrome", f"{name}_Chrome", dirt=0.3)
    black = mats.preset("plastic_gloss", f"{name}_Bakelite", color="#0d0d0d", edge_wear=0.15,
                        wear_color="#3a3a3a")
    walnut = mats.preset("wood_walnut", f"{name}_Walnut")
    rubber = mats.preset("rubber", f"{name}_Rubber")
    ceramic = mats.preset("ceramic", f"{name}_Ceramic", color="#f3efe7")
    glass = mats.preset("glass", f"{name}_Glass")
    needle_m = mats.pbr(f"{name}_NeedleRed", "#b3141b", 0.35, coat=0.3)
    lamp = mats.preset("emissive", f"{name}_Lamp", color="#ffb347", emission="#ff9a2e",
                       emission_strength=6.0)
    crema = mats.pbr(f"{name}_Crema", "#9a5f2c", 0.32, color_var=0.5, color_var_scale=60.0,
                     bump=0.08, bump_scale=400.0)

    # ---------------------------------------------------------------- badan
    body = shapes.extrude_profile(f"{name}_Body", shapes.rounded_rect(W, D, CORNER, 6), TOP - FOOT,
                                  "XY", C, steel, loc=(0, 0, FOOT), bevel=0.0025, segments=3,
                                  center=False)
    # ceruk drip tray
    shapes.boolean(body, shapes.slot_cutter(f"{name}_Body_TrayRecessCut", (0.248, 0.08, 0.07),
                                            (0, FY + 0.02, FOOT + 0.03), coll=C))
    # ceruk cup tray di atas
    shapes.boolean(body, shapes.slot_cutter(f"{name}_Body_CupRecessCut", (W - 0.05, D - 0.07, 0.016),
                                            (0, 0.01, TOP), coll=C))
    # garis panel depan & samping (alur 2.5 mm)
    shapes.boolean(body, shapes.slot_cutter(f"{name}_Body_PanelLineFront", (W + 0.02, 0.005, 0.0025),
                                            (0, FY, 0.165), coll=C))
    for sx in (-1, 1):
        shapes.boolean(body, shapes.slot_cutter(f"{name}_Body_PanelLineSide{'LR'[sx > 0]}",
                                                (0.005, D + 0.02, 0.0025), (sx * W / 2, 0, 0.165), coll=C))
    vent = shapes.slot_cutter(f"{name}_Body_VentCut", (0.006, 0.01, 0.07), (-0.066, D / 2, 0.29), coll=C)
    shapes.array_linear(vent, 12, (0.012, 0, 0), relative=False)
    shapes.boolean(body, vent)
    own(body)
    own(shapes.box(f"{name}_PowerInlet", (0.032, 0.006, 0.024), C, black, loc=(0.09, D / 2 + 0.002, 0.06),
                   bevel=0.0015, segments=2))
    # kabel daya: konektor IEC menancap di inlet -> turun ke meja -> steker
    own(shapes.box(f"{name}_PowerCord_Connector", (0.028, 0.022, 0.02), C, rubber,
                   loc=(0.09, D / 2 + 0.016, 0.06), bevel=0.003, segments=3))
    cord = [(0.09, D / 2 + 0.026, 0.06), (0.09, D / 2 + 0.045, 0.058), (0.093, D / 2 + 0.062, 0.04),
            (0.098, D / 2 + 0.072, 0.015), (0.106, D / 2 + 0.085, CORD_R), (0.125, D / 2 + 0.11, CORD_R),
            (0.118, D / 2 + 0.135, CORD_R)]
    cord_o = shapes.sweep(f"{name}_PowerCord", cord, CORD_R, C, rubber, resolution=6)
    # handle Bezier otomatis sedikit melampaui titik saat kabel mendarat -> tembus meja 1-2 mm.
    # Kabel karet yang tergeletak memang pipih di bawah: ratakan vertex yang z < 0.
    for v in cord_o.data.vertices:
        v.co.z = max(v.co.z, -cord_o.location.z)
    own(cord_o)
    own(shapes.box(f"{name}_PowerCord_Plug", (0.022, 0.034, 0.016), C, rubber,
                   loc=(0.1145, D / 2 + 0.152, 0.0), rot=(0, 0, 12), base=True, bevel=0.004, segments=3))
    _screws(name, C, chrome, own)
    # tutup reservoir air di belakang ceruk atas + engsel + tab
    own(shapes.extrude_profile(f"{name}_ReservoirLid", shapes.rounded_rect(0.2, 0.09, 0.012, 4, 0, 0.13),
                               0.003, "XY", C, steel, loc=(0, 0, TOP - 0.008), bevel=0.001, segments=2,
                               center=False))
    own(shapes.cylinder(f"{name}_ReservoirLid_Hinge", 0.003, 0.17, 16, C, chrome,
                        loc=(0, 0.176, TOP - 0.004), rot=(0, 90, 0), bevel=0.0006))
    own(shapes.box(f"{name}_ReservoirLid_Tab", (0.04, 0.01, 0.006), C, black,
                   loc=(0, 0.083, TOP - 0.003), bevel=0.002, segments=2))

    # kaki
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        f = shapes.lathe(f"{name}_Foot_{i + 1:02d}", [(0, 0), (0.016, 0), (0.017, 0.003), (0.014, 0.006),
                                                      (0.011, FOOT), (0, FOOT)], 32, C, rubber,
                         loc=(sx * (W / 2 - 0.035), sy * (D / 2 - 0.045), 0))
        own(f)

    # ---------------------------------------------------------------- group head
    # Proporsi E61: badan silinder ~ 2x jari-jari keranjang, leher tebal, tutup jamur lebar.
    neck = shapes.cylinder(f"{name}_GroupNeck", 0.033, abs(GY - FY) + 0.01, 48, C, chrome,
                           loc=(GX, (FY + GY) / 2 + 0.005, NECK_Z), rot=(90, 0, 0), bevel=0.0015)
    own(neck)
    flange = shapes.lathe(f"{name}_GroupFlange", [(0.0, 0.0), (0.045, 0.0), (0.047, 0.002), (0.047, 0.006),
                                                  (0.036, 0.009), (0.0, 0.009)], 48, C, chrome,
                          loc=(GX, FY - 0.0002, NECK_Z), rot=(90, 0, 0))
    own(flange)
    gprof = [(0.0, G_BOT), (0.031, G_BOT), (0.039, G_BOT + 0.004), (0.041, G_BOT + 0.012),
             (0.041, G_BOT + 0.024), (0.036, G_BOT + 0.027), (0.036, G_BOT + 0.033),
             (0.04, G_BOT + 0.036), (0.04, G_BOT + 0.046), (0.036, G_BOT + 0.049),
             (0.036, G_BOT + 0.056), (0.042, G_BOT + 0.06), (0.042, G_BOT + 0.11),
             (0.037, G_BOT + 0.116), (0.034, G_BOT + 0.13), (0.034, G_TOP - 0.022),
             (0.039, G_TOP - 0.018), (0.039, G_TOP - 0.01), (0.03, G_TOP - 0.004), (0.012, G_TOP),
             (0.0, G_TOP)]
    # jari-jari diperlebar 1.2x (iterasi 5: versi lama terlalu ramping dibanding E61)
    gprof = [(r * GROUP_SCALE, z) for r, z in gprof]
    group = shapes.lathe(f"{name}_GroupHead", gprof, 64, C, chrome, loc=(GX, GY, 0))
    own(group)
    # tuas cam + bola
    lever = shapes.sweep(f"{name}_GroupLever", [(GX, GY, G_TOP - 0.004), (GX, GY + 0.006, G_TOP + 0.03),
                                                (GX, GY + 0.022, G_TOP + 0.07)], 0.0055, C, chrome)
    own(lever)
    own(shapes.sphere(f"{name}_GroupLever_Ball", 0.0135, C, black, loc=(GX, GY + 0.024, G_TOP + 0.08)))

    # ---------------------------------------------------------------- portafilter
    P_TOP = G_BOT
    basket = shapes.lathe(f"{name}_Portafilter_Basket", [(0.0, P_TOP - 0.05), (0.024, P_TOP - 0.05),
                                                          (0.032, P_TOP - 0.045), (0.036, P_TOP - 0.035),
                                                          (0.037, P_TOP - 0.008), (0.042, P_TOP - 0.006),
                                                          (0.042, P_TOP), (0.0, P_TOP)], 64, C, chrome,
                          loc=(GX, GY, 0))
    own(basket)
    for sx in (-1, 1):  # telinga bayonet
        own(shapes.box(f"{name}_Portafilter_Lug{'LR'[sx > 0]}", (0.012, 0.01, 0.005), C, chrome,
                       loc=(GX + sx * 0.045, GY, P_TOP - 0.003), bevel=0.0012, segments=2))
    spout = shapes.lathe(f"{name}_Portafilter_Spout", [(0.0, P_TOP - 0.064), (0.012, P_TOP - 0.064),
                                                        (0.016, P_TOP - 0.056), (0.016, P_TOP - 0.05),
                                                        (0.0, P_TOP - 0.05)], 32, C, chrome, loc=(GX, GY, 0))
    own(spout)
    for sx in (-1, 1):
        own(shapes.cylinder(f"{name}_Portafilter_Nozzle{'LR'[sx > 0]}", 0.0035, 0.014, 16, C, chrome,
                            loc=(GX + sx * 0.0085, GY, P_TOP - 0.07), rot=(0, sx * 14, 0), bevel=0.0006))
    handle_prof = [(0.0, 0.0), (0.009, 0.0), (0.0095, 0.03), (0.0115, 0.032), (0.012, 0.036),
                   (0.0135, 0.06), (0.0158, 0.1), (0.0155, 0.13), (0.013, 0.142), (0.006, 0.147), (0.0, 0.148)]
    ferrule = shapes.lathe(f"{name}_Portafilter_Ferrule", handle_prof[:5] + [(0.0, 0.036)], 32, C, chrome,
                           loc=(GX, GY - 0.036, P_TOP - 0.022), rot=(100, 0, 0))
    own(ferrule)
    grip = shapes.lathe(f"{name}_Portafilter_Grip", [(0.0, 0.034)] + handle_prof[3:], 48, C, walnut,
                        loc=(GX, GY - 0.036, P_TOP - 0.022), rot=(100, 0, 0))
    own(grip)

    # ---------------------------------------------------------------- knob & wand
    for side, sx in (("Steam", -1), ("Water", 1)):
        kx = sx * KNOB_X
        knob = shapes.lathe(f"{name}_{side}Knob", [(0.0, 0.0), (0.012, 0.0), (0.012, 0.006), (0.019, 0.008),
                                                   (0.0205, 0.012), (0.0205, 0.03), (0.019, 0.034),
                                                   (0.012, 0.037), (0.0, 0.038)], 48, C, black,
                            loc=(kx, FY, KNOB_Z), rot=(90, 0, 0))
        own(knob)
        rib = shapes.box(f"{name}_{side}Knob_Rib", (0.003, 0.003, 0.021), C, black,
                         loc=(kx + 0.0205, FY - 0.021, KNOB_Z), rot=(90, 0, 0), bevel=0.0008, segments=2)
        ribs = shapes.radial_copies(rib, 18, center=(kx, FY, KNOB_Z), axis="Y")
        for r in ribs:
            core.apply_modifiers(r)
        grip_k = core.join(ribs, f"{name}_{side}Knob_Grip")
        for r in ribs:
            bpy.data.objects.remove(r, do_unlink=True)
        core.smooth_by_angle(grip_k, 40)
        own(grip_k)
        own(shapes.lathe(f"{name}_{side}Knob_Collar", [(0.0, 0.0), (0.016, 0.0), (0.016, 0.004),
                                                       (0.013, 0.006), (0.0, 0.006)], 48, C, chrome,
                         loc=(kx, FY + 0.0005, KNOB_Z), rot=(90, 0, 0)))

        wz = KNOB_Z - 0.05
        length = 0.15 if side == "Steam" else 0.085
        base_pt = (kx, FY - 0.004, wz)
        joint = (kx + sx * 0.004, FY - 0.03, wz - 0.006)
        tip = (kx + sx * 0.03, FY - 0.07, wz - length)
        own(shapes.lathe(f"{name}_{side}Wand_Mount", [(0, 0), (0.011, 0), (0.011, 0.012), (0.008, 0.016),
                                                      (0, 0.016)], 32, C, chrome, loc=(kx, FY, wz), rot=(90, 0, 0)))
        own(shapes.sweep(f"{name}_{side}Wand_Arm", [base_pt, (kx, FY - 0.02, wz), joint], 0.0045, C, chrome))
        own(shapes.sphere(f"{name}_{side}Wand_Joint", 0.008, C, chrome, loc=joint))
        mid = ((joint[0] + tip[0]) / 2, (joint[1] + tip[1]) / 2 - 0.006, (joint[2] + tip[2]) / 2)
        own(shapes.sweep(f"{name}_{side}Wand_Pipe", [joint, mid, tip], 0.0042, C, chrome))
        own(shapes.lathe(f"{name}_{side}Wand_Tip", [(0, -0.014), (0.0042, -0.014), (0.0058, -0.004),
                                                    (0.0058, 0.0), (0, 0.0)], 24, C, chrome, loc=tip))

    # ---------------------------------------------------------------- manometer
    gx, gz = GAUGE
    own(shapes.lathe(f"{name}_Gauge_Bezel", [(0.0, 0.0), (0.033, 0.0), (0.034, 0.005), (0.032, 0.011),
                                             (0.028, 0.0125), (0.027, 0.006), (0.0, 0.006)], 64, C, chrome,
                     loc=(gx, FY + 0.0004, gz), rot=(90, 0, 0)))
    dial_img = mats.canvas(f"{name}_DialTex", 512, 512, _dial_pixels)
    dial = shapes.cylinder(f"{name}_Gauge_Face", 0.0272, 0.001, 64, C, mats.decal_material(
        f"{name}_Dial", dial_img, rough=0.35), loc=(gx, FY - 0.0065, gz), rot=(90, 0, 0), bevel=0)
    uv.planar_fit(dial, "Z")
    own(dial)
    for val in (0, 4, 8, 12, 16):
        a = math.radians(225 - val / 16 * 270)
        own(shapes.text(f"{name}_Gauge_Num{val:02d}", str(val), 0.0055, 0.0002, C, black,
                        loc=(gx + 0.0165 * math.cos(a), FY - 0.0072, gz + 0.0165 * math.sin(a) - 0.0003),
                        rot=(90, 0, 0)))
    needle_a = 225 - 9.2 / 16 * 270  # 9.2 bar (ekstraksi)
    needle = shapes.box(f"{name}_Gauge_Needle", (0.022, 0.0008, 0.0016), C, needle_m,
                        loc=(gx + 0.008 * math.cos(math.radians(needle_a)), FY - 0.0077,
                             gz + 0.008 * math.sin(math.radians(needle_a))),
                        rot=(0, -needle_a, 0), bevel=0)
    own(needle)
    own(shapes.cylinder(f"{name}_Gauge_Hub", 0.0024, 0.002, 16, C, black, loc=(gx, FY - 0.0082, gz),
                        rot=(90, 0, 0), bevel=0.0004))
    # kaca: pelat tipis di depan hub, tidak berpotongan dengan dial (volume transmisi yang
    # menembus permukaan lain = artefak gelap di Cycles)
    own(shapes.cylinder(f"{name}_Gauge_Glass", 0.0285, 0.0012, 48, C, glass, loc=(gx, FY - 0.0105, gz),
                        rot=(90, 0, 0), bevel=0.0003))

    # ---------------------------------------------------------------- saklar & lampu
    sx_, sz_ = SWITCH
    own(shapes.box(f"{name}_Switch_Plate", (0.026, 0.003, 0.036), C, black, loc=(sx_, FY - 0.0012, sz_),
                   bevel=0.0012, segments=2))
    own(shapes.box(f"{name}_Switch_Rocker", (0.016, 0.006, 0.022), C, black, loc=(sx_, FY - 0.004, sz_ + 0.003),
                   rot=(-8, 0, 0), bevel=0.002, segments=3))
    own(shapes.lathe(f"{name}_Lamp_Bezel", [(0, 0), (0.0065, 0), (0.0065, 0.002), (0.0045, 0.003), (0, 0.003)],
                     24, C, chrome, loc=(sx_, FY, sz_ - 0.032), rot=(90, 0, 0)))
    own(shapes.sphere(f"{name}_Lamp", 0.0042, C, lamp, loc=(sx_, FY - 0.0028, sz_ - 0.032), scale=(1, 0.6, 1)))

    # ---------------------------------------------------------------- drip tray
    # tray menjorok cukup jauh agar cangkir di bawah group (GY) berdiri penuh di atas grille
    tray = shapes.box(f"{name}_DripTray", (0.244, TRAY_D, 0.05), C, steel, loc=(0, TRAY_Y, FOOT + 0.003),
                      base=True, bevel=0.003)
    shapes.boolean(tray, shapes.slot_cutter(f"{name}_DripTray_BasinCut", (0.228, TRAY_D - 0.015, 0.05),
                                            (0, TRAY_Y, TRAY_TOP), coll=C))
    own(tray)
    grille = shapes.box(f"{name}_DripTray_Grille", (0.238, TRAY_D - 0.008, 0.003), C, steel,
                        loc=(0, TRAY_Y, TRAY_TOP - 0.0015), bevel=0.0008, segments=2)
    cut = shapes.slot_cutter(f"{name}_DripTray_SlotCut", (0.005, TRAY_D - 0.03, 0.02), (-0.108, TRAY_Y, TRAY_TOP),
                             coll=C)
    shapes.array_linear(cut, 19, (0.012, 0, 0), relative=False)
    shapes.boolean(grille, cut)
    own(grille)
    lip_y = TRAY_Y - TRAY_D / 2 - 0.0005
    own(shapes.box(f"{name}_DripTray_Lip", (0.244, 0.004, 0.026), C, steel,
                   loc=(0, lip_y, FOOT + 0.035), bevel=0.0015, segments=2))
    # logo timbul di muka lip: selalu terlihat dari depan (iterasi 5: dulu terhalang cangkir & portafilter)
    own(shapes.text(f"{name}_Logo", "AGORA", 0.0145, 0.0008, C, black,
                    loc=(0, lip_y - 0.0022, FOOT + 0.035), rot=(90, 0, 0)))

    # ---------------------------------------------------------------- rail & cangkir atas
    rail_pts = [(x, y, TOP + 0.03) for x, y in shapes.rounded_rect(W - 0.04, D - 0.06, 0.02, 4, 0, 0.01)]
    rail = shapes.sweep(f"{name}_CupRail", rail_pts, 0.0035, C, chrome, smooth=False, closed=True, caps=False)
    own(rail)
    for i, (x, y) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, 0), (1, 0))):
        own(shapes.cylinder(f"{name}_CupRail_Post_{i + 1:02d}", 0.0035, 0.032, 16, C, chrome,
                            loc=(x * (W / 2 - 0.022), 0.01 + y * (D / 2 - 0.032), TOP - 0.002), base=True,
                            bevel=0.0006))
    for i, (x, y) in enumerate(((-0.06, -0.03), (0.035, 0.02))):
        own(_cup(f"{name}_TopCup_{i + 1:02d}", C, ceramic, (x, y, TOP - 0.008), upside_down=True,
                 yaw=30 + i * 70))

    # cangkir berisi crema di grille
    own(_cup(f"{name}_ShotCup", C, ceramic, (GX, GY + 0.002, TRAY_TOP), yaw=-35, crema=crema))
    return root


# ---------------------------------------------------------------- komponen pendukung
def _screws(name, C, mat, own):
    """Sekrup panel kepala-pan Phillips: 1 master (lathe + 2 cutter boolean, diterapkan), sisanya instans
    linked (mesh dipakai bersama -> hemat memori; bake tetap per objek)."""
    master = shapes.lathe(f"{name}_Screw_01", [(0, 0), (0.0036, 0), (0.0036, 0.0007), (0.0031, 0.0015),
                                               (0.0019, 0.002), (0, 0.0021)], 24, C, mat)
    for i, rz in enumerate((0, 90)):
        shapes.boolean(master, shapes.slot_cutter(f"{name}_Screw_Slot{i}", (0.0048, 0.0007, 0.0016),
                                                  (0, 0, 0.0021), rot=(0, 0, rz), coll=C))
    core.apply_modifiers(master)
    for c in [c for c in master.children if c.get("bkit_cutter")]:
        bpy.data.objects.remove(c, do_unlink=True)
    spots = []
    for sx in (-1, 1):  # panel samping: 4 sekrup dekat sudut
        for y in (-D / 2 + 0.035, D / 2 - 0.035):
            for z in (0.04, 0.37):
                spots.append(((sx * (W / 2 - 0.0002), y, z), (0, sx * 90, 0)))
    for x in (-0.13, 0.13):  # panel belakang
        for z in (0.04, 0.37):
            spots.append(((x, D / 2 - 0.0002, z), (-90, 0, 0)))
    for i, (loc, rot) in enumerate(spots):
        o = master if i == 0 else shapes.duplicate(master, f"{name}_Screw_{i + 1:02d}", linked=True)
        core.place(o, loc, rot)
        own(o)


def _cup(name, C, mat, loc, upside_down=False, yaw=0.0, crema=None):
    """Cangkir espresso demitasse (~70 ml): dinding tebal, bibir membulat, kaki cincin, gagang."""
    prof = [(0.0, 0.0), (0.017, 0.0), (0.018, 0.002), (0.016, 0.004), (0.019, 0.006), (0.027, 0.02),
            (0.031, 0.04), (0.032, 0.054), (0.031, 0.057), (0.029, 0.057), (0.028, 0.05),
            (0.025, 0.03), (0.018, 0.013), (0.0, 0.011)]
    cup = shapes.lathe(name, prof, 48, C, mat, smooth_angle=50)
    handle = shapes.sweep(name + "_Handle", [(0.029, 0, 0.045), (0.043, 0, 0.044), (0.046, 0, 0.03),
                                             (0.035, 0, 0.018), (0.024, 0, 0.017)], 0.0035, C, mat)
    core.parent(handle, cup)
    if crema is not None:
        c = shapes.cylinder(name + "_Crema", 0.0272, 0.002, 48, C, crema, loc=(0, 0, 0.044), bevel=0)
        core.parent(c, cup)
    cup.rotation_euler = (math.pi if upside_down else 0, 0, math.radians(yaw))
    cup.location = (loc[0], loc[1], loc[2] + (0.057 if upside_down else 0))
    return cup


def _dial_pixels(u, v):
    """Muka manometer: krem, skala 0-16 bar 270 derajat, zona hijau 8-10, merah 13-16, tick mayor/minor."""
    import numpy as np
    x, y = u - 0.5, v - 0.5
    r = np.hypot(x, y) * 2
    ang = (np.degrees(np.arctan2(y, x)) + 360) % 360
    val = ((225 - ang) % 360) / 270 * 16  # 0..16 di sepanjang busur
    on_arc = ((225 - ang) % 360) <= 270
    img = np.zeros(u.shape + (4,), np.float32)
    img[...] = (0.93, 0.91, 0.85, 1.0)
    img[r > 0.97] = (0.08, 0.08, 0.08, 1.0)
    band = (r > 0.76) & (r < 0.86) & on_arc
    img[band & (val >= 8) & (val <= 10)] = (0.18, 0.55, 0.25, 1)
    img[band & (val >= 13)] = (0.75, 0.1, 0.1, 1)
    frac = val - np.round(val)
    minor = on_arc & (np.abs(frac) < 0.045) & (r > 0.84) & (r < 0.93)
    half = on_arc & (np.abs(val - np.round(val * 2) / 2) < 0.03) & (r > 0.88) & (r < 0.93)
    major = on_arc & (np.abs((val / 4) - np.round(val / 4)) < 0.012) & (r > 0.78) & (r < 0.93)
    img[minor | half | major] = (0.06, 0.06, 0.06, 1)
    # tulisan "BAR" sebagai blok kecil tidak dipakai; angka adalah teks 3D
    return img
