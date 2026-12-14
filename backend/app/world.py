"""Map prosedural: denah dari AI -> dunia 3D sederhana (props) + data navigasi berformat map.json.

AI hanya menulis denah: nama tempat, jenis tanah, dan untuk tiap zona sebuah label serta satu jenis isi dari
daftar tetap (KINDS). Python memvalidasi denah lalu menyusun dunia secara deterministik dari seed:
letak pohon, rumah, kolam, dan rintangannya. Lorong dari zona tengah ke tiap zona selalu dikosongkan,
jadi agen selalu bisa berjalan antarzona. Frontend merender `props`/`areas` dan memakai sisanya untuk
navigasi, sama seperti map.json buatan Blender.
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
            accent = {"plantation": "palm", "forest": "tree", "market": "stall", "field": "bale"}.get(kind, "lamp")
            for i in range(8):
                angle = math.pi / 4 + i * math.pi / 2 + (math.pi / 8 if i >= 4 else 0)
                dist = radius + (2.8 if i < 4 else 4.8)
                x, z = cx + math.cos(angle) * dist, cz + math.sin(angle) * dist
                if accent == "stall":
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
                placed += self.put_box("house", x, z, 4.4, 4.0, self.facing(x, z, cx, cz), 3.2,
                                       color=rng.choice(WALL_COLORS), roof=rng.choice(ROOF_COLORS))
        elif kind in ("building", "factory"):
            w, d = (12.0, 7.0) if kind == "building" else (13.0, 9.0)
            for x, z in self.spots(zone, math.hypot(w, d) / 2):
                if self.put_box(kind, x, z, w, d, self.facing(x, z, cx, cz), 6.5 if kind == "building" else 7.5,
                                color=rng.choice(WALL_COLORS), roof=rng.choice(ROOF_COLORS)):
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
        if kind in ("plaza", "building", "market", "factory", "houses"):
            for x, z in self.ring(zone, 1.0, 2.0, 12):
                if self.put_round("lamp", x, z, 0.25):
                    break

    def filler(self):
        """Pepohonan di sisa pulau supaya tidak kosong; jenis pohon mengikuti suasana map."""
        plantation = sum(z["kind"] == "plantation" for z in self.zones.values())
        for _ in range(260):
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
        }


FILL_ORDER = ("water", "factory", "building", "market", "houses", "field", "plaza", "plantation", "forest")
WALL_COLORS = ("#efe6d2", "#e8d5b0", "#d9c3a0", "#f1e3c4", "#cfd8dc", "#e6cfc0")
ROOF_COLORS = ("#b5523b", "#8d4a2f", "#4e6a8e", "#6d4c41", "#9e3b2c")
STALL_COLORS = ("#d84315", "#1e88e5", "#43a047", "#fdd835", "#8e24aa")


def build_world(layout: dict, seed: int) -> dict:
    """Dunia deterministik dari denah tervalidasi dan seed."""
    return _Builder(layout, seed).build()
