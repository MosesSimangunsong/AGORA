"""Validasi profil dan pembentukan populasi sintetis untuk ruleset v0.2."""

from math import isfinite
from random import Random

from .personas import validate_personas
from .scene import ZONE_IDS, validate_scene


POPULATION_SIZE = 50  # jumlah agen bawaan (profil tanpa `population`)
POPULATION_MIN, POPULATION_MAX = 10, 50  # ruang kecil (kafe) cukup 10-20 agen; nama tetap (NAMES) ada 50


def population_of(profile: dict) -> int:
    """Jumlah agen sebuah profil tervalidasi."""
    return profile.get("population", POPULATION_SIZE)
ZONES = ZONE_IDS
# Bobot zona asal peran (scene plan) terhadap empat zona lain: sekitar 60% agen mulai di zona asalnya.
HOME_ZONE_WEIGHT = 6
APPEARANCES = ("casual", "formal", "uniform", "worker", "student")
NAMES = (
    "Adel", "Adi", "Aji", "Alya", "Andi", "Anisa", "Arga", "Ayu", "Bagas", "Bayu",
    "Bima", "Citra", "Damar", "Dewi", "Dian", "Dimas", "Eka", "Farah", "Fauzi", "Galih",
    "Gita", "Hana", "Hendra", "Indah", "Indra", "Intan", "Jaya", "Karin", "Laras", "Lina",
    "Maya", "Mira", "Nadia", "Nanda", "Nisa", "Putra", "Putri", "Raka", "Rani", "Ratna",
    "Reza", "Rina", "Rizki", "Sari", "Sinta", "Surya", "Tari", "Tio", "Wulan", "Yuda",
)


def stance_label(score: int) -> str:
    if score < -20:
        return "oppose"
    if score > 20:
        return "support"
    return "neutral"


def _text(value, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} harus berupa teks yang terisi.")
    return value.strip()


def _list(value, field: str) -> list:
    if not isinstance(value, list):
        raise ValueError(f"{field} harus berupa daftar.")
    return value


def _rows(profile, field: str, key: str, minimum: int, maximum: int) -> dict[str, dict]:
    rows = _list(profile.get(field), field)
    if not minimum <= len(rows) <= maximum:
        raise ValueError(f"{field} harus berisi {minimum} sampai {maximum} entri.")
    by_id = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError(f"Entri {field} harus berupa objek.")
        item_id = _text(row.get(key), f"{field}.{key}")
        if item_id in by_id:
            raise ValueError(f"ID ganda di {field}: {item_id}.")
        by_id[item_id] = row
    return by_id


def _bounded(value, field, low, high, corrections):
    if type(value) not in (int, float) or (isinstance(value, float) and not isfinite(value)):
        raise ValueError(f"{field} harus berupa angka yang terbatas.")
    result = max(low, min(high, value))
    if result != value:
        corrections.append(f"{field} dikoreksi ke {result}.")
    return result


def _references(value, field, valid, corrections):
    kept = []
    for ref in _list(value, field):
        if not isinstance(ref, str) or ref not in valid:
            corrections.append(f"Referensi tidak dikenal di {field} dihapus.")
        elif ref not in kept:
            kept.append(ref)
    return kept


def _role_counts(roles: dict, corrections: list[str], size: int = POPULATION_SIZE) -> dict[str, int]:
    counts = {}
    for role_id, role in roles.items():
        count = role.get("count")
        if type(count) is not int:
            raise ValueError(f"{role_id}.count harus bilangan bulat.")
        counts[role_id] = max(0, count)
        if count < 0:
            corrections.append(f"{role_id}.count yang negatif dikoreksi ke nol.")
    total = sum(counts.values())
    if total == 0:
        raise ValueError("Total count peran harus positif.")
    if total != size or 0 in counts.values():
        largest = max(counts, key=counts.get)
        # Semua peran tetap terwakili saat proporsi kecil dibulatkan ke jumlah agen utuh.
        counts = {key: max(1, value * size // total) for key, value in counts.items()}
        counts[largest] += size - sum(counts.values())
        corrections.append(f"Jumlah peran disesuaikan menjadi total {size}, minimal satu agen per peran.")
    return counts


def validate_profile(raw: dict) -> tuple[dict, list[str]]:
    """Salin data JSON ke profil tervalidasi sehingga perubahan input tidak masuk ke run."""
    if not isinstance(raw, dict):
        raise ValueError("Profil skenario harus berupa objek.")
    corrections = []
    interests = _rows(raw, "interests", "id", 3, 5)
    roles = _rows(raw, "roles", "role_id", 3, 7)
    arguments = _rows(raw, "arguments", "argument_id", 3, 8)
    profile = {
        "main_question": _text(raw.get("main_question"), "main_question"),
        "announcement": _text(raw.get("announcement"), "announcement"),
        "interests": [{"id": key, "label": _text(item.get("label"), f"{key}.label")}
                      for key, item in interests.items()],
        "roles": [],
        "arguments": [],
        "assumptions": [_text(item, "assumptions") for item in _list(raw.get("assumptions"), "assumptions")],
    }
    size = raw.get("population", POPULATION_SIZE)
    if type(size) is not int or not POPULATION_MIN <= size <= POPULATION_MAX:
        fixed = max(POPULATION_MIN, min(POPULATION_MAX, size)) if type(size) is int else POPULATION_SIZE
        corrections.append(f"population harus bilangan bulat {POPULATION_MIN}-{POPULATION_MAX}; dipakai {fixed}.")
        size = fixed
    if size != POPULATION_SIZE:  # profil lama (50 agen) tetap sama persis, tanpa kunci baru
        profile["population"] = size
    counts = _role_counts(roles, corrections, size)
    for key, row in roles.items():
        weights = row.get("interest_weights")
        if not isinstance(weights, dict):
            raise ValueError(f"{key}.interest_weights harus berupa objek.")
        if any(ref not in interests for ref in weights):
            corrections.append(f"Referensi tidak dikenal di {key}.interest_weights dihapus.")
        if any(ref not in weights for ref in interests):
            corrections.append(f"Bobot kepentingan yang kosong di {key}.interest_weights diisi nol.")
        role = {
            "role_id": key,
            "label": _text(row.get("label"), f"{key}.label"),
            "count": counts[key],
            "impact": _bounded(row.get("impact"), f"{key}.impact", -1, 1, corrections),
            "interest_weights": {ref: _bounded(weights.get(ref, 0), f"{key}.{ref}", 0, 1, corrections)
                                 for ref in interests},
        }
        for field, options in (("appearance", APPEARANCES), ("speech_style", ("informal", "formal"))):
            value = row.get(field)
            if value not in options:
                value = options[0]
                corrections.append(f"{key}.{field} memakai nilai cadangan {value}.")
            role[field] = value
        profile["roles"].append(role)

    for key, row in arguments.items():
        if key == "arg_announcement":
            raise ValueError("arg_announcement dikhususkan untuk pengumuman.")
        direction = row.get("direction")
        if type(direction) is not int or direction not in (-1, 1):
            raise ValueError(f"{key}.direction harus -1 atau 1.")
        release = row.get("release_round")
        if type(release) is not int:
            raise ValueError(f"{key}.release_round harus bilangan bulat.")
        refs = _references(row.get("interests"), f"{key}.interests", interests, corrections)
        if not refs:
            raise ValueError(f"{key} harus merujuk setidaknya satu kepentingan yang valid.")
        profile["arguments"].append({
            "argument_id": key,
            "summary": _text(row.get("summary"), f"{key}.summary"),
            "direction": direction,
            "strength": _bounded(row.get("strength"), f"{key}.strength", 0, 1, corrections),
            "interests": refs,
            "initial_holders": _references(row.get("initial_holders"), f"{key}.initial_holders", roles, corrections),
            "release_round": _bounded(release, f"{key}.release_round", 1, 5, corrections),
        })
    if len({argument["direction"] for argument in profile["arguments"]}) < 2:
        raise ValueError("Profil harus memuat argumen mendukung dan menolak.")
    validate_scene(raw, profile, corrections)
    if "personas" in raw:  # profil tanpa persona (contoh lama) tetap memakai sifat acak seperti sebelumnya
        profile["personas"] = validate_personas(raw["personas"], profile["roles"], NAMES, corrections)
    return profile, corrections


def generate_population(profile: dict, rng: Random) -> tuple[list[dict], dict[str, dict]]:
    """Bentuk casting visual dan state ronde nol dari profil tervalidasi dan PRNG milik run."""
    names = rng.sample(NAMES, population_of(profile))
    personas = profile.get("personas")
    casting, states = [], {}
    for role in profile["roles"]:
        initial_knowledge = sorted(
            arg["argument_id"] for arg in profile["arguments"]
            if arg["release_round"] == 1 and role["role_id"] in arg["initial_holders"]
        )
        for _ in range(role["count"]):
            index = len(casting)
            agent_id = f"agent_{index + 1:02}"
            impact = round(max(-1, min(1, role["impact"] + rng.uniform(-0.2, 0.2))), 4)
            interests = {
                key: round(max(0, min(1, weight + rng.uniform(-0.1, 0.1))), 4)
                for key, weight in role["interest_weights"].items()
            }
            score = round(impact * 60 + rng.uniform(-15, 15))
            # Tanpa zona asal: zona pusat (persimpangan) berbobot dua. Dengan zona asal dari scene plan, zona itu
            # yang diunggulkan. Satu undian yang sama dipakai di kedua cabang, jadi urutan PRNG (dan hasil
            # profil lama untuk seed yang sama) tidak berubah.
            home = role.get("home_zone")
            weights = [HOME_ZONE_WEIGHT if zone == home else 1 for zone in ZONES] if home else (2, 1, 1, 1, 1)
            zone = rng.choices(ZONES, weights=weights)[0]
            confidence = round(rng.uniform(0.25, 0.85), 4)
            persona = personas[index] if personas else None
            extra = {}
            if persona:
                # Undian acak di atas tetap diambil agar urutan PRNG (graf sosial, zona) sama dengan run tanpa persona;
                # nilainya diganti angka dari sifat persona supaya perhitungannya bisa dijelaskan.
                numbers = persona["engine"]
                names[index] = persona["name"]
                impact, score, confidence = numbers["impact"], numbers["initial_score"], numbers["stubbornness"]
                extra = {"trust_factor": numbers["trust_factor"], "talk_weight": numbers["talk_weight"]}
            states[agent_id] = {
                "agent_id": agent_id,
                "role_id": role["role_id"],
                "stance_score": score,
                "confidence": confidence,
                "persuadability": round(rng.uniform(0.3, 0.9), 4),
                "influence_strength": round(rng.uniform(0.3, 0.9), 4),
                "interests": interests,
                "policy_impact": impact,
                "known_information": initial_knowledge.copy(),
                "memories": [],
                "zone_id": zone,
                "activity": "IDLE",
                **extra,
            }
            casting.append({
                "agent_id": agent_id,
                "display_name": names[index],
                "role_id": role["role_id"],
                "role_label": role["label"],
                "speech_style": role["speech_style"],
                "appearance": role["appearance"],
                "zone_id": zone,
                "stance_score": score,
                "stance_label": stance_label(score),
                **({"persona": persona} if persona else {}),
            })
    return casting, states
