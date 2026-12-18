"""Map prosedural: denah dari AI -> dunia 3D sederhana (props) + data navigasi berformat map.json.

AI hanya menulis denah: nama tempat, jenis tanah, dan untuk tiap zona sebuah label serta satu jenis isi dari
daftar tetap (KINDS). Python memvalidasi denah lalu menyusun dunia secara deterministik dari seed:
letak pohon, rumah, kolam, dan rintangannya. Lorong dari zona tengah ke tiap zona selalu dikosongkan,
jadi agen selalu bisa berjalan antarzona. Frontend merender `props`/`areas`/`decor` dan memakai sisanya untuk
navigasi, sama seperti map.json buatan Blender. `decor` (rumput, bunga, batu, semak) hanya hiasan dan tidak
menghalangi agen.
"""

import math
import re
from random import Random

ZONE_IDS = ("center", "north", "south", "east", "west")
KINDS = {
    "plaza": "lapangan atau alun-alun terbuka",
    "plantation": "kebun berderet (sawit, karet, kelapa)",
    "forest": "hutan atau pepohonan lebat",
    "field": "sawah, ladang, atau lahan terbuka",
    "houses": "permukiman, rumah warga",
    "building": "satu gedung besar (balai, kantor, sekolah, gedung pertemuan)",
    "market": "pasar atau deretan lapak",
    "water": "kolam, danau, atau tepi sungai",
    "factory": "pabrik atau gudang besar",
    "office": "gedung tinggi atau menara kaca (kantor modern, bank, bursa efek, kantor pusat perusahaan)",
    "park": "taman kota dengan pepohonan, bangku, dan bunga",
    "parking": "lapangan parkir berisi mobil",
}
GROUNDS = ("grass", "dirt", "sand", "paved")
# Ruangan dalam gedung: aula, kantor, kelas, bangsal, pusat data. Lantai dan jenis isinya berbeda dari luar ruangan.
ENVIRONMENTS = ("outdoor", "indoor")
INDOOR_KINDS = {
    "desks": "meja kerja berderet dengan komputer (kantor terbuka, lab)",
    "meeting": "meja rapat panjang dengan kursi",
    "seating": "kursi berderet menghadap ke depan (aula, kelas, ruang tunggu)",
    "lounge": "sofa dan meja kopi (lobi, ruang santai)",
    "counter": "meja layanan panjang (resepsionis, kasir, pantry, bar)",
    "shelves": "rak tinggi (perpustakaan, gudang, toko)",
    "servers": "rak server (pusat data, ruang IT)",
    "beds": "ranjang (rumah sakit, asrama)",
    "plants": "taman dalam ruangan dengan pot tanaman",
    "open": "area lapang tanpa perabot (lobi, lantai dansa)",
}
FLOORS = ("tile", "wood", "carpet", "concrete")
# Landmark di pusat zona tengah: agen berkumpul mengelilinginya. Nilai = (deskripsi, radius rintangan).
LANDMARKS = {
    "none": ("tanpa landmark", 0.0),
    "monument": ("tugu atau monumen", 1.2),
    "statue": ("patung di atas alas", 1.0),
    "fountain": ("air mancur", 1.9),
    "flagpole": ("tiang bendera", 0.8),
    "banyan": ("pohon beringin besar", 1.1),
    "gazebo": ("pendopo atau gazebo", 2.0),
    "clocktower": ("menara jam", 1.4),
    "stage": ("panggung kecil", 2.1),
    "gate": ("gapura (agen bisa lewat di tengahnya)", 0.5),
    "podium": ("mimbar atau podium (cocok di dalam ruangan)", 0.8),
    "bar": ("meja bar pulau dengan kasir, mesin kopi, dan etalase kue (kafe, kedai kopi)", 2.4),
}
BAR_SIZE = (5.2, 3.0)  # meja bar pulau: persegi panjang, agen mengelilinginya
PALETTE_KEYS = ("ground", "wall", "accent")
# Kepadatan isi zona (dari foto: sedikit/sedang/banyak benda) -> pengali jumlah benda.
AMOUNTS = {"few": 0.5, "some": 1.0, "many": 1.6}
SEEN_MAX = 120
# Benda di dinding ruangan (dinding utara, yang selalu terlihat kamera). Hanya hiasan, bukan rintangan.
WALL_ITEMS = {
    "whiteboard": "papan tulis",
    "bulletin": "papan pengumuman atau mading",
    "screen": "layar TV, monitor besar, atau proyektor",
    "clock": "jam dinding",
    "flag": "bendera",
    "painting": "lukisan atau foto berbingkai",
    "logo": "logo atau tulisan nama di dinding",
    "ac": "AC dinding",
}
WALL_ITEMS_MAX = 6
WALL_STYLES = {"solid": "tembok biasa berjendela", "glass": "dinding kaca dari lantai ke langit-langit"}
# Denah bebas dari foto: tiap benda yang terlihat ditaruh di letaknya sendiri, tanpa zona melingkar.
# jenis -> (keterangan, lebar, dalam, tinggi, jadi rintangan). Ukuran dalam meter, sisi depan = lebar.
ROOM_OBJECTS = {
    "sofa": ("sofa lurus", 2.4, 1.0, 0.8, True),
    "sofa_l": ("sofa sudut bentuk L", 3.2, 2.6, 0.8, True),
    "armchair": ("kursi santai satu orang", 1.0, 1.0, 0.8, True),
    "coffee_table": ("meja kopi atau meja tamu rendah", 1.2, 1.2, 0.45, True),
    "tv": ("TV di atas rak atau meja TV", 2.0, 0.5, 1.4, True),
    "desk": ("meja kerja dengan komputer dan kursi", 2.2, 1.3, 0.8, True),
    "chairs": ("deret tiga kursi", 2.2, 0.8, 0.9, True),
    "table": ("meja makan atau meja kafe kecil dengan kursi", 1.6, 1.6, 0.75, True),
    "meeting_table": ("meja rapat panjang dengan kursi", 4.4, 2.0, 0.78, True),
    "counter": ("meja layanan, kasir, atau dapur panjang", 4.0, 1.0, 1.1, True),
    "bar_table": ("meja bar tinggi dengan kursi bar", 2.0, 0.7, 1.05, True),
    "bar": ("meja bar pulau kafe dengan mesin kopi", 5.2, 3.0, 1.1, True),
    "shelf": ("rak atau lemari", 2.4, 0.6, 2.0, True),
    "server": ("rak server", 1.2, 1.2, 2.2, True),
    "bed": ("ranjang", 1.4, 2.2, 0.6, True),
    "plant": ("tanaman pot", 0.8, 0.8, 1.0, True),
    "tall_plant": ("tanaman atau pohon hias tinggi dalam pot", 1.0, 1.0, 2.6, True),
    "xmas_tree": ("pohon natal", 1.3, 1.3, 2.4, True),
    "floor_lamp": ("lampu berdiri", 0.5, 0.5, 1.7, True),
    "boxes": ("tumpukan kardus atau barang", 0.9, 0.7, 0.6, True),
    "dispenser": ("dispenser air atau kulkas kecil", 0.6, 0.6, 1.2, True),
    "printer": ("printer atau mesin fotokopi", 1.0, 0.7, 1.0, True),
    "whiteboard": ("papan tulis beroda", 2.0, 0.5, 1.9, True),
    "rug": ("karpet", 3.0, 2.2, 0.0, False),
    "pendant_lamps": ("lampu gantung di langit-langit", 1.6, 0.4, 0.0, False),
}
OBJECTS_MAX = 40
ROOM_METERS = (6.0, 60.0)  # rentang perkiraan lebar/dalam ruangan dari foto (`size_m`)
AREA_PER_AGENT = 6.0  # luas lantai minimum per agen pada denah bebas (m2), supaya agen bisa bergerak
# Arah sisi depan benda menurut foto -> rotasi y (sisi depan = +z lokal; +z dunia = ke arah kamera foto).
FACINGS = {"down": 0.0, "up": math.pi, "right": math.pi / 2, "left": -math.pi / 2}
HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
LABEL_MAX = 40

HALF_W, HALF_D = 34.0, 28.0
# Posisi zona sama untuk semua map prosedural (pola map kantor): utara = -z, timur = +x.
ZONE_POS = {"center": (0.0, 0.0, 5.0), "north": (0.0, -15.0, 4.6), "south": (0.0, 15.0, 4.6),
            "east": (20.0, 0.0, 4.6), "west": (-20.0, 0.0, 4.6)}
# Ruangan (indoor) jauh lebih kecil daripada pulau luar ruangan, dan ukurannya ikut kepadatan isinya:
# (setengah lebar, setengah dalam, jarak zona utara/selatan, jarak zona timur/barat) per ukuran ruangan.
ROOM_SIZES = {"compact": (20.0, 16.5, 10.5, 14.0), "normal": (23.0, 19.0, 11.5, 16.0), "roomy": (26.5, 21.5, 13.0, 18.5)}
ROOM_RADIUS = {"center": 4.2, "other": 3.4}
# Ruangan untuk sedikit agen ikut mengecil: skala = akar(agen / 50), dengan batas bawah supaya zona tetap muat.
FULL_CROWD = 50  # sama dengan population.POPULATION_SIZE (diimpor dari sana akan memutar impor)
CROWD_SCALE_MIN = 0.62
ZONE_SCALE_MIN = 0.75  # lingkaran zona tidak mengecil sebanyak ruangan: agen tetap perlu tempat berkumpul
EDGE = 1.5  # jarak benda dari tepi pulau
ROOM_PATH_CLEAR = 1.2  # lorong di ruangan lebih sempit: cukup untuk dua agen berpapasan
ROOM_EDGE = 0.6  # di ruangan dinding berdiri 3 m di luar area jalan, jadi perabot boleh lebih ke tepi
ZONE_CORE = 0.45  # perabot berderet boleh masuk zonanya sendiri, kecuali inti ini (x radius): tempat agen berkumpul
PATH_CLEAR = 1.9  # setengah lebar lorong zona tengah -> zona lain yang tidak boleh berisi benda
ZONE_MARGIN = 1.0  # jarak benda dari lingkaran zona


def _text(value, field: str, limit: int = LABEL_MAX) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} harus berupa teks yang terisi.")
    return value.strip()[:limit]


def _known(value, options) -> bool:
    """Pilihan yang dikenal. AI kadang mengirim objek di tempat teks; itu dianggap tidak dikenal, bukan galat."""
    return isinstance(value, str) and value in options


def validate_layout(raw) -> tuple[dict, list[str]]:
    """Denah tervalidasi: nama, lingkungan, tanah/lantai, landmark, palet, dan kelima zona (label + jenis)."""
    if not isinstance(raw, dict):
        raise ValueError("layout harus berupa objek.")
    corrections = []
    environment = raw.get("environment", "outdoor")
    if not _known(environment, ENVIRONMENTS):
        corrections.append("layout.environment memakai nilai cadangan outdoor.")
        environment = "outdoor"
    indoor = environment == "indoor"
    kinds, grounds = (INDOOR_KINDS, FLOORS) if indoor else (KINDS, GROUNDS)
    ground = raw.get("ground")
    if not _known(ground, grounds):
        corrections.append(f"layout.ground memakai nilai cadangan {grounds[0]}.")
        ground = grounds[0]
    landmark = raw.get("landmark", "none")
    if not _known(landmark, LANDMARKS):
        corrections.append("layout.landmark tidak dikenal dan diganti none.")
        landmark = "none"
    palette = {}
    palette_raw = raw.get("palette")
    if isinstance(palette_raw, dict):
        for key in PALETTE_KEYS:
            value = palette_raw.get(key)
            if value is None:
                continue
            if isinstance(value, str) and HEX_COLOR.match(value):
                palette[key] = value.lower()
            else:
                corrections.append(f"layout.palette.{key} bukan warna #rrggbb dan diabaikan.")
    zones_raw = raw.get("zones")
    if not isinstance(zones_raw, dict):
        raise ValueError("layout.zones harus berupa objek berisi center, north, south, east, west.")
    zones = {}
    for zone in ZONE_IDS:
        row = zones_raw.get(zone)
        if not isinstance(row, dict):
            raise ValueError(f"layout.zones.{zone} wajib diisi.")
        kind = row.get("kind")
        if not _known(kind, kinds):
            raise ValueError(f"layout.zones.{zone}.kind untuk {environment} harus salah satu dari {', '.join(kinds)}.")
        amount = row.get("amount", "some")
        if not _known(amount, AMOUNTS):
            corrections.append(f"layout.zones.{zone}.amount memakai nilai cadangan some.")
            amount = "some"
        zones[zone] = {"label": _text(row.get("label"), f"layout.zones.{zone}.label"), "kind": kind, "amount": amount}
        seen = row.get("seen")
        if isinstance(seen, str) and seen.strip():
            zones[zone]["seen"] = seen.strip()[:SEEN_MAX]
    result = {"name": _text(raw.get("name"), "layout.name", 60), "environment": environment, "ground": ground,
              "landmark": landmark, "zones": zones}
    if palette:
        result["palette"] = palette
    items_raw = raw.get("wall_items", [])
    if not isinstance(items_raw, list):
        items_raw = []
        corrections.append("layout.wall_items harus berupa daftar dan diabaikan.")
    items = []
    for item in items_raw:
        if _known(item, WALL_ITEMS) and item not in items:
            items.append(item)
        else:
            corrections.append(f"layout.wall_items: {item!r} tidak dikenal atau ganda dan diabaikan.")
    if items:
        result["wall_items"] = items[:WALL_ITEMS_MAX]
    walls = raw.get("walls", "solid")
    if not _known(walls, WALL_STYLES):
        corrections.append("layout.walls memakai nilai cadangan solid.")
        walls = "solid"
    if indoor and walls != "solid":
        result["walls"] = walls
    objects = _objects(raw.get("objects"), indoor, corrections)
    if objects:
        result["objects"] = objects
        size = raw.get("size_m")
        if size is not None:
            if (isinstance(size, list) and len(size) == 2
                    and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in size)):
                lo, hi = ROOM_METERS
                result["size_m"] = [round(max(lo, min(hi, float(v))), 1) for v in size]
            else:
                corrections.append("layout.size_m harus [lebar, dalam] dalam meter dan diabaikan.")
    return result, corrections


def _objects(raw, indoor: bool, corrections: list[str]) -> list[dict]:
    """Daftar benda denah bebas: jenis, letak (x kiri->kanan, z belakang->depan foto, 0..1), arah hadap."""
    if raw is None:
        return []
    if not indoor:
        corrections.append("layout.objects hanya untuk indoor dan diabaikan.")
        return []
    if not isinstance(raw, list):
        corrections.append("layout.objects harus berupa daftar dan diabaikan.")
        return []
    objects = []
    for i, row in enumerate(raw):
        if len(objects) >= OBJECTS_MAX:
            corrections.append(f"layout.objects dipotong menjadi {OBJECTS_MAX} benda.")
            break
        if not isinstance(row, dict) or not _known(row.get("type"), ROOM_OBJECTS):
            corrections.append(f"layout.objects[{i}] jenisnya tidak dikenal dan diabaikan.")
            continue
        spot = {}
        for axis in ("x", "z"):
            value = row.get(axis)
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                corrections.append(f"layout.objects[{i}].{axis} bukan angka; dipakai 0.5.")
                value = 0.5
            elif not 0 <= value <= 1:
                corrections.append(f"layout.objects[{i}].{axis} di luar 0..1 dan dibatasi.")
            spot[axis] = round(max(0.0, min(1.0, float(value))), 3)
        facing = row.get("facing", "down")
        if not _known(facing, FACINGS):
            corrections.append(f"layout.objects[{i}].facing memakai nilai cadangan down.")
            facing = "down"
        objects.append({"type": row["type"], **spot, "facing": facing})
    return objects


def _dist_to_segment(px, pz, a, b) -> float:
    abx, abz = b[0] - a[0], b[1] - a[1]
    len2 = abx * abx + abz * abz
    t = max(0.0, min(1.0, ((px - a[0]) * abx + (pz - a[1]) * abz) / len2)) if len2 else 0.0
    return math.hypot(px - (a[0] + t * abx), pz - (a[1] + t * abz))


def _rects_overlap(a, b, pad: float = 0.0) -> bool:
    """Dua persegi panjang (titik sudut, searah atau berlawanan jarum jam) bertumpuk? Uji sumbu pemisah."""
    for poly in (a, b):
        for i in range(4):
            (x1, z1), (x2, z2) = poly[i], poly[(i + 1) % 4]
            nx, nz = z2 - z1, x1 - x2
            length = math.hypot(nx, nz) or 1.0
            nx, nz = nx / length, nz / length
            pa = [px * nx + pz * nz for px, pz in a]
            pb = [px * nx + pz * nz for px, pz in b]
            if max(pa) + pad <= min(pb) or max(pb) + pad <= min(pa):
                return False
    return True


def _poly_distance(x, z, pts) -> float:
    """Jarak titik ke poligon (0 bila di dalamnya)."""
    inside = False
    for (xi, zi), (xj, zj) in zip(pts, pts[-1:] + pts[:-1]):
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            inside = not inside
    if inside:
        return 0.0
    return min(_dist_to_segment(x, z, a, b) for a, b in zip(pts, pts[1:] + pts[:1]))


def _rect(x, z, w, d, rot) -> list[list[float]]:
    """Sudut persegi panjang w x d berpusat (x, z), diputar `rot` radian (searah sumbu y Three.js)."""
    c, s = math.cos(rot), math.sin(rot)
    pts = []
    for dx, dz in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)):
        pts.append([round(x + dx * c + dz * s, 3), round(z - dx * s + dz * c, 3)])
    return pts


def room_size(layout: dict) -> str:
    """Ukuran ruangan dari kepadatan empat zona luar: banyak zona padat -> lapang, banyak zona sepi -> rapat."""
    score = sum({"few": -1, "some": 0, "many": 1}[layout["zones"][z].get("amount", "some")]
                for z in ZONE_IDS if z != "center")
    return "compact" if score <= -2 else "roomy" if score >= 1 else "normal"


def crowd_scale(population: int) -> float:
    return max(CROWD_SCALE_MIN, min(1.0, math.sqrt(population / FULL_CROWD)))


def free_plan_size(layout: dict, population: int) -> tuple[float, float]:
    """Setengah lebar dan dalam ruangan denah bebas: perkiraan dari foto, diperbesar bila terlalu sempit untuk
    agennya dan perabotnya (tanpa perkiraan: luas itu dengan perbandingan 4:3)."""
    furniture = sum(ROOM_OBJECTS[o["type"]][1] * ROOM_OBJECTS[o["type"]][2]
                    for o in layout["objects"] if ROOM_OBJECTS[o["type"]][4])
    need = population * AREA_PER_AGENT + furniture
    width, depth = layout.get("size_m") or (math.sqrt(need * 4 / 3), math.sqrt(need * 3 / 4))
    if width * depth < need:
        k = math.sqrt(need / (width * depth))
        width, depth = width * k, depth * k
    return round(width / 2, 2), round(depth / 2, 2)


def zone_positions(layout: dict, population: int = FULL_CROWD) -> tuple[float, float, dict]:
    """(setengah lebar, setengah dalam, posisi zona) untuk denah ini dan jumlah agennya."""
    if layout.get("environment") != "indoor":
        return HALF_W, HALF_D, ZONE_POS
    if layout.get("objects"):  # denah bebas: zona hanya titik kumpul tak terlihat di lima bagian ruangan
        half_w, half_d = free_plan_size(layout, population)
        c = round(max(1.6, min(ROOM_RADIUS["center"], math.sqrt(population) * 0.45)), 2)
        o = round(c * 0.85, 2)
        ns, ew = round(half_d * 0.6, 2), round(half_w * 0.6, 2)
        return half_w, half_d, {"center": (0.0, 0.0, c), "north": (0.0, -ns, o), "south": (0.0, ns, o),
                                "east": (ew, 0.0, o), "west": (-ew, 0.0, o)}
    k = crowd_scale(population)
    half_w, half_d, ns, ew = (round(v * k, 2) for v in ROOM_SIZES[room_size(layout)])
    zk = max(k, ZONE_SCALE_MIN)
    c, o = round(ROOM_RADIUS["center"] * zk, 2), round(ROOM_RADIUS["other"] * zk, 2)
    return half_w, half_d, {"center": (0.0, 0.0, c), "north": (0.0, -ns, o), "south": (0.0, ns, o),
                            "east": (ew, 0.0, o), "west": (-ew, 0.0, o)}


class _Builder:
    def __init__(self, layout: dict, seed: int, population: int = FULL_CROWD):
        self.rng = Random(seed)
        self.layout = layout
        self.indoor = layout.get("environment") == "indoor"
        # Denah bebas (dari foto): hanya benda di `objects`, di letaknya; zona jadi titik kumpul tak terlihat.
        self.free_plan = self.indoor and bool(layout.get("objects"))
        self.crowd = crowd_scale(population) if self.indoor else 1.0
        self.half_w, self.half_d, positions = zone_positions(layout, population)
        self.zones = {z: {"center": [x, zz], "radius": r, "label": layout["zones"][z]["label"],
                          "kind": layout["zones"][z]["kind"], "amount": layout["zones"][z].get("amount", "some")}
                      for z, (x, zz, r) in positions.items()}
        self.paths = [((0.0, 0.0), tuple(self.zones[z]["center"])) for z in ZONE_IDS if z != "center"]
        self.taken: list[tuple[float, float, float]] = []  # lingkaran pembatas benda yang sudah ditaruh
        self.props: list[dict] = []
        self.areas: list[dict] = []
        self.obstacles: list[dict] = []
        self.decor: list[dict] = []

    def free(self, x, z, r, own=None) -> bool:
        """Titik (x, z) berjari-jari r kosong. `own`: zona pemilik perabot, yang boleh dimasuki kecuali intinya."""
        edge = ROOM_EDGE if self.indoor else EDGE
        if abs(x) > self.half_w - edge - r or abs(z) > self.half_d - edge - r:
            return False
        for name, zone in self.zones.items():
            cx, cz = zone["center"]
            keep = zone["radius"] * ZONE_CORE if name == own else zone["radius"] + ZONE_MARGIN
            if math.hypot(x - cx, z - cz) < keep + r:
                return False
        clear = ROOM_PATH_CLEAR if self.indoor else PATH_CLEAR
        if any(_dist_to_segment(x, z, a, b) < clear + r for a, b in self.paths):
            return False
        return all(math.hypot(x - tx, z - tz) >= r + tr + 0.3 for tx, tz, tr in self.taken)

    def put_round(self, kind, x, z, r, **extra) -> bool:
        if not self.free(x, z, r):
            return False
        self.taken.append((x, z, r))
        self.props.append({"kind": kind, "x": round(x, 3), "z": round(z, 3), "r": round(r, 3), **extra})
        self.obstacles.append({"type": "circle", "x": round(x, 3), "z": round(z, 3), "r": round(r, 3)})
        return True

    def put_box(self, kind, x, z, w, d, rot, h, bound=None, own=None, **extra) -> bool:
        """`bound`: radius lingkaran pembatas; bawaannya lingkaran luar kotak (aman untuk segala arah)."""
        r = bound if bound is not None else math.hypot(w, d) / 2
        if not self.free(x, z, r, own):
            return False
        self.taken.append((x, z, r))
        self.props.append({"kind": kind, "x": round(x, 3), "z": round(z, 3), "w": w, "d": d, "h": h,
                           "rot": round(rot, 4), **extra})
        self.obstacles.append({"type": "poly", "pts": _rect(x, z, w, d, rot)})
        return True

    def spots(self, zone, reach):
        """Calon pusat benda besar di samping zona: arah keluar dulu, lalu bergeser ke samping."""
        cx, cz = zone["center"]
        out = math.atan2(cz, cx)
        for turn in (0.0, 0.8, -0.8, 1.6, -1.6, 2.4, -2.4):
            for extra in (0.0, 1.5, 3.0):
                dist = zone["radius"] + ZONE_MARGIN + reach + 0.4 + extra
                yield cx + math.cos(out + turn) * dist, cz + math.sin(out + turn) * dist

    @staticmethod
    def facing(x, z, cx, cz) -> float:
        """Rotasi y supaya sisi depan (+z lokal) menghadap titik (cx, cz)."""
        return math.atan2(cx - x, cz - z)

    def ring(self, zone, near, far, tries):
        """Titik acak di cincin sekitar zona, menjauh dari zona tengah bila zona itu bukan tengah."""
        cx, cz = zone["center"]
        out_angle = math.atan2(cz, cx) if (cx or cz) else None
        for _ in range(tries):
            if out_angle is None:
                angle = self.rng.uniform(0, 2 * math.pi)
            else:
                angle = out_angle + self.rng.uniform(-2.2, 2.2)
            dist = self.rng.uniform(zone["radius"] + near, zone["radius"] + far)
            yield cx + math.cos(angle) * dist, cz + math.sin(angle) * dist

    # Isi per jenis zona. Zona tengah hanya diberi aksen kecil supaya lapangan pengumuman tetap lapang.
    def place_landmark(self):
        """Landmark di pusat zona tengah; rintangannya kecil supaya agen bisa berkumpul mengelilinginya."""
        kind = self.layout.get("landmark", "none")
        r = LANDMARKS[kind][1]
        if not r:
            return
        cx, cz = self.zones["center"]["center"]
        self.props.append({"kind": "landmark", "type": kind, "x": cx, "z": cz, "r": r})
        if kind == "gate":  # dua tiang gapura; jalan di tengahnya tetap terbuka
            for side in (-1, 1):
                self.obstacles.append({"type": "circle", "x": cx + side * 2.2, "z": cz, "r": r})
        elif kind == "stage":
            self.obstacles.append({"type": "poly", "pts": _rect(cx, cz, 4.2, 3.0, 0.0)})
        elif kind == "bar":
            self.obstacles.append({"type": "poly", "pts": _rect(cx, cz, *BAR_SIZE, 0.0)})
        else:
            self.obstacles.append({"type": "circle", "x": cx, "z": cz, "r": r})

    @staticmethod
    def count(zone, n) -> int:
        """Jumlah benda untuk zona menurut kepadatannya (few/some/many)."""
        return max(1, round(n * AMOUNTS[zone.get("amount", "some")]))

    def arc(self, zone, kind, unit, rows, per_row, h, **extra):
        """Perabot berderet melengkung di sisi luar zona, menghadap pusat zona (pola deret kursi aula)."""
        (cx, cz), radius = zone["center"], zone["radius"]
        w, d = unit
        out = math.atan2(cz, cx) if (cx or cz) else -math.pi / 2
        gap = math.hypot(w, d) + 0.35  # jarak antarpusat yang lolos pemeriksaan lingkaran pembatas
        amount = zone.get("amount", "some")
        rows = 1 if amount == "few" else rows + (1 if amount == "many" else 0)
        per_row = self.count(zone, per_row)
        for row in range(rows):
            dist = radius + ZONE_MARGIN + gap / 2 + 0.1 + row * gap
            step = gap / dist
            for i in range(per_row):
                angle = out + (i - (per_row - 1) / 2) * step
                if abs(angle - out) > 2.5:
                    continue
                x, z = cx + math.cos(angle) * dist, cz + math.sin(angle) * dist
                self.put_box(kind, x, z, w, d, self.facing(x, z, cx, cz), h, **extra)

    # Lorong antarderet dan antarperabot dalam satu deret: cukup untuk agen (radius 0,55 + margin navigasi).
    AISLE = 1.4

    def rows(self, name, zone, unit, size, rows, per_row, h, **extra):
        """Perabot berbaris lurus berlorong (pola kelas/kantor) di sekitar zona, di wilayah zona itu sendiri.

        Deret sejajar sisi zona yang menghadap pusat ruangan; tiap perabot menghadap ke zona (perabot sejajar
        zona menghadap pusat ruangan). Yang terdekat ke zona ditaruh dulu sampai jumlahnya sesuai kepadatan.
        """
        (cx, cz), radius = zone["center"], zone["radius"]
        w, d = size
        bound = max(w, d) / 2 + 0.05  # kotak sejajar sumbu: lingkaran dalam + sedikit, lorong menutup sisanya
        along = max(w + self.AISLE, 2 * bound + 0.35)
        across = max(d + self.AISLE, 2 * bound + 0.35)
        sideways = abs(cx) > abs(cz)  # zona timur/barat: deret membujur utara-selatan
        # Wilayah zona = bagian ruangan yang lebih dekat ke zona ini daripada ke zona lain yang juga berisi deret
        # perabot. Zona tengah dan zona berisi sedikit benda (open, plants, meja tunggal) tidak memesan wilayah:
        # benturan dengan isinya cukup dicegah oleh free().
        others = [z for n, z in self.zones.items() if n not in (name, "center") and z["kind"] in INDOOR_UNITS]
        spots = []
        # Deret dimulai tepat di luar lorong dari zona tengah (lorong membelah wilayah zona lewat sumbunya).
        start = (ROOM_PATH_CLEAR if self.indoor else PATH_CLEAR) + bound + 0.05
        for i in range(-12, 12):
            for j in range(-8, 9):
                u, v = (1 if i >= 0 else -1) * (start + (i if i >= 0 else -i - 1) * along), j * across
                x, z = (cx + v, cz + u) if sideways else (cx + u, cz + v)
                gap = math.hypot(x - cx, z - cz) - radius
                if gap > 12 or any(math.hypot(x - o["center"][0], z - o["center"][1]) - o["radius"] < gap for o in others):
                    continue  # terlalu jauh, atau lebih dekat ke zona lain
                if j:
                    facing = 0.0 if j < 0 else math.pi  # menghadap ke deret zona
                else:  # sejajar zona: menghadap pusat ruangan
                    facing = 0.0 if (cz if not sideways else cx) < 0 else math.pi
                rot = facing + (math.pi / 2 if sideways else 0.0)
                spots.append((gap, x, z, rot))
        want, placed = max(1, round(self.count(zone, rows * per_row) * self.crowd)), 0
        for _, x, z, rot in sorted(spots):
            if placed >= want:
                break
            placed += self.put_box(unit, x, z, w, d, rot, h, bound=bound, own=name, **extra)

    def fill_indoor(self, name, zone):
        kind, (cx, cz), radius, rng = zone["kind"], zone["center"], zone["radius"], self.rng
        accent = self.layout.get("palette", {}).get("accent")
        color = accent or rng.choice(FURNITURE_COLORS)
        spec = INDOOR_UNITS.get(kind)
        if name == "center":
            # Perabot melingkari zona tengah menghadap landmark, dua per kuadran di sekitar diagonal (lorong
            # jalan ke empat zona lain berada di sumbu). Tanpa perabot berderet, sudutnya diberi pot tanaman.
            if spec:
                unit, (w, d), rows, _, h = spec
                gap = math.hypot(w, d) + 0.35
                for row in range(1 if zone.get("amount") == "few" else 2):
                    dist = radius + ZONE_MARGIN + gap / 2 + 0.1 + row * gap
                    spread = gap / dist / 2
                    for q in range(4):
                        for side in (-1, 1):
                            angle = math.pi / 4 + q * math.pi / 2 + side * spread
                            x, z = cx + math.cos(angle) * dist, cz + math.sin(angle) * dist
                            self.put_box(unit, x, z, w, d, self.facing(x, z, cx, cz), h, color=color)
                return
            for i in range(4):
                angle = math.pi / 4 + i * math.pi / 2
                dist = radius + 2.8
                self.put_round("planter", cx + math.cos(angle) * dist, cz + math.sin(angle) * dist, 0.5)
            return
        if spec:
            self.rows(name, zone, *spec, color=color)
        elif kind in ("meeting", "counter"):
            w, d, h = (7.0, 2.4, 0.78) if kind == "meeting" else (8.0, 1.2, 1.1)
            unit = "meeting_table" if kind == "meeting" else "counter"
            for scale in (1.0, 0.75, 0.55):
                sw = round(w * scale, 1)
                if any(self.put_box(unit, x, z, sw, d, self.facing(x, z, cx, cz), h, color=color)
                       for x, z in self.spots(zone, math.hypot(sw, d) / 2)):
                    break
        elif kind == "plants":
            for x, z in self.ring(zone, 1.0, 6.0, self.count(zone, 90)):
                self.put_round("planter", x, z, round(rng.uniform(0.45, 0.7), 2))
        else:  # open
            for x, z in self.ring(zone, 1.5, 3.0, 20):
                self.put_round("planter", x, z, 0.5)

    def fill(self, name, zone):
        if self.indoor:
            return self.fill_indoor(name, zone)
        kind, (cx, cz), radius, rng = zone["kind"], zone["center"], zone["radius"], self.rng
        ground = "plaza" if kind in ("plaza", "market", "building", "factory") else "clearing"
        self.areas.append({"kind": ground, "shape": "circle", "x": cx, "z": cz, "r": radius + 0.6})
        if name == "center":
            accent = {"plantation": "palm", "forest": "tree", "market": "stall", "field": "bale",
                      "park": "tree"}.get(kind, "lamp")
            for i in range(8):
                angle = math.pi / 4 + i * math.pi / 2 + (math.pi / 8 if i >= 4 else 0)
                dist = radius + (2.8 if i < 4 else 4.8)
                x, z = cx + math.cos(angle) * dist, cz + math.sin(angle) * dist
                if accent == "lamp" and i >= 4:
                    # Lingkar luar lapangan: bangku menghadap pusat, di antara tiang lampu.
                    self.put_box("bench", x, z, 1.8, 0.7, self.facing(x, z, cx, cz), 0.9)
                elif accent == "stall":
                    self.put_box("stall", x, z, 2.4, 1.8, self.facing(x, z, cx, cz), 2.2, color=rng.choice(STALL_COLORS))
                else:
                    self.put_round(accent, x, z, {"palm": 0.5, "tree": 0.9, "bale": 0.6, "lamp": 0.25}[accent],
                                   **({"h": round(rng.uniform(5, 7), 2)} if accent == "palm" else {}))
            return
        if kind == "plantation":
            self.areas.append({"kind": "plantation", "shape": "circle", "x": cx, "z": cz, "r": radius + 9})
            step = 3.2
            half = min(6, max(2, self.count(zone, 5)))
            for gx in range(-half, half + 1):
                for gz in range(-half, half + 1):
                    x, z = cx + gx * step + rng.uniform(-0.3, 0.3), cz + gz * step + rng.uniform(-0.3, 0.3)
                    self.put_round("palm", x, z, 0.5, h=round(rng.uniform(4.5, 7.5), 2))
        elif kind == "forest":
            for x, z in self.ring(zone, 1.5, 10, self.count(zone, 160)):
                self.put_round("tree", x, z, round(rng.uniform(0.8, 1.3), 2))
        elif kind == "field":
            self.areas.append({"kind": "field", "shape": "rect", "x": cx, "z": cz, "w": 2 * radius + 12,
                               "d": 2 * radius + 9, "rot": 0})
            bales = 0
            for x, z in self.ring(zone, 1.2, 5, 30):
                if bales >= self.count(zone, 6):
                    break
                bales += self.put_round("bale", x, z, 0.6)
        elif kind == "houses":
            placed = 0
            for x, z in self.ring(zone, 3.5, 8, self.count(zone, 80)):
                if placed >= self.count(zone, 5):
                    break
                placed += self.put_box("house", x, z, round(rng.uniform(3.8, 5.0), 1), round(rng.uniform(3.6, 4.4), 1),
                                       self.facing(x, z, cx, cz), round(rng.uniform(2.8, 3.4), 1),
                                       color=rng.choice(WALL_COLORS), roof=rng.choice(ROOF_COLORS))
        elif kind in ("building", "factory"):
            w, d, h = (12.0, 7.0, 6.5) if kind == "building" else (13.0, 9.0, 7.5)
            # Bila tempat sudah sesak, gedung dikecilkan daripada hilang sama sekali.
            for scale in (1.0, 0.8, 0.62):
                sw, sd = round(w * scale, 1), round(d * scale, 1)
                if any(self.put_box(kind, x, z, sw, sd, self.facing(x, z, cx, cz), round(h * max(scale, 0.8), 1),
                                    color=rng.choice(WALL_COLORS), roof=rng.choice(ROOF_COLORS))
                       for x, z in self.spots(zone, math.hypot(sw, sd) / 2)):
                    break
        elif kind == "market":
            stalls = self.count(zone, 10)
            for i in range(stalls):
                angle = math.atan2(cz, cx) + (i - (stalls - 1) / 2) * 0.42
                dist = radius + 2.9
                x, z = cx + math.cos(angle) * dist, cz + math.sin(angle) * dist
                self.put_box("stall", x, z, 2.4, 1.8, self.facing(x, z, cx, cz), 2.2, color=rng.choice(STALL_COLORS))
        elif kind == "water":
            pr = 4.5
            reach = pr * 1.25
            for x, z in self.spots(zone, reach):
                if self.free(x, z, reach):
                    self.taken.append((x, z, reach))
                    pts = [[round(x + math.cos(a) * pr * (1.25 if i % 2 else 1.1), 3),
                            round(z + math.sin(a) * pr * 0.85, 3)]
                           for i, a in enumerate(k * math.pi / 8 for k in range(16))]
                    self.areas.append({"kind": "water", "shape": "poly", "pts": pts})
                    self.obstacles.append({"type": "poly", "pts": pts})
                    break
        elif kind == "office":
            towers = 0
            for size in (7.5, 6.0, 5.0):
                for x, z in self.spots(zone, math.hypot(size, size) / 2):
                    if towers >= {"few": 1, "some": 2, "many": 3}[zone.get("amount", "some")]:
                        break
                    towers += self.put_box("office", x, z, size, size, self.facing(x, z, cx, cz),
                                           round(rng.uniform(13, 21), 1), color=rng.choice(GLASS_COLORS))
        elif kind == "park":
            benches = self.count(zone, 6)
            for i in range(benches):
                angle = math.atan2(cz, cx) + (i - (benches - 1) / 2) * 0.7
                x, z = cx + math.cos(angle) * (radius + 2.0), cz + math.sin(angle) * (radius + 2.0)
                self.put_box("bench", x, z, 1.8, 0.7, self.facing(x, z, cx, cz), 0.9)
            for x, z in self.ring(zone, 3.5, 8, self.count(zone, 60)):
                self.put_round("tree", x, z, round(rng.uniform(0.8, 1.2), 2))
            for x, z in self.ring(zone, 1.0, 3.5, self.count(zone, 70)):
                self.add_decor("flower", x, z, round(rng.uniform(0.25, 0.4), 2), color=rng.choice(FLOWER_COLORS))
        elif kind == "parking":
            cols, w, d = 5, 13.0, 11.0
            for x, z in self.spots(zone, math.hypot(w, d) / 2):
                if not self.free(x, z, math.hypot(w, d) / 2):
                    continue
                self.taken.append((x, z, math.hypot(w, d) / 2))
                rot = self.facing(x, z, cx, cz)
                self.areas.append({"kind": "parking", "shape": "rect", "x": round(x, 3), "z": round(z, 3),
                                   "w": w, "d": d, "rot": round(rot, 4), "cols": cols})
                c, sn = math.cos(rot), math.sin(rot)
                for row in (-1, 1):  # dua baris mobil, lorong di tengah
                    for col in range(cols):
                        if rng.random() < {"few": 0.6, "some": 0.25, "many": 0.05}[zone.get("amount", "some")]:
                            continue  # slot kosong
                        lx, lz = (col - (cols - 1) / 2) * (w / cols), row * d * 0.3
                        px, pz = x + lx * c + lz * sn, z - lx * sn + lz * c
                        car_rot = rot + (0 if row < 0 else math.pi)
                        self.props.append({"kind": "car", "x": round(px, 3), "z": round(pz, 3), "w": 1.8, "d": 3.8,
                                           "h": 1.4, "rot": round(car_rot, 4), "color": rng.choice(CAR_COLORS)})
                        self.obstacles.append({"type": "poly", "pts": _rect(px, pz, 1.8, 3.8, car_rot)})
                break
        if kind in ("plaza", "building", "market", "factory", "houses", "office", "parking"):
            for x, z in self.ring(zone, 1.0, 2.0, 12):
                if self.put_round("lamp", x, z, 0.25):
                    break

    def add_decor(self, kind, x, z, size, **extra) -> bool:
        """Hiasan tanpa rintangan: di pulau, di luar zona, lorong, dan benda yang sudah ada."""
        if abs(x) > self.half_w - 0.5 or abs(z) > self.half_d - 0.5:
            return False
        if any(math.hypot(x - zx, z - zz) < zone["radius"] + 0.4
               for zone in self.zones.values() for zx, zz in [zone["center"]]):
            return False
        if any(_dist_to_segment(x, z, a, b) < 1.5 for a, b in self.paths):
            return False
        if any(math.hypot(x - tx, z - tz) < tr + 0.2 for tx, tz, tr in self.taken):
            return False
        self.decor.append({"kind": kind, "x": round(x, 2), "z": round(z, 2), "s": size, **extra})
        return True

    def scatter(self):
        """Rumput, bunga, batu, dan semak di sela-sela; kepadatan rumput mengikuti jenis tanah."""
        rng, ground = self.rng, self.layout["ground"]
        if self.indoor:
            return
        grass = {"grass": 1.0, "dirt": 0.6, "sand": 0.25, "paved": 0.15}[ground]
        counts = {"tuft": int(420 * grass), "flower": int(90 * grass), "rock": 45, "bush": int(60 * grass) + 10}
        for kind, count in counts.items():
            for _ in range(count * 2):
                if count <= 0:
                    break
                x, z = rng.uniform(-self.half_w, self.half_w), rng.uniform(-self.half_d, self.half_d)
                size = {"tuft": (0.25, 0.5), "flower": (0.18, 0.3), "rock": (0.2, 0.55), "bush": (0.45, 0.8)}[kind]
                extra = {"color": rng.choice(FLOWER_COLORS)} if kind == "flower" else {}
                count -= self.add_decor(kind, x, z, round(rng.uniform(*size), 2), **extra)

    def filler(self):
        """Pepohonan di sisa pulau supaya tidak kosong; jenis pohon mengikuti suasana map.

        Di dalam ruangan: tiang penyangga berpola grid dan beberapa pot tanaman.
        """
        if self.indoor:
            # Hanya aula besar yang diberi tiang (sudut petak 3 x 3); ruangan biasa tidak ditambah apa-apa.
            if self.half_w >= HALL_HALF_WIDTH:
                for gx in (-1, 1):
                    for gz in (-1, 1):
                        for k in (1, 2):
                            self.put_round("pillar", gx * self.half_w * k / 3, gz * self.half_d * k / 3, 0.45)
            return
        plantation = sum(z["kind"] == "plantation" for z in self.zones.values())
        # Kawasan berlantai keras (kota) lebih lapang daripada desa berumput.
        tries = {"grass": 260, "dirt": 220, "sand": 140, "paved": 110}[self.layout["ground"]]
        for _ in range(tries):
            x, z = self.rng.uniform(-self.half_w, self.half_w), self.rng.uniform(-self.half_d, self.half_d)
            if self.rng.random() < 0.2 * plantation:
                self.put_round("palm", x, z, 0.5, h=round(self.rng.uniform(4.5, 7.5), 2))
            else:
                self.put_round("tree", x, z, round(self.rng.uniform(0.8, 1.3), 2))

    def place_objects(self):
        """Denah bebas: tiap benda di letaknya pada foto (diskalakan ke ruangan), tanpa tambahan apa pun.

        Benda yang bertumpuk dengan benda sebelumnya digeser sedikit; bila tetap tidak muat, dilewati.
        """
        accent = self.layout.get("palette", {}).get("accent")
        placed: list[list[list[float]]] = []
        for obj in self.layout["objects"]:
            _, w, d, h, solid = ROOM_OBJECTS[obj["type"]]
            rot = FACINGS[obj["facing"]]
            ex, ez = (d, w) if obj["facing"] in ("left", "right") else (w, d)  # tapak di sumbu dunia
            room_w, room_d = self.half_w - OBJECT_INSET - ex / 2, self.half_d - OBJECT_INSET - ez / 2
            x0, z0 = (obj["x"] - 0.5) * 2 * room_w, (obj["z"] - 0.5) * 2 * room_d
            extra = {"color": accent} if accent and obj["type"] in SOFT_OBJECTS else {}
            prop = {"kind": obj["type"], "w": w, "d": d, "h": h, "rot": round(rot, 4), **extra}
            if not solid:  # karpet dan lampu gantung: tidak menghalangi agen
                self.props.append({**prop, "x": round(x0, 3), "z": round(z0, 3)})
                continue
            for dist, angle in NUDGES:
                x = max(-room_w, min(room_w, x0 + dist * math.cos(angle)))
                z = max(-room_d, min(room_d, z0 + dist * math.sin(angle)))
                pts = _rect(x, z, w, d, rot)
                if not any(_rects_overlap(pts, other, OBJECT_GAP) for other in placed):
                    placed.append(pts)
                    self.taken.append((x, z, max(w, d) / 2))
                    self.props.append({**prop, "x": round(x, 3), "z": round(z, 3)})
                    self.obstacles.append({"type": "poly", "pts": pts})
                    break

    def open_zone_anchors(self):
        """Denah bebas: titik kumpul zona di lantai kosong dekat benda yang disebut labelnya.

        Label "Area Sofa dan Meja Kopi" -> titik dekat sofa dan meja kopi; label tanpa benda yang dikenal
        (misalnya "Bagian Depan Ruangan") tetap di arahnya. Titik digeser ke lantai kosong terdekat yang cukup jauh
        dari benda dan dari titik zona lain, supaya label tidak terlempar atau saling tumpuk.
        """
        polys = [o["pts"] for o in self.obstacles if o["type"] == "poly"]
        lim_w, lim_d = self.half_w - ANCHOR_CLEAR, self.half_d - ANCHOR_CLEAR
        done: list[tuple[float, float]] = []

        def clear(x, z, gap):
            return (abs(x) <= lim_w and abs(z) <= lim_d
                    and all(_poly_distance(x, z, pts) >= ANCHOR_CLEAR for pts in polys)
                    and all(math.hypot(x - ox, z - oz) >= gap for ox, oz in done))

        for name, zone in self.zones.items():
            info = self.layout["zones"][name]
            cx, cz = self.label_target(info["label"]) or self.label_target(info.get("seen", "")) or zone["center"]
            spot = None
            for gap in (ANCHOR_SPACING, ANCHOR_SPACING / 2, 0.0):  # ruangan sempit: jarak antarzona dilonggarkan
                if clear(cx, cz, gap):
                    spot = (cx, cz)
                for step in range(1, 48):
                    if spot:
                        break
                    dist = step * 0.25
                    ring = [(cx + dist * math.cos(a), cz + dist * math.sin(a)) for a in ANCHOR_DIRECTIONS]
                    ring = [p for p in ring if clear(*p, gap)]
                    if ring:
                        spot = min(ring, key=lambda p: math.hypot(p[0] - cx, p[1] - cz))
                if spot:
                    break
            if spot:
                zone["center"] = [round(spot[0], 2), round(spot[1], 2)]
            done.append(tuple(zone["center"]))

    def label_target(self, text: str):
        """Titik tengah benda di map yang disebut teks label (kata kunci OBJECT_WORDS), atau None."""
        text = text.lower()
        hits = [(p["x"], p["z"]) for p in self.props
                if any(re.search(rf"\b{re.escape(word)}\b", text) for word in OBJECT_WORDS.get(p["kind"], ()))]
        if not hits:
            return None
        return sum(x for x, _ in hits) / len(hits), sum(z for _, z in hits) / len(hits)

    def build(self) -> dict:
        if not self.indoor:  # di ruangan tidak ada jalur atau lingkaran di lantai yang tidak ada di tempat aslinya
            for a, b in self.paths:
                self.areas.append({"kind": "path", "shape": "segment", "a": list(a), "b": list(b), "width": 2.6})
        if self.free_plan:
            self.place_objects()
            self.open_zone_anchors()
            return self.result()
        self.place_landmark()
        # Benda besar dulu (kolam, gedung, rumah), lalu kebun dan hutan mengisi sisa ruang.
        fill_order = INDOOR_FILL_ORDER if self.indoor else FILL_ORDER
        order = ("center", *sorted((z for z in ZONE_IDS if z != "center"),
                                   key=lambda z: fill_order.index(self.zones[z]["kind"])))
        for name in order:
            self.fill(name, self.zones[name])
        self.filler()
        self.scatter()
        return self.result()

    def result(self) -> dict:
        center = self.zones["center"]
        return {
            "name": self.layout["name"],
            "environment": "indoor" if self.indoor else "outdoor",
            "ground": self.layout["ground"],
            "landmark": "none" if self.free_plan else self.layout.get("landmark", "none"),
            "walls": self.layout.get("walls", "solid"),
            "palette": self.layout.get("palette", {}),
            "wall_items": self.layout.get("wall_items", []),
            "walk": {"halfWidth": self.half_w, "halfDepth": self.half_d},
            "zones": {name: {"center": z["center"], "radius": z["radius"], "label": z["label"], "kind": z["kind"]}
                      for name, z in self.zones.items()},
            "plaza": {"center": center["center"], "radius": center["radius"], "label": center["label"]},
            "obstacles": self.obstacles,
            "clearance": {"agentRadius": 0.55, "spawnSpacing": 1.5},
            "areas": self.areas,
            "props": self.props,
            "decor": self.decor,
        }


# Denah bebas: jarak dari dinding, jarak minimum antarbenda, dan geseran bila benda bertumpuk.
OBJECT_INSET = 0.5
OBJECT_GAP = 0.1
NUDGES = [(0.0, 0.0)] + [(dist, k * math.pi / 4) for dist in (0.5, 1.0, 1.5, 2.2, 3.0) for k in range(8)]
SOFT_OBJECTS = ("armchair",)  # benda yang diwarnai aksen palet (sofa memakai warna sendiri dari foto)
HALL_HALF_WIDTH = 22.0
ANCHOR_CLEAR = 0.9  # titik kumpul zona di denah bebas minimal sejauh ini dari benda
ANCHOR_DIRECTIONS = [k * math.pi / 24 for k in range(48)]  # cukup halus untuk celah sempit di samping benda
ANCHOR_SPACING = 2.4  # dan sejauh ini dari titik zona lain (dilonggarkan bila ruangan sempit)
# Kata di label zona hasil scan -> jenis benda yang dimaksud, untuk menaruh titik zona di dekat benda itu.
OBJECT_WORDS = {
    "sofa": ("sofa",), "sofa_l": ("sofa",), "armchair": ("kursi santai", "armchair"),
    "coffee_table": ("meja kopi", "meja tamu"), "tv": ("tv", "televisi"), "desk": ("meja kerja", "komputer"),
    "chairs": ("kursi",), "table": ("meja makan", "meja kafe"), "meeting_table": ("meja rapat",),
    "counter": ("bar", "kasir", "dapur", "pantry", "counter", "meja layanan"), "bar_table": ("bar",),
    "bar": ("bar", "kasir", "kopi"), "shelf": ("rak", "lemari"), "server": ("server",), "bed": ("ranjang", "kasur"),
    "plant": ("tanaman",), "tall_plant": ("tanaman", "pohon hias"), "xmas_tree": ("natal",),
    "floor_lamp": ("lampu berdiri",), "boxes": ("kardus",), "dispenser": ("dispenser", "kulkas"),
    "printer": ("printer", "fotokopi"), "whiteboard": ("papan tulis",), "rug": ("karpet",),
    "pendant_lamps": ("lampu gantung",),
}  # ruangan selebar ini ke atas dianggap aula dan diberi tiang

FILL_ORDER = ("water", "parking", "factory", "office", "building", "market", "houses", "park", "field", "plaza",
              "plantation", "forest")
WALL_COLORS = ("#efe6d2", "#e8d5b0", "#d9c3a0", "#f1e3c4", "#cfd8dc", "#e6cfc0")
ROOF_COLORS = ("#b5523b", "#8d4a2f", "#4e6a8e", "#6d4c41", "#9e3b2c")
STALL_COLORS = ("#d84315", "#1e88e5", "#43a047", "#fdd835", "#8e24aa")
# Perabot berderet per jenis zona ruangan: (jenis benda, (lebar, dalam), jumlah deret, per deret, tinggi).
INDOOR_UNITS = {
    "desks": ("desk", (2.2, 1.3), 2, 9, 0.8),
    "seating": ("chairs", (2.2, 0.8), 3, 9, 0.9),
    "lounge": ("sofa", (2.4, 1.0), 2, 7, 0.8),
    "shelves": ("shelf", (3.2, 0.7), 2, 7, 2.2),
    "servers": ("server", (1.2, 1.2), 3, 10, 2.2),
    "beds": ("bed", (1.3, 2.3), 2, 8, 0.6),
}
INDOOR_FILL_ORDER = ("meeting", "counter", "servers", "shelves", "beds", "desks", "seating", "lounge", "plants", "open")
FURNITURE_COLORS = ("#5c6bc0", "#26a69a", "#8d6e63", "#78909c", "#ef6c00", "#455a64")
GLASS_COLORS = ("#5d8fb8", "#4f7ea8", "#6fa3c7", "#7aa6a1", "#56789a")
CAR_COLORS = ("#c62828", "#1565c0", "#f5f5f5", "#424242", "#9e9e9e", "#2e7d32", "#f9a825")
FLOWER_COLORS = ("#f06292", "#ffd54f", "#ffffff", "#ba68c8", "#ff8a65")


def build_world(layout: dict, seed: int, population: int = FULL_CROWD) -> dict:
    """Dunia deterministik dari denah tervalidasi, seed, dan jumlah agen (ruangan mengecil untuk sedikit agen)."""
    return _Builder(layout, seed, population).build()


def layout_options() -> dict:
    """Pilihan denah untuk editor hasil scan di browser (sumber yang sama dengan validasi)."""
    return {
        "environments": list(ENVIRONMENTS),
        "kinds": {"outdoor": KINDS, "indoor": INDOOR_KINDS},
        "grounds": {"outdoor": list(GROUNDS), "indoor": list(FLOORS)},
        "landmarks": {kind: text for kind, (text, _) in LANDMARKS.items()},
        "amounts": list(AMOUNTS),
        "wall_items": WALL_ITEMS,
        "objects": {kind: text for kind, (text, *_) in ROOM_OBJECTS.items()},
        "facings": list(FACINGS),
        "walls": WALL_STYLES,
    }
