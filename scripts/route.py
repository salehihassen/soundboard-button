#!/usr/bin/env python3
"""Autoroute hardware/soundboard.kicad_pcb with Freerouting (Specctra DSN/SES).

Run with `kicad-python scripts/route.py`. Existing tracks are kept as fixed
(Freerouting treats them as pre-routed). GND and +3V3 reach their inner planes
through vias that Freerouting places; zones are refilled after import.
The result must still pass `kicad-cli pcb drc` -- a router "success" is not
accepted on its own.
"""

import math
import os
import subprocess
import sys

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, "hardware", "soundboard.kicad_pcb")
DSN = os.path.join(ROOT, "build", "soundboard.dsn")
SES = os.path.join(ROOT, "build", "soundboard.ses")
PASSES = os.environ.get("ROUTE_PASSES", "40")


COPPER = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)


def add_return_vias(board, radii_mm=(0.9, 1.0, 1.2), clearance_mm=0.25):
    """Put a GND via beside every signal via so return current can follow the
    signal when it changes reference plane (kicad-happy EMC RP-001).

    A candidate is kept only if it clears every other-net copper item on all
    layers, stays out of footprint courtyards and rule areas (antenna keepout),
    and lies inside the board; DRC re-checks the result afterwards.
    """
    gnd = board.FindNet("GND")
    edge = board.GetBoardEdgesBoundingBox()
    margin = pcbnew.FromMM(1.0)
    clr = pcbnew.FromMM(clearance_mm)
    keepouts = [z for z in board.Zones() if z.GetIsRuleArea()]
    for fp in board.GetFootprints():
        keepouts += [z for z in fp.Zones() if z.GetIsRuleArea()]
    courtyards = []
    for fp in board.GetFootprints():
        for layer in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            poly = fp.GetCourtyard(layer)
            if poly.OutlineCount():
                courtyards.append(poly)
    obstacles = []  # (layer, shape, netcode)
    for t in board.GetTracks():
        for layer in COPPER:
            if t.IsOnLayer(layer):
                obstacles.append((layer, t.GetEffectiveShape(layer), t.GetNetCode()))
    for pad in board.GetPads():
        for layer in COPPER:
            if pad.IsOnLayer(layer):
                obstacles.append((layer, pad.GetEffectiveShape(layer), pad.GetNetCode()))
    via_r = pcbnew.FromMM(0.3)  # 0.6 mm stitching via
    hole_gap = pcbnew.FromMM(0.85)  # centre spacing; 0.3 mm drills -> 0.55 mm hole-to-hole
    holes = [v.GetPosition() for v in board.GetTracks() if v.Type() == pcbnew.PCB_VIA_T]
    holes += [pad.GetPosition() for pad in board.GetPads() if pad.HasHole()]
    added = 0
    signal_vias = [v for v in board.GetTracks()
                   if v.Type() == pcbnew.PCB_VIA_T and v.GetNetname() not in ("GND",)]
    candidates = [(pcbnew.FromMM(rm), math.radians(30 * k)) for rm in radii_mm for k in range(12)]
    for sv in signal_vias:
        c = sv.GetPosition()
        for r, ang in candidates:
            p = pcbnew.VECTOR2I(int(c.x + r * math.cos(ang)), int(c.y + r * math.sin(ang)))
            if not (edge.GetLeft() + margin < p.x < edge.GetRight() - margin and
                    edge.GetTop() + margin < p.y < edge.GetBottom() - margin):
                continue
            # Whole via, not just its centre: gen_pcb's no-via zones under labels are
            # tight, and a ring overlapping the edge still violates them.
            if any(z.GetDoNotAllowVias() and z.Outline().Collide(p, via_r) for z in keepouts):
                continue
            if any(cy.Contains(p) for cy in courtyards):
                continue
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(p)
            via.SetWidth(pcbnew.FromMM(0.6))
            via.SetDrill(pcbnew.FromMM(0.3))
            via.SetNet(gnd)
            shape = via.GetEffectiveShape(pcbnew.F_Cu)
            if any(net != gnd.GetNetCode() and obs.Collide(shape, clr)
                   for _layer, obs, net in obstacles):
                continue
            # Hole-to-hole spacing applies to every via and drilled pad, any net.
            if any((h - p).EuclideanNorm() < hole_gap for h in holes):
                continue
            board.Add(via)
            holes.append(p)
            for layer in COPPER:
                obstacles.append((layer, via.GetEffectiveShape(layer), gnd.GetNetCode()))
            added += 1
            break
    return added


def drop_edge_gnd_vias(board, clearance_mm=0.45):  # 0.3 mm rule + outline width margin
    """Remove GND vias Freerouting put inside the board-edge clearance, with the
    stub tracks that only served them. Freerouting doesn't apply KiCad's edge
    rule; the outer GND pours (solid on connector shells) carry those pads, and
    the DRC unconnected-items gate proves it."""
    edge = board.GetBoardEdgesBoundingBox()
    removed = 0
    for v in [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND"]:
        p, r = v.GetPosition(), v.GetWidth(pcbnew.F_Cu) // 2 + pcbnew.FromMM(clearance_mm)
        if min(p.x - edge.GetLeft(), edge.GetRight() - p.x, p.y - edge.GetTop(), edge.GetBottom() - p.y) >= r:
            continue
        for t in [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() == "GND"]:
            if p in (t.GetStart(), t.GetEnd()):
                board.Remove(t)
        board.Remove(v)
        removed += 1
    return removed


def trim_fixed_stubs(board):
    """Fixed (locked) feed tracks end in open space for the router to pick up.
    If the router joins one partway along instead, cut the unused tail back to
    the furthest junction so no dangling copper is left."""
    tracks = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
    vias = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    pads = [p for fp in board.GetFootprints() for p in fp.Pads()]

    def touched(t, pt):
        # Any same-net track through the point counts, including a T into its middle.
        return (any(o is not t and o.GetNetname() == t.GetNetname() and o.HitTest(pt, 0) for o in tracks)
                or any(v.GetNetname() == t.GetNetname() and v.GetPosition() == pt for v in vias)
                or any(p.GetNetname() == t.GetNetname() and p.HitTest(pt) for p in pads))

    trimmed = 0
    for t in [t for t in tracks if t.IsLocked()]:
        for end, keep in ((t.GetEnd(), t.GetStart()), (t.GetStart(), t.GetEnd())):
            if touched(t, end):
                continue
            joins = [pt for o in tracks if o is not t and o.GetNetname() == t.GetNetname()
                     for pt in (o.GetStart(), o.GetEnd()) if pt != keep and t.HitTest(pt, 0)]
            if not joins:
                continue
            new = min(joins, key=lambda pt: (pt - end).EuclideanNorm())
            if end == t.GetEnd():
                t.SetEnd(new)
            else:
                t.SetStart(new)
            trimmed += 1
    return trimmed


def split_at_t_junctions(board):
    """Where one track ends on the middle of another same-net track (the router
    likes to tee into a fixed feed), split the other track there. KiCad only counts
    track *ends* as junctions, so an unsplit tee reads as a dangling end."""
    split = 0
    tracks = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
    for t in tracks:
        for pt in (t.GetStart(), t.GetEnd()):
            for o in tracks:
                if o is t or o.GetNetCode() != t.GetNetCode() or o.GetLayer() != t.GetLayer():
                    continue
                a, b = o.GetStart(), o.GetEnd()
                if pt in (a, b) or not o.HitTest(pt, 0):
                    continue
                # split point: pt projected onto o's centreline
                ab = b - a
                k = max(0.0, min(1.0, ((pt.x - a.x) * ab.x + (pt.y - a.y) * ab.y) / float(ab.x ** 2 + ab.y ** 2)))
                m = pcbnew.VECTOR2I(int(round(a.x + k * ab.x)), int(round(a.y + k * ab.y)))
                if m in (a, b):
                    continue
                tail = pcbnew.PCB_TRACK(board)  # (PCB_TRACK(o) would make o the *parent*, not a copy)
                tail.SetStart(m)
                tail.SetEnd(b)
                tail.SetWidth(o.GetWidth())
                tail.SetLayer(o.GetLayer())
                tail.SetNet(o.GetNet())
                tail.SetLocked(o.IsLocked())
                o.SetEnd(m)
                board.Add(tail)
                tracks.append(tail)
                if t.GetStart() == pt:
                    t.SetStart(m)
                else:
                    t.SetEnd(m)
                split += 1
                break
    return split


def drop_duplicate_tracks(board):
    """Remove exact duplicate segments (same ends, layer, net, width); splitting
    tees can leave the router's own copy of a segment behind."""
    seen, removed = set(), 0
    for t in [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]:
        a, b = sorted([(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)])
        k = (a, b, t.GetLayer(), t.GetNetCode(), t.GetWidth())
        if k in seen:
            board.Remove(t)
            removed += 1
        else:
            seen.add(k)
    return removed


def drop_dangling_tracks(board):
    """Remove router-made track stubs with a free end (pure leftovers; they carry no
    current). Locked (fixed) tracks are left to trim_fixed_stubs."""
    zones = list(board.Zones())
    removed = 0
    while True:
        tracks = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
        vias = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
        pads = list(board.GetPads())

        def joined(t, pt):
            net = t.GetNetCode()
            return (any(o is not t and o.GetNetCode() == net and o.IsOnLayer(t.GetLayer()) and o.HitTest(pt, 0)
                        for o in tracks)
                    or any(v.GetNetCode() == net and v.HitTest(pt, 0) for v in vias)
                    or any(p.GetNetCode() == net and p.IsOnLayer(t.GetLayer()) and p.HitTest(pt) for p in pads)
                    or any(z.GetNetCode() == net and not z.GetIsRuleArea()
                           and z.HitTestFilledArea(t.GetLayer(), pt) for z in zones))

        # Short ones only: a long free-ended track would mean a real routing fault,
        # which DRC should report rather than this quietly deleting it.
        stubs = [t for t in tracks if not t.IsLocked() and t.GetLength() < pcbnew.FromMM(1.0)
                 and not (joined(t, t.GetStart()) and joined(t, t.GetEnd()))]
        if not stubs:
            return removed
        for t in stubs:
            board.Remove(t)
            removed += 1


def main():
    board = pcbnew.LoadBoard(PCB)
    if not pcbnew.ExportSpecctraDSN(board, DSN):
        sys.exit("DSN export failed")
    if os.path.exists(SES):
        os.remove(SES)
    cmd = ["freerouting", "-de", DSN, "-do", SES, "-mp", PASSES, "-mt", "1",
           "--gui.enabled=false",
           # No vias in or touching SMD pads: solder wicks down open holes, and the
           # owner hand-solders with a stencil. (A DSN `via_at_smd` control is ignored.)
           "--router.autorouter.via_in_pad=false", "--router.autorouter.via_touching_pad=false",
           # When a net won't fit at its net-class width, the default fallback
           # ("continue-auto-neck") reroutes the *whole net* at 0.15 mm. That thinned
           # VBUS / +5V end to end. Keep going without necking; DRC's unconnected
           # check and check_dfm's power-path widths catch what that leaves.
           # (Automatic neckdown at pins stays on: fine-pitch pins need it.)
           "--router.autorouter.fallback_strategies=continue-no-neck"]
    print("+", " ".join(cmd), flush=True)
    log = open(os.path.join(ROOT, "build", "freerouting.log"), "w")
    subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=1800)
    if not os.path.exists(SES):
        sys.exit("Freerouting produced no session file (see build/freerouting.log)")
    if not pcbnew.ImportSpecctraSES(board, SES):
        sys.exit("SES import failed")
    # KiCad's SES import applies the net class drill to whichever via padstack
    # Freerouting picked; restore the drill that matches each pad diameter.
    drill_for = {pcbnew.FromMM(0.6): pcbnew.FromMM(0.3), pcbnew.FromMM(0.8): pcbnew.FromMM(0.4)}
    for v in board.GetTracks():
        if v.Type() == pcbnew.PCB_VIA_T:
            v.SetDrill(drill_for[v.GetWidth(pcbnew.F_Cu)])
    n_stitch = add_return_vias(board)
    print(f"added {n_stitch} GND return vias next to signal vias")
    sys.path.insert(0, os.path.dirname(__file__))
    from gen_pcb import add_zone
    add_zone(board, pcbnew.F_Cu, "GND", inset=0.3)
    add_zone(board, pcbnew.B_Cu, "GND", inset=0.3)
    # Removing items invalidates pcbnew's connectivity caches, which crashed
    # later steps: save, reload, then edit the fresh board.
    board.Save(PCB)
    board = pcbnew.LoadBoard(PCB)
    print(f"removed {drop_edge_gnd_vias(board)} GND vias inside the edge clearance")
    print(f"trimmed {trim_fixed_stubs(board)} unused fixed-track tails")
    print(f"split {split_at_t_junctions(board)} tracks at tee junctions")
    print(f"removed {drop_duplicate_tracks(board)} duplicate track segments")
    print(f"removed {drop_dangling_tracks(board)} dangling router stubs")
    from gen_pcb import clean_silkscreen
    print("silkscreen clean-up: trimmed %d lines, dropped %d shapes, moved %d library texts to Fab" % clean_silkscreen(board))
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.Save(PCB)
    import shutil  # pcbnew rewrites the project file on save; restore the canonical one
    shutil.copy(os.path.join(ROOT, "build", "soundboard.kicad_pro"),
                os.path.join(ROOT, "hardware", "soundboard.kicad_pro"))
    tracks = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
    vias = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    print(f"routed: {len(tracks)} track segments, {len(vias)} vias")


if __name__ == "__main__":
    main()
