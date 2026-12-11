#!/usr/bin/env bash
# Pipeline lengkap map sekolah (jalankan dari root repo, Git Bash). Urutan = urutan /map + /build-map.
#   BLENDER=".../blender.exe" bash assets/maps/sekolah/src/run_pipeline.sh
set -euo pipefail
B="${BLENDER:-/c/Program Files/Blender Foundation/Blender 5.3/blender.exe}"
S=assets/maps/sekolah
A=.claude/skills/agora-blender-architect/scripts
LOG="${TMPDIR:-/tmp}/sekolah-pipeline"
mkdir -p "$LOG"

# 1. aset prosedural -> raw/<id>.glb (+ src/raw_summary.json berisi ukuran & tris terukur)
"$B" -b --factory-startup --python-exit-code 1 -P $S/src/export_raw.py -- --no-render > "$LOG/export_raw.log" 2>&1
# 2. rancangan: manifest kurasi, lint semua pelanggaran, check_plan resmi, plan.py (meshy.md/modeling.md), blueprint
python $S/src/make_manifest.py
python $S/src/lint_layout.py
python $A/check_plan.py "sekolah"
python $A/plan.py "sekolah"
python $S/src/make_blueprint.py
# 3. scan raw lalu build resmi (folder run baru)
"$B" -b --factory-startup --python-exit-code 1 -P $A/build.py -- "sekolah" --scan > "$LOG/scan.log" 2>&1
SCAN=$(grep OUTPUT "$LOG/scan.log" | sed 's/OUTPUT //' | tr -d '\r')
cp "$SCAN/inventory.json" "$LOG/inventory-scan.json" && rm -rf "$SCAN"
"$B" -b --factory-startup --python-exit-code 1 -P $A/build.py -- "sekolah" > "$LOG/build.log" 2>&1
RUN=$(grep OUTPUT "$LOG/build.log" | sed 's/OUTPUT //' | tr -d '\r')
cp "$LOG/build.log" "$LOG/scan.log" "$RUN/"
for f in top entry reverse; do cp "$RUN/$f.png" "$RUN/raw-$f.png"; done
# 4. polish tema (lantai, nama kelas, dedupe material, ekspor ulang, render siang)
"$B" -b "$RUN/scene.blend" --factory-startup --python-exit-code 1 -P $S/polish.py -- "$RUN" > "$RUN/polish.log" 2>&1
# 5. QC render tiap raw GLB
"$B" -b --factory-startup --python-exit-code 1 -P $S/src/qc_raw.py -- "$RUN/asset-qc" > "$RUN/qc.log" 2>&1
echo "RUN $RUN"
