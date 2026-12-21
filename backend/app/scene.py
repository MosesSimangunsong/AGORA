"""Katalog tempat (map 3D yang sudah ada) untuk scene plan: AI memilih tempat dan zona asal tiap peran.

AI tidak membuat map. Ia hanya memilih `setting` dari katalog ini dan `home_zone` per peran dari lima zona
yang sama di semua map; Python memvalidasi pilihannya. Label zona dibaca dari map.json milik frontend
(satu sumber kebenaran dengan dunia 3D), kecuali desa yang map.json-nya belum memberi label.
"""

import json
from functools import cache

from . import config
from .world import (AMOUNTS, FACINGS, FLOORS, GROUNDS, INDOOR_KINDS, KINDS, LANDMARKS, OBJECTS_MAX, ROOM_OBJECTS,
                    WALL_ITEMS, WALL_STYLES, validate_layout)

ZONE_IDS = ("center", "north", "south", "east", "west")
# Arah zona di map = arah di foto (dilihat dari kamera), supaya denah hasil scan sama letaknya dengan fotonya.
PHOTO_ORIENTATION = (
    "north = bagian atas/belakang foto (paling jauh dari kamera), south = bagian bawah/depan (dekat kamera), "
    "west = kiri, east = kanan, center = tengah foto"
)
# Tempat tanpa map Blender: dunia dibangun dari denah (`layout`) oleh backend/app/world.py.
PROCEDURAL = "prosedural"
PROCEDURAL_EXAMPLE = {
    "name": "Perkebunan sawit Desa Sukamaju", "environment": "outdoor", "ground": "grass", "landmark": "banyan",
    "zones": {
        "center": {"label": "Balai desa", "kind": "plaza"},
        "north": {"label": "Kebun sawit tua", "kind": "plantation"},
        "south": {"label": "Permukiman petani", "kind": "houses"},
        "east": {"label": "Hutan sisa", "kind": "forest"},
        "west": {"label": "Tepi sungai", "kind": "water"},
    },
}
MODELS_DIR = config.ROOT_DIR / "frontend" / "public" / "models"

# Urutan = urutan di prompt. `map` relatif ke frontend/public/models; id harus sama dengan THEMES di
# frontend/src/lib/mapTheme.ts supaya frontend bisa memuat map yang dipilih.
SETTINGS = {
    "desa": {
        "label": "Desa",
        "description": "Desa kecil: rumah warga, kebun sayur, sungai, kincir angin, lapangan di tengah.",
        "map": "map.json",
        "zone_labels": {
            "center": "Lapangan tengah desa", "north": "Permukiman utara", "south": "Permukiman selatan",
            "east": "Sisi timur desa", "west": "Kebun dan sisi barat desa",
        },
    },
    "kantor": {
        "label": "Kantor",
        "description": "Kantor terbuka: ruang rapat, meja kerja, lobi, pantri. Cocok untuk karyawan, manajer, kebijakan kerja.",
        "map": "maps/kantor/map.json",
    },
    "sekolah": {
        "label": "Sekolah",
        "description": "Sekolah (SMP): lapangan upacara, kelas, kantin, ruang guru. Paling dekat untuk skenario kampus atau pendidikan.",
        "map": "maps/sekolah/map.json",
    },
    "city": {
        "label": "Pusat kota",
        "description": "Pusat kota: alun-alun, balai kota, halte, ruko dan kafe, taman. Cocok untuk kebijakan publik dan warga kota.",
        "map": "maps/city/map.json",
    },
}


# Scene plan untuk profil contoh (backend/examples): contoh di prompt penyusun skenario dan jawaban mode
# tiruan. Sengaja tidak ditulis ke file JSON-nya: engine aturan dan rekaman replay seed 42 tetap sama.
EXAMPLE_SCENES = {
    "campus-motor": {"setting": "sekolah", "home_zone": {
        "student": "center", "lecturer": "west", "staff": "south", "organizer": "center", "vendor": "east"}},
    "campus-medicine": {"setting": "sekolah", "home_zone": {
        "patient_student": "north", "student": "center", "lecturer": "west", "security": "south",
        "organizer": "center", "clinic": "west"}},
    "kantor-wfo": {"setting": "kantor", "home_zone": {
        "employee": "east", "manager": "north", "hr": "north", "it": "east", "support": "south", "intern": "west"}},
}


def with_scene(raw: dict, example: str) -> dict:
    """Salinan profil contoh mentah yang diberi scene plan contohnya."""
    plan = EXAMPLE_SCENES[example]
    data = json.loads(json.dumps(raw))
    data["setting"] = plan["setting"]
    for role in data["roles"]:
        if role["role_id"] in plan["home_zone"]:
            role["home_zone"] = plan["home_zone"][role["role_id"]]
    return data


@cache
def zone_labels(setting: str) -> dict[str, str]:
    """Label lima zona untuk satu tempat; label dari map.json didahulukan, lalu cadangan di katalog."""
    entry = SETTINGS[setting]
    labels = {zone: zone for zone in ZONE_IDS}
    labels.update(entry.get("zone_labels", {}))
    try:
        zones = json.loads((MODELS_DIR / entry["map"]).read_text(encoding="utf-8")).get("zones", {})
    except (OSError, ValueError):
        zones = {}
    for zone in ZONE_IDS:
        label = (zones.get(zone) or {}).get("label")
        if isinstance(label, str) and label.strip():
            labels[zone] = label.strip()
    return labels


def builtin_maps() -> list[dict]:
    """Map Blender bawaan sebagai pilihan tempat siap pakai: AI hanya menyusun skenario, tanpa merancang tempat."""
    return [{"id": setting, "label": entry["label"], "description": entry["description"],
             "zones": zone_labels(setting)} for setting, entry in SETTINGS.items()]


def fixed_place_for_prompt(setting: str) -> str:
    """Keterangan map bawaan yang sudah dipilih pengguna, untuk prompt penyusun skenario."""
    entry = SETTINGS[setting]
    zones = ", ".join(f"{zone} = {label}" for zone, label in zone_labels(setting).items())
    return f'"{setting}" ({entry["label"]}): {entry["description"]} Zona: {zones}.'


def catalog_for_prompt() -> str:
    """Katalog map Blender + aturan denah prosedural (dokumentasi; penyusun skenario AI hanya memakai denah)."""
    lines = []
    for setting, entry in SETTINGS.items():
        zones = ", ".join(f"{zone} = {label}" for zone, label in zone_labels(setting).items())
        lines.append(f'- "{setting}": {entry["description"]} Zona: {zones}.')
    lines.append(f'- "{PROCEDURAL}": {layout_rules_for_prompt()}')
    return "\n".join(lines)


def layout_rules_for_prompt() -> str:
    """Aturan menulis `layout` map prosedural untuk prompt penyusun skenario."""
    kinds = "; ".join(f"{kind} = {text}" for kind, text in KINDS.items())
    indoor_kinds = "; ".join(f"{kind} = {text}" for kind, text in INDOOR_KINDS.items())
    landmarks = "; ".join(f"{kind} = {text}" for kind, (text, _) in LANDMARKS.items())
    return (
        'Tulis `layout`: {"name": "<nama tempat, maks 60 karakter>", "environment": "outdoor|indoor", '
        '"ground": "<jenis tanah/lantai>", "landmark": "<landmark>", '
        '"palette": {"ground": "#rrggbb", "wall": "#rrggbb", "accent": "#rrggbb"}, '
        '"zones": {"center"|"north"|"south"|"east"|"west": {"label": "<maks 40 karakter>", "kind": "<jenis>"}}} '
        "dengan kelima zona terisi. Zona center adalah tempat berkumpul utama, landmark berdiri di tengahnya. "
        f"environment outdoor (lapangan terbuka): ground {'|'.join(GROUNDS)}; jenis zona: {kinds}. "
        f"environment indoor (di dalam satu ruangan atau gedung): ground {'|'.join(FLOORS)}; jenis zona: {indoor_kinds}. "
        f"Landmark: {landmarks}. palette opsional: warna dominan lantai/tanah, dinding, dan aksen (perabot, karpet). "
        f"Tiap zona boleh punya `amount` ({'|'.join(AMOUNTS)}: sedikit/sedang/banyak benda) dan `seen` (maks 120 "
        "karakter: dari mana zona itu diambil, misalnya bagian foto dan benda yang terlihat). "
        f"Untuk indoor boleh ada `wall_items` (maks 6): {'; '.join(f'{k} = {v}' for k, v in WALL_ITEMS.items())}. "
        f"Bila tempat diambil dari foto, letak zona mengikuti letak di foto: {PHOTO_ORIENTATION}. "
        "Untuk indoor dari FOTO, tulis denah bebas `objects` (maks "
        f"{OBJECTS_MAX}): daftar benda yang terlihat, masing-masing "
        '{"type": "<jenis>", "x": <0 = tepi kiri foto .. 1 = tepi kanan>, "z": <0 = paling belakang/jauh .. 1 = paling '
        f'depan/dekat kamera>, "facing": "{"|".join(FACINGS)}"}} (arah sisi depan benda di foto: down = menghadap '
        "kamera, up = membelakangi kamera). Jenis benda: "
        f"{'; '.join(f'{k} = {v[0]}' for k, v in ROOM_OBJECTS.items())}. Dengan `objects`, map hanya berisi benda "
        "itu di letaknya (tanpa landmark, tanpa isi zona), dan zona hanya titik kumpul. "
        f"`walls` indoor: {'; '.join(f'{k} = {v}' for k, v in WALL_STYLES.items())}. "
        "`size_m` opsional: [lebar, dalam] ruangan dalam meter. "
        f"Contoh layout: {json.dumps(PROCEDURAL_EXAMPLE, ensure_ascii=False)}"
    )


def validate_scene(raw: dict, profile: dict, corrections: list[str]) -> None:
    """Salin `setting` dan `home_zone` yang valid ke profil tervalidasi.

    Keduanya opsional supaya profil lama tetap jalan. `setting` di luar katalog ditolak (penyusun bisa
    diminta memperbaiki); `home_zone` yang tidak dikenal cukup dihapus dan dicatat sebagai koreksi.
    """
    setting = raw.get("setting")
    if setting is not None:
        if setting == PROCEDURAL:
            layout, fixes = validate_layout(raw.get("layout"))
            profile["layout"] = layout
            corrections.extend(fixes)
        elif setting not in SETTINGS:
            raise ValueError(f"setting harus salah satu dari {', '.join([*SETTINGS, PROCEDURAL])}.")
        profile["setting"] = setting
    rows = {row.get("role_id"): row for row in raw.get("roles", []) if isinstance(row, dict)}
    for role in profile["roles"]:
        zone = rows.get(role["role_id"], {}).get("home_zone")
        if zone is None:
            continue
        if zone in ZONE_IDS:
            role["home_zone"] = zone
        else:
            corrections.append(f"{role['role_id']}.home_zone tidak dikenal dan dihapus.")


def place_of(profile: dict, zone: str) -> dict:
    """Nama tempat dan zona dalam bahasa biasa untuk konteks agen (kosong bila profil tanpa setting)."""
    setting = profile.get("setting")
    if setting == PROCEDURAL:
        layout = profile["layout"]
        return {"place": layout["name"], "zone_label": layout["zones"].get(zone, {}).get("label", zone)}
    if setting not in SETTINGS:
        return {}
    return {"place": SETTINGS[setting]["label"], "zone_label": zone_labels(setting).get(zone, zone)}


def zone_names(profile: dict) -> dict[str, str]:
    """Label zona tempat sebuah profil (denah prosedural atau map bawaan); kosong bila profil tanpa tempat."""
    setting = profile.get("setting")
    if setting == PROCEDURAL:
        return {zone: row["label"] for zone, row in profile["layout"]["zones"].items()}
    return dict(zone_labels(setting)) if setting in SETTINGS else {}


def place_name(profile: dict) -> str | None:
    """Nama tempat untuk ditampilkan: nama denah untuk map prosedural, label katalog untuk map Blender."""
    setting = profile.get("setting")
    if setting == PROCEDURAL:
        return profile["layout"]["name"]
    return SETTINGS.get(setting, {}).get("label")
