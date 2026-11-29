#!/usr/bin/env bash
# Design checks without exporting anything; CI runs this on every PR and push to main.
#   nix develop .#ci -c ./scripts/check_hardware.sh
# Fails on: any ERC violation, any DRC violation or unconnected item, any
# schematic/PCB parity issue, a DFM error (scripts/check_dfm.py: via in pad,
# pads of different parts < 0.15 mm apart), or a hand-schematic connection that
# differs from scripts/design.py. Reports go to reports/erc.rpt and reports/drc.rpt.
set -euo pipefail
cd "$(dirname "$0")/.."
SCH=hardware/soundboard.kicad_sch
PCB=hardware/soundboard.kicad_pcb
mkdir -p build reports

# Private KiCad config with the stock library tables. A fresh machine (e.g. a CI runner)
# has no global sym/fp-lib-table, and ERC then flags every symbol as "library not
# configured". This also keeps the result independent of your own KiCad settings.
KICAD_CONFIG_HOME="$PWD/build/kicad-config"
export KICAD_CONFIG_HOME
cfg="$KICAD_CONFIG_HOME/$(kicad-cli version | cut -d. -f1,2)"
mkdir -p "$cfg"
# install -m 644: the Nix store copies are read-only, so a plain cp fails on a rerun.
install -m 644 "$(dirname "$KICAD10_SYMBOL_DIR")/template/sym-lib-table" "$cfg/sym-lib-table"
install -m 644 "$(dirname "$KICAD10_FOOTPRINT_DIR")/template/fp-lib-table" "$cfg/fp-lib-table"

echo "== ERC"
kicad-cli sch erc --exit-code-violations -o reports/erc.rpt "$SCH"

echo "== DRC + schematic/PCB parity"
kicad-cli pcb drc --schematic-parity --refill-zones --exit-code-violations -o reports/drc.rpt "$PCB"

echo "== Fab DFM (via-in-pad, pad spacing; JLCPCB DFM thresholds)"
python3 scripts/check_dfm.py "$PCB"

echo "== Hand schematic vs scripts/design.py"
# gen_schematic also rewrites the project file; check the committed one, not a regenerated copy.
cp hardware/soundboard.kicad_pro build/kicad_pro.committed
python3 scripts/gen_schematic.py >/dev/null
cp build/kicad_pro.committed hardware/soundboard.kicad_pro
kicad-cli sch export netlist --format kicadsexpr -o build/generated.net build/generated/soundboard.kicad_sch >/dev/null
kicad-cli sch export netlist --format kicadsexpr -o build/hand.net "$SCH" >/dev/null
python3 scripts/check_sch_equiv.py build/generated.net build/hand.net

echo "All hardware checks passed."
