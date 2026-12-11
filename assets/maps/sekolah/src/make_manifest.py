"""Tulis assets/maps/sekolah/manifest.json dari rancangan kurasi + ukuran aset terukur.

python assets/maps/sekolah/src/make_manifest.py      (dari root repo)

Ukuran (size) dan batas tris per jenis diambil dari src/raw_summary.json (hasil export_raw.py),
sehingga rasio normalisasi build.py ~1,0 dan anggaran = tris aktual + cadangan 5 %.
Semua koordinat placement adalah pusat bbox instans dalam koordinat Three (x, z), utara = -Z.
"""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
S = json.loads((HERE / "raw_summary.json").read_text(encoding="utf8"))

STYLE = (
    "Realistic Indonesian public junior high school (SMP Negeri) at true real-world scale, built procedurally "
    "in Blender (bkit + bkit.arch), no Meshy. Palette: cream plaster #EFE6CF walls, school-green dado #3F6B58 "
    "and trim #2F5D4A, terracotta clay roof tiles #B5562F, exposed red brick #A44B32 on gate and fence, light "
    "ceramic 40 cm tiles #E4E1DA, teak furniture #A8743F, grey concrete #A9A59C. Matte plaster (rough 0.85), "
    "glossy tile (0.3), oiled teak (0.5); tileable 512 px textures with height-derived normal maps, small "
    "1-segment bevels on every hard edge. Cutaway dollhouse buildings: classrooms and teacher room have no "
    "roof over the room so the furnished interior reads from the isometric camera; only the front verandah "
    "keeps its tiled lean-to roof."
)

DESIGN = {
    "identity": (
        "SMP Negeri 1 AGORA: sekolah negeri Indonesia khas tahun 1980-an yang dirawat baik. Deret kelas "
        "berselasar (teras beratap genteng, kolom putih berkaki hijau, tiga anak tangga), cat krem dengan lis "
        "hijau sekolah, jendela kaca bertralis + roster ventilasi, lapangan upacara dengan tiang bendera merah "
        "putih, gerbang bata ekspos berpapan nama hijau-emas, kantin tiga kios dan ruang guru. Realistis dan "
        "berskala nyata agar satu bahasa visual dengan karakter MPFB."
    ),
    "silhouette": (
        "Dari atas terbaca huruf U terbalik: pita panjang empat ruang kelas (44 m) di utara dengan atap emper "
        "genteng oranye, kotak ruang guru tegak lurus di barat, atap pelana kantin di timur laut, dan gerbang "
        "bata + pagar jeruji menutup sisi selatan. Lapangan upacara hijau di tengah. Tiang bendera 9 m adalah "
        "elemen tertinggi dan landmark tunggal map; pohon ketapang bertingkat (5,2 m) menjadi titik hijau di "
        "tiga kuadran dan dua sudut."
    ),
    "palette": {
        "creamPlaster": "#EFE6CF", "schoolGreenDado": "#3F6B58", "trimGreen": "#2F5D4A",
        "terracottaRoof": "#B5562F", "exposedBrick": "#A44B32", "mortar": "#D9D2C3",
        "ceramicTile": "#E4E1DA", "teak": "#A8743F", "doorWood": "#6B4428", "concrete": "#A9A59C",
        "glass": "#A9C3C8 alpha 0.38", "flagRed": "#C8102E", "flagWhite": "#F5F5F2", "signGold": "#D8B25A",
        "navy": "#23395B", "leaf": "#4E7A35",
    },
    "materials": (
        "Plester krem bertekstur halus (dinding), plester hijau (lis bawah 0,9 m dan kaki kolom), keramik 40x40 "
        "dengan nat (lantai bangunan/teras/wastafel), beton abu (plint, tangga, pot), genteng tanah liat "
        "berbaris (atap), bata ekspos bersiar putih (gerbang, pagar), kayu jati berserat (meja, kursi, bangku), "
        "kayu gelap (daun pintu, lemari), besi cat hijau tua (pagar, gerbang, lampu), aluminium (whiteboard, "
        "lemari arsip). Kaca transparan alpha 0,38."
    ),
    "floor": (
        "Satu mesh lantai prosedural pada y=0 (polish.py): paving blok abu untuk halaman; lapangan upacara "
        "beton cat hijau 14x12 m dengan garis putih (barisan upacara + lingkaran tengah); selasar keramik di "
        "depan deret kelas; lantai keramik untuk area makan kantin dan lobi ruang guru; lapangan basket "
        "setengah biru di tenggara dengan garis putih; rumput di kuadran taman dan tepi; aspal + trotoar di "
        "luar gerbang (z > 26,6); strip tepi charcoal."
    ),
    "variation": (
        "Satu mesh per jenis dipakai ulang lewat placement (4 kelas, 8 pagar, 6 pohon, 8 lampu). Nama kelas "
        "VII-A, VII-B, VIII-A, VIII-B ditulis per instans oleh polish.py di papan hijau atas pintu sehingga "
        "instancing tetap utuh. Yaw dipakai untuk arah hadap; tidak ada recolor per instans."
    ),
    "detailHierarchy": [
        "L1 landmark: tiang bendera merah putih 9 m (pusat), gerbang bata 'SMP NEGERI 1 AGORA' (selatan), "
        "deret kelas beratap genteng (utara), atap pelana 'KANTIN SEHAT' (timur), papan 'RUANG GURU' (barat)",
        "L2 struktur: dinding plester berjendela tralis, roster, pintu kayu terbuka, kolom selasar, tangga",
        "L3 furnitur: 15 meja ganda + 30 kursi kayu per kelas, meja guru, papan tulis, meja kerja guru dengan "
        "monitor, lemari arsip, lemari piala, meja panjang kantin, bangku taman",
        "L4 detail & signage: Garuda + foto presiden, slogan 'JUJUR . DISIPLIN . SANTUN . BERPRESTASI', papan "
        "gabus, jam dinding, lampu TL, toples kerupuk, tempat sampah 3 warna berlabel, wastafel 'CUCI TANGAN "
        "PAKAI SABUN', mading, plakat NPSN & alamat",
    ],
    "camera": {
        "default": "Three position [60,52,60] menatap asal (tenggara, elevasi ~37 derajat). Semua fasad "
                   "utama menghadap selatan/timur sehingga terbaca dari kamera ini: deret kelas dan kantin "
                   "menghadap selatan (yaw 0), ruang guru menghadap timur (yaw 90), papan nama gerbang menghadap "
                   "luar (selatan) dengan sisi belakang bertuliskan 'SELAMAT BELAJAR'.",
        "sightlines": [
            "Dari gerbang (z=26) lurus ke utara melewati lobi, lapangan upacara, hingga selasar kelas VII-B/"
            "VIII-A: sumbu X=0 kosong total selebar 4 m.",
            "Dari pusat lapangan, tiang bendera di timur laut (6,6, -6,6) menjadi titik fokus; bendera "
            "berkibar ke timur sehingga siluetnya terbaca dari kamera tenggara.",
            "Kelas tanpa atap ruang: dari atas terlihat barisan meja, papan tulis dan slogan di dinding "
            "belakang; atap emper hanya menutup selasar.",
        ],
    },
    "routes": (
        "Rute radial selebar 4 m dari pusat ke tiap zona (sumbu X dan Z) kosong total. Halaman antar zona "
        "berupa paving terbuka; agen tidak masuk ke dalam bangunan (badan bangunan adalah penghalang AABB), "
        "aktivitas terjadi di selasar, lapangan, lobi, area makan dan teras ruang guru."
    ),
    "zoneFunctions": {
        "center": "Lapangan Upacara: lapangan beton hijau bergaris, tempat apel/berkumpul semua rute. Tiang "
                  "bendera di sudut timur laut, lampu taman di keempat rute.",
        "north": "Selasar Kelas: halaman keramik di depan deret empat ruang kelas (VII-A..VIII-B); siswa "
                 "berkumpul di depan pintu kelas, bangku dan pot bunga di tepi selasar.",
        "south": "Gerbang & Lobi: titik masuk dari jalan di selatan; gerbang bata berpapan nama, pos satpam "
                 "menghadap jalur masuk, pot bunga pengapit, bangku tunggu.",
        "east": "Kantin: area makan dengan lima meja panjang mengelilingi disk zona; tiga kios (nasi uduk, "
                "bakso & mie, es & jus) di bawah atap pelana di utara, wastafel cuci tangan dan tempat sampah "
                "terpilah.",
        "west": "Ruang Guru: teras ruang guru menghadap timur; mading sekolah, bangku dan pot bunga di depan "
                "disk; interior dua klaster meja guru, lemari arsip, lemari piala.",
    },
    "scaleChecks": (
        "Pintu 1,0 x 2,15 m (ganda 1,5 m di ruang guru), tinggi dinding 3,2 m di atas peil 0,45 m (3 anak "
        "tangga 15 cm), meja siswa 0,74 m, kursi 0,46 m, kolom selasar 0,24 m, gerbang bersih 4,9 m, tiang "
        "bendera 9 m, pagar 2 m."
    ),
    "sources": "Semua aset dibangun prosedural oleh assets/maps/sekolah/src/assets.py (bkit + bkit.arch); "
               "meshy.md hanya cadangan prompt bila ingin mengganti aset dengan Meshy.",
}

ZONES = {
    "center": dict(center=[0, 0], radius=5.0, label="Lapangan Upacara"),
    "north": dict(center=[0, -12], radius=4.6, label="Selasar Kelas"),
    "south": dict(center=[0, 17], radius=4.6, label="Gerbang & Lobi"),
    "east": dict(center=[18, 0], radius=4.6, label="Kantin"),
    "west": dict(center=[-18, 0], radius=4.6, label="Ruang Guru"),
}


def P(zone, x, z, yaw=0, note=None):
    d = dict(zone=zone, x=round(x, 3), z=round(z, 3), yaw=yaw)
    if note:
        d["label"] = note
    return d


# id: (kategori, wajib, deskripsi, placements)
ASSETS = {
    "ruang-kelas": ("structure", True,
        "Cutaway Indonesian classroom block 10x7 m on a 0.45 m tiled plinth: cream plaster walls 3.2 m with "
        "0.9 m green dado and green ring-beam cap, front wall with one open teak door + glass transom, three "
        "green-framed glass windows with muntins and concrete roster vents, back wall three windows, east "
        "wall two windows, 2 m front verandah (selasar) with four white columns on green bases under a "
        "terracotta lean-to roof with green fascia, two 3-step concrete stairs. Interior: whiteboard with "
        "maths writing, Garuda + presidential photos, teacher desk and chair, 15 teak double desks with 30 "
        "chairs facing the board, cork boards, slogan board, cabinet, wall clock, TL lamps, flag.",
        [P("north", -16.05, -22.6, 0, "KELAS VII-A"), P("north", -5.35, -22.6, 0, "KELAS VII-B"),
         P("north", 5.35, -22.6, 0, "KELAS VIII-A"), P("north", 16.05, -22.6, 0, "KELAS VIII-B")]),
    "ruang-guru": ("hero", True,
        "Cutaway teachers' room 12x5 m with 1.8 m verandah, double teak door, four windows, green signboard "
        "'RUANG GURU' on the fascia, two clusters of four teacher desks with monitors and navy chairs, three "
        "aluminium filing cabinets, glass trophy cabinet with gold cups, round meeting table, vision-mission "
        "board, Garuda and photos, water dispenser, notice cork board on the verandah.",
        [P("west", -28.4, 0, 90)]),
    "kantin": ("hero", True,
        "School canteen 12x4 m: three stalls under a terracotta gable roof (ridge along X), tiled counters "
        "with teak tops and coloured kick strips, glass display case and cracker jars, menu boards, cooking "
        "pots, drink cooler, pendant lamps, stall name boards and a white 'KANTIN SEHAT' roof sign.",
        [P("east", 20.5, -9.2, 0)]),
    "meja-kantin": ("furniture", True,
        "Long teak canteen table 2.2x0.8 m on dark-green steel legs with two attached benches, plates, glasses "
        "and a sauce bottle.",
        [P("east", 14.6, 6.4, 0), P("east", 18.4, 6.4, 0), P("east", 22.2, 6.4, 0),
         P("east", 25.2, -2.2, 90), P("east", 25.2, 2.2, 90)]),
    "wastafel": ("detail", True,
        "Tiled hand-wash trough with three taps, soap, tiled splash-back and blue sign 'CUCI TANGAN PAKAI "
        "SABUN' on two green posts.",
        [P("east", 11.2, -8.0, 0)]),
    "tempat-sampah": ("detail", False,
        "Three-colour sorted waste bins (green ORGANIK, yellow ANORGANIK, red B3) on a steel frame with "
        "label plates.",
        [P("east", 11.0, -4.6, 0), P("north", -11.0, -15.8, 0), P("west", -13.5, -5.0, 0)]),
    "gerbang": ("hero", True,
        "Main school gate: two exposed-brick pillars with concrete caps and lantern lamps, green beam sign "
        "'SMP NEGERI 1 AGORA' in gold (back face 'SELAMAT BELAJAR'), star-book emblem, low brick wing walls "
        "with NPSN and address plaques, two green iron gate leaves swung open inward.",
        [P("south", 0, 25.0, 0)]),
    "pagar": ("structure", True,
        "6 m front fence module: brick plinth and three brick piers with concrete caps, dark-green iron "
        "railings with spear tips, two small planters behind.",
        [P("south", s * x, 25.72, 0) for x in (7.87, 14.25, 20.63, 27.01) for s in (-1, 1)]),
    "pos-satpam": ("structure", True,
        "Security post 2.4x2 m: cream walls with green dado, service window with teak sill, side door, flat "
        "concrete roof with parapet and navy 'POS SATPAM' sign, CCTV camera, guard desk and chair.",
        [P("south", -7.6, 21.0, 90)]),
    "tiang-bendera": ("hero", True,
        "Flagpole landmark: three-tier concrete/tile plinth, 9 m white pole with gold finial, waving red-and-"
        "white Indonesian flag (Sang Merah Putih), halyard rope, four short posts, navy plaque.",
        [P("center", 6.6, -6.6, 0)]),
    "pohon-ketapang": ("detail", True,
        "Stylised ketapang (Terminalia catappa) shade tree: straight trunk, four flat horizontal leaf tiers "
        "(pagoda silhouette typical of Indonesian schoolyards), octagonal teak ring bench around the trunk.",
        [P("center", -9.5, 9.5, 0), P("center", 9.5, 9.5, 90), P("center", -9.5, -8.5, 180),
         P("west", -28.0, -13.0, 270), P("east", 28.0, -16.2, 0), P("west", -27.0, 16.0, 90)]),
    "lampu-taman": ("detail", True,
        "Cast-iron style garden lamp post 3.7 m, dark green, square lantern with warm emissive glass.",
        [P("center", s * 3.3, -7.0, 0) for s in (-1, 1)] + [P("center", s * 3.3, 9.0, 0) for s in (-1, 1)]
        + [P("center", 9.0, s * 3.3, 0) for s in (-1, 1)] + [P("center", -9.0, s * 3.3, 0) for s in (-1, 1)]),
    "bangku-taman": ("furniture", True,
        "Park bench 1.8 m: concrete end supports, three teak seat slats and two back slats.",
        [P("west", -18.0, 6.2, 180), P("west", -14.5, 6.2, 180), P("south", 5.8, 19.5, -90),
         P("north", -7.0, -15.6, 0), P("north", 7.0, -15.6, 0),
         P("south", 9.8, 15.2, 90), P("south", 9.8, 18.4, 90)]),
    "mading": ("sign", True,
        "School wall-magazine board (MADING SEKOLAH): green posts, glazed cork board with coloured papers, "
        "small terracotta roof, title signboard.",
        [P("west", -18.0, -6.2, 0)]),
    "ring-basket": ("detail", False,
        "Basketball hoop: navy pole on concrete pad, white backboard with red target square, orange rim, net.",
        [P("south", 17.0, 22.6, 180)]),
    "pot-tanaman": ("detail", False,
        "Tapered concrete planter with soil and a round leafy shrub.",
        [P("north", s * 4.2, -16.6, 0) for s in (-1, 1)] + [P("south", s * 3.4, 22.0, 0) for s in (-1, 1)]
        + [P("west", -23.2, s * 4.5, 0) for s in (-1, 1)]),
    "parkir-sepeda": ("furniture", False,
        "Bicycle shelter 5x2.4 m: concrete pad, green steel posts, sloped translucent-aluminium roof with "
        "green rafters, parking rail, four student bicycles (red, blue, green, navy), navy sign 'PARKIR "
        "SEPEDA'.",
        [P("south", -14.5, 21.5, 0)]),
    "bedeng-tanaman": ("detail", False,
        "Raised brick garden bed 3x1.2 m ('APOTEK HIDUP' medicinal plants), soil, three rows of herbs, "
        "green sign on a wooden stake.",
        [P("west", -20.0, 12.5, 0), P("west", -15.5, 12.5, 0), P("west", -20.0, 16.0, 0)]),
}


def main():
    path = BASE / "manifest.json"
    old = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    assets = []
    for aid, (cat, req, brief, pl) in ASSETS.items():
        s = S[aid]
        assets.append(dict(
            id=aid, category=cat, brief=brief, size=s["size"],
            triangles=int(math.ceil(s["triangles"] * 1.05 / 10) * 10), required=req,
            file=f"raw/{aid}.glb", frontCorrection=0, source="blender-procedural",
            builder=f"src/assets.py:{aid.replace('-', '_')}", placements=pl))
    d = dict(
        version=1, theme="sekolah", units="m", style=STYLE, design=DESIGN,
        walk=dict(halfWidth=33, halfDepth=28),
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
