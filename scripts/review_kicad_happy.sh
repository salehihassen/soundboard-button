#!/usr/bin/env bash
# Independent design review with kicad-happy (https://github.com/aklofas/kicad-happy),
# pinned to a release commit. Runs its stdlib-only analyzer scripts directly; nothing is
# installed globally and no procurement/API credentials are used.
# Output: reports/kicad-happy/. Treat findings as a second reviewer, not an authority.
set -euo pipefail
cd "$(dirname "$0")/.."
TAG=v3.0.2
SHA=6b9767e19979cdef91631573753b1547efdbeab9
KH=build/tools/kicad-happy
if [ ! -d "$KH/.git" ]; then
  mkdir -p build/tools
  git clone -q --depth 1 --branch "$TAG" https://github.com/aklofas/kicad-happy.git "$KH"
fi
test "$(git -C "$KH" rev-parse HEAD)" = "$SHA" || { echo "kicad-happy commit mismatch" >&2; exit 1; }

S=$KH/skills
OUT=reports/kicad-happy
mkdir -p "$OUT"
J=build/kicad-happy
mkdir -p "$J"

python3 -sE "$S/kicad/scripts/analyze_schematic.py" hardware/soundboard.kicad_sch --output "$J/sch.json"
python3 -sE "$S/kicad/scripts/analyze_pcb.py" hardware/soundboard.kicad_pcb --full --output "$J/pcb.json" --schematic "$J/sch.json"
python3 -sE "$S/kicad/scripts/analyze_gerbers.py" manufacturing/gerbers/ --output "$J/gerbers.json"

python3 -sE "$S/kicad/scripts/analyze_schematic.py" hardware/soundboard.kicad_sch --audience reviewer --text > "$OUT/schematic.txt"
python3 -sE "$S/kicad/scripts/analyze_pcb.py" hardware/soundboard.kicad_pcb --schematic "$J/sch.json" --stage layout --audience reviewer --text > "$OUT/pcb.txt"
python3 -sE "$S/kicad/scripts/cross_analysis.py" -s "$J/sch.json" -p "$J/pcb.json" --stage pre_fab --text > "$OUT/cross.txt"
python3 -sE "$S/kicad/scripts/analyze_gerbers.py" manufacturing/gerbers/ --text > "$OUT/gerbers.txt" 2>&1 || true
python3 -sE "$S/emc/scripts/analyze_emc.py" --schematic "$J/sch.json" --pcb "$J/pcb.json" --text > "$OUT/emc.txt"
python3 -sE "$S/kicad/scripts/analyze_thermal.py" -s "$J/sch.json" -p "$J/pcb.json" --ambient 40 --text > "$OUT/thermal.txt"
echo "kicad-happy $TAG ($SHA) reports in $OUT/"
