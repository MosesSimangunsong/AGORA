"""Map prosedural: denah dari AI -> dunia 3D sederhana (props) + data navigasi berformat map.json.

AI hanya menulis denah: nama tempat, jenis tanah, dan untuk tiap zona sebuah label serta satu jenis isi dari
daftar tetap (KINDS). Python memvalidasi denah lalu menyusun dunia secara deterministik dari seed:
letak pohon, rumah, kolam, dan rintangannya. Lorong dari zona tengah ke tiap zona selalu dikosongkan,
jadi agen selalu bisa berjalan antarzona. Frontend merender `props`/`areas`/`decor` dan memakai sisanya untuk
navigasi, sama seperti map.json buatan Blender. `decor` (rumput, bunga, batu, semak) hanya hiasan dan tidak
menghalangi agen.
"""

import math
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
LABEL_MAX = 40

HALF_W, HALF_D = 34.0, 28.0
# Posisi zona sama untuk semua map prosedural (pola map kantor): utara = -z, timur = +x.
ZONE_POS = {"center": (0.0, 0.0, 5.0), "north": (0.0, -15.0, 4.6), "south": (0.0, 15.0, 4.6),
            "east": (20.0, 0.0, 4.6), "west": (-20.0, 0.0, 4.6)}
EDGE = 1.5  # jarak benda dari tepi pulau
PATH_CLEAR = 1.9  # setengah lebar lorong zona tengah -> zona lain yang tidak boleh berisi benda
ZONE_MARGIN = 1.0  # jarak benda dari lingkaran zona


def _text(value, field: str, limit: int = LABEL_MAX) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} harus berupa teks yang terisi.")
    return value.strip()[:limit]


def validate_layout(raw) -> tuple[dict, list[str]]:
    """Denah tervalidasi: nama, tanah, dan kelima zona masing-masing dengan label dan jenis dari KINDS."""
    if not isinstance(raw, dict):
        raise ValueError("layout harus berupa objek.")
    corrections = []
    ground = raw.get("ground")
    if ground not in GROUNDS:
        corrections.append(f"layout.ground memakai nilai cadangan {GROUNDS[0]}.")
        ground = GROUNDS[0]
    zones_raw = raw.get("zones")
    if not isinstance(zones_raw, dict):
        raise ValueError("layout.zones harus berupa objek berisi center, north, south, east, west.")
    zones = {}
    for zone in ZONE_IDS:
        row = zones_raw.get(zone)
        if not isinstance(row, dict):
            raise ValueError(f"layout.zones.{zone} wajib diisi.")
        kind = row.get("kind")
        if kind not in KINDS:
            raise ValueError(f"layout.zones.{zone}.kind harus salah satu dari {', '.join(KINDS)}.")
        zones[zone] = {"label": _text(row.get("label"), f"layout.zones.{zone}.label"), "kind": kind}
    return {"name": _text(raw.get("name"), "layout.name", 60), "ground": ground, "zones": zones}, corrections


def _dist_to_segment(px, pz, a, b) -> float:
    abx, abz = b[0] - a[0], b[1] - a[1]
    len2 = abx * abx + abz * abz
    t = max(0.0, min(1.0, ((px - a[0]) * abx + (pz - a[1]) * abz) / len2)) if len2 else 0.0
    return math.hypot(px - (a[0] + t * abx), pz - (a[1] + t * abz))


def _rect(x, z, w, d, rot) -> list[list[float]]:
    """Sudut persegi panjang w x d berpusat (x, z), diputar `rot` radian (searah sumbu y Three.js)."""
    c, s = math.cos(rot), math.sin(rot)
    pts = []
    for dx, dz in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)):
        pts.append([round(x + dx * c + dz * s, 3), round(z - dx * s + dz * c, 3)])
    return pts


class _Builder:
    def __init__(self, layout: dict, seed: int):
        self.rng = Random(seed)
        self.layout = layout
        self.zones = {z: {"center": [x, zz], "radius": r, "label": layout["zones"][z]["label"],
                          "kind": layout["zones"][z]["kind"]} for z, (x, zz, r) in ZONE_POS.items()}
        self.paths = [((0.0, 0.0), tuple(self.zones[z]["center"])) for z in ZONE_IDS if z != "center"]
        self.taken: list[tuple[float, float, float]] = []  # lingkaran pembatas benda yang sudah ditaruh
        self.props: list[dict] = []
        self.areas: list[dict] = []
        self.obstacles: list[dict] = []
        self.decor: list[dict] = []

    def free(self, x, z, r) -> bool:
        if abs(x) > HALF_W - EDGE - r or abs(z) > HALF_D - EDGE - r:
            return False
        for zone in self.zones.values():
            cx, cz = zone["center"]
            if math.hypot(x - cx, z - cz) < zone["radius"] + ZONE_MARGIN + r:
                return False
        if any(_dist_to_segment(x, z, a, b) < PATH_CLEAR + r for a, b in self.paths):
            return False
        return all(math.hypot(x - tx, z - tz) >= r + tr + 0.3 for tx, tz, tr in self.taken)

    def put_round(self, kind, x, z, r, **extra) -> bool:
        if not self.free(x, z, r):
            return False
        self.taken.append((x, z, r))
        self.props.append({"kind": kind, "x": round(x, 3), "z": round(z, 3), "r": round(r, 3), **extra})
        self.obstacles.append({"type": "circle", "x": round(x, 3), "z": round(z, 3), "r": round(r, 3)})
        return True

    def put_box(self, kind, x, z, w, d, rot, h, **extra) -> bool:
        r = math.hypot(w, d) / 2
        if not self.free(x, z, r):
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
    def fill(self, name, zone):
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
            for gx in range(-5, 6):
                for gz in range(-5, 6):
                    x, z = cx + gx * step + rng.uniform(-0.3, 0.3), cz + gz * step + rng.uniform(-0.3, 0.3)
                    self.put_round("palm", x, z, 0.5, h=round(rng.uniform(4.5, 7.5), 2))
        elif kind == "forest":
            for x, z in self.ring(zone, 1.5, 10, 160):
                self.put_round("tree", x, z, round(rng.uniform(0.8, 1.3), 2))
        elif kind == "field":
            self.areas.append({"kind": "field", "shape": "rect", "x": cx, "z": cz, "w": 2 * radius + 12,
                               "d": 2 * radius + 9, "rot": 0})
            bales = 0
            for x, z in self.ring(zone, 1.2, 5, 30):
                if bales >= 6:
                    break
                bales += self.put_round("bale", x, z, 0.6)
        elif kind == "houses":
            placed = 0
            for x, z in self.ring(zone, 3.5, 8, 80):
                if placed >= 5:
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
            for i in range(10):
                angle = math.atan2(cz, cx) + (i - 4.5) * 0.42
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
                    if towers >= 2:
                        break
                    towers += self.put_box("office", x, z, size, size, self.facing(x, z, cx, cz),
                                           round(rng.uniform(13, 21), 1), color=rng.choice(GLASS_COLORS))
        elif kind == "park":
            for i in range(6):
                angle = math.atan2(cz, cx) + (i - 2.5) * 0.7
                x, z = cx + math.cos(angle) * (radius + 2.0), cz + math.sin(angle) * (radius + 2.0)
                self.put_box("bench", x, z, 1.8, 0.7, self.facing(x, z, cx, cz), 0.9)
            for x, z in self.ring(zone, 3.5, 8, 60):
                self.put_round("tree", x, z, round(rng.uniform(0.8, 1.2), 2))
            for x, z in self.ring(zone, 1.0, 3.5, 70):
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
                        if rng.random() < 0.25:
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
        if abs(x) > HALF_W - 0.5 or abs(z) > HALF_D - 0.5:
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
        grass = {"grass": 1.0, "dirt": 0.6, "sand": 0.25, "paved": 0.15}[ground]
        counts = {"tuft": int(420 * grass), "flower": int(90 * grass), "rock": 45, "bush": int(60 * grass) + 10}
        for kind, count in counts.items():
            for _ in range(count * 2):
                if count <= 0:
                    break
                x, z = rng.uniform(-HALF_W, HALF_W), rng.uniform(-HALF_D, HALF_D)
                size = {"tuft": (0.25, 0.5), "flower": (0.18, 0.3), "rock": (0.2, 0.55), "bush": (0.45, 0.8)}[kind]
                extra = {"color": rng.choice(FLOWER_COLORS)} if kind == "flower" else {}
                count -= self.add_decor(kind, x, z, round(rng.uniform(*size), 2), **extra)

    def filler(self):
        """Pepohonan di sisa pulau supaya tidak kosong; jenis pohon mengikuti suasana map."""
        plantation = sum(z["kind"] == "plantation" for z in self.zones.values())
        # Kawasan berlantai keras (kota) lebih lapang daripada desa berumput.
        tries = {"grass": 260, "dirt": 220, "sand": 140, "paved": 110}[self.layout["ground"]]
        for _ in range(tries):
            x, z = self.rng.uniform(-HALF_W, HALF_W), self.rng.uniform(-HALF_D, HALF_D)
            if self.rng.random() < 0.2 * plantation:
                self.put_round("palm", x, z, 0.5, h=round(self.rng.uniform(4.5, 7.5), 2))
            else:
                self.put_round("tree", x, z, round(self.rng.uniform(0.8, 1.3), 2))

    def build(self) -> dict:
        for a, b in self.paths:
            self.areas.append({"kind": "path", "shape": "segment", "a": list(a), "b": list(b), "width": 2.6})
        # Benda besar dulu (kolam, gedung, rumah), lalu kebun dan hutan mengisi sisa ruang.
        order = ("center", *sorted((z for z in ZONE_IDS if z != "center"),
                                   key=lambda z: FILL_ORDER.index(self.zones[z]["kind"])))
        for name in order:
            self.fill(name, self.zones[name])
        self.filler()
        self.scatter()
        center = self.zones["center"]
        return {
            "name": self.layout["name"],
            "ground": self.layout["ground"],
            "walk": {"halfWidth": HALF_W, "halfDepth": HALF_D},
            "zones": {name: {"center": z["center"], "radius": z["radius"], "label": z["label"], "kind": z["kind"]}
                      for name, z in self.zones.items()},
            "plaza": {"center": center["center"], "radius": center["radius"], "label": center["label"]},
            "obstacles": self.obstacles,
            "clearance": {"agentRadius": 0.55, "spawnSpacing": 1.5},
            "areas": self.areas,
            "props": self.props,
            "decor": self.decor,
        }


FILL_ORDER = ("water", "parking", "factory", "office", "building", "market", "houses", "park", "field", "plaza",
              "plantation", "forest")
WALL_COLORS = ("#efe6d2", "#e8d5b0", "#d9c3a0", "#f1e3c4", "#cfd8dc", "#e6cfc0")
ROOF_COLORS = ("#b5523b", "#8d4a2f", "#4e6a8e", "#6d4c41", "#9e3b2c")
STALL_COLORS = ("#d84315", "#1e88e5", "#43a047", "#fdd835", "#8e24aa")
GLASS_COLORS = ("#5d8fb8", "#4f7ea8", "#6fa3c7", "#7aa6a1", "#56789a")
CAR_COLORS = ("#c62828", "#1565c0", "#f5f5f5", "#424242", "#9e9e9e", "#2e7d32", "#f9a825")
FLOWER_COLORS = ("#f06292", "#ffd54f", "#ffffff", "#ba68c8", "#ff8a65")


def build_world(layout: dict, seed: int) -> dict:
    """Dunia deterministik dari denah tervalidasi dan seed."""
    return _Builder(layout, seed).build()
