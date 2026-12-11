"""Create or refresh a map brief. Run from repository root."""

import json, re, sys, unicodedata
from pathlib import Path

ZONES = dict(center=[0, 0], north=[0, -16], south=[0, 16], east=[20, 0], west=[-20, 0])


def slug(text):
    ascii_name = (
        unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    )
    key = re.sub("[^a-z0-9]+", "-", ascii_name).strip("-")
    if not key or len(key) > 64:
        raise ValueError("Gunakan nama Latin 1–64 karakter")
    return key


def root(theme):
    return Path("assets/maps") / slug(theme)


def save(path, data):
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf8",
    )


def initial(theme):
    hospital = slug(theme) in ("rumah-sakit", "hospital")
    labels = (
        ["Atrium dan informasi", "Pemeriksaan", "Penerimaan", "Ruang tunggu", "Farmasi"]
        if hospital
        else ["Plaza", "Layanan", "Masuk", "Aktivitas", "Istirahat"]
    )
    rows = [
        (
            "structure",
            "partition",
            "low modular privacy wall" if hospital else "low modular partition",
            [4, 0.25, 2.1],
            3500,
            True,
            "north",
            8,
            -18,
        ),
        (
            "hero",
            "counter",
            "hospital reception counter" if hospital else "signature service counter",
            [3, 1, 1.15],
            9000,
            True,
            "south",
            8,
            17,
        ),
        (
            "furniture",
            "bench",
            "waiting room bench",
            [2, 0.7, 0.9],
            3500,
            True,
            "east",
            20,
            7,
        ),
        (
            "detail",
            "planter",
            "floor planter with compact foliage",
            [0.7, 0.7, 1.2],
            1800,
            False,
            "center",
            -6,
            6,
        ),
        (
            "sign",
            "directory",
            "freestanding blank directory sign with stable base",
            [1, 0.45, 1.8],
            1500,
            False,
            "west",
            -20,
            -7,
        ),
    ]
    assets = []
    for category, key, brief, size, tris, required, zone, x, z in rows:
        assets.append(
            dict(
                id=key,
                category=category,
                brief=brief,
                size=size,
                triangles=tris,
                required=required,
                file="raw/" + key + ".glb",
                frontCorrection=0,
                placements=[dict(zone=zone, x=x, z=z, yaw=0)],
            )
        )
    return dict(
        version=1,
        theme=theme,
        units="m",
        style="stylized low-poly miniature diorama, soft bevels, matte ivory, muted teal and warm oak, restrained amber accents",
        walk=dict(halfWidth=30, halfDepth=24),
        clearance=dict(agentRadius=0.55, aisle=4, gap=0.25, spawnSpacing=1.5),
        zones={
            k: dict(center=v, radius=4.6, label=l)
            for (k, v), l in zip(ZONES.items(), labels)
        },
        budgets=dict(triangles=200000, texture=2048, bytes=16000000),
        assets=assets,
    )


def prompts(d, base):
    lines = [
        "# " + d["theme"],
        "Lantai datar dibuat oleh Blender. Unduh satu GLB per jenis aset. Ukuran dalam meter.",
    ]
    seen = set()
    for a in sorted(d["assets"], key=lambda a: a["category"]):
        key = a["id"]
        if (
            not re.fullmatch("[a-z][a-z0-9_-]*", key)
            or key in seen
            or a["file"] != "raw/" + key + ".glb"
        ):
            raise ValueError("ID/path invalid atau ganda: " + key)
        seen.add(key)
        w, depth, h = a["size"]
        lines.extend(
            [
                "## " + a["category"] + " / " + key,
                ("Wajib" if a["required"] else "Opsional")
                + " · "
                + (base / a["file"]).as_posix(),
                "Create one isolated "
                + a["brief"]
                + ". "
                + d["style"]
                + ". Width × depth × height "
                + f"{w} × {depth} × {h} metres. Target at most {a['triangles']} triangles after triangulation. "
                + "Game-ready clean topology, consistent outward normals, clean UV islands, embedded PBR base color, roughness, metallic and tangent normal. Upright neutral pose, front toward glTF +Z, base centered on ground. All parts attached. No floating parts, characters, lettering, backdrop, baked lighting, shadows or extra ground. Export GLB.",
            ]
        )
    return "\n\n".join(lines) + "\n"


def briefs(d, base):
    """Brief modeling per aset untuk skill blender-3d-artist (jalur utama, tanpa Meshy)."""
    runner = ".claude/skills/blender-3d-artist/scripts/run_asset.py"
    lines = [
        "# " + d["theme"] + " : brief modeling Blender",
        "Jalur utama: bangun tiap aset sendiri dengan skill blender-3d-artist (bkit). Satu skrip per jenis "
        "di src/<id>.py dari templates/asset_template.py; META.size = [X lebar, Y kedalaman, Z tinggi] "
        "Blender (= size manifest [x, z, y]); depan -Y Blender (glTF +Z); dasar-tengah di origin. "
        "meshy.md hanya fallback bila pengguna memintanya.",
        "Gaya bersama: " + d["style"] + ".",
    ]
    for a in sorted(d["assets"], key=lambda a: (not a["required"], a["category"], a["id"])):
        w, depth, h = a["size"]
        key = a["id"]
        src = (base / "src" / (key + ".py")).as_posix()
        lines.extend([
            "## " + a["category"] + " / " + key + (" (wajib)" if a["required"] else " (opsional)"),
            f"- Brief: {a['brief']}",
            f"- META: name={key!r}, size=[{w}, {depth}, {h}], tris_budget={a['triangles']}, "
            f"instans={len(a.get('placements', []))}",
            f"- Skrip: {src}",
            f"- Build: blender -b --factory-startup --python-exit-code 1 -P {runner} -- {src} "
            f"--out {(base / 'src' / 'out' / key).as_posix()} --bake 1024 --lod --publish "
            f"{(base / a['file']).as_posix()}",
        ])
    return "\n\n".join(lines) + "\n"


if __name__ == "__main__":
    theme = " ".join(sys.argv[1:])
    base = root(theme)
    (base / "raw").mkdir(parents=True, exist_ok=True)
    path = base / "manifest.json"
    if not path.exists():
        save(path, initial(theme))
    d = json.loads(path.read_text(encoding="utf8"))
    (base / "modeling.md").write_text(briefs(d, base), encoding="utf8")
    (base / "meshy.md").write_text(prompts(d, base), encoding="utf8")  # fallback opsional
    print(path)
