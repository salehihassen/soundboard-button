#!/usr/bin/env bash
# Regenerate schematic + unrouted PCB from scripts/design.py. Run in `nix develop .#hardware`.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build reports
python3 scripts/gen_schematic.py
kicad-cli sch erc --exit-code-violations -o reports/erc.rpt hardware/soundboard.kicad_sch
kicad-cli sch export netlist --format kicadsexpr -o build/soundboard.net hardware/soundboard.kicad_sch
kicad-python scripts/gen_pcb.py
