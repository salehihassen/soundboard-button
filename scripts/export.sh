#!/usr/bin/env bash
# Validate and export fabrication candidate outputs. Run in `nix develop .#hardware`.
# Fails (non-zero) on any ERC/DRC violation, unconnected pad or schematic/PCB parity issue.
set -euo pipefail
cd "$(dirname "$0")/.."
SCH=hardware/soundboard.kicad_sch
PCB=hardware/soundboard.kicad_pcb
OUT=manufacturing
mkdir -p reports "$OUT"

kicad-cli version > reports/kicad-version.txt
kicad-cli sch erc --exit-code-violations -o reports/erc.rpt "$SCH"
kicad-cli pcb drc --schematic-parity --refill-zones --exit-code-violations -o reports/drc.rpt "$PCB"
kicad-python scripts/check_dfm.py "$PCB"

rm -rf "${OUT:?}"/*
mkdir -p "$OUT/gerbers"
kicad-cli pcb export gerbers --check-zones --subtract-soldermask \
  --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
  -o "$OUT/gerbers/" "$PCB" >/dev/null
kicad-cli pcb export drill --format excellon --excellon-separate-th --generate-map --map-format pdf \
  -o "$OUT/gerbers/" "$PCB" >/dev/null
(cd "$OUT/gerbers" && zip -q -r ../soundboard-gerbers.zip .)

# Assembly: CPL (position) + BOM. Rotations are KiCad's; verify against the
# assembler's preview before ordering (JLCPCB rotation offsets differ per part).
kicad-cli pcb export pos --format csv --units mm --side both --exclude-dnp \
  -o "$OUT/soundboard-cpl.csv" "$PCB" >/dev/null
kicad-cli sch export bom --exclude-dnp \
  --fields 'Reference,Value,Footprint,MPN,Manufacturer,LCSC,${QUANTITY},Description' \
  --labels 'Designator,Value,Footprint,MPN,Manufacturer,LCSC,Qty,Description' \
  --group-by 'Value,Footprint,MPN' --ref-range-delimiter '' \
  -o "$OUT/soundboard-bom.csv" "$SCH" >/dev/null
# Full BOM including DNP parts and the DNP column, kept with the design.
kicad-cli sch export bom \
  --fields 'Reference,Value,Footprint,MPN,Manufacturer,LCSC,${QUANTITY},${DNP},Description' \
  --labels 'Refs,Value,Footprint,MPN,Manufacturer,LCSC,Qty,DNP,Description' \
  --group-by 'Value,Footprint,MPN,${DNP}' --ref-range-delimiter '' \
  -o hardware/bom.csv "$SCH" >/dev/null

# JLCPCB assembly (PCBA) upload files: JLC column names, SMD-only and with-THT sets.
python3 scripts/export_jlc_pcba.py

# Documentation / review renders.
kicad-cli sch export pdf -o "$OUT/soundboard-schematic.pdf" "$SCH" >/dev/null
kicad-cli pcb export pdf --mode-separate --cdnp \
  --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.SilkS,B.SilkS,F.Fab,B.Fab,Edge.Cuts \
  -o "$OUT/board-layers/" "$PCB" >/dev/null
kicad-cli pcb export step --subst-models --no-dnp -o "$OUT/soundboard.step" "$PCB" >/dev/null 2>&1 \
  || echo "warning: STEP export failed (3D models)" >&2
for side in top bottom; do
  kicad-cli pcb render --side "$side" --quality basic -w 1600 -h 1200 \
    -o "$OUT/render-$side.png" "$PCB" >/dev/null 2>&1 || echo "warning: render $side failed" >&2
done

cp hardware/STACKUP.md "$OUT/README-STACKUP.md"
(cd "$OUT" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
echo "exported to $OUT/"
