#!/usr/bin/env bash
# Design checks without exporting anything; CI runs this on every PR and push to main.
#   nix develop .#ci -c ./scripts/check_hardware.sh
# Fails on: any ERC violation, any DRC violation or unconnected item, any
# schematic/PCB parity issue, or a hand-schematic connection that differs from
# scripts/design.py. Reports go to reports/erc.rpt and reports/drc.rpt.
set -euo pipefail
cd "$(dirname "$0")/.."
SCH=hardware/soundboard.kicad_sch
PCB=hardware/soundboard.kicad_pcb
mkdir -p build reports

echo "== ERC"
kicad-cli sch erc --exit-code-violations -o reports/erc.rpt "$SCH"

echo "== DRC + schematic/PCB parity"
kicad-cli pcb drc --schematic-parity --refill-zones --exit-code-violations -o reports/drc.rpt "$PCB"

echo "== Hand schematic vs scripts/design.py"
# gen_schematic also rewrites the project file; check the committed one, not a regenerated copy.
cp hardware/soundboard.kicad_pro build/kicad_pro.committed
python3 scripts/gen_schematic.py >/dev/null
cp build/kicad_pro.committed hardware/soundboard.kicad_pro
kicad-cli sch export netlist --format kicadsexpr -o build/generated.net build/generated/soundboard.kicad_sch >/dev/null
kicad-cli sch export netlist --format kicadsexpr -o build/hand.net "$SCH" >/dev/null
python3 scripts/check_sch_equiv.py build/generated.net build/hand.net

echo "All hardware checks passed."
