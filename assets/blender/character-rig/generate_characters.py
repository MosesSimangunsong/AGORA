"""Membuat karakter statis AGORA dengan MPFB (tanpa antarmuka, lewat Blender CLI).

Jalankan (dari folder repo):
  blender -b --factory-startup --python assets/blender/character-rig/generate_characters.py -- <dari> <sampai>
  contoh: ... -- 3 50        (membuat person3 sampai person50)
          ... -- 4,6,9,41    (hanya nomor tertentu)

Syarat: add-on MPFB terpasang dan paket "makehuman_system_assets" (CC0) sudah dipasang di MPFB.
Hasil per karakter: assets/person/personN/person.glb (statis, tanpa rangka). Rangka dan animasi
ditambahkan oleh rig_character.py. Roster (jenis kelamin, usia, pakaian, rambut) ditulis ke
assets/person/roster.json. Semua pilihan acak memakai seed = nomor karakter, jadi hasilnya bisa diulang.
"""

import json
import os
import random
import sys

import addon_utils
import bpy

MPFB = "bl_ext.user_default.mpfb"
OUT_DIR = os.path.join(os.getcwd(), "assets", "person")

# Pakaian per jenis tampilan (kosakata `appearance` di docs/07-3D-VISUALIZATION.md).
OUTFITS = {
    "male": {
        "casual": ["male_casualsuit01", "male_casualsuit02", "male_casualsuit03", "male_casualsuit04", "male_casualsuit05", "male_casualsuit06"],
        "student": ["male_casualsuit02", "male_casualsuit04", "male_casualsuit06"],
        "formal": ["male_elegantsuit01"],
        "worker": ["male_worksuit01"],
        "uniform": ["male_worksuit01"],
    },
    # Pakaian pria muat di badan wanita (overall, kemeja, jaket), jadi dipakai sebagai pakaian unisex.
    # Paket gratis hanya punya 4 pakaian wanita; tanpa ini setengah wanita memakai kaus biru yang sama.
    "female": {
        "casual": ["female_casualsuit01", "female_casualsuit02", "male_casualsuit01", "male_casualsuit03", "male_casualsuit05", "male_casualsuit01"],
        "student": ["female_casualsuit01", "female_casualsuit02", "male_casualsuit02", "male_casualsuit04", "male_casualsuit06"],
        "formal": ["female_elegantsuit01", "male_elegantsuit01"],
        "worker": ["male_worksuit01", "male_casualsuit03"],
        "uniform": ["female_sportsuit01", "male_worksuit01"],
    },
}
SHOES = {"casual": ["shoes02", "shoes03", "shoes04"], "student": ["shoes01", "shoes02", "shoes05"],
         "formal": ["shoes03", "shoes06"], "worker": ["shoes04", "shoes05"], "uniform": ["shoes01", "shoes05"]}
HAIR = {
    "male": ["short01", "short02", "short03", "short04"],
    "female": ["bob01", "bob02", "long01", "ponytail01", "braid01", "short02"],
}
APPEARANCE_WEIGHTS = [("casual", 0.40), ("student", 0.22), ("formal", 0.16), ("worker", 0.12), ("uniform", 0.10)]
# Nilai usia MPFB: 0.5 = 25 tahun, 1.0 = 90 tahun (linear di antaranya); 0.1875 = 11 tahun.
AGE_RANGE = {"casual": (0.47, 0.68), "student": (0.36, 0.45), "formal": (0.55, 0.74), "worker": (0.5, 0.7), "uniform": (0.5, 0.65)}


def pick_weighted(rng, items):
    r = rng.random()
    acc = 0.0
    for name, w in items:
        acc += w
        if r <= acc:
            return name
    return items[-1][0]


def roster_entry(n):
    rng = random.Random(1000 + n)
    gender = "male" if n % 2 == 1 else "female"
    appearance = pick_weighted(rng, APPEARANCE_WEIGHTS)
    age = rng.uniform(*AGE_RANGE[appearance])
    if rng.random() < 0.08:
        age = rng.uniform(0.76, 0.86)  # sesekali lansia
    group = "young" if age < 0.58 else "middleage" if age < 0.74 else "old"
    macro = {
        "gender": 1.0 if gender == "male" else 0.0,
        "age": round(age, 3),
        "muscle": round(rng.uniform(0.3, 0.65), 3),
        "weight": round(rng.uniform(0.35, 0.65), 3),
        "proportions": round(rng.uniform(0.4, 0.6), 3),
        "height": round(rng.uniform(0.35, 0.7) if gender == "male" else rng.uniform(0.3, 0.65), 3),
        "cupsize": 0.5,
        "firmness": 0.5,
        "race": {"asian": 0.9, "caucasian": 0.05, "african": 0.05},
    }
    # Kulit 'old' MakeHuman tampak oranye; lansia memakai kulit paruh baya (bentuk badan tetap menua).
    skin = f"{'middleage' if group == 'old' else group}_asian_{gender}"
    hair = rng.choice(HAIR[gender])
    override = os.environ.get("AGORA_OUTFIT_OVERRIDE")
    outfit = override or rng.choice(OUTFITS[gender][appearance])
    return {
        "id": f"p{n}",
        "number": n,
        "gender": gender,
        "age_group": group,
        "appearance": appearance,
        "outfit": outfit,
        "shoes": rng.choice(SHOES[appearance]),
        "hair": hair,
        "eyebrows": f"eyebrow{rng.randint(1, 12):03d}",
        "eyelashes": f"eyelashes0{rng.randint(1, 4)}",
        "skin": skin,
        "macro": macro,
    }


def human_info(entry):
    from bl_ext.user_default.mpfb.services import HumanService

    info = HumanService._create_default_human_info_dict()  # pylint: disable=protected-access
    info.update({
        "name": entry["id"],
        "phenotype": entry["macro"],
        "skin_mhmat": f"{entry['skin']}/{entry['skin']}.mhmat",
        "skin_material_type": "MAKESKIN",
        "eyes": "low-poly/low-poly.mhclo",
        "eyebrows": f"{entry['eyebrows']}/{entry['eyebrows']}.mhclo",
        "eyelashes": f"{entry['eyelashes']}/{entry['eyelashes']}.mhclo",
        "teeth": "teeth_base/teeth_base.mhclo",
        "tongue": "tongue01/tongue01.mhclo",
        "hair": f"{entry['hair']}/{entry['hair']}.mhclo",
        "clothes": [f"{entry['outfit']}/{entry['outfit']}.mhclo", f"{entry['shoes']}/{entry['shoes']}.mhclo"],
    })
    return info


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.armatures):
        for item in list(coll):
            if item.users == 0:
                coll.remove(item)


def build_and_export(entry, out_path):
    from bl_ext.user_default.mpfb.services import ExportService, HumanService, ObjectService, TargetService

    settings = HumanService.get_default_deserialization_settings()
    settings.update({"subdiv_levels": 0, "override_rig": "NONE"})
    basemesh = HumanService.deserialize_from_dict(human_info(entry), settings)
    TargetService.bake_targets(basemesh)
    ExportService.bake_modifiers_remove_helpers(basemesh, bake_masks=True, bake_subdiv=False, remove_helpers=True, also_proxy=True)

    bpy.ops.object.select_all(action="DESELECT")
    objs = [basemesh] + [c for c in basemesh.children_recursive if c.type == "MESH"]
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = basemesh
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=out_path, export_format="GLB", export_yup=True, use_selection=True,
        export_animations=False, export_morph=False, export_image_format="WEBP", export_apply=True,
    )
    return [o.name for o in objs]


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    # Dua angka = rentang (3 50); satu argumen berkoma = daftar nomor (4,6,8).
    numbers = [int(x) for x in args[0].split(",")] if "," in args[0] else list(range(int(args[0]), int(args[1]) + 1))
    addon_utils.enable(MPFB, default_set=True, persistent=False)
    roster_path = os.path.join(OUT_DIR, "roster.json")
    roster = json.load(open(roster_path, encoding="utf-8")) if os.path.exists(roster_path) else {}
    for n in numbers:
        clear_scene()
        entry = roster_entry(n)
        out = os.path.join(OUT_DIR, f"person{n}", "person.glb")
        try:
            names = build_and_export(entry, out)
        except Exception as error:  # noqa: BLE001 - satu karakter gagal tidak boleh menghentikan yang lain
            print(f"GAGAL person{n}: {error!r}")
            continue
        entry["meshes"] = names
        roster[str(n)] = entry
        print(f"OK person{n}: {entry['gender']} {entry['age_group']} {entry['appearance']} {entry['outfit']} {entry['hair']} -> {len(names)} mesh")
        json.dump(roster, open(roster_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


main()
