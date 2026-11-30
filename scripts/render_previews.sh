#!/usr/bin/env bash
# Review images for a PR: schematic PDF, 2D front/back layout, 3D front/back renders.
#   nix develop .#ci-render -c ./scripts/render_previews.sh [out_dir]   (default build/previews)
set -euo pipefail
cd "$(dirname "$0")/.."
SCH=hardware/soundboard.kicad_sch
PCB=hardware/soundboard.kicad_pcb
OUT=${1:-build/previews}
rm -rf "$OUT"
mkdir -p "$OUT"

kicad-cli sch export pdf -o "$OUT/schematic.pdf" "$SCH" >/dev/null

# 2D layout: copper + silkscreen + outline, board area only. The back view is mirrored
# so it reads as if you flipped the board over.
svg() {  # side layers [extra kicad-cli flags...]
  kicad-cli pcb export svg --mode-single --page-size-mode 2 --exclude-drawing-sheet \
    --layers "$2" "${@:3}" -o "$OUT/layout-$1.svg" "$PCB" >/dev/null
  rsvg-convert --width 1600 --keep-aspect-ratio --background-color white \
    -o "$OUT/layout-$1.png" "$OUT/layout-$1.svg"
  rm "$OUT/layout-$1.svg"
}
svg front F.Cu,F.SilkS,Edge.Cuts
svg back B.Cu,B.SilkS,Edge.Cuts --mirror

# 3D renders with component models (KICAD10_3DMODEL_DIR from the ci-render shell).
for side in top bottom; do
  name=$([ "$side" = top ] && echo front || echo back)
  kicad-cli pcb render --side "$side" --quality basic -w 1600 -h 1200 \
    -o "$OUT/3d-$name.png" "$PCB" >/dev/null
done

ls -la "$OUT"
