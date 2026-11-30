#!/usr/bin/env python3
"""Write JLCPCB PCBA upload files from the KiCad exports in manufacturing/.

    python3 scripts/export_jlc_pcba.py

Reads manufacturing/soundboard-bom.csv (DNP already excluded) and
manufacturing/soundboard-cpl.csv (kicad-cli pos, mm). Writes, in manufacturing/jlcpcb/:

  soundboard-jlc-bom.csv / -cpl.csv           SMD only. The 3 through-hole JST
                                              connectors (J3/J4/J5) are left out
                                              for hand soldering, which allows
                                              JLC's SMD-only "Economic" assembly.
  soundboard-jlc-bom-tht.csv / -cpl-tht.csv   everything, including J3/J4/J5
                                              (needs "Standard" assembly)

Rotations are KiCad's, unchanged. JLC's placement preview is the check: rotate
any part whose pin 1 / polarity mark doesn't line up there (docs/JLCPCB_ASSEMBLY.md).
Every CPL designator is checked against the BOM, so the upload can't fail on
orphan rows.
"""

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import design  # noqa: E402

ROOT = design.ROOT
MFG = os.path.join(ROOT, "manufacturing")
OUT = os.path.join(MFG, "jlcpcb")
THT = {"J3", "J4", "J5"}  # JST S2B-PH-K-S, through-hole


def main():
    bom = list(csv.DictReader(open(os.path.join(MFG, "soundboard-bom.csv"))))
    cpl = {r["Ref"]: r for r in csv.DictReader(open(os.path.join(MFG, "soundboard-cpl.csv")))}
    os.makedirs(OUT, exist_ok=True)
    for suffix, skip in (("", THT), ("-tht", set())):
        rows, refs = [], []
        for r in bom:
            des = [d for d in r["Designator"].split(",") if d and d not in skip]
            if not des:
                continue
            if not r["LCSC"]:
                sys.exit(f"{r['Designator']}: no LCSC part number")
            rows.append([r["Value"], ",".join(des), r["Footprint"].split(":")[-1], r["LCSC"]])
            refs += des
        missing = [d for d in refs if d not in cpl]
        if missing:
            sys.exit(f"in BOM but not in placement file: {missing}")
        with open(os.path.join(OUT, f"soundboard-jlc-bom{suffix}.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
            w.writerows(rows)
        with open(os.path.join(OUT, f"soundboard-jlc-cpl{suffix}.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
            for d in sorted(refs, key=lambda s: (s.rstrip("0123456789"), int(s[len(s.rstrip("0123456789")):]))):
                p = cpl[d]
                w.writerow([d, f"{float(p['PosX']):.4f}mm", f"{float(p['PosY']):.4f}mm",
                            "Top" if p["Side"] == "top" else "Bottom", f"{float(p['Rot']):g}"])
        print(f"jlcpcb{suffix or ' (SMD only)'}: {len(rows)} BOM lines, {len(refs)} placements")


if __name__ == "__main__":
    main()
