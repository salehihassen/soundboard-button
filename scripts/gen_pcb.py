#!/usr/bin/env python3
"""Build hardware/soundboard.kicad_pcb from the schematic netlist.

Run with `kicad-python` (pcbnew bindings). Steps:
  1. read build/soundboard.net (exported from the schematic by kicad-cli)
  2. load stock footprints, assign schematic links, fields and nets
  3. deterministic placement (PLACEMENT below), board outline, mounting holes
  4. stackup: F.Cu signal, In1.Cu GND plane, In2.Cu +3V3 plane, B.Cu signal + GND pour
  5. a few hand-placed fixed tracks (FIXED_TRACKS) that the autorouter keeps
  6. save; routing of remaining nets is done by scripts/route.sh (Freerouting)

The PCB is a generated artifact; change placement here, never by hand-editing
the board, or record the deviation in reports/DECISIONS.md.
"""

import argparse
import os
import sys
import tempfile

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
import design  # noqa: E402
from sexpr import find, find_all, parse  # noqa: E402

ROOT = design.ROOT
FPDIR = os.environ["KICAD10_FOOTPRINT_DIR"]
NETLIST = os.path.join(ROOT, "build", "soundboard.net")
OUT = os.path.join(ROOT, "hardware", "soundboard.kicad_pcb")

# Board: 80 x 60 mm, origin at (100, 100) mm.
X0, Y0, W, H = 100.0, 100.0, 80.0, 60.0
CORNER_R = 2.0
BOARD_REVISION = "D"

# ref: (x, y, rotation_deg, side)  side: "F" or "B"
PLACEMENT = {
    # MCU: antenna on top edge, Espressif keepout lies outside/above the board
    "U1": (140.0, 113.3, 0, "F"),
    "C9": (127.0, 109.0, 90, "F"), "C8": (124.5, 109.0, 90, "F"),
    "R6": (126.5, 117.0, 0, "F"), "C10": (126.5, 119.0, 0, "F"),
    "R7": (126.5, 121.0, 0, "F"),
    "SW2": (123.0, 130.0, 0, "F"), "SW3": (123.0, 135.5, 0, "F"),

    # USB-C on left edge, protection next to it
    # Shell front 0.65 mm past the edge so plug overmolds clear the FR-4 (review F-04).
    "J1": (103.0, 121.0, 270, "F"),
    "U5": (113.0, 124.0, 0, "F"),
    "D1": (111.5, 114.0, 0, "F"),
    "F1": (117.0, 117.0, 90, "F"),
    "C19": (111.2, 117.5, 90, "F"),
    "R1": (111.0, 131.5, 0, "F"), "R2": (111.0, 133.5, 0, "F"),
    "R3": (115.5, 131.5, 0, "F"), "R4": (115.5, 133.5, 0, "F"),

    # 3.3 V LDO, bottom-left (Rev C). Pins face the left edge, the tab (VOUT) faces right
    # and is stitched to the In2 +3V3 plane for heat. C4 (C5 DNP) above the tab; C1/C2
    # ~1 cm from VIN, which is fine for an LDO (only COUT sets loop stability).
    "U3": (111.5, 146.0, 0, "F"),
    "C1": (118.8, 149.8, 0, "F"), "C2": (118.8, 152.0, 0, "F"),
    "C4": (117.0, 143.4, 90, "F"), "C5": (119.4, 143.4, 90, "F"),

    # Amp rail switch
    "U4": (147.0, 137.0, 0, "F"),
    "C7": (142.5, 137.0, 90, "F"), "C6": (147.0, 133.0, 0, "F"),
    "R5": (142.5, 141.5, 0, "F"), "R22": (147.0, 141.0, 0, "F"),

    # Amplifier + speaker, bottom-right
    "U2": (160.0, 145.0, 0, "F"),
    # C14 100 nF directly under VDD pins 7/8 (fixed fan-out below), C13 10 uF beside it.
    "C14": (160.5, 149.3, 270, "F"), "C13": (162.4, 149.6, 270, "F"),
    "C15": (156.0, 145.6, 90, "F"),  # 47 uF bulk, fixed 0.6 mm feed into the U2 VDD bar
    "R15": (155.5, 149.5, 0, "F"), "R16": (155.5, 151.5, 0, "F"),
    "R17": (164.5, 137.0, 0, "F"), "R18": (164.5, 139.0, 0, "F"),
    "FB1": (166.0, 143.5, 90, "F"), "FB2": (169.0, 143.5, 90, "F"),
    "C16": (172.0, 143.5, 90, "F"), "C17": (175.0, 143.5, 90, "F"),
    "J3": (166.0, 151.0, 0, "F"),

    # microSD, right edge
    "J2": (170.5, 117.0, 90, "F"),
    "U6": (160.5, 128.5, 0, "F"),
    "R8": (156.0, 128.5, 0, "F"),
    "R9": (153.0, 132.0, 90, "F"), "R10": (151.0, 132.0, 90, "F"),
    "R11": (155.0, 132.0, 90, "F"), "R12": (157.0, 135.0, 90, "F"),
    "R13": (159.0, 135.0, 90, "F"), "R14": (161.0, 135.0, 90, "F"),
    "C12": (159.1, 117.6, 90, "F"), "C11": (156.8, 117.6, 90, "F"),

    # Button / LED, bottom-middle
    "J4": (128.0, 151.0, 0, "F"),
    "D3": (134.5, 150.0, 90, "F"),
    "R19": (134.5, 145.0, 0, "F"), "R20": (138.0, 141.5, 90, "F"),
    "C18": (138.0, 145.5, 90, "F"),
    "SW1": (139.5, 154.5, 180, "F"),  # 180 deg: pin 2 pads on the BUTTON copper (see design.py)
    "R21": (129.5, 141.0, 0, "F"), "D2": (129.5, 143.5, 0, "F"),

    # Arcade button lamp, between SW1 and the amplifier; J5 beside J4/SW1 on the bottom edge
    "J5": (148.0, 151.0, 0, "F"),
    "R23": (142.6, 143.8, 0, "F"), "R24": (142.6, 145.4, 0, "F"),
    "Q1": (146.8, 144.4, 0, "F"),
    "D4": (150.0, 146.5, 0, "F"),  # >= 3 mm from J5's through-hole pins (JLCDFM THT-to-SMD)
    # Supply-select links 3 mm apart and labelled, so a bridge can't short +5V to +3V3 (F-05).
    "R25": (141.9, 147.6, 0, "F"), "R26": (141.9, 150.6, 0, "F"),
    "F2": (144.4, 152.2, 90, "F"), "R27": (144.4, 155.8, 90, "F"),

    # Mounting holes
    "H1": (104.0, 104.0, 0, "F"), "H2": (176.0, 104.0, 0, "F"),
    "H3": (104.0, 156.0, 0, "F"), "H4": (176.0, 156.0, 0, "F"),
}

# Short silkscreen names for the test pads.
TP_LABELS = {"VBUS": "VBUS", "+5V": "5V", "+3V3": "3V3", "GND": "GND", "EN": "EN", "BOOT": "BOOT",
             "SD_CS": "CS", "I2S_BCLK": "BCK", "I2S_LRCLK": "LRC", "I2S_DOUT": "DIN",
             "U0TXD": "TX", "U0RXD": "RX", "+5V_AMP": "5VA"}

# Test points on the front (owner preference): a 5 x 3 grid in the open area under
# the ESP32 module, between SW2/SW3 and the amp load switch.
TP_X0, TP_Y0, TP_DX, TP_DY, TP_COLS = 127.5, 129.8, 3.0, 3.4, 5
for i, (ref, _net) in enumerate(design.TESTPOINTS):
    PLACEMENT[ref] = (TP_X0 + TP_DX * (i % TP_COLS), TP_Y0 + TP_DY * (i // TP_COLS), 0, "F")


# Reference centers relative to their footprint anchor (dx, dy in mm, text angle
# in board coordinates). These positions were checked on the routed board so
# dense groups stay legible and align with the part they identify.
SILK_REFERENCE_PLACEMENT = {
    "C1": (0, -1.425, 0), "C2": (0, 1.35, 0),
    "C4": (-1.875, 0, 0), "C5": (1.575, 0, 90),
    "C6": (0, -1.2, 0), "C7": (0, -1.9, 0),
    "C8": (-1.425, 0, 90), "C9": (1.35, 0, 90),
    "C10": (2.05, 0, 90), "C11": (0, 2.25, 0),
    "C12": (0, -1.9, 0), "C13": (0, -2.1, 0),
    "C14": (0, 2.05, 0), "C15": (-1.6, 0, 90),
    "C16": (1.35, 0, 90), "C17": (1.35, 0, 90),
    "C18": (-1.2, 0, 90), "C19": (-1.2, 0, 90),
    "D1": (0, -1.7, 0), "D2": (0, 1.5, 0),
    "D3": (-1.65, 0, 90), "D4": (0, -1.7, 0),
    "F1": (-1.6, 0, 90), "F2": (0, -2.1, 0),
    "FB1": (0, 2.25, 0), "FB2": (0, 2.25, 0),
    "H1": (0, 4.2, 0), "H2": (0, 4.2, 0),
    "H3": (0, -4.2, 0), "H4": (0, -4.2, 0),
    "J1": (0, -5.57, 0), "J2": (0.175, -7.725, 0),
    "J3": (1, -2, 0), "J4": (1, -2, 0),
    "J5": (1, -2, 0),
    "Q1": (0, 2.4, 0),
    "R1": (-0.4, -1.212, 0), "R2": (0, 1.363, 0),
    "R3": (0, -1.212, 0), "R4": (0, 1.363, 0),
    "R5": (0, -1.212, 0), "R6": (0, -1.212, 0),
    "R7": (-0.4, 1.363, 0), "R8": (0, -1.212, 0),
    "R9": (0, 2.05, 0), "R10": (0, -2.5, 0),
    "R11": (1.363, 0, 90), "R12": (-1.212, 0, 90),
    "R13": (0, -2.2, 0), "R14": (1.363, 0, 90),
    "R15": (-1.9, 0, 90), "R16": (0, 1.363, 0),
    "R17": (0, -1.212, 0), "R18": (0, 1.363, 0),
    "R19": (0, 1.363, 0), "R20": (-1.212, 0, 90),
    "R21": (0, -1.513, 0), "R22": (2.05, 0, 90),
    "R23": (-1.9, 0.8, 90), "R24": (1.6, 1.2, 0),
    "R25": (-1.75, -1.2, 0), "R26": (0, 1.363, 0),
    "R27": (-1.425, 0, 90),
    "SW1": (0, 2.55, 0), "SW2": (0, 2.55, 0),
    "SW3": (0, 2.55, 0),
    "U1": (0, 14, 0), "U2": (2.6, 0, 90),
    "U3": (0, -4.15, 0), "U4": (0, 2.4, 0),
    "U5": (0, -2.25, 0), "U6": (0, -2.4, 0),
    **{ref: (0, 1.45, 0) for ref, _net in design.TESTPOINTS},
}

BOARD_MARKING_TEXT = f"SOUNDBOARD REV {BOARD_REVISION}"
BENCH_STATUS_TEXT = f"REV {BOARD_REVISION} - NOT BENCH VALIDATED"


def mm(v):
    return pcbnew.FromMM(v)


def pt(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def read_netlist():
    tree = parse(open(NETLIST).read())[0]
    comps = {}
    for c in find_all(find(tree, "components"), "comp"):
        ref = find(c, "ref")[1]
        fields = {}
        fl = find(c, "fields")
        if fl:
            for f in find_all(fl, "field"):
                name = find(f, "name")[1]
                fields[name] = f[2] if len(f) > 2 and not isinstance(f[2], list) else ""
        sheetpath = find(c, "sheetpath")
        comps[ref] = {
            "value": find(c, "value")[1],
            "footprint": find(c, "footprint")[1],
            "tstamp": find(c, "tstamps")[1],
            "fields": fields,
            "sheetnames": find(sheetpath, "names")[1],
            "dnp": any(find(p, "name")[1] == "dnp" for p in find_all(c, "property")),
            "exclude_bom": any(find(p, "name")[1] == "exclude_from_bom" for p in find_all(c, "property")),
        }
    nets = []
    for n in find_all(find(tree, "nets"), "net"):
        name = find(n, "name")[1]
        nodes = [(find(nd, "ref")[1], find(nd, "pin")[1]) for nd in find_all(n, "node")]
        nets.append((name, nodes))
    return comps, nets


def new_board():
    """Create an empty 4-layer board file and load it, so project settings apply."""
    stub = os.path.join(ROOT, "build", "empty.kicad_pcb")
    with open(stub, "w") as f:
        f.write('(kicad_pcb (version 20241229) (generator "pcbnew") (generator_version "10.0")\n'
                ' (general (thickness 1.6) (legacy_teardrops no))\n (paper "A4")\n (layers\n'
                '  (0 "F.Cu" signal) (4 "In1.Cu" power) (6 "In2.Cu" power) (2 "B.Cu" signal)\n'
                '  (9 "F.Adhes" user "F.Adhesive") (11 "B.Adhes" user "B.Adhesive")\n'
                '  (13 "F.Paste" user) (15 "B.Paste" user) (5 "F.SilkS" user "F.Silkscreen")\n'
                '  (7 "B.SilkS" user "B.Silkscreen") (1 "F.Mask" user) (3 "B.Mask" user)\n'
                '  (17 "Dwgs.User" user "User.Drawings") (19 "Cmts.User" user "User.Comments")\n'
                '  (25 "Edge.Cuts" user) (27 "Margin" user) (31 "F.CrtYd" user "F.Courtyard")\n'
                '  (29 "B.CrtYd" user "B.Courtyard") (35 "F.Fab" user) (33 "B.Fab" user)\n )\n'
                ' (setup (pad_to_mask_clearance 0))\n (net 0 "")\n)\n')
    board = pcbnew.LoadBoard(stub)
    board.SetFileName(OUT)
    return board


def add_outline(board):
    x1, y1, x2, y2, r = X0, Y0, X0 + W, Y0 + H, CORNER_R
    segs = [((x1 + r, y1), (x2 - r, y1)), ((x2, y1 + r), (x2, y2 - r)),
            ((x2 - r, y2), (x1 + r, y2)), ((x1, y2 - r), (x1, y1 + r))]
    for a, b in segs:
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pt(*a)); s.SetEnd(pt(*b))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1))
        board.Add(s)
    k = r * (1 - 0.70710678)
    corners = [((x1, y1 + r), (x1 + k, y1 + k), (x1 + r, y1)),
               ((x2 - r, y1), (x2 - k, y1 + k), (x2, y1 + r)),
               ((x2, y2 - r), (x2 - k, y2 - k), (x2 - r, y2)),
               ((x1 + r, y2), (x1 + k, y2 - k), (x1, y2 - r))]
    for s0, m0, e0 in corners:
        a = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        a.SetArcGeometry(pt(*s0), pt(*m0), pt(*e0))
        a.SetLayer(pcbnew.Edge_Cuts); a.SetWidth(mm(0.1))
        board.Add(a)


def add_zone(board, layer, netname, priority=0, inset=0.0):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    net = board.FindNet(netname)
    z.SetNet(net)
    z.SetAssignedPriority(priority)
    z.SetLocalClearance(mm(0.25))
    z.SetMinThickness(mm(0.2))
    z.SetThermalReliefGap(mm(0.3))
    z.SetThermalReliefSpokeWidth(mm(0.4))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in [(X0 + inset, Y0 + inset), (X0 + W - inset, Y0 + inset),
                 (X0 + W - inset, Y0 + H - inset), (X0 + inset, Y0 + H - inset)]:
        ol.Append(mm(x), mm(y))
    board.Add(z)
    return z


def add_track(board, net, a, b, width, layer=pcbnew.F_Cu):
    t = pcbnew.PCB_TRACK(board)
    t.SetStart(a)
    t.SetEnd(b)
    t.SetWidth(mm(width))
    t.SetLayer(layer)
    t.SetNet(board.FindNet(net))
    t.SetLocked(True)  # exported to Freerouting as fixed wiring
    board.Add(t)


def pad_pos(board, ref, num):
    return [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == num][0].GetPosition()


def add_via(board, net, at, width=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(at)
    v.SetWidth(mm(width))
    v.SetDrill(mm(drill))
    v.SetNet(board.FindNet(net))
    v.SetLocked(True)
    board.Add(v)


def add_ldo_heat_vias(board):
    """LDO tab (pin 2 = +3V3) dissipates up to ~0.45 W: three vias in the tab tie
    it to the In2 +3V3 plane, which spreads the heat (Rev C)."""
    fp = board.FindFootprintByReference("U3")
    tab = max((p for p in fp.Pads() if p.GetNumber() == "2"), key=lambda p: p.GetSize().x)
    c = tab.GetPosition()
    for dx in (-1.2, 0.0, 1.2):
        add_via(board, "+3V3", pcbnew.VECTOR2I(c.x + mm(dx), c.y))


MIN_DRILL_MM = 0.3       # JLC's base-price via option; 0.2 mm holes cost extra
MIN_ANNULAR_MM = 0.13    # design_rules.json min_via_annular_width


def fit_u2_thermal_vias(board):
    """U2's library footprint has four 0.2 mm thermal vias at +/-0.365 mm in a
    1.23 mm exposed pad. At 0.3 mm drill their rings stick out of the pad and leave
    copper slivers (JLCDFM "pad spacing" Danger). Keep two, on the diagonal, as
    0.3/0.6 mm vias fully inside the pad, with 0.25 mm between their rings."""
    fp = board.FindFootprintByReference("U2")
    c = fp.GetPosition()
    vias = [p for p in fp.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and p.GetNumber() == "17"]
    assert len(vias) == 4, "U2 footprint changed: revisit fit_u2_thermal_vias"
    keep = sorted(vias, key=lambda p: (p.GetPosition().x - c.x) * (p.GetPosition().y - c.y))[:2]
    for p in vias:
        if p not in keep:
            fp.Remove(p)
    for p, (dx, dy) in zip(keep, ((0.3, -0.3), (-0.3, 0.3))):
        p.SetPosition(pcbnew.VECTOR2I(c.x + mm(dx), c.y + mm(dy)))
        p.SetDrillSize(pcbnew.VECTOR2I(mm(0.3), mm(0.3)))
        p.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(mm(0.6), mm(0.6)))


def fit_usb_c_slots(board, ref="J1", width_mm=0.65, ring_mm=0.225):
    """JLCDFM flags plated slots under 0.65 mm wide, or shorter than twice their
    width (JLC's capability page says 0.35 mm, but its DFM tool is stricter).
    Widen J1's shell slots and grow the pads to keep a >= 0.2 mm copper ring."""
    fp = board.FindFootprintByReference(ref)
    for p in fp.Pads():
        if p.GetDrillShape() != pcbnew.PAD_DRILL_SHAPE_OBLONG:
            continue
        dw, dl = p.GetDrillSize().x, p.GetDrillSize().y
        w = max(dw, mm(width_mm))
        ln = max(dl, 2 * w)
        p.SetDrillSize(pcbnew.VECTOR2I(w, ln))
        sz = p.GetSize(pcbnew.F_Cu)
        p.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(max(sz.x, w + 2 * mm(ring_mm)), max(sz.y, ln + 2 * mm(ring_mm))))


def widen_small_holes(board):
    """Library thermal-via pads (U1 module GND pad, U2 TQFN exposed pad) use
    0.2 mm drills. Open them to 0.3 mm, growing the pad only as far as the
    annular-ring minimum needs. Positions are unchanged."""
    changed = 0
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_PTH or p.GetDrillSize().x >= mm(MIN_DRILL_MM):
                continue
            p.SetDrillSize(pcbnew.VECTOR2I(mm(MIN_DRILL_MM), mm(MIN_DRILL_MM)))
            d = max(p.GetSize(pcbnew.F_Cu).x, mm(MIN_DRILL_MM + 2 * MIN_ANNULAR_MM))
            p.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(d, d))
            changed += 1
    return changed


def add_fixed_tracks(board):
    """U2 VDD (pins 7/8, 0.5 mm pitch) to its 100 nF C14: 0.25 mm necks out of
    the pads join a 0.6 mm bar that drops straight onto C14 (review F-03)."""
    p7, p8 = pad_pos(board, "U2", "7"), pad_pos(board, "U2", "8")
    pads = {p.GetNetname(): p.GetPosition() for p in board.FindFootprintByReference("C14").Pads()}
    c = pads["/+5V_AMP"]
    bar_y = p7.y + mm(1.06)
    mid = pcbnew.VECTOR2I((p7.x + p8.x) // 2, bar_y)
    assert bar_y < c.y < pads["GND"].y and abs(c.x - mid.x) < mm(0.05), \
        "C14's +5V_AMP pad must be the upper pad, directly under pins 7/8"
    for p in (p7, p8):
        add_track(board, "/+5V_AMP", p, pcbnew.VECTOR2I(p.x, bar_y), 0.25)
    add_track(board, "/+5V_AMP", pcbnew.VECTOR2I(p7.x, bar_y), pcbnew.VECTOR2I(p8.x, bar_y), 0.6)
    add_track(board, "/+5V_AMP", mid, c, 0.6)
    # Bulk C15 left of U2: its lower (+5V_AMP) pad drops to the bar line and runs
    # under the NC pins 5/6 to the bar, so the router can't neck it down.
    bulk = {p.GetNetname(): p.GetPosition() for p in board.FindFootprintByReference("C15").Pads()}
    b = bulk["/+5V_AMP"]
    assert bulk["GND"].y < b.y < bar_y, "C15's +5V_AMP pad must be its lower pad, above the bar line"
    corner = pcbnew.VECTOR2I(b.x, bar_y)
    add_track(board, "/+5V_AMP", b, corner, 0.6)
    add_track(board, "/+5V_AMP", corner, pcbnew.VECTOR2I(p7.x, bar_y), 0.6)
    # Feed from the load switch side: carry the 0.6 mm track out of the crowded
    # area round U2 (the router necked it to 0.15 mm there) to open space at
    # (153, 141), where the router picks it up toward U4.
    west = pcbnew.VECTOR2I(corner.x - mm(3.0), bar_y)
    north = pcbnew.VECTOR2I(west.x, bar_y - mm(6.5))
    add_track(board, "/+5V_AMP", corner, west, 0.6)
    add_track(board, "/+5V_AMP", west, north, 0.6)
    # U2's GND pins (3, 11, 15; 0.25 mm pads at 0.5 mm pitch) tie straight inward to the
    # GND exposed pad, whose vias reach the In1 plane. A 0.6 mm Power-class GND track
    # can't enter those pins without necking, which the router no longer does.
    ep = board.FindFootprintByReference("U2").GetPosition()
    inside = mm(0.3)  # end 0.3 mm in from the EP centre on the pin's axis
    for num in ("3", "11", "15"):
        p = pad_pos(board, "U2", num)
        dx, dy = p.x - ep.x, p.y - ep.y
        end = (pcbnew.VECTOR2I(ep.x + (inside if dx > 0 else -inside), p.y) if abs(dx) > abs(dy)
               else pcbnew.VECTOR2I(p.x, ep.y + (inside if dy > 0 else -inside)))
        add_track(board, "GND", p, end, 0.25)


SILK_MIN_WIDTH_MM = 0.16  # JLCPCB minimum is 0.15 and JLCDFM warns *at* 0.15; KiCad libraries use 0.12
SILK_PAD_CLEARANCE_MM = 0.17  # JLCPCB pad/hole to silkscreen is 0.15; a little margin
REFERENCE_SIZE_MM = 0.8


def add_text(board, text, x, y, layer, size=1.0, hjust=None, vjust=None, reserve_space=True):
    """Board silkscreen text, with a no-via keepout under it so the autorouter
    can't put a hole through the label (check_dfm.py enforces it)."""
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetPosition(pt(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(SILK_MIN_WIDTH_MM))
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    if hjust is not None:
        t.SetHorizJustify(hjust)
    if vjust is not None:
        t.SetVertJustify(vjust)
    board.Add(t)
    if reserve_space:
        add_silk_keepout(board, t)


def add_silk_keepout(board, t):
    bb = t.GetBoundingBox()
    m = mm(0.2)
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowTracks(False)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowZoneFills(False)
    z.SetDoNotAllowFootprints(False)
    z.SetLayerSet(pcbnew.LSET.AllCuMask())
    z.SetZoneName(f"no vias under text: {t.GetText().splitlines()[0][:24]}")
    o = z.Outline()
    o.NewOutline()
    for cx, cy in ((bb.GetLeft() - m, bb.GetTop() - m), (bb.GetRight() + m, bb.GetTop() - m),
                   (bb.GetRight() + m, bb.GetBottom() + m), (bb.GetLeft() - m, bb.GetBottom() + m)):
        o.Append(int(cx), int(cy))
    board.Add(z)


def place_silk_references(board, reserve_space=False):
    """Use the footprint's own reference field so the text follows its designator."""
    footprints = sorted(board.GetFootprints(), key=lambda f: f.GetReference())
    for fp in footprints:
        ref = fp.GetReference()
        if ref not in SILK_REFERENCE_PLACEMENT:
            sys.exit(f"{ref}: place its silkscreen reference in SILK_REFERENCE_PLACEMENT")
        dx, dy, angle = SILK_REFERENCE_PLACEMENT[ref]
        field = fp.Reference()
        back = fp.GetLayer() == pcbnew.B_Cu
        field.SetLayer(pcbnew.B_SilkS if back else pcbnew.F_SilkS)
        field.SetMirrored(back)
        field.SetVisible(True)
        width = 0.7 if ref.startswith("TP") else REFERENCE_SIZE_MM
        field.SetTextSize(pt(width, REFERENCE_SIZE_MM))
        field.SetTextThickness(mm(SILK_MIN_WIDTH_MM))
        field.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
        field.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        field.SetTextAngleDegrees(angle)
        field.SetPosition(fp.GetPosition() + pt(dx, dy))
        if reserve_space:
            add_silk_keepout(board, field)
    return len(footprints)


def test_point_key_entries():
    for i, (ref, net) in enumerate(design.TESTPOINTS):
        col, row = divmod(i, 7)
        yield ref, net, f"{ref[2:]:>2}  {TP_LABELS.get(net, net)}", 109.0 + 7.4 * col, 103.1 + 1.3 * row


def add_test_point_key_title(board, reserve_space=True):
    add_text(board, "TEST POINTS", 109.0, 101.55, pcbnew.F_SilkS, 0.95,
             hjust=pcbnew.GR_TEXT_H_ALIGN_LEFT, reserve_space=reserve_space)


def update_routed_silkscreen():
    """Apply Rev D markings to the reviewed routed board, preserving copper."""
    board = pcbnew.LoadBoard(OUT)
    updates = {"SOUNDBOARD REV C 2026-11": BOARD_MARKING_TEXT,
               "REV C - NOT BENCH VALIDATED": BENCH_STATUS_TEXT, "J5 LAMP": "LAMP"}
    captions = {}
    for ref, net, caption, key_x, key_y in test_point_key_entries():
        x, y, _angle, _side = PLACEMENT[ref]
        captions[TP_LABELS.get(net, net), mm(x), mm(y + 1.45)] = (caption, key_x, key_y)
    has_test_point_key = False
    for item in board.GetDrawings():
        if not isinstance(item, pcbnew.PCB_TEXT) or item.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            continue
        text = item.GetText()
        position = item.GetPosition()
        old_caption = (text, position.x, position.y)
        if item.GetLayer() == pcbnew.F_SilkS and old_caption in captions:
            caption, x, y = captions[old_caption]
            item.SetText(caption)
            item.SetPosition(pt(x, y))
            item.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        elif text in updates:
            item.SetText(updates[text])
        has_test_point_key |= text == "TEST POINTS"
    if not has_test_point_key:
        add_test_point_key_title(board, reserve_space=False)
    count = place_silk_references(board)
    # KiCad can write project and local settings alongside the board. Keep them temporary.
    with tempfile.TemporaryDirectory(dir=os.path.dirname(OUT)) as temp:
        candidate = os.path.join(temp, os.path.basename(OUT))
        if not board.Save(candidate):
            sys.exit(f"could not save {candidate}")
        os.replace(candidate, OUT)
    print(f"updated Rev {BOARD_REVISION} silkscreen for {count} footprints")


def clean_silkscreen(board, clearance_mm=SILK_PAD_CLEARANCE_MM, step_mm=0.05):
    """Keep footprint silkscreen >= clearance from pad copper and drilled holes
    (JLCPCB: 0.15 mm). Line segments are trimmed where they come too close; other
    shapes (circles, arcs, polygons) that come too close are dropped; conflicting
    library text is moved to Fab. Reference fields are checked by check_dfm.py.
    Run after routing, when the vias exist."""
    clr = mm(clearance_mm)
    pads = list(board.GetPads())
    holes = [(v.GetPosition(), v.GetDrillValue() // 2) for v in board.GetTracks() if v.Type() == pcbnew.PCB_VIA_T]
    holes += [(p.GetPosition(), max(p.GetDrillSize().x, p.GetDrillSize().y) // 2) for p in pads if p.HasHole()]
    silk = (pcbnew.F_SilkS, pcbnew.B_SilkS)

    def cu(layer):
        return pcbnew.F_Cu if layer == pcbnew.F_SilkS else pcbnew.B_Cu

    def clear(pt, layer, half_w):
        return (not any(p.IsOnLayer(cu(layer)) and p.GetEffectiveShape(cu(layer)).Collide(pt, clr + half_w) for p in pads)
                and not any((pt - c).EuclideanNorm() < r + clr + half_w for c, r in holes))

    def shape_clear(it):
        sh = it.GetEffectiveShape(it.GetLayer())
        L = cu(it.GetLayer())
        return (not any(p.IsOnLayer(L) and sh.Collide(p.GetEffectiveShape(L), clr) for p in pads)
                and not any(sh.Collide(c, r + clr) for c, r in holes))

    trimmed = dropped = moved = 0
    for fp in board.GetFootprints():
        for g in list(fp.GraphicalItems()):
            if g.GetLayer() not in silk:
                continue
            if isinstance(g, pcbnew.PCB_TEXT):
                if not shape_clear(g):
                    g.SetLayer(pcbnew.F_Fab if g.GetLayer() == pcbnew.F_SilkS else pcbnew.B_Fab)
                    moved += 1
                continue
            if shape_clear(g):
                continue
            if g.GetShape() != pcbnew.SHAPE_T_SEGMENT:
                fp.Remove(g)
                dropped += 1
                continue
            a, b2 = g.GetStart(), g.GetEnd()
            n = max(1, int((b2 - a).EuclideanNorm() / mm(step_mm)))
            pts = [pcbnew.VECTOR2I(a.x + (b2.x - a.x) * k // n, a.y + (b2.y - a.y) * k // n) for k in range(n + 1)]
            ok = [clear(pt, g.GetLayer(), g.GetWidth() // 2) for pt in pts]
            runs, start = [], None
            for k, good in enumerate(ok + [False]):
                if good and start is None:
                    start = k
                elif not good and start is not None:
                    if k - 1 > start and (pts[k - 1] - pts[start]).EuclideanNorm() >= mm(0.3):
                        runs.append((pts[start], pts[k - 1]))
                    start = None
            for s0, s1 in runs:
                seg = pcbnew.PCB_SHAPE(fp)
                seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
                seg.SetLayer(g.GetLayer())
                seg.SetWidth(g.GetWidth())
                seg.SetStart(s0)
                seg.SetEnd(s1)
                fp.Add(seg)
            fp.Remove(g)
            trimmed += 1
        value = fp.Value()
        if value.IsVisible() and value.GetLayer() in silk and not shape_clear(value):
            value.SetLayer(pcbnew.F_Fab if value.GetLayer() == pcbnew.F_SilkS else pcbnew.B_Fab)
            moved += 1
    return trimmed, dropped, moved


def widen_thin_silk(board):
    """Raise library footprint silkscreen strokes to SILK_MIN_WIDTH_MM."""
    w = mm(SILK_MIN_WIDTH_MM)
    n = 0
    for fp in board.GetFootprints():
        for g in fp.GraphicalItems():
            if g.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                continue
            if isinstance(g, pcbnew.PCB_TEXT):
                if g.GetTextThickness() < w:
                    g.SetTextThickness(w)
                    n += 1
            elif 0 < g.GetWidth() < w:
                g.SetWidth(w)
                n += 1
        for t in (fp.Reference(), fp.Value()):
            if t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and t.GetTextThickness() < w:
                t.SetTextThickness(w)
                n += 1
    return n


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--silkscreen-only", action="store_true",
                        help="update markings on the existing routed board")
    if parser.parse_args().silkscreen_only:
        update_routed_silkscreen()
        return

    comps, nets = read_netlist()
    board = new_board()
    board.SetCopperLayerCount(4)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(mm(1.6))

    netinfo = {}
    for name, _ in nets:
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netinfo[name] = ni
    pin_net = {}
    for name, nodes in nets:
        for ref, pin in nodes:
            pin_net[(ref, pin)] = name

    missing = set(comps) - set(PLACEMENT)
    if missing:
        sys.exit(f"no placement for {sorted(missing)}")

    for ref in sorted(comps):
        c = comps[ref]
        lib, name = c["footprint"].split(":")
        fp = pcbnew.FootprintLoad(os.path.join(FPDIR, lib + ".pretty"), name)
        if fp is None:
            sys.exit(f"{ref}: footprint {c['footprint']} not found")
        fp.SetFPIDAsString(c["footprint"])
        fp.SetReference(ref)
        fp.SetValue(c["value"])
        fp.SetPath(pcbnew.KIID_PATH("/" + c["tstamp"]))
        fp.SetSheetname(c["sheetnames"])
        fp.SetSheetfile("soundboard.kicad_sch")
        for k in ("MPN", "Manufacturer", "LCSC", "Description"):
            if k in c["fields"]:
                fp.SetField(k, c["fields"][k])
                f = fp.GetField(k)
                f.SetVisible(False)
                f.SetLayer(pcbnew.F_Fab)
        fp.SetDNP(c["dnp"])
        fp.SetExcludedFromBOM(c["exclude_bom"])
        x, y, r, side = PLACEMENT[ref]
        board.Add(fp)
        fp.SetPosition(pt(x, y))
        fp.SetOrientationDegrees(r)
        if side == "B":
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM)
        for pad in fp.Pads():
            n = pin_net.get((ref, pad.GetNumber()))
            if n:
                pad.SetNet(netinfo[n])
            if pad.GetNumber() == "SH" or (ref in ("J3", "J4", "J5", "U2") and n == "GND"):
                # Connector shells and off-board wire GND pins: solid zone connection
                # (mechanical + ESD path; routed tracks can't starve their thermal spokes).
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        if ref == "J1":
            # The shell overhangs the board edge (F-04): drop body silk that would
            # print past the edge; F.Fab keeps the full outline.
            for item in list(fp.GraphicalItems()):
                if item.GetLayer() == pcbnew.F_SilkS and item.GetBoundingBox().GetLeft() < mm(X0 + 1.5):
                    fp.Remove(item)

    add_outline(board)

    # Planes: In1 solid GND; In2 +3V3; pours on outer layers tie to GND.
    add_zone(board, pcbnew.In1_Cu, "GND", inset=0.3)
    add_zone(board, pcbnew.In2_Cu, "+3V3", inset=0.3)
    # Outer-layer GND pours are added by route.py after autorouting, so the
    # router must give every GND pad its own via to the In1 plane.

    add_text(board, BOARD_MARKING_TEXT, 118.0, 158.3, pcbnew.F_SilkS, 0.9)
    add_text(board, BENCH_STATUS_TEXT, 140.0, 136.0, pcbnew.B_SilkS, 0.8)
    # Owner's text (added by hand in KiCad, 2026-11-29): left/bottom anchored.
    add_text(board, "Made on Earth by \nhumans... and AI.", 164.5, 131.5, pcbnew.F_SilkS, 1.0,
             hjust=pcbnew.GR_TEXT_H_ALIGN_LEFT, vjust=pcbnew.GR_TEXT_V_ALIGN_BOTTOM)
    add_text(board, "SPK: BTL - NO PIN IS GND", 166.0, 158.6, pcbnew.F_SilkS, 0.8)
    add_text(board, "LAMP", 142.9, 158.6, pcbnew.F_SilkS, 0.8)
    add_text(board, "+", 148.0, 158.6, pcbnew.F_SilkS, 0.8)   # J5 pin 1
    add_text(board, "-", 150.0, 158.6, pcbnew.F_SilkS, 0.8)   # J5 pin 2
    # Supply-select links: rail name beside each footprint.
    add_text(board, "5V", 139.4, 147.6, pcbnew.F_SilkS, 0.8)    # R25
    add_text(board, "3V3", 139.0, 150.6, pcbnew.F_SilkS, 0.8)   # R26 (DNP)
    add_text(board, "FIT 1", 141.9, 149.1, pcbnew.F_SilkS, 0.8)
    add_text(board, "LAMP: R25=5V OR R26=3V3, NOT BOTH", 140.0, 157.5, pcbnew.B_SilkS, 0.8)
    add_test_point_key_title(board)
    for _ref, _net, caption, x, y in test_point_key_entries():
        add_text(board, caption, x, y, pcbnew.F_SilkS, 0.8, hjust=pcbnew.GR_TEXT_H_ALIGN_LEFT)
    add_fixed_tracks(board)
    add_ldo_heat_vias(board)
    fit_u2_thermal_vias(board)
    fit_usb_c_slots(board)
    print(f"widened {widen_small_holes(board)} thermal-via pads to {MIN_DRILL_MM} mm drill")
    place_silk_references(board, reserve_space=True)
    print(f"widened {widen_thin_silk(board)} silkscreen strokes to {SILK_MIN_WIDTH_MM} mm")

    board.Save(OUT)
    # pcbnew rewrites the .kicad_pro of the board it loaded; restore the
    # canonical project (rules, net classes, ERC waivers) from gen_schematic.
    import shutil
    shutil.copy(os.path.join(ROOT, "build", "soundboard.kicad_pro"),
                os.path.join(ROOT, "hardware", "soundboard.kicad_pro"))
    print(f"wrote {OUT}: {len(comps)} footprints, {len(nets)} nets")


if __name__ == "__main__":
    main()
