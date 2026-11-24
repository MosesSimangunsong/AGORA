"""Unduh aset CC0 dari Poly Haven (polyhaven.com) yang dipakai generator map.

Hanya memakai pustaka standar Python, jadi jalan di Windows dan Mac:

    python fetch_assets.py                 # unduh semua ke ./work/ph
    python fetch_assets.py --workdir D:\\agora_work
    python fetch_assets.py --only white_stucco wine_barrel_01

File yang sudah ada dilewati. Total sekitar 150 MB. Lisensi aset: CC0.
"""
import argparse
import json
import os
import sys
import urllib.request

API = "https://api.polyhaven.com/files/"
HEADERS = {"User-Agent": "agora-asset-fetch"}

# Tekstur PBR (diffuse + normal + arm) yang dipakai material di core.py
TEXTURES = [
    "cobblestone_floor_04", "gravel_floor", "leafy_grass", "farm_soil", "clay_roof_tiles_02", "roof_slates_03",
    "reed_roof_03", "dark_wood", "stone_wall", "excavated_soil_wall", "weathered_brown_planks", "medieval_wood",
    "white_stucco", "white_stucco_02",
]
# Model yang dipakai penabur properti (scatter.py)
MODELS = [
    "shrub_02", "shrub_03", "grass_medium_01", "dandelion_01", "celandine_01", "periwinkle_plant", "fern_02",
    "tree_stump_01", "painted_wooden_bench", "wicker_basket_01", "wine_barrel_01", "wooden_bucket_01",
    "wooden_bucket_02", "wooden_crate_01", "wooden_crate_02",
]


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=60) as r:
        return json.load(r)


def download(url, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=300) as r, open(dest + ".part", "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    os.replace(dest + ".part", dest)


def safe_rel(path):
    # Jalur relatif dari respons API: tolak yang absolut atau keluar dari folder tujuan.
    norm = os.path.normpath(path)
    if os.path.isabs(norm) or norm.startswith("..") or ":" in norm:
        raise ValueError(f"jalur tidak aman: {path}")
    return norm


def fetch_texture(name, root):
    files = get_json(API + name)
    for kind in ("Diffuse", "nor_gl", "arm"):
        entry = files.get(kind, {}).get("1k", {})
        fmt = "jpg" if "jpg" in entry else "png" if "png" in entry else None
        if fmt:
            download(entry[fmt]["url"], os.path.join(root, "textures", f"{name}_{kind}.{fmt}"))
    print("tekstur ok:", name)


def fetch_model(name, root):
    files = get_json(API + name)
    gltf = files["gltf"]["1k"]["gltf"]
    folder = os.path.join(root, "models", name)
    download(gltf["url"], os.path.join(folder, f"{name}.gltf"))
    for rel, info in gltf.get("include", {}).items():
        download(info["url"], os.path.join(folder, safe_rel(rel)))
    print("model ok:", name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workdir", default=os.environ.get("AGORA_WORKDIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "work"))
    ap.add_argument("--only", nargs="*", help="hanya unduh nama aset ini")
    args = ap.parse_args()
    root = os.path.join(args.workdir, "ph")
    wanted = set(args.only or [])
    for n in TEXTURES:
        if not wanted or n in wanted:
            fetch_texture(n, root)
    for n in MODELS:
        if not wanted or n in wanted:
            fetch_model(n, root)
    print("selesai. folder aset:", root)


if __name__ == "__main__":
    sys.exit(main())
