"""Membangun semua karakter siap pakai: rig + animasi (Blender), lalu optimasi (gltf-transform).

  python assets/blender/character-rig/build_characters.py [--from 1] [--to 50] [--blender PATH] [--texture-size 512]

Untuk tiap nomor N:
  assets/person/personN/person.glb  ->  person_rigged.glb  ->  frontend/public/models/personN.glb
Butuh: Blender 4.2+ (path lewat --blender atau variabel lingkungan BLENDER) dan Node (npx). Berjalan di Windows dan Mac.

Tekstur diperkecil ke 512 px (WebP) dan geometri dikompres meshopt: 50 karakter berukuran ~30 MB, bukan ~140 MB,
dan memori GPU turun hingga 16x. Naikkan --texture-size jika kamera akan sering memperbesar wajah karakter.
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RIG_SCRIPT = ROOT / "assets" / "blender" / "character-rig" / "rig_character.py"


def find_blender(explicit):
    if explicit:
        return explicit
    if os.environ.get("BLENDER"):
        return os.environ["BLENDER"]
    if platform.system() == "Windows":
        base = Path("C:/Program Files/Blender Foundation")
        versions = sorted(base.glob("Blender *"), reverse=True) if base.exists() else []
        if versions:
            return str(versions[0] / "blender.exe")
    elif platform.system() == "Darwin":
        return "/Applications/Blender.app/Contents/MacOS/Blender"
    return shutil.which("blender") or "blender"


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="first", type=int, default=1)
    ap.add_argument("--to", dest="last", type=int, default=50)
    ap.add_argument("--blender")
    ap.add_argument("--texture-size", type=int, default=512)
    args = ap.parse_args()
    blender = find_blender(args.blender)
    npx = "npx.cmd" if platform.system() == "Windows" else "npx"
    out_dir = ROOT / "frontend" / "public" / "models"
    failed = []
    for n in range(args.first, args.last + 1):
        src = ROOT / "assets" / "person" / f"person{n}" / "person.glb"
        rigged = src.with_name("person_rigged.glb")
        if not src.exists():
            print(f"person{n}: person.glb tidak ada, dilewati")
            failed.append(n)
            continue
        try:
            run([blender, "-b", "--factory-startup", "-noaudio", "--python", str(RIG_SCRIPT), "--", str(src), str(rigged)],
                stdout=subprocess.DEVNULL, cwd=ROOT)
            run([npx, "--yes", "gltf-transform", "optimize", str(rigged), str(out_dir / f"person{n}.glb"),
                 "--texture-compress", "webp", "--texture-size", str(args.texture_size), "--compress", "meshopt"],
                stdout=subprocess.DEVNULL, cwd=ROOT / "frontend")
        except subprocess.CalledProcessError as error:
            print(f"person{n}: GAGAL ({error})")
            failed.append(n)
            continue
        size = (out_dir / f"person{n}.glb").stat().st_size / 1024
        print(f"person{n}: OK ({size:.0f} KB)")
    if failed:
        print("Gagal/dilewati:", failed)
        sys.exit(1)


if __name__ == "__main__":
    main()
