#!/usr/bin/env python3
"""Check LCSC stock/price for every orderable part and that each LCSC code maps
to the MPN recorded in scripts/design.py. Uses kicad-happy's LCSC search client
(no credentials). Writes reports/stock.csv. Prices/stock are a dated snapshot,
not a quote.

    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt python3 scripts/check_stock.py
"""

import csv
import datetime
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
import design  # noqa: E402

ROOT = design.ROOT
SEARCH = os.path.join(ROOT, "build/tools/kicad-happy/skills/lcsc/scripts/search_lcsc.py")


def norm(s):
    return "".join(ch for ch in s.upper() if ch.isalnum())


def main():
    rows = {}
    for p in design.PARTS:
        if not p.lcsc:
            continue
        r = rows.setdefault(p.lcsc, {"lcsc": p.lcsc, "mpn": p.mpn, "refs": [], "qty": 0, "dnp_qty": 0})
        r["refs"].append(p.ref)
        if p.dnp:
            r["dnp_qty"] += 1
        else:
            r["qty"] += 1
    today = datetime.date.today().isoformat()
    out = []
    problems = 0
    for code, r in sorted(rows.items()):
        res = subprocess.run([sys.executable, "-sE", SEARCH, code, "--json", "-n", "1"],
                             capture_output=True, text=True, timeout=120)
        try:
            comp = json.loads(res.stdout)["components"][0]
        except (ValueError, KeyError, IndexError):
            comp = {}
        lcsc_mpn = comp.get("mpn", "")
        match = bool(lcsc_mpn) and (norm(r["mpn"]) in norm(lcsc_mpn) or norm(lcsc_mpn) in norm(r["mpn"]))
        stock = comp.get("stock", "")
        status = "ok"
        if not comp:
            status = "LOOKUP FAILED"
        elif not match:
            status = f"MPN MISMATCH (LCSC has {lcsc_mpn})"
        elif not stock:
            status = "OUT OF STOCK"
        if status != "ok":
            problems += 1
        out.append({
            "lcsc": code, "design_mpn": r["mpn"], "lcsc_mpn": lcsc_mpn,
            "manufacturer": comp.get("manufacturer", ""), "refs": " ".join(r["refs"]),
            "qty_per_board": r["qty"], "dnp_qty": r["dnp_qty"], "stock": stock,
            "unit_price_usd_qty5": (comp.get("prices") or [{}])[0].get("price", ""),
            "jlc_basic": comp.get("is_basic", ""), "datasheet": comp.get("datasheet_url", ""),
            "status": status, "checked": today,
        })
        print(f"{code:9s} {r['mpn']:28s} stock={stock!s:>8} {status}", flush=True)
    path = os.path.join(ROOT, "reports", "stock.csv")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    total = sum(float(o["unit_price_usd_qty5"] or 0) * o["qty_per_board"] for o in out)
    print(f"wrote {path}; {problems} problem(s); est. parts cost/board (qty-5 prices) ${total:.2f}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
