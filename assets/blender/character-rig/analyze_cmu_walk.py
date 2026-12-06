"""Cari satu siklus langkah terbaik di klip mocap CMU (BVH) dan tulis ke JSON.

  blender -b --factory-startup --python analyze_cmu_walk.py -- <folder_bvh> <keluar.json> [nama1 nama2 ...]

Tanpa nama, semua *.bvh di folder dianalisis. Hasil per klip: t0 (frame awal), length (frame), periode, kecepatan jalan,
perubahan arah selama siklus, dan selisih pose awal-akhir (loop_err). Siklus dengan selisih kecil dan arah lurus
paling cocok dijadikan klip Walk/Stroll (dipilih manual dari tabel ini).
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402

from mocap_cmu import MocapClip, find_cycle  # noqa: E402


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    folder, out = argv[0], argv[1]
    names = argv[2:] or sorted(f[:-4] for f in os.listdir(folder) if f.endswith(".bvh"))
    result = {}
    print(f"{'klip':8} {'frame':>5} {'periode':>7} {'t0':>4} {'L':>4} {'dur':>5} {'m/s':>5} {'arah':>5} {'biaya':>6} {'err_rata':>8} {'err_maks':>8}")
    for nm in names:
        clip = MocapClip(os.path.join(folder, nm + ".bvh"))
        res = find_cycle(clip)
        if res is None:
            print(f"{nm:8} {clip.n:5d}  (terlalu pendek)")
            continue
        res.update(frames=clip.n, fps=clip.fps)
        result[nm] = res
        print(f"{nm:8} {clip.n:5d} {res['period']:7d} {res['t0']:4d} {res['length']:4d} {res['duration']:5.2f} "
              f"{res['speed_mps']:5.2f} {res['dphi_deg']:5.1f} {res['cost']:6.3f} {res['loop_err_mean_deg']:8.1f} {res['loop_err_max_deg']:8.1f}")
    with open(out, "w", encoding="utf8") as f:
        json.dump(result, f, indent=1)
    print("ditulis:", out)


main()
