#!/usr/bin/env python3
"""Check two KiCad netlists are electrically identical, ignoring where anything is drawn.

    python3 scripts/check_sch_equiv.py before.net after.net

Compares every component (value, footprint, fields, DNP/BOM flags) and every net
as a set of (ref, pin) nodes. Moving or rewiring symbols without changing what
connects to what passes; a swapped pin, renamed net or changed part fails.
Exit 0 = identical, 1 = differences (listed).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from sexpr import find, find_all, parse  # noqa: E402


def load(path):
    t = parse(open(path).read())[0]
    comps = {}
    for c in find_all(find(t, "components"), "comp"):
        fields = {}
        fl = find(c, "fields")
        if fl:
            for f in find_all(fl, "field"):
                fields[find(f, "name")[1]] = f[2] if len(f) > 2 and not isinstance(f[2], list) else ""
        props = {find(p, "name")[1] for p in find_all(c, "property")}
        comps[find(c, "ref")[1]] = (find(c, "value")[1], find(c, "footprint")[1], tuple(sorted(fields.items())),
                                    "dnp" in props, "exclude_from_bom" in props)
    nets = {find(n, "name")[1]: frozenset((find(x, "ref")[1], find(x, "pin")[1]) for x in find_all(n, "node"))
            for n in find_all(find(t, "nets"), "net")}
    return comps, nets


def main():
    a_c, a_n = load(sys.argv[1])
    b_c, b_n = load(sys.argv[2])
    diffs = []
    for r in sorted(set(a_c) | set(b_c)):
        if a_c.get(r) != b_c.get(r):
            diffs.append(f"component {r}:\n  {a_c.get(r)}\n  {b_c.get(r)}")
    if set(a_n) != set(b_n) or any(a_n[k] != b_n[k] for k in a_n if k in b_n):
        for k in sorted(set(a_n) | set(b_n)):
            if a_n.get(k) != b_n.get(k):
                gone = sorted(a_n.get(k, frozenset()) - b_n.get(k, frozenset()))
                new = sorted(b_n.get(k, frozenset()) - a_n.get(k, frozenset()))
                diffs.append(f"net {k}: removed {gone} added {new}")
    for d in diffs:
        print("DIFF", d)
    print(f"{len(b_c)} components, {len(b_n)} nets: "
          + ("electrically identical" if not diffs else f"{len(diffs)} difference(s)"))
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main())
