#!/usr/bin/env bash
# Generate the schematic from scripts/design.py (or check the hand-maintained one against it) + unrouted PCB. Run in `nix develop .#hardware`.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build reports
python3 scripts/gen_schematic.py
if [ -f build/generated/soundboard.kicad_sch ]; then
  # Hand-maintained schematic (design.SCHEMATIC_HAND_MAINTAINED): it must match
  # the generated one pin for pin before anything is built from it.
  kicad-cli sch export netlist --format kicadsexpr -o build/generated.net build/generated/soundboard.kicad_sch
  kicad-cli sch export netlist --format kicadsexpr -o build/hand.net hardware/soundboard.kicad_sch
  python3 scripts/check_sch_equiv.py build/generated.net build/hand.net
fi
kicad-cli sch erc --exit-code-violations -o reports/erc.rpt hardware/soundboard.kicad_sch
kicad-cli sch export netlist --format kicadsexpr -o build/soundboard.net hardware/soundboard.kicad_sch
kicad-python scripts/gen_pcb.py
