"""Katalog tempat (map 3D yang sudah ada) untuk scene plan: AI memilih tempat dan zona asal tiap peran.

AI tidak membuat map. Ia hanya memilih `setting` dari katalog ini dan `home_zone` per peran dari lima zona
yang sama di semua map; Python memvalidasi pilihannya. Label zona dibaca dari map.json milik frontend
(satu sumber kebenaran dengan dunia 3D), kecuali desa yang map.json-nya belum memberi label.
"""

import json
from functools import cache

from . import config

ZONE_IDS = ("center", "north", "south", "east", "west")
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


def catalog_for_prompt() -> str:
    """Katalog ringkas untuk prompt penyusun skenario."""
    lines = []
    for setting, entry in SETTINGS.items():
        zones = ", ".join(f"{zone} = {label}" for zone, label in zone_labels(setting).items())
        lines.append(f'- "{setting}": {entry["description"]} Zona: {zones}.')
    return "\n".join(lines)


def validate_scene(raw: dict, profile: dict, corrections: list[str]) -> None:
    """Salin `setting` dan `home_zone` yang valid ke profil tervalidasi.

    Keduanya opsional supaya profil lama tetap jalan. `setting` di luar katalog ditolak (penyusun bisa
    diminta memperbaiki); `home_zone` yang tidak dikenal cukup dihapus dan dicatat sebagai koreksi.
    """
    setting = raw.get("setting")
    if setting is not None:
        if setting not in SETTINGS:
            raise ValueError(f"setting harus salah satu dari {', '.join(SETTINGS)}.")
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
    if setting not in SETTINGS:
        return {}
    return {"place": SETTINGS[setting]["label"], "zone_label": zone_labels(setting).get(zone, zone)}
