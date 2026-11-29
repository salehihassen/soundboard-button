#!/usr/bin/env python3
"""Generate hardware/soundboard.kicad_sch from scripts/design.py.

Symbols are copied verbatim from the pinned KiCad 10 stock libraries
($KICAD10_SYMBOL_DIR) so pin numbers/names are never hand-typed. Every pin is
connected with a short wire stub ending in a power symbol, a net label, or a
no-connect marker, so connectivity is explicit and reviewable.

The generated schematic is a checked-in artifact: edit design.py and rerun
`scripts/build_hardware.sh`; do not hand-edit the .kicad_sch.
"""

import json
import math
import os
import sys
import uuid as uuidlib

sys.path.insert(0, os.path.dirname(__file__))
import design  # noqa: E402
from sexpr import Q, dumps, find, find_all, parse  # noqa: E402

SYMDIR = os.environ.get("KICAD10_SYMBOL_DIR")
if not SYMDIR:
    sys.exit("KICAD10_SYMBOL_DIR not set (run inside `nix develop .#hardware`)")

HAND_SCH = os.path.join(design.ROOT, "hardware", "soundboard.kicad_sch")
# With a hand-maintained schematic, the generated one is only a reference for
# scripts/check_sch_equiv.py and must never overwrite the hand layout.
OUT = (os.path.join(design.ROOT, "build", "generated", "soundboard.kicad_sch")
       if design.SCHEMATIC_HAND_MAINTAINED else HAND_SCH)
PROJECT = "soundboard"
STUB = 2.54

# Deterministic UUIDs so regeneration produces stable diffs.
_NS = uuidlib.UUID("6d1f6a3e-0b7e-4f39-9a51-5b0a9c3e2a10")


def uid(*key):
    return Q(str(uuidlib.uuid5(_NS, "/".join(str(k) for k in key))))


ROOT_UUID = uid("root")

_libcache = {}


def load_lib(lib):
    if lib not in _libcache:
        tree = parse(open(os.path.join(SYMDIR, lib + ".kicad_sym")).read())[0]
        _libcache[lib] = {s[1]: s for s in find_all(tree, "symbol")}
    return _libcache[lib]


def flat_symbol(lib_id):
    """Return the library symbol with `extends` resolved, renamed to lib_id."""
    lib, name = lib_id.split(":")
    syms = load_lib(lib)
    sym = syms[name]
    ext = find(sym, "extends")
    if ext:
        parent = syms[ext[1]]
        child_props = {p[1]: p for p in find_all(sym, "property")}
        body = []
        for c in parent[2:]:
            if isinstance(c, list) and c[0] == "property" and c[1] in child_props:
                body.append(child_props.pop(c[1]))
            elif isinstance(c, list) and c[0] == "symbol":
                sub = list(c)
                sub[1] = Q(sub[1].replace(ext[1], name, 1))
                body.append(sub)
            else:
                body.append(c)
        # Child-only properties (e.g. ki_fp_filters overrides).
        insert_at = max(i for i, c in enumerate(body) if isinstance(c, list) and c[0] == "property") + 1
        for p in child_props.values():
            body.insert(insert_at, p)
        sym = ["symbol", Q(name)] + body
    sym = list(sym)
    sym[1] = Q(lib_id)
    return sym


def symbol_pins(sym):
    """pin number -> (x, y, angle) in library coordinates (y up)."""
    pins = {}

    def walk(node):
        for c in node:
            if isinstance(c, list) and c and c[0] == "symbol":
                walk(c)
            elif isinstance(c, list) and c and c[0] == "pin":
                at = find(c, "at")
                num = find(c, "number")[1]
                pins.setdefault(str(num), (float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0))
    walk(sym)
    return pins


def symbol_bbox(pins):
    if not pins:
        return (-2.54, -2.54, 2.54, 2.54)
    xs = [p[0] for p in pins.values()]
    ys = [p[1] for p in pins.values()]
    return min(xs), min(ys), max(xs), max(ys)


def rot(x, y, deg):
    r = math.radians(deg)
    return x * math.cos(r) - y * math.sin(r), x * math.sin(r) + y * math.cos(r)


def snap(v):
    return round(v / 1.27) * 1.27


def pin_geometry(part_at, pin):
    """Schematic endpoint and outward unit vector (schematic coords, y down)."""
    X, Y, r = part_at
    px, py, pa = pin
    rx, ry = rot(px, py, r)
    end = (snap(X + rx), snap(Y - ry))
    ox, oy = rot(math.cos(math.radians(pa + 180)), math.sin(math.radians(pa + 180)), r)
    return end, (round(ox), round(-oy))


def fmt(v):
    return float(round(v, 4))


def effects(size=1.27, justify=None, hide=False, bold=False):
    e = ["effects", ["font", ["size", size, size]] + ([["bold", "yes"]] if bold else [])]
    if justify:
        e.append(["justify"] + justify)
    if hide:
        e.append(["hide", "yes"])
    return e


def prop(name, value, x, y, angle=0, hide=False, justify=None, size=1.27):
    return ["property", Q(name), Q(str(value)), ["at", fmt(x), fmt(y), angle],
            effects(size=size, justify=justify, hide=hide)]


def instance_block(ref, unit=1):
    return ["instances", ["project", Q(PROJECT), ["path", Q("/" + ROOT_UUID), ["reference", Q(ref)], ["unit", unit]]]]


power_counter = [0]


def power_symbol(lib_id, net, pos, out_dir):
    """Place a power port so its graphic points away from the pin."""
    power_counter[0] += 1
    ref = f"#PWR{power_counter[0]:03d}"
    is_gnd = net == "GND"
    # GND graphic hangs downward by default; supply symbols point upward.
    default = (0, 1) if is_gnd else (0, -1)
    angle_of = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}
    a = (angle_of[out_dir] - angle_of[default]) % 360
    x, y = pos
    dist = 5.08 if is_gnd else 3.81
    lx, ly = x + out_dir[0] * dist, y + out_dir[1] * dist
    return ["symbol", ["lib_id", Q(lib_id)], ["at", fmt(x), fmt(y), a], ["unit", 1],
            ["exclude_from_sim", "no"], ["in_bom", "no"], ["on_board", "yes"], ["dnp", "no"],
            ["uuid", uid("pwr", ref)],
            prop("Reference", ref, x, y, hide=True),
            prop("Value", net, lx, ly),
            prop("Footprint", "", x, y, hide=True),
            prop("Datasheet", "", x, y, hide=True),
            ["pin", Q("1"), ["uuid", uid("pwrpin", ref)]],
            instance_block(ref)]


def label(net, pos, out_dir):
    angle = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[out_dir]
    just = ["left", "bottom"] if angle in (0, 90) else ["right", "bottom"]
    return ["label", Q(net), ["at", fmt(pos[0]), fmt(pos[1]), angle],
            effects(justify=just), ["uuid", uid("label", net, pos)]]


def wire(a, b):
    return ["wire", ["pts", ["xy", fmt(a[0]), fmt(a[1])], ["xy", fmt(b[0]), fmt(b[1])]],
            ["stroke", ["width", 0], ["type", "default"]], ["uuid", uid("wire", a, b)]]


def main():
    lib_symbols = {}
    items = []
    used_endpoints = {}
    pin_power_port = {}
    pin_pos = {}

    needed = {p.lib_id for p in design.PARTS} | set(design.POWER_SYMBOLS.values()) | {"power:PWR_FLAG"}
    for lid in sorted(needed):
        lib_symbols[lid] = flat_symbol(lid)

    for part in design.PARTS:
        sym = lib_symbols[part.lib_id]
        pins = symbol_pins(sym)
        missing = set(part.pins) - set(pins)
        if missing:
            sys.exit(f"{part.ref}: pins {missing} not in symbol {part.lib_id}")
        unassigned = [n for n in pins if n not in part.pins and part.lib_id != "Mechanical:MountingHole"]
        if unassigned:
            sys.exit(f"{part.ref}: symbol pins {unassigned} have no net (use design.NC)")

        X, Y, r = part.at
        x0, y0, x1, y1 = symbol_bbox(pins)
        # Reference above, value below the body (in schematic coordinates).
        top = Y - max(y1, 2.54) - 1.27
        bot = Y - min(y0, -2.54) + 1.27
        if r in (90, 270):
            top, bot = Y - max(x1, 2.54) - 1.27, Y + max(x1, 2.54) + 1.27
        lcsc = part.lcsc
        props = [
            prop("Reference", part.ref, X, top),
            prop("Value", part.value, X, bot),
            prop("Footprint", part.footprint, X, Y, hide=True),
            prop("Datasheet", part.datasheet or "~", X, Y, hide=True),
            prop("Description", part.description, X, Y, hide=True),
            prop("MPN", part.mpn, X, Y, hide=True),
            prop("Manufacturer", part.manufacturer, X, Y, hide=True),
            prop("LCSC", lcsc, X, Y, hide=True),
        ]
        in_bom = "no" if part.extra.get("Exclude from BOM") else "yes"
        node = ["symbol", ["lib_id", Q(part.lib_id)], ["at", fmt(X), fmt(Y), r], ["unit", 1],
                ["exclude_from_sim", "no"], ["in_bom", in_bom], ["on_board", "yes"],
                ["dnp", "yes" if part.dnp else "no"], ["uuid", uid("sym", part.ref)]] + props
        for num in sorted(pins):
            node.append(["pin", Q(num), ["uuid", uid("pin", part.ref, num)]])
        node.append(instance_block(part.ref))
        items.append(node)

        # Stacked pins (same endpoint, e.g. module GND 1/40/41) get one stub.
        done = set()
        for num, net in part.pins.items():
            end, d = pin_geometry(part.at, pins[num])
            if end in done:
                continue
            done.add(end)
            if end in used_endpoints and used_endpoints[end] != (part.ref, net):
                sys.exit(f"{part.ref}.{num} endpoint {end} collides with {used_endpoints[end]}")
            used_endpoints[end] = (part.ref, net)
            if net == design.NC:
                if sym and find_pin_type(sym, num) == "no_connect":
                    continue
                items.append(["no_connect", ["at", fmt(end[0]), fmt(end[1])], ["uuid", uid("nc", part.ref, num)]])
                continue
            tip = (snap(end[0] + d[0] * STUB), snap(end[1] + d[1] * STUB))
            items.append(wire(end, tip))
            if net in design.POWER_SYMBOLS:
                items.append(power_symbol(design.POWER_SYMBOLS[net], net, tip, d))
                pin_power_port[(part.ref, num)] = f"#PWR{power_counter[0]:03d}"
            else:
                items.append(label(net, tip, d))
            pin_pos[(part.ref, num)] = end

    # PWR_FLAGs in a row at the top-left.
    for i, net in enumerate(design.PWR_FLAGS):
        x, y = 134.62 + 12.7 * i, 254.0
        ref = f"#FLG{i+1:02d}"
        items.append(["symbol", ["lib_id", Q("power:PWR_FLAG")], ["at", fmt(x), fmt(y), 0], ["unit", 1],
                      ["exclude_from_sim", "no"], ["in_bom", "no"], ["on_board", "yes"], ["dnp", "no"],
                      ["uuid", uid("flag", ref)],
                      prop("Reference", ref, x, y, hide=True), prop("Value", "PWR_FLAG", x, y - 3.81),
                      prop("Footprint", "", x, y, hide=True), prop("Datasheet", "~", x, y, hide=True),
                      ["pin", Q("1"), ["uuid", uid("flagpin", ref)]], instance_block(ref)])
        tip = (x, y + STUB)
        items.append(wire((x, y), tip))
        if net in design.POWER_SYMBOLS:
            items.append(power_symbol(design.POWER_SYMBOLS[net], net, tip, (0, 1)))
        else:
            items.append(label(net, tip, (0, 1)))

    for title, x1, y1, x2, y2 in design.BLOCKS:
        items.append(["rectangle", ["start", fmt(x1), fmt(y1)], ["end", fmt(x2), fmt(y2)],
                      ["stroke", ["width", 0.254], ["type", "dash"]], ["fill", ["type", "none"]],
                      ["uuid", uid("rect", title)]])
        items.append(["text", Q(title), ["exclude_from_sim", "no"], ["at", fmt(x1 + 1.27), fmt(y1 + 3.81), 0],
                      effects(size=2.0, justify=["left"], bold=True), ["uuid", uid("text", title)]])

    notes = ("Generated by scripts/gen_schematic.py from scripts/design.py - do not hand edit.\\n"
             "Pin map: hardware/pinmap.json. Notes: hardware/SPEC.md")
    items.append(["text", Q(notes.replace("\\n", "\n")), ["exclude_from_sim", "no"], ["at", 205.74, 22.86, 0],
                  effects(size=1.5, justify=["left"]), ["uuid", uid("text", "notes")]])

    sch = ["kicad_sch", ["version", 20250114], ["generator", Q("eeschema")], ["generator_version", Q("10.0")],
           ["uuid", ROOT_UUID], ["paper", Q("A2")],
           ["title_block", ["title", Q("Soundboard Button Rev C")], ["date", Q("2026-11-29")],
            ["rev", Q("C")], ["comment", 1, Q("ESP32-S3 + MAX98357A + microSD, USB-C powered")],
            ["comment", 2, Q("NOT bench validated - see reports/STATUS.md")]],
           ["lib_symbols"] + [lib_symbols[k] for k in sorted(lib_symbols)]] + items + \
          [["sheet_instances", ["path", Q("/"), ["page", Q("1")]]], ["embedded_fonts", "no"]]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        f.write(dumps(sch) + "\n")
    write_project(pin_power_port, pin_pos)
    print(f"wrote {OUT}: {len(design.PARTS)} parts")


def write_project(pin_power_port, pin_pos):
    """Write soundboard.kicad_pro: ERC waivers plus board rules from design_rules.json."""
    path = "/" + ROOT_UUID
    exclusions = []
    for ref, num, code, why in design.ERC_WAIVERS:
        port = pin_power_port[(ref, num)]
        x, y = pin_pos[(ref, num)]
        key = "|".join([code, str(round(x * 10000)), str(round(y * 10000)),
                        uid("pin", ref, num), uid("pwrpin", port), path, path, path])
        exclusions.append([key, why])
    rules = json.load(open(os.path.join(design.ROOT, "hardware", "design_rules.json")))
    pro = {
        "meta": {"filename": "soundboard.kicad_pro", "version": 3},
        "erc": {"erc_exclusions": exclusions},
        "board": rules["board"],
        "net_settings": rules["net_settings"],
        "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []},
        "text_variables": {},
    }
    hand_pro = os.path.join(design.ROOT, "hardware", "soundboard.kicad_pro")
    if design.SCHEMATIC_HAND_MAINTAINED and os.path.exists(hand_pro):
        # ERC waivers are keyed by schematic position, so keep the ones KiCad
        # maintains for the hand layout instead of the generated coordinates.
        pro["erc"] = json.load(open(hand_pro)).get("erc", pro["erc"])
    for dest in ("hardware", "build"):
        os.makedirs(os.path.join(design.ROOT, dest), exist_ok=True)
        with open(os.path.join(design.ROOT, dest, "soundboard.kicad_pro"), "w") as f:
            json.dump(pro, f, indent=2)
            f.write("\n")


def find_pin_type(sym, num):
    def walk(node):
        for c in node:
            if isinstance(c, list) and c and c[0] == "symbol":
                t = walk(c)
                if t:
                    return t
            elif isinstance(c, list) and c and c[0] == "pin" and str(find(c, "number")[1]) == num:
                return c[1]
        return None
    return walk(sym)


if __name__ == "__main__":
    main()
