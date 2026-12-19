#!/usr/bin/env python3
"""Fab (DFM) checks that KiCad's DRC can't express, tuned to JLCPCB's DFM report.

    nix develop .#ci -c python3 scripts/check_dfm.py [--strict] [board.kicad_pcb]

Profiles: the default "hobby" profile fails only on real defects; cosmetic rules
(COSMETIC below, all of which JLC trims, tolerates or only needs for assembly-line
soldering) print as warnings. Use --strict (or DFM_PROFILE=strict) to fail on every
JLCDFM Danger, e.g. before a production or JLC-assembly order. The generator keeps
the board clean on all rules either way.

KiCad's clearance rules only apply between *different* nets, and its DRC doesn't
model JLCPCB's DFM checks. This reproduces the JLCDFM "Danger" categories so CI fails
on them before ordering. Run by check_hardware.sh, and so in CI.
Limits come from jlcpcb.com/capabilities and the JLCDFM reports (2026-11-29).

Rules (each a JLCDFM Danger; errors in both profiles unless listed in COSMETIC):
  via-in-pad    a via inside or touching an SMD pad (solder wicks down the hole).
                Deliberate thermal vias are listed in VIA_IN_PAD_OK.
  pad-spacing   pads of different parts < 0.15 mm apart on a copper layer, any net.
  pad-sliver    a drilled pad that overlaps, but sticks out of, a pad of its own
                footprint (e.g. a thermal via ring poking out of an exposed pad).
  slot          a plated slot < 0.65 mm wide or shorter than twice its width.
  tht-smd       a through-hole pad < 2.0 mm from another part's SMD pad.
  power-path    a design.POWER_PATHS path that only connects through narrower track.
  silk-width    a silkscreen stroke < 0.15 mm.
  silk-pad / silk-hole
                any silkscreen < 0.15 mm from pad copper or a drilled hole.
                gen_pcb.clean_silkscreen trims library silk to satisfy this.
  silk-reference
                a missing or clipped footprint designator on the component side.
Always warnings:
  tht-smd       2.0-3.0 mm (JLCDFM warning band)
  mask-trace    a same-net track passing < 0.1 mm from a pad without touching it: usually
                the pad's own exit track bending past its corner. JLCDFM calls the mask
                sliver Danger; it's harmless because the copper is the same, connected net.
"""

import os
import sys
from collections import deque

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
import design  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = [a for a in sys.argv[1:] if a != "--strict"]
STRICT = "--strict" in sys.argv[1:] or os.environ.get("DFM_PROFILE") == "strict"
PCB = ARGS[0] if ARGS else os.path.join(ROOT, "hardware", "soundboard.kicad_pcb")
# Rules that are warnings in the hobby profile: silkscreen the fab trims anyway,
# a USB-C slot JLC can make (capability 0.35 mm), THT-to-SMD spacing that matters
# for machine through-hole soldering, and same-net mask slivers.
COSMETIC = ("silk-pad", "silk-hole", "silk-width", "slot", "tht-smd", "mask-trace")

PAD_SPACING_MM = 0.15
SLOT_MIN_WIDTH_MM = 0.65
THT_SMD_ERROR_MM, THT_SMD_WARN_MM = 2.0, 3.0
SILK_MIN_WIDTH_MM = 0.15
SILK_CLEARANCE_MM = 0.15
# ref -> reason. Vias placed in these parts' pads on purpose.
VIA_IN_PAD_OK = {"U3": "LDO tab heat vias to the In2 +3V3 plane (gen_pcb.add_ldo_heat_vias)"}


def mm(v):
    return pcbnew.FromMM(v)


def where(p):
    return f"({p.x / 1e6:.2f}, {p.y / 1e6:.2f})"


def gap_mm(sa, sb, limit_mm):
    """Edge-to-edge distance between two shapes in mm, or None if >= limit."""
    if sa.Collide(sb, 0):
        return 0.0
    if not sa.Collide(sb, mm(limit_mm)):
        return None
    lo, hi = 0.0, limit_mm
    for _ in range(16):
        m = (lo + hi) / 2
        lo, hi = (lo, m) if sa.Collide(sb, mm(m)) else (m, hi)
    return hi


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

    for fp in board.GetFootprints():
        ref = fp.GetReference()
        drilled = [p for p in fp.Pads() if p.HasHole() and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
        smd = [p for p in fp.Pads() if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
        for d in drilled:
            for layer in copper:
                if not d.IsOnLayer(layer):
                    continue
                dp = d.GetEffectivePolygon(layer, pcbnew.ERROR_INSIDE)
                for sp in (p for p in smd if p.IsOnLayer(layer)):
                    poly = sp.GetEffectivePolygon(layer, pcbnew.ERROR_INSIDE)
                    if not d.GetEffectiveShape(layer).Collide(sp.GetEffectiveShape(layer), 0):
                        continue
                    outline = dp.COutline(0)
                    if not all(poly.Contains(outline.CPoint(k)) for k in range(outline.PointCount())):
                        errors.append(f"pad-sliver: {ref} drilled pad at {where(d.GetPosition())} sticks out of "
                                      f"pad {sp.GetNumber()} on {board.GetLayerName(layer)}")
        for d in drilled:
            if d.GetDrillShape() == pcbnew.PAD_DRILL_SHAPE_OBLONG:
                w, ln = sorted((d.GetDrillSize().x, d.GetDrillSize().y))
                if w < mm(SLOT_MIN_WIDTH_MM) or ln < 2 * w:
                    errors.append(f"slot: {ref} plated slot {w / 1e6:.2f} x {ln / 1e6:.2f} mm (need >= "
                                  f"{SLOT_MIN_WIDTH_MM} wide and >= 2x as long)")

    tht = [p for p in pads if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and min(p.GetDrillSize().x, p.GetDrillSize().y) >= mm(0.5)
           and p.GetDrillShape() != pcbnew.PAD_DRILL_SHAPE_OBLONG]
    smd_all = [p for p in pads if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    for t in tht:
        for sp in smd_all:
            if sp.GetParentFootprint().GetReference() == t.GetParentFootprint().GetReference():
                continue
            g = gap_mm(t.GetEffectiveShape(pcbnew.F_Cu), sp.GetEffectiveShape(pcbnew.F_Cu), THT_SMD_WARN_MM)
            if g is None:
                continue
            msg = (f"tht-smd: {t.GetParentFootprint().GetReference()} pin {t.GetNumber()} is {g:.2f} mm from "
                   f"{sp.GetParentFootprint().GetReference()} pad {sp.GetNumber()}")
            (errors if g < THT_SMD_ERROR_MM else warnings).append(msg)

    for layer in copper:
        lp = [p for p in pads if p.IsOnLayer(layer)]
        for t in board.GetTracks():
            if t.Type() != pcbnew.PCB_TRACE_T or t.GetLayer() != layer:
                continue
            st = t.GetEffectiveShape(layer)
            for p in lp:
                if p.GetNetCode() == t.GetNetCode():
                    g = gap_mm(p.GetEffectiveShape(layer), st, 0.1)
                    if g is not None and g > 0:
                        warnings.append(f"mask-trace: {t.GetNetname()} track passes {g:.3f} mm from "
                                        f"{p.GetParentFootprint().GetReference()} pad {p.GetNumber()}")

    # Silkscreen (all of it: board text and library footprint silk).
    silk_layers = (pcbnew.F_SilkS, pcbnew.B_SilkS)
    holes = [(v.GetPosition(), v.GetDrillValue() // 2) for v in vias]
    holes += [(p.GetPosition(), max(p.GetDrillSize().x, p.GetDrillSize().y) // 2) for p in pads if p.HasHole()]
    items = [("board", d) for d in board.GetDrawings() if d.GetLayer() in silk_layers]
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        label = fp.Reference()
        expected_layer = pcbnew.B_SilkS if fp.GetLayer() == pcbnew.B_Cu else pcbnew.F_SilkS
        if not label.IsVisible() or label.GetLayer() != expected_layer:
            errors.append(f"silk-reference: {ref} is missing from the component-side silkscreen")
        items += [(ref, g) for g in fp.GraphicalItems() if g.GetLayer() in silk_layers]
        items += [(ref, t) for t in (label, fp.Value()) if t.IsVisible() and t.GetLayer() in silk_layers]
    w_min, clr = mm(SILK_MIN_WIDTH_MM), mm(SILK_CLEARANCE_MM)
    for owner, it in items:
        layer = it.GetLayer()
        width = it.GetTextThickness() if isinstance(it, pcbnew.PCB_TEXT) else it.GetWidth()
        name = f"\"{it.GetText().splitlines()[0]}\"" if isinstance(it, pcbnew.PCB_TEXT) else "silkscreen"
        is_reference = isinstance(it, pcbnew.PCB_FIELD) and it.IsReference()
        if 0 < width < w_min:
            rule = "silk-reference" if is_reference else "silk-width"
            errors.append(f"{rule}: {owner} {name} stroke {width / 1e6:.3f} mm < {SILK_MIN_WIDTH_MM} mm")
        shape = it.GetEffectiveShape(layer)
        for c, r in holes:
            if shape.Collide(pcbnew.VECTOR2I(c.x, c.y), r + clr):
                rule = "silk-reference" if is_reference else "silk-hole"
                errors.append(f"{rule}: {owner} {name} within {SILK_CLEARANCE_MM} mm of a hole at {where(c)}")
                break
        cu = pcbnew.F_Cu if layer == pcbnew.F_SilkS else pcbnew.B_Cu
        for p in pads:
            mask = pcbnew.F_Mask if layer == pcbnew.F_SilkS else pcbnew.B_Mask
            clearance = clr + max(0, p.GetSolderMaskExpansion(mask)) if is_reference and p.IsOnLayer(mask) else clr
            if p.IsOnLayer(cu) and shape.Collide(p.GetEffectiveShape(cu), clearance):
                rule = "silk-reference" if is_reference else "silk-pad"
                errors.append(f"{rule}: {owner} {name} within {SILK_CLEARANCE_MM} mm of "
                              f"{p.GetParentFootprint().GetReference()} pad {p.GetNumber()}")
                break

    if not STRICT:
        warnings += [e for e in errors if e.startswith(COSMETIC)]
        errors = [e for e in errors if not e.startswith(COSMETIC)]
    for w in warnings:
        print("WARNING", w)
    for e in errors:
        print("ERROR  ", e)
    print(f"DFM ({'strict' if STRICT else 'hobby'} profile): {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
