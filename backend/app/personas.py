"""Persona per agen: AI menulis watak tiap orang, Python mengubah tiga sifat menjadi angka engine yang tetap.

Rumus (sama untuk semua run, ditampilkan di kartu persona):
- keteguhan (stubbornness) = bobot opini awal dalam Friedkin-Johnsen tiap ronde:
  opini baru = keteguhan x opini awal + (1 - keteguhan) x rata-rata opini yang didengar.
- pengaruh (influence) mengalikan kepercayaan pendengar kepada orang ini (maksimal 1).
- keaktifan (activity) membagi antrean giliran: urutan = (giliran yang sudah didapat + 1) / bobot; kecil lebih dulu.
- condong (leaning) menggeser dampak peran: opini awal = (dampak peran + condong) x 60, dibatasi -60..60.
"""

import re
from concurrent.futures import ThreadPoolExecutor
from random import Random

LEVELS = ("low", "medium", "high")
STUBBORNNESS = {"low": 0.3, "medium": 0.55, "high": 0.8}
INFLUENCE = {"low": 0.7, "medium": 1.0, "high": 1.3}
ACTIVITY = {"low": 0.5, "medium": 1.0, "high": 1.5}
LEANINGS = {"much_more_oppose": -0.4, "more_oppose": -0.2, "role": 0.0, "more_support": 0.2, "much_more_support": 0.4}
OPINION_SCALE = 60  # sama dengan skala opini awal populasi tanpa persona (impact x 60)
AGE_RANGE = (17, 80)
TEXT_LIMITS = {"background": 200, "speech": 120, "worry": 150, "prompt_note": 120}
TRAITS_MAX, TRAIT_CHARS, NAME_CHARS = 4, 30, 20

# Watak cadangan bila AI tidak tersedia (mode tiruan) atau gagal: bervariasi, tetap masuk akal untuk peran apa pun.
TEMPLATES = (
    {"traits": ["tenang", "praktis"], "stubbornness": "medium", "influence": "medium", "activity": "medium",
     "leaning": "role", "speech": "lugas dan to the point", "age": 31},
    {"traits": ["teliti", "kritis"], "stubbornness": "high", "influence": "high", "activity": "medium",
     "leaning": "more_oppose", "speech": "banyak bertanya soal detail", "age": 38},
    {"traits": ["antusias", "mudah bergaul"], "stubbornness": "low", "influence": "medium", "activity": "high",
     "leaning": "more_support", "speech": "santai dan bersemangat", "age": 25},
    {"traits": ["pendiam", "hati-hati"], "stubbornness": "medium", "influence": "low", "activity": "low",
     "leaning": "role", "speech": "singkat dan pelan", "age": 29},
    {"traits": ["vokal", "berpengalaman"], "stubbornness": "high", "influence": "high", "activity": "high",
     "leaning": "role", "speech": "tegas, sering memberi contoh", "age": 45},
    {"traits": ["ragu-ragu", "suka mendengar"], "stubbornness": "low", "influence": "low", "activity": "medium",
     "leaning": "role", "speech": "sopan, sering minta pendapat", "age": 23},
)


def stance_text(impact: float) -> str:
    if impact > 0.2:
        return "mendukung"
    if impact < -0.2:
        return "menolak atau khawatir"
    return "netral atau belum menentukan sikap"


def engine_numbers(persona: dict, role: dict) -> dict:
    """Angka yang dipakai engine untuk persona ini, dihitung dari level sifat (bukan ditulis AI)."""
    leaning = LEANINGS[persona["leaning"]]
    impact = round(max(-1.0, min(1.0, role["impact"] + leaning)), 4)
    return {
        "stubbornness": STUBBORNNESS[persona["stubbornness"]],
        "trust_factor": INFLUENCE[persona["influence"]],
        "talk_weight": ACTIVITY[persona["activity"]],
        "role_impact": role["impact"],
        "leaning": leaning,
        "impact": impact,
        "initial_score": round(impact * OPINION_SCALE),
    }


def template_persona(role: dict, name: str, index: int) -> dict:
    base = TEMPLATES[index % len(TEMPLATES)]
    return {
        "role_id": role["role_id"], "name": name, "age": base["age"] + index % 5,
        "background": f"{role['label']} yang sudah cukup lama di sini.",
        "traits": list(base["traits"]), "speech": base["speech"],
        "worry": f"Bagaimana keputusan ini memengaruhi pekerjaannya sebagai {role['label'].lower()}.",
        "stubbornness": base["stubbornness"], "influence": base["influence"], "activity": base["activity"],
        "leaning": base["leaning"], "from_prompt": False, "prompt_note": "", "from_library": False,
    }


def _text(value, limit: int, default: str) -> str:
    return value.strip()[:limit] if isinstance(value, str) and value.strip() else default


def _clean(raw, role: dict, name: str, index: int, corrections: list[str]) -> dict:
    """Satu persona dari AI, dengan nilai cadangan untuk kolom yang kosong atau di luar pilihan."""
    fallback = template_persona(role, name, index)
    if not isinstance(raw, dict):
        corrections.append(f"Persona {name} ({role['label']}) memakai watak cadangan.")
        return fallback
    persona = {"role_id": role["role_id"], "name": name}
    age = raw.get("age")
    persona["age"] = max(AGE_RANGE[0], min(AGE_RANGE[1], age)) if type(age) is int else fallback["age"]
    for field in ("background", "speech", "worry", "prompt_note"):
        persona[field] = _text(raw.get(field), TEXT_LIMITS[field], fallback[field])
    traits = raw.get("traits")
    traits = [t.strip()[:TRAIT_CHARS] for t in traits if isinstance(t, str) and t.strip()] if isinstance(traits, list) else []
    persona["traits"] = traits[:TRAITS_MAX] or fallback["traits"]
    for field, options in (("stubbornness", LEVELS), ("influence", LEVELS), ("activity", LEVELS), ("leaning", LEANINGS)):
        value = raw.get(field)
        if value not in options:
            corrections.append(f"Persona {name}: {field} tidak dikenal, dipakai {fallback[field]}.")
            value = fallback[field]
        persona[field] = value
    persona["from_prompt"] = raw.get("from_prompt") is True
    if not persona["from_prompt"]:
        persona["prompt_note"] = ""
    persona["from_library"] = raw.get("from_library") is True
    return persona


NUMBER_WORDS = {"dua": 2, "tiga": 3, "empat": 4, "lima": 5, "enam": 6, "tujuh": 7, "delapan": 8, "sembilan": 9,
                "sepuluh": 10}


def leading_count(note) -> int | None:
    """Angka di awal kutipan prompt ("3 intern ...", "dua PO ..."), atau None."""
    word = str(note or "").strip().split(" ", 1)[0].lower()
    return int(word) if word.isdigit() else NUMBER_WORDS.get(word)


def validate_personas(raw, roles: list[dict], names_pool: tuple[str, ...], corrections: list[str]) -> list[dict]:
    """Persona per agen, urut sesuai peran dan jumlahnya (sama dengan urutan pembentukan populasi).

    Persona berlebih dibuang, yang kurang diisi watak cadangan, nama ganda diganti nama yang belum dipakai.
    """
    if not isinstance(raw, list):
        raise ValueError("personas harus berupa daftar.")
    by_role: dict[str, list] = {}
    for item in raw:
        if isinstance(item, dict) and isinstance(item.get("role_id"), str):
            by_role.setdefault(item["role_id"], []).append(item)
    for role in roles:
        items = [i for i in by_role.get(role["role_id"], []) if isinstance(i, dict)]
        # "Dari prompt" menandai individu khusus, bagian dari kelompok. Bila semua anggota ditandai dengan kutipan yang
        # sama, yang disebut prompt adalah sifat seluruh kelompok, jadi tandanya dilepas (wataknya tetap).
        if (len(items) > 1 and all(i.get("from_prompt") is True for i in items)
                and len({str(i.get("prompt_note", "")).strip() for i in items}) == 1):
            for item in items:
                item["from_prompt"] = False
        # Kutipan yang diawali jumlah seluruh kelompok ("2 product owner yang ingin ...") juga sifat kelompok.
        for item in items:
            if item.get("from_prompt") is True and role["count"] > 1 and leading_count(item.get("prompt_note")) == role["count"]:
                item["from_prompt"] = False
    used, result = set(), []
    spare = (name for name in names_pool if name not in {
        str(item.get("name", "")).strip() for items in by_role.values() for item in items})
    for role in roles:
        items = by_role.get(role["role_id"], [])
        if len(items) != role["count"]:
            corrections.append(f"Persona {role['label']}: {len(items)} untuk {role['count']} agen, disesuaikan.")
        for index in range(role["count"]):
            item = items[index] if index < len(items) else None
            name = str(item.get("name", "")).strip()[:NAME_CHARS] if isinstance(item, dict) else ""
            if not name or name in used:
                name = next(spare, f"Agen {len(result) + 1}")
            used.add(name)
            persona = _clean(item, role, name, index, corrections) if item is not None else template_persona(role, name, index)
            persona["engine"] = engine_numbers(persona, role)
            result.append(persona)
    return result


def build_personas(llm, prompt: str, profile: dict, seed: int, names_pool: tuple[str, ...]) -> tuple[list[dict], list[str]]:
    """Persona mentah untuk setiap peran: satu panggilan AI per peran, paralel. Nama dibagikan Python agar unik.

    Peran yang gagal dibuat AI memakai watak cadangan, jadi skenario tetap bisa berjalan.
    """
    total = sum(role["count"] for role in profile["roles"])
    names = Random(seed).sample(names_pool, total)
    batches, start = [], 0
    for role in profile["roles"]:
        batches.append((role, names[start:start + role["count"]]))
        start += role["count"]
    write = getattr(llm, "write_personas", None)

    def one(batch):
        role, role_names = batch
        if write is None:
            return [template_persona(role, name, i) for i, name in enumerate(role_names)], None
        try:
            items = write(prompt, profile, role, role_names)
        except Exception as error:  # noqa: BLE001 - peran ini memakai watak cadangan
            return ([template_persona(role, name, i) for i, name in enumerate(role_names)],
                    f"Persona {role['label']} memakai watak cadangan ({type(error).__name__}).")
        for item in items:
            if isinstance(item, dict):
                item["role_id"] = role["role_id"]
        return items, None

    with ThreadPoolExecutor(max_workers=max(1, len(batches))) as pool:
        results = list(pool.map(one, batches))
    personas = [item for items, _ in results for item in items]
    return personas, [note for _, note in results if note]


def carry_personas(llm, prompt: str, profile: dict, previous: list[dict]) -> tuple[list[dict], list[str]]:
    """Orang yang sama di skenario lanjutan: watak, level sifat, dan condongnya tetap; angka engine dihitung ulang
    dari sikap peran yang baru (oleh validate_personas), dan hal yang dipedulikan ditulis ulang AI, satu panggilan per
    peran. Peran yang gagal ditulis ulang tetap memakai yang lama, dan dicatat."""
    rewrite = getattr(llm, "rewrite_worries", None)
    batches = [(role, [dict(p) for p in previous if p.get("role_id") == role["role_id"]]) for role in profile["roles"]]

    def one(batch):
        role, people = batch
        if rewrite is None or not people:
            return people, None
        try:
            worries = rewrite(prompt, profile, role, people)
        except Exception as error:  # noqa: BLE001 - yang dipedulikan lama tetap dipakai
            return people, f"Persona {role['label']}: yang dipedulikan tidak ditulis ulang ({type(error).__name__})."
        for person in people:
            person["worry"] = worries.get(person["name"], person["worry"])
        missing = [p["name"] for p in people if p["name"] not in worries]
        return people, (f"Persona {', '.join(missing)}: yang dipedulikan tidak ditulis ulang." if missing else None)

    with ThreadPoolExecutor(max_workers=max(1, len(batches))) as pool:
        results = list(pool.map(one, batches))
    return [p for people, _ in results for p in people], [note for _, note in results if note]


def persona_for_prompt(persona: dict) -> dict:
    """Bagian persona yang dibaca agen saat memutuskan (tanpa angka engine)."""
    return {"umur": persona["age"], "latar": persona["background"], "sifat": persona["traits"],
            "cara_bicara": persona["speech"], "yang_dipedulikan": persona["worry"]}


# Pustaka karakter: watak yang bisa dipakai ulang di skenario lain. Peran, kutipan prompt, dan angka engine tidak
# disimpan, karena semuanya bergantung pada skenario tempat karakter itu dipakai.
CHARACTER_FIELDS = ("name", "age", "background", "traits", "speech", "worry",
                    "stubbornness", "influence", "activity", "leaning")
LEVEL_WORDS = {"rendah": "low", "sedang": "medium", "tinggi": "high"}
LEANING_WORDS = {"jauh lebih menolak": "much_more_oppose", "lebih menolak": "more_oppose", "sesuai peran": "role",
                 "lebih mendukung": "more_support", "jauh lebih mendukung": "much_more_support"}
LEVEL_LINE = re.compile(r"^\s*[-*]?\s*(keteguhan|pengaruh|keaktifan|opini awal)\s*:", re.IGNORECASE)
MARKDOWN_SECTIONS = {"latar": "background", "sifat": "traits", "cara bicara": "speech",
                     "yang dipedulikan": "worry", "condong": "leaning"}


def edited_persona(current: dict, raw, role: dict) -> dict:
    """Persona yang disunting pengguna di layar Cek persona. Kolom yang tidak dikirim atau dikosongkan memakai isi
    lama; level sifat, condong, dan umur di luar pilihan ditolak (bukan diganti diam-diam)."""
    if not isinstance(raw, dict):
        raise ValueError("Isi persona harus berupa objek.")
    merged = dict(current)
    for field in ("background", "speech", "worry"):
        value = raw.get(field)
        if isinstance(value, str) and value.strip():
            merged[field] = value
    traits = raw.get("traits")
    if isinstance(traits, str):
        traits = traits.split(",")
    if isinstance(traits, list) and any(isinstance(t, str) and t.strip() for t in traits):
        merged["traits"] = traits
    for field, options in (("stubbornness", LEVELS), ("influence", LEVELS), ("activity", LEVELS), ("leaning", LEANINGS)):
        if field in raw:
            if raw[field] not in options:
                raise ValueError(f"{field} harus salah satu dari {', '.join(options)}.")
            merged[field] = raw[field]
    if "age" in raw:
        age = raw["age"]
        if type(age) is not int or not AGE_RANGE[0] <= age <= AGE_RANGE[1]:
            raise ValueError(f"Umur harus bilangan bulat {AGE_RANGE[0]}-{AGE_RANGE[1]}.")
        merged["age"] = age
    name = str(raw.get("name", current["name"])).strip()[:NAME_CHARS]
    if not name:
        raise ValueError("Nama tidak boleh kosong.")
    return _clean(merged, role, name, 0, [])


def clean_character(raw) -> tuple[dict, list[str]]:
    """Karakter pustaka yang valid; kolom yang kosong atau di luar pilihan diisi nilai cadangan (dicatat)."""
    if not isinstance(raw, dict):
        raise ValueError("Karakter harus berupa objek.")
    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Nama karakter kosong.")
    corrections = []
    person = _clean(raw, {"role_id": "-", "label": "orang"}, name.strip()[:NAME_CHARS], 0, corrections)
    return {key: person[key] for key in CHARACTER_FIELDS}, corrections


def parse_markdown(text: str) -> dict:
    """Karakter dari file .md berformat sama dengan hasil "Unduh .md" (judul "# Nama, Peran" dan bagian ##).

    Level sifat dibaca dari baris "Keteguhan: tinggi" dan sejenisnya; yang tidak ada memakai nilai cadangan.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("File .md kosong.")
    title = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    if not title:
        raise ValueError('Baris judul "# Nama, Peran" tidak ditemukan.')
    name, _, role = title.group(1).strip().partition(",")
    raw = {"name": name.strip(), "source_role": role.strip()}
    age = re.search(r"umur\s+(\d{1,3})", text, re.IGNORECASE)
    if age:
        raw["age"] = int(age.group(1))
    for section in re.split(r"^##\s+", text, flags=re.MULTILINE)[1:]:
        heading, _, body = section.partition("\n")
        key = MARKDOWN_SECTIONS.get(heading.strip().lower())
        body = body.strip()
        # Baris level ("Keteguhan: tinggi") dibaca terpisah di bawah, bukan bagian isi.
        body = "\n".join(line for line in body.splitlines() if not LEVEL_LINE.match(line)).strip()
        if key is None or not body:
            continue
        if key == "traits":
            raw[key] = [t.strip() for t in re.split(r"[,\n]", body) if t.strip()]
        elif key == "leaning":
            raw[key] = LEANING_WORDS.get(body.lower().strip(" ."), body)
        else:
            raw[key] = " ".join(body.split())
    for field, label in (("stubbornness", "keteguhan"), ("influence", "pengaruh"), ("activity", "keaktifan")):
        found = re.search(label + r"\s*:\s*\**\s*(rendah|sedang|tinggi)", text, re.IGNORECASE)
        if found:
            raw[field] = LEVEL_WORDS[found.group(1).lower()]
    missing = [label for label, key in (("Latar", "background"), ("Sifat", "traits")) if not raw.get(key)]
    if missing:
        raise ValueError("Bagian " + " dan ".join(f"## {m}" for m in missing) + " tidak ada atau kosong.")
    return raw


def cast_persona(character: dict, role: dict) -> dict:
    """Karakter pustaka sebagai persona untuk satu peran; angka engine dihitung ulang oleh validate_personas."""
    return {**{k: character[k] for k in CHARACTER_FIELDS}, "role_id": role["role_id"], "from_prompt": False,
            "prompt_note": "", "from_library": True}
