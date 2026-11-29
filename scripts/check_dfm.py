#!/usr/bin/env python3
"""Fab (DFM) checks that KiCad's DRC can't express, tuned to JLCPCB's DFM report.

    nix develop .#ci -c python3 scripts/check_dfm.py [board.kicad_pcb]

KiCad's clearance rules only apply between *different* nets, and DRC has no
notion of solder wicking or silk printed over a hole. JLCPCB's DFM tool flags
these as Danger, so this catches them before ordering. Run by check_hardware.sh
(and so in CI). Limits come from jlcpcb.com/capabilities (2026-11-29): SMD pad-to-pad
0.15 mm, pad to silkscreen 0.15 mm, silkscreen line 0.15 mm or wider.

Errors (exit 1), the things that make a bad or hard-to-solder board:
  via-in-pad    a via inside or touching an SMD pad: solder wicks down the open
                hole. Deliberate thermal vias are listed in VIA_IN_PAD_OK.
  pad-spacing   pads of *different* parts closer than 0.15 mm on the same copper
                layer, whatever their nets: a solder-bridge risk (JLC Danger < 0.1).
  power-path    a high-current path in design.POWER_PATHS that only connects through
                track narrower than its declared width (the router necked it).
  silk-width    any silkscreen stroke thinner than 0.15 mm (JLC's minimum).
  text-hole / text-pad
                *our* board text (labels the generator or you place) over a hole
                or within 0.15 mm of pad copper: the fab clips it, so it becomes
                unreadable. gen_pcb puts a no-via keepout under every label.
Warnings (printed, don't fail), cosmetic because the fab clips library silk:
  silk-hole / silk-pad   library footprint silkscreen over a hole / near a pad
"""

import os
import sys
from collections import deque

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
import design  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "hardware", "soundboard.kicad_pcb")

PAD_SPACING_MM = 0.15
SILK_MIN_WIDTH_MM = 0.15
TEXT_PAD_CLEARANCE_MM = 0.15
# ref -> reason. Vias placed in these parts' pads on purpose.
VIA_IN_PAD_OK = {"U3": "LDO tab heat vias to the In2 +3V3 plane (gen_pcb.add_ldo_heat_vias)"}


def mm(v):
    return pcbnew.FromMM(v)


def where(p):
    return f"({p.x / 1e6:.2f}, {p.y / 1e6:.2f})"


def connected_at_width(board, net, src, dst, min_w):
    """True if some copper path joins pads src -> dst on `net` using only tracks
    at least min_w wide (vias and pads always count). Pads are "REF.PIN"."""
    def pads_of(names):
        out = []
        for n in names:
            ref, num = n.split(".")
            out += [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == num]
        return out
    items = [t for t in board.GetTracks() if t.GetNetname() == net
             and (t.Type() == pcbnew.PCB_VIA_T or t.GetWidth() >= pcbnew.FromMM(min_w))]
    items += [p for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetname() == net]
    layers = [lyr for lyr in board.GetEnabledLayers().CuStack()]
    shapes = [{lyr: it.GetEffectiveShape(lyr) for lyr in layers if it.IsOnLayer(lyr)} for it in items]
    key = lambda it: (it.GetParentFootprint().GetReference() if isinstance(it, pcbnew.PAD) else "", it.GetPosition().x,
                      it.GetPosition().y, it.GetNumber() if isinstance(it, pcbnew.PAD) else "", it.GetClass())
    index = {key(it): i for i, it in enumerate(items)}
    goal = {index[key(p)] for p in pads_of(dst)}
    start = [index[key(p)] for p in pads_of(src)]
    seen, q = set(start), deque(start)
    while q:
        i = q.popleft()
        if i in goal:
            return True
        for j in range(len(items)):
            if j not in seen and any(lyr in shapes[j] and shapes[i][lyr].Collide(shapes[j][lyr], 0) for lyr in shapes[i]):
                seen.add(j)
                q.append(j)
    return False


def main():
    board = pcbnew.LoadBoard(PCB)
    errors, warnings = [], []
    vias = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]
    copper = [pcbnew.F_Cu, pcbnew.B_Cu]

    # via-in-pad: the via's copper ring overlaps an SMD pad on that pad's layer.
    for p in pads:
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        ref = p.GetParentFootprint().GetReference()
        if ref in VIA_IN_PAD_OK:
            continue
        for layer in (lyr for lyr in copper if p.IsOnLayer(lyr)):
            shape = p.GetEffectiveShape(layer)
            for v in vias:
                if v.GetEffectiveShape(layer).Collide(shape, 0):
                    errors.append(f"via-in-pad: via {where(v.GetPosition())} [{v.GetNetname()}] "
                                  f"touches {ref} pad {p.GetNumber()}")

    # pad-spacing: different footprints, same copper layer, any net.
    for layer in copper:
        lp = [p for p in pads if p.IsOnLayer(layer)]
        shapes = [(p, p.GetEffectiveShape(layer), p.GetBoundingBox()) for p in lp]
        for i, (a, sa, ba) in enumerate(shapes):
            for b, sb, bb in shapes[i + 1:]:
                if a.GetParentFootprint().GetReference() == b.GetParentFootprint().GetReference():
                    continue  # the footprint's own pitch (SWIG wrappers aren't identical objects)
                g = mm(PAD_SPACING_MM)  # cheap box test first, then the exact shapes
                if (ba.GetRight() + g < bb.GetLeft() or bb.GetRight() + g < ba.GetLeft()
                        or ba.GetBottom() + g < bb.GetTop() or bb.GetBottom() + g < ba.GetTop()):
                    continue
                if not sa.Collide(sb, g):
                    continue
                errors.append(f"pad-spacing: {a.GetParentFootprint().GetReference()} pad {a.GetNumber()} and "
                              f"{b.GetParentFootprint().GetReference()} pad {b.GetNumber()} are under "
                              f"{PAD_SPACING_MM} mm apart on {board.GetLayerName(layer)}")

    for net, src, dst, min_w, what in design.POWER_PATHS:
        if not connected_at_width(board, net, src, dst, min_w):
            errors.append(f"power-path: {what} ({net}) needs track >= {min_w} mm end to end; "
                          f"the router necked it narrower")

    # Silkscreen: our board text must stay clear of holes and pads (error); library
    # footprint silk is only reported (the Gerber export trims it at mask openings).
    silk_layers = (pcbnew.F_SilkS, pcbnew.B_SilkS)
    holes = [(v.GetPosition(), v.GetDrillValue() // 2) for v in vias]
    holes += [(p.GetPosition(), p.GetDrillSize().x // 2) for p in pads if p.GetDrillSize().x > 0]
    items = [("board", d) for d in board.GetDrawings() if d.GetLayer() in silk_layers]
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        items += [(ref, g) for g in fp.GraphicalItems() if g.GetLayer() in silk_layers]
        items += [(ref, t) for t in (fp.Reference(), fp.Value()) if t.IsVisible() and t.GetLayer() in silk_layers]
    w_min = mm(SILK_MIN_WIDTH_MM)
    for owner, it in items:
        layer = it.GetLayer()
        ours = owner == "board"
        width = it.GetTextThickness() if isinstance(it, pcbnew.PCB_TEXT) else it.GetWidth()
        name = f"\"{it.GetText().splitlines()[0]}\"" if isinstance(it, pcbnew.PCB_TEXT) else "silkscreen"
        if 0 < width < w_min:
            errors.append(f"silk-width: {owner} {name} stroke {width / 1e6:.3f} mm < {SILK_MIN_WIDTH_MM} mm")
        shape = it.GetEffectiveShape(layer)
        for c, r in holes:
            if shape.Collide(pcbnew.VECTOR2I(c.x, c.y), r):
                (errors if ours else warnings).append(
                    f"{'text' if ours else 'silk'}-hole: {owner} {name} over hole at {where(c)}")
                break
        cu = pcbnew.F_Cu if layer == pcbnew.F_SilkS else pcbnew.B_Cu
        gap = mm(TEXT_PAD_CLEARANCE_MM) if ours else 0
        for p in pads:
            if p.IsOnLayer(cu) and shape.Collide(p.GetEffectiveShape(cu), gap):
                (errors if ours else warnings).append(
                    f"{'text' if ours else 'silk'}-pad: {owner} {name} on/near "
                    f"{p.GetParentFootprint().GetReference()} pad {p.GetNumber()}")
                break

    for w in warnings:
        print("WARNING", w)
    for e in errors:
        print("ERROR  ", e)
    print(f"DFM: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
