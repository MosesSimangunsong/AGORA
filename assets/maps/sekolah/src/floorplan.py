"""Region lantai sekolah (koordinat Three x,z; utara = -Z). Dipakai polish.py (mesh lantai) dan
make_blueprint.py (gambar blueprint) supaya keduanya selalu sama."""
import json
from pathlib import Path

_m = json.loads((Path(__file__).resolve().parent.parent / "manifest.json").read_text(encoding="utf8"))
W, H = _m["walk"]["halfWidth"], _m["walk"]["halfDepth"]
FIELD = (-7.0, 7.0, -5.0, 6.0)
COURT = (11.0, 23.0, 11.5, 23.0)
PATIO = (12.6, 26.2, -6.2, 8.4)
REGIONS = [
    ("paving", -W, W, -H, H),
    ("grass", -W, -21.6, -H, -7.2),           # barat laut (pohon sudut)
    ("grass", 21.6, W, -H, -12.6),            # timur laut
    ("grass", -W, -12.0, 8.2, 24.6),           # taman barat daya (apotek hidup, pohon)
    ("grass", 26.2, W, -6.6, 24.6),            # tepi timur
    ("grass", -13.0, -6.0, 6.0, 13.0),          # bawah pohon kuadran
    ("grass", 6.0, 13.0, 6.0, 12.6),
    ("grass", -13.0, -6.0, -12.0, -5.0),
    ("tile", -21.6, 21.6, -17.6, -14.6),        # selasar depan kelas
    ("patio", 12.6, 26.2, -6.2, 8.4),           # area makan kantin (decal keramik + medalion zona)
    ("tile", -24.6, -22.0, -6.4, 6.4),          # teras depan ruang guru
    ("redpave", -2.2, 2.2, -14.6, 26.6),         # jalur utama gerbang -> kelas
    ("redpave", -22.0, 12.6, -2.0, 2.0),         # jalur timur-barat
    ("field",) + FIELD,
    ("court",) + COURT,
    ("sidewalk", -W, W, 26.6, 27.3),
    ("asphalt", -W, W, 27.3, H),
]


