#!/usr/bin/env bash
# Full hardware pipeline: generate -> ERC -> PCB -> autoroute -> DRC/parity -> exports -> review.
# Run inside `nix develop` (or `nix develop .#hardware`). Takes ~4 min (Freerouting).
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ${1:-} == --silkscreen-only && $# == 1 ]]; then
  kicad-python scripts/gen_pcb.py --silkscreen-only
  ./scripts/export.sh
  exit
fi
if (( $# != 0 )); then
  echo "Usage: $0 [--silkscreen-only]" >&2
  exit 2
fi
./scripts/build_hardware.sh
kicad-python scripts/route.py
./scripts/export.sh
./scripts/review_kicad_happy.sh
SSL_CERT_FILE=${SSL_CERT_FILE:-/etc/ssl/certs/ca-certificates.crt} python3 scripts/check_stock.py || \
  echo "WARNING: stock check reported problems (see reports/stock.csv)" >&2
