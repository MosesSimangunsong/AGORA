"""Tulis assets/maps/city/manifest.json dari rancangan kurasi + ukuran aset terukur.

python assets/maps/city/src/make_manifest.py      (dari root repo)

Ukuran (size) dan batas tris per jenis diambil dari src/raw_summary.json (hasil export_raw.py),
sehingga rasio normalisasi build.py ~1,0 dan anggaran = tris aktual + cadangan 5 %.
Semua koordinat placement adalah pusat bbox instans dalam koordinat Three (x, z), utara = -Z.
yaw: 0 = depan menghadap selatan (+Z), 90 = timur (+X), -90 = barat (-X), 180 = utara.
"""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
S = json.loads((HERE / "raw_summary.json").read_text(encoding="utf8"))

STYLE = (
    "Realistic contemporary Indonesian city centre (pusat kota) at true real-world scale, built procedurally in "
    "Blender (bkit + bkit.arch), no Meshy. Javanese alun-alun layout: open square with a white obelisk "
    "monument, colonial white city hall with clock tower to the north, shophouse (ruko) row with awnings to the "
    "east, park with a joglo pendopo to the west, bus stop and bank to the south. Palette: colonial white "
    "#ECE8DF, ruko cream #E6D8B8 / salmon #D99A7E / teal #7FB2A8 / sky #9DB9D3, terracotta roof #9E4A2C, "
    "glass curtain wall #4E7489, granite #5B5753, andesite #7C7A74, asphalt #3A3B3D, street-sign green "
    "#1E6B45. Tileable 512 px textures with height-derived normal maps (plaster with tropical rain stains, "
    "curtain wall, apartment window bays, roof tiles, granite, andesite, teak, rolling shutters); small "
    "1-segment bevels. Flat walkable ground at y=0 with painted road markings and black-white curbs."
)

DESIGN = {
    "identity": (
        "Kota AGORA: pusat kota Indonesia yang tertata mengikuti pola alun-alun Jawa. Alun-alun berpaving "
        "andesit dengan Tugu Kota putih berpuncak emas, Balai Kota kolonial bermenara jam di utara, deret "
        "ruko 2-4 lantai warna-warni berkanopi dan papan nama toko di timur, taman kota dengan pendopo joglo "
        "di barat, halte TransAGORA dan Bank AGORA di selatan. Jalan aspal bermarka, zebra cross, kansteen "
        "hitam-putih, lampu PJU, lampu lalu lintas, angkot, taksi biru, mobil parkir dan deret motor."
    ),
    "silhouette": (
        "Skyline naik dari depan (tenggara, kamera) ke belakang (utara): parkir & bank rendah di depan, ruko "
        "9-16 m di timur, balai kota 19 m dengan menara jam di utara, apartemen 22 m di barat laut dan Menara "
        "AGORA 36 m (landmark tertinggi) di timur laut. Tugu kota 13 m menjadi titik fokus di tengah."
    ),
    "palette": {
        "colonialWhite": "#ECE8DF", "rukoCream": "#E6D8B8", "rukoSalmon": "#D99A7E", "rukoTeal": "#7FB2A8",
        "rukoSky": "#9DB9D3", "roof": "#9E4A2C", "sirap": "#5E4634", "curtainGlass": "#4E7489",
        "granite": "#5B5753", "andesite": "#7C7A74", "asphalt": "#3A3B3D", "sidewalk": "#B9B4AA",
        "streetGreen": "#1E6B45", "busBlue": "#1F5FA8", "angkotTeal": "#2C9FA8", "gold": "#D4AF5A",
    },
    "materials": (
        "Plester bertekstur dengan noda hujan (bangunan), kaca tirai bertekstur (menara), fasad jendela "
        "apartemen bertekstur + balkon geometri, genteng tanah liat (balai kota, kantor pos), sirap kayu "
        "(pendopo), granit poles (bank, podium menara), andesit (tugu, plint), kayu jati (pendopo, bangku), "
        "rolling door baja bergelombang (ruko), cat mobil mengilap (roughness 0,25), kaca gelap."
    ),
    "floor": (
        "Satu mesh lantai pada y=0 (polish.py): aspal bertekstur untuk tiga jalan dan pelataran parkir, "
        "paving trotoar terang, alun-alun andesit bermotif (decal) dengan mata angin di titik kumpul, "
        "terakota di promenade kafe, rumput + setapak di taman, paving pelataran halte. Marka cat 1 cm di "
        "atas lantai: garis tengah putus-putus, garis tepi, zebra cross di tiap sumbu rute, garis henti, "
        "kotak kuning bus, petak parkir, kansteen hitam-putih di tepi jalan."
    ),
    "variation": (
        "Enam ruko unik (warna, jumlah lantai 2-4, kanopi, papan nama, rolling door) membentuk deret yang tidak "
        "monoton; empat model mobil parkir dipakai ulang lewat placement (yaw mengikuti arah lajur kiri), "
        "pohon glodokan, lampu PJU, bangku dan pot berulang."
    ),
    "detailHierarchy": [
        "L1 landmark: Menara AGORA (NE), Balai Kota bermenara jam (N), Tugu Kota (pusat), pendopo joglo (W)",
        "L2 struktur: ruko berkanopi, apartemen berbalkon, kantor pos kolonial, bank granit, halte",
        "L3 jalan: aspal bermarka, zebra cross, kansteen hitam-putih, lampu PJU, lampu lalu lintas, rambu",
        "L4 detail: mobil/angkot/taksi berpelat nomor, deret motor, gerobak bakso, meja kafe berpayung, toren "
        "di atap ruko, AC outdoor, jemuran balkon, bis surat, ATM, tempat sampah terpilah",
    ],
    "camera": {
        "default": "Three position [60,52,60] menatap asal (tenggara). Bangunan rendah (parkir, bank, halte) di "
                   "depan; bangunan tinggi di utara/barat laut/timur laut sehingga tidak menutupi agen.",
        "sightlines": [
            "Dari halte (selatan) lurus ke utara melewati zebra cross, alun-alun, hingga serambi balai kota: "
            "sumbu X=0 kosong selebar 5,6 m.",
            "Dari promenade kafe (timur) ke barat melewati zebra Jl. Sudirman, alun-alun dan pendopo.",
            "Tugu kota di sudut barat laut alun-alun terlihat dari semua zona.",
        ],
    },
    "routes": (
        "Rute radial (koridor bersih 5,6 m) dari pusat alun-alun ke tiap zona: utara di atas pelataran, selatan "
        "menyeberang Jl. Merdeka lewat zebra, timur/barat menyeberang Jl. Sudirman/Diponegoro lewat zebra. Agen "
        "tidak masuk bangunan (badan bangunan = penghalang AABB). Jalan aspal tetap dapat dilalui (mobil statis "
        "parkir di tepi, lebar sisa jalur >= 4 m)."
    ),
    "zoneFunctions": {
        "center": "Alun-alun Kota: paving andesit bermotif dengan mata angin; Tugu Kota di sudut barat laut, "
                  "bangku dan pot bunga di tepi, lampu PJU di sisi jalan.",
        "north": "Pelataran Balai Kota: ruang upacara/warga di depan serambi berkolom Balai Kota; pohon "
                 "glodokan dan bangku di kedua sisi.",
        "south": "Halte & Bank: pelataran di selatan Jl. Merdeka; halte TransAGORA dengan angkot berhenti, "
                 "Bank AGORA dan ATM di belakang zona.",
        "east": "Jalan Ruko & Kafe: promenade terakota di depan deret enam ruko; meja kafe berpayung, gerobak "
                "bakso, deret motor parkir.",
        "west": "Taman Kota: rumput dan setapak, pendopo joglo di barat zona, pohon trembesi, bangku taman.",
    },
    "scaleChecks": (
        "Lajur jalan 3,25 m (jalan 6,5 m), trotoar >= 2,5 m, pintu toko 2,45 m, lantai dasar ruko 3,8 m, "
        "lantai atas 3,5 m, mobil 4,5 x 1,75 x 1,5 m, angkot 3,9 x 1,6 x 1,9 m, lampu PJU 8 m, lampu lalu "
        "lintas 3,6 m, bangku 0,45 m."
    ),
    "sources": "Semua aset dibangun prosedural oleh assets/maps/city/src/assets.py (bkit + bkit.arch); "
               "meshy.md hanya cadangan prompt.",
}

ZONES = {
    "center": dict(center=[0, 0], radius=5.0, label="Alun-alun Kota"),
    "north": dict(center=[0, -14], radius=4.6, label="Pelataran Balai Kota"),
    "south": dict(center=[0, 17.5], radius=4.0, label="Halte & Bank"),
    "east": dict(center=[21, 0], radius=4.6, label="Jalan Ruko & Kafe"),
    "west": dict(center=[-21, 0], radius=4.6, label="Taman Kota"),
}


def P(zone, x, z, yaw=0, note=None):
    d = dict(zone=zone, x=round(x, 3), z=round(z, 3), yaw=yaw)
    if note:
        d["label"] = note
    return d


RUKO_X = 31.5
RUKO_Z = (-14.4, -9.0, -3.6, 1.8, 7.2, 12.6)

# id: (kategori, wajib, deskripsi, placements)
ASSETS = {
    "balai-kota": ("hero", True,
        "Colonial (indische) white city hall 15x7 m, two storeys on an andesite plinth with front stair; tall "
        "windows with dark-green louvred shutters, 4-column double-height portico with balcony and triangular "
        "pediment 'BALAI KOTA AGORA' and gold city emblem, terracotta hipped roof, central clock tower with four "
        "clock faces, pyramid roof and red-white flag.",
        [P("north", 0, -25.5, 0)]),
    "menara-kantor": ("hero", True,
        "Office tower 'MENARA AGORA' 36 m: granite podium with glazed two-storey lobby, revolving doors and "
        "steel-glass canopy; 6-storey curtain-wall shaft (textured glass with spandrels) with vertical aluminium "
        "fins and floor bands; set-back plant room crown with illuminated name signs and antenna.",
        [P("east", 26.7, -24.6, -90)]),
    "apartemen": ("structure", True,
        "6-storey apartment block 14x11 m: ground-floor 24-hour minimarket and lobby with signs, textured window "
        "facade with alternating glass-railed balconies, laundry and potted plants, AC units, roof stair tower, "
        "two water tanks and a satellite dish.",
        [P("west", -27.5, -24.0, 90)]),
    "kantor-pos": ("structure", True,
        "Colonial post office 13x7 m: white walls with orange post-band, tall windows with coloured transom "
        "glass, projecting front gable 'KANTOR POS' and '1928', terracotta gable roof, andesite terrace and "
        "steps, orange mailbox.",
        [P("west", -27.5, 23.5, 90)]),
    "gedung-bank": ("structure", True,
        "Modern 2-storey bank 'BANK AGORA': polished granite base and frame, glazed banking hall, a horizontal "
        "ribbon window with aluminium fins, blue parapet sign with logo, steel entrance canopy, granite steps "
        "and a glass ATM booth 'ATM 24 JAM'.",
        [P("south", 0, 27.01, 0)]),
    "ruko-a": ("structure", True, "3-storey cream shophouse 'TOKO EMAS SINAR' (gold shop), red awning.",
               [P("east", RUKO_X, RUKO_Z[0], -90)]),
    "ruko-b": ("structure", True, "2-storey salmon shophouse 'APOTEK SEHAT' (pharmacy), green awning.",
               [P("east", RUKO_X, RUKO_Z[1], -90)]),
    "ruko-c": ("structure", True, "4-storey teal shophouse 'KEDAI KOPI AGORA' (coffee shop), cream awning, "
               "balcony.", [P("east", RUKO_X, RUKO_Z[2], -90)]),
    "ruko-d": ("structure", True, "3-storey sky-blue shophouse 'TOKO BUKU PELITA' (bookshop), half-open "
               "rolling door.", [P("east", RUKO_X, RUKO_Z[3], -90)]),
    "ruko-e": ("structure", True, "3-storey white shophouse 'RUMAH MAKAN PADANG', red awning.",
               [P("east", RUKO_X, RUKO_Z[4], -90)]),
    "ruko-f": ("structure", True, "2-storey cream shophouse 'TOKO ELEKTRONIK JAYA', rolling door.",
               [P("east", RUKO_X, RUKO_Z[5], -90)]),
    "pendopo": ("hero", True,
        "Javanese joglo pendopo: andesite stepped plinth with terrazzo floor, 4 teak soko guru and 12 outer "
        "posts on stone umpak, two-tier joglo roof in wooden shingles with gold finial, name plaque.",
        [P("west", -31.3, 0, 90)]),
    "tugu-kota": ("hero", True,
        "City monument: three-tier andesite/granite base with gold plaque 'TUGU KOTA AGORA 17.08.1945', tapered "
        "white obelisk with gold bands, gold sphere and flame finial, four chain posts.",
        [P("center", -7.1, -4.3, 0)]),
    "halte-bus": ("structure", True,
        "Bus shelter 'HALTE TRANSAGORA': blue steel frame, curved aluminium roof, glass back with route map and "
        "poster, perforated steel bench, bus stop pole, bin.",
        [P("south", 5.95, 13.4, 180)]),
    "lampu-jalan": ("detail", True,
        "8 m galvanised street light (PJU): concrete footing, tapered pole, 1.3 m arm, LED cobra head.",
        [P("center", -8.6, y, -90) for y in (-11.5, -18.0, 3.3)]
        + [P("center", 8.6, y, 90) for y in (-11.5, -18.0, 3.3)]
        + [P("south", sx * 3.1, 12.7, 180) for sx in (-1, 1)]
        + [P("east", 16.1, y, -90) for y in (-9.0, 9.0, -17.0)]
        + [P("west", -16.1, y, 90) for y in (-9.0, 9.0, -17.0, 17.0)]),
    "lampu-lalulintas": ("detail", True,
        "Traffic signal on a 3.6 m pole: two three-aspect heads, red countdown timer, pedestrian push button.",
        [P("center", 7.9, 4.8, 0), P("center", -7.9, 4.8, 0), P("east", 15.6, 12.6, 180), P("west", -15.6, 12.6, 180)]),
    "rambu-jalan": ("sign", True,
        "Street-name post with two crossed green blades 'JL. MERDEKA' / 'JL. SUDIRMAN' and a blue pedestrian "
        "crossing sign.",
        [P("east", 15.9, -4.2, 0), P("west", -15.9, 4.2, 180), P("south", -7.6, 13.2, 0)]),
    "bangku-kota": ("furniture", True,
        "City bench: black cast-iron frame, teak seat and back slats.",
        [P("center", 6.3, -3.6, 0), P("center", 6.3, 3.6, 180), P("center", -6.0, 3.6, 180),
         P("north", 6.9, -12.4, -90), P("north", -6.9, -12.4, 90), P("north", 6.9, -16.6, -90),
         P("north", -6.9, -16.6, 90), P("west", -21.0, 6.3, 180), P("west", -21.0, -6.3, 0)]),
    "tempat-sampah": ("detail", False,
        "Two-colour sorted litter bins (ORGANIK / ANORGANIK) on a steel frame.",
        [P("center", 4.8, -5.2, 0), P("north", 5.2, -9.5, 0), P("west", -24.0, -6.3, 0), P("east", 25.2, 4.8, -90)]),
    "pohon-glodokan": ("detail", True,
        "Glodokan tiang (Polyalthia longifolia) street tree: slim columnar weeping canopy 8 m on a cast-iron "
        "tree grate.",
        [P("north", sx * 7.2, -8.6, 0) for sx in (-1, 1)]
        + [P("south", sx * 7.4, 20.0, 0) for sx in (-1, 1)]
        + [P("west", -24.9, sz * 8.0, 0) for sz in (-1, 1)]
        + [P("east", 16.3, sz * 15.2, 0) for sz in (-1, 1)]
        + [P("west", -16.3, sz * 15.2, 0) for sz in (-1, 1)]),
    "pohon-trembesi": ("detail", True,
        "Rain tree (trembesi) for the city park: short branching trunk, wide flat umbrella canopy, ring of "
        "andesite seats.",
        [P("west", -30.5, sz * 10.3, 0) for sz in (-1, 1)]),
    "pot-bunga": ("detail", False,
        "Concrete planter 1.6x0.6 m with shrubs and pink, red and yellow flowers.",
        [P("center", sx * 4.7, 4.95, 0) for sx in (-1, 1)] + [P("south", sx * 4.6, 21.2, 0) for sx in (-1, 1)]),
    "meja-kafe": ("furniture", True,
        "Sidewalk cafe set: round teak table, four chairs, cream parasol, coffee cups.",
        [P("east", x, sz * 6.65, 0) for x in (18.3, 23.4) for sz in (-1, 1)]),
    "gerobak-bakso": ("detail", True,
        "Indonesian bakso street-food cart: teak body 'BAKSO MALANG', glass display, soup pot, tin roof, two "
        "bicycle wheels, plastic stools.",
        [P("east", 18.7, -12.2, 90), P("east", 18.7, 12.2, 90)]),
    "parkir-motor": ("detail", True,
        "Row of four parked scooters (red, black, blue, white) on a concrete pad, typical in front of ruko.",
        [P("east", 23.4, sz * 12.0, 0) for sz in (-1, 1)]),
    "mobil-sedan-putih": ("detail", True, "Parked white sedan, plate 'B 1745 AG'.",
        [P("east", 14.0, -28.5, 0), P("east", 28.0, 24.6, 0), P("west", -14.0, 21.0, 180), P("east", 22.4, 24.6, 0)]),
    "mobil-sedan-merah": ("detail", True, "Parked red sedan, plate 'B 2208 KT'.",
        [P("east", 14.0, 20.4, 0), P("east", 25.2, 24.6, 0), P("west", -14.0, -22.0, 180)]),
    "mobil-mpv-silver": ("detail", True, "Parked silver MPV (family car), plate 'D 1290 AA'.",
        [P("east", 14.0, -22.4, 0), P("east", 19.6, 24.6, 0), P("west", -14.0, 27.0, 180), P("east", 30.8, 24.6, 0)]),
    "mobil-mpv-hitam": ("detail", True, "Parked black MPV, plate 'B 9017 AGR'.",
        [P("east", 14.0, 26.4, 0), P("east", 33.6, 24.6, 0), P("west", -14.0, -28.0, 180)]),
    "taksi": ("detail", True, "Blue city taxi with yellow 'TAKSI' roof sign, parked at the square kerb.",
        [P("center", -6.0, 6.6, 90)]),
    "angkot": ("detail", True,
        "Teal angkot microbus with open left sliding door, route board 'KOTA - TERMINAL', stopped at the bus "
        "stop.",
        [P("south", 5.6, 10.9, -90)]),
}


def main():
    path = BASE / "manifest.json"
    assets = []
    for aid, (cat, req, brief, pl) in ASSETS.items():
        s = S[aid]
        assets.append(dict(
            id=aid, category=cat, brief=brief, size=s["size"],
            triangles=int(math.ceil(s["triangles"] * 1.05 / 10) * 10), required=req,
            file=f"raw/{aid}.glb", frontCorrection=0, source="blender-procedural",
            builder=f"src/assets.py:{aid.replace('-', '_')}", placements=pl))
    d = dict(
        version=1, theme="city", units="m", style=STYLE, design=DESIGN,
        walk=dict(halfWidth=36, halfDepth=32),
        clearance=dict(agentRadius=0.55, aisle=4, gap=0.25, spawnSpacing=1.5),
        zones=ZONES,
        budgets=dict(triangles=200000, texture=2048, bytes=16000000),
        assets=assets,
    )
    path.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    n = sum(len(a["placements"]) for a in assets)
    t = sum(a["triangles"] * len(a["placements"]) for a in assets)
    print(f"manifest: {len(assets)} jenis, {n} instans, plafon tris {t}")


main()
