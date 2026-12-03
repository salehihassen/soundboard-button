"""Measure release geometry, check installed clearances, and audit print meshes."""

import argparse
import hashlib
import json
import sys
from itertools import combinations
from math import hypot
from pathlib import Path

import numpy as np
import trimesh
from build123d import Compound, export_step

from board import coordinates
from model import HERE, box, cylinder, front_cylinder, load_case

COLLISION_LIMIT = 0.001  # mm³, to ignore numerical noise at contact surfaces


def overlaps_bounds(first, second):
    a, b = coordinates(first)
    c, d = coordinates(second)
    return all(min(hi1, hi2) - max(lo1, lo2) > 1e-6
               for lo1, hi1, lo2, hi2 in zip(a, b, c, d))


def overlap(first, second):
    if not overlaps_bounds(first, second):
        return 0.0
    intersection = first.intersect(second)
    return sum(solid.volume for shape in intersection or [] for solid in shape.solids())


def overlap_pcb(part, pcb_parts):
    return sum(overlap(part, component) for component in pcb_parts
               if overlaps_bounds(part, component) and part.distance_to(component) < 1e-5)


def require_clear(first, second, label):
    volume = overlap(first, second)
    assert volume < COLLISION_LIMIT, f"{label}: {volume:.4f} mm³ overlap"
    return round(volume, 4)


def port_offset(base, x, y, z, height, name):
    """Recover the full-width Y/Z rectangle from a B-rep strip in the wall."""
    mask = box(x, y, z - 4, 0.25, 18, 9.7)
    missing = mask - base
    lower, upper = coordinates(missing)
    full_width = [vertex.center().Z for vertex in missing.vertices()
                  if min(abs(vertex.center().Y - lower.Y),
                         abs(vertex.center().Y - upper.Y)) < 0.001]
    measured_y = (lower.Y + upper.Y) / 2
    measured_z = (min(full_width) + max(full_width)) / 2
    assert abs(max(full_width) - min(full_width) - height) < 0.01, name
    dy, dz = measured_y - y, measured_z - z
    assert hypot(dy, dz) <= 0.3, name
    return {"center_y_z_mm": [round(measured_y, 3), round(measured_z, 3)],
            "offset_y_z_mm": [round(dy, 4), round(dz, 4)],
            "minimum_width_height_mm": [round(upper.Y - lower.Y, 3), height]}


def verify_assembly(case, base, shell, clamp, rod):
    board = case.board
    # A located compound's .children retain their original positions.
    pcb_parts = [part.moved(board.translation) for part in board.source.children]
    connector = board.usb_envelope()
    optional_base = case.base(window=True)
    parts = {"base-tray": base, "top-shell": shell, "speaker-clamp": clamp,
             "optional-d2-light-pipe": rod, "optional-base-tray": optional_base}
    pcb_checks = {}
    for name, part in parts.items():
        print(f"Checking {name} against the PCB", file=sys.stderr, flush=True)
        pcb_volume = overlap_pcb(part, pcb_parts)
        assert pcb_volume < COLLISION_LIMIT, f"{name} / PCB: {pcb_volume:.4f} mm³ overlap"
        pcb_checks[name] = {
            "released_step_mm3": round(pcb_volume, 4),
            "j1_drawing_mm3": require_clear(part, connector, name + " / J1"),
        }

    for (name, part), (other_name, other) in combinations(parts.items(), 2):
        bare_base_and_rod = name == "base-tray" and other_name == "optional-d2-light-pipe"
        duplicate_trays = "base-tray" in name and "base-tray" in other_name
        if duplicate_trays or (bare_base_and_rod and not case.light_pipe["enabled"]):
            continue
        require_clear(part, other, name + " / " + other_name)

    print("Measuring ports and installed hardware envelopes", file=sys.stderr, flush=True)
    ports = {
        "USB-C": port_offset(base, case.usb_face + case.wall / 2, board.usb_y,
                             board.usb_z, case.usb_height, "USB-C"),
        "microSD": port_offset(base, case.sd_face - case.wall / 2, board.sd_y,
                               board.sd_z, case.sd_height, "microSD"),
    }
    plug_length = board.usb_mouth_x + case.half_width + 5
    plug = box(board.usb_mouth_x - plug_length / 2, board.usb_y,
               board.usb_z - case.usb_height / 2, plug_length, case.usb_width, case.usb_height)
    card_length = case.half_width - board.sd_mouth_x + 5
    card = box(board.sd_mouth_x + card_length / 2, board.sd_y, board.sd_z - 0.6,
               card_length, 11, 1.2)
    press_length = case.half_width - board.sd_pressed_x + 5
    fingertip = box(board.sd_pressed_x + press_length / 2, board.sd_y, board.sd_z - 0.7,
                    press_length, 9, 5)
    for tool, name in [(plug, "12.5 × 7 USB-C overmold"),
                       (card, "SD card travel"), (fingertip, "SD finger notch approach")]:
        require_clear(tool, base, name)
        require_clear(tool, shell, name)
    assert overlap_pcb(fingertip, pcb_parts) < COLLISION_LIMIT, "SD finger notch / PCB"

    b, s = case.button, case.speaker
    button_bottom = case.height - b["below_panel"]
    mechanism = cylinder(0, 0, button_bottom, b["mechanism_diameter"], case.roof_z - button_bottom)
    speaker_frame = front_cylinder(0, case.speaker_face, case.speaker_z,
                                   s["diameter"], s["flange_thickness"])
    speaker_basket = front_cylinder(0, case.clamp_y, case.speaker_z,
                                    s["basket_at_flange"], s["depth"] - s["flange_thickness"])
    speaker = speaker_frame + speaker_basket
    assert overlap_pcb(mechanism, pcb_parts) < COLLISION_LIMIT, "button / PCB"
    assert overlap_pcb(speaker, pcb_parts) < COLLISION_LIMIT, "speaker / PCB"
    for shape, name in [(base, "base"), (shell, "shell"), (clamp, "clamp"),
                        (rod, "optional light pipe")]:
        require_clear(mechanism, shape, "button / " + name)
        require_clear(speaker, shape, "speaker / " + name)
    require_clear(mechanism, speaker, "button / speaker")

    jst_clearance = {}
    for jst in board.jst:
        lower, upper = coordinates(jst)
        x = (lower.X + upper.X) / 2
        plug = box(x, lower.Y - 6, board.component_plane,
                   upper.X - lower.X, 12, upper.Z - board.component_plane)
        assert overlap_pcb(plug, pcb_parts) < COLLISION_LIMIT, f"JST at X={x:g} / PCB"
        for shape in (base, shell, speaker, clamp, mechanism, rod):
            require_clear(plug, shape, f"JST at X={x:g} insertion envelope")
        jst_clearance[str(round(x, 2))] = 12

    metal = [
        cylinder(x, y, board.bottom_z - 4.5, 6.0, 8.8) for x, y in board.mounts
    ] + [
        cylinder(x, y, 0.5, 6.4, case.seam + 6) for x, y in case.fastener_points
    ] + [speaker] + [
        front_cylinder(x, case.front_y + 2.0, z, 5.4,
                       case.clamp_y + case.clamp_thickness + 2 - case.front_y)
        for x, z in case.speaker_mount_points()
    ]
    # With the switch and lamp terminals facing front, keep button metal
    # and its terminals at Y <= 8 mm. Include the full depth of the mechanism.
    button_metal_limit = 8
    diameter = b["mechanism_diameter"]
    button_metal = box(0, (button_metal_limit - diameter / 2) / 2, button_bottom,
                       diameter, button_metal_limit + diameter / 2, case.roof_z - button_bottom)
    nearest = min(board.antenna.distance_to(part) for part in [*metal, button_metal])
    assert nearest >= 15, nearest

    return {
        "case_assembled_height_mm": round(case.height, 3),
        "nominal_shell_wall_height_mm": round(case.height - case.seam, 3),
        "pcb_width_depth_mm": [board.width, board.depth],
        "pcb_mount_holes_relative_mm": [[x - board.left, board.rear_y - y, drill]
                                        for (x, y), drill in zip(board.mounts, board.drills)],
        "pcb_model_height_above_underside_mm": round(board.top_z - board.bottom_z, 3),
        "pcb_component_height_above_mount_plane_mm": round(board.top_z - board.component_plane, 3),
        "clearance_below_pins_mm": round(board.lowest_z - case.case["floor"], 3),
        "button_bottom_to_highest_pcb_mm": round(button_bottom - board.top_z, 3),
        "button_to_speaker_envelope_mm": round(mechanism.distance_to(speaker), 3),
        "minimum_antenna_to_added_metal_mm": round(nearest, 3),
        "per_part_pcb_intersection": pcb_checks,
        "port_alignment": ports,
        "sd_card_tail_x_mm": {"pressed": round(board.sd_pressed_x, 3),
                              "locked": round(board.sd_locked_x, 3),
                              "ejected": round(board.sd_ejected_x, 3)},
        "jst_mating_room_mm_at_each_x": jst_clearance,
    }


def measure_walls(case, base, shell):
    # Intersect thin rectangular probes with the real B-reps. Each probe
    # cuts perpendicular to a representative uninterrupted surface.
    x, y = case.half_width, -case.front_y
    board = case.board
    z_mid = (case.seam + case.roof_z) / 2
    probes = {
        "shell_side": (shell, box(x - 1, 0, z_mid, 10, 0.2, 0.2)),
        "shell_back": (shell, box(0, y - 1, z_mid, 0.2, 10, 0.2)),
        "shell_front": (shell, box(37, -y + 1, z_mid, 0.2, 10, 0.2)),
        "button_panel": (shell, box(case.button["hole_diameter"] / 2 + 4, 0,
                                    case.roof_z - 2, 0.2, 0.2, case.panel + 4)),
        "tray_floor": (base, box(0, 12, -0.1, 0.2, 0.2, case.case["floor"] + 2)),
        "locating_lip": (base, box(0, y - 4, case.seam + 1, 0.2, 10, 0.2)),
        "usb_pocket": (base, box(case.usb_face, board.usb_y + 9, 5, 12, 0.2, 0.2)),
        "sd_pocket": (base, box(case.sd_face, board.sd_y - 9, 5, 12, 0.2, 0.2)),
    }
    thickness = {name: round(overlap(part, probe) / 0.04, 3)
                 for name, (part, probe) in probes.items()}
    assert all(value >= 2.0 for value in thickness.values()), thickness
    return thickness


def verify_print_files(directory):
    report = {}
    for path in sorted(directory.glob("*.stl")):
        mesh = trimesh.load_mesh(path)
        components = mesh.split(only_watertight=False)
        count = 4 if path.stem == "mk4-single-set" else 1
        assert mesh.is_watertight and mesh.is_winding_consistent and len(components) == count, path
        assert np.all(mesh.extents <= (250, 210, 220)), path
        assert abs(mesh.bounds[0, 2]) < 0.001, path
        # Inspect downward non-bed faces. Vertical walls have a magnitude of
        # zero from vertical; 45-degree roofs have normalized Z of -sqrt(.5).
        z = mesh.vertices[mesh.faces][:, :, 2]
        steep = (mesh.face_normals[:, 2] < -0.709) & (z.max(axis=1) > 0.03)
        adjacent = mesh.face_adjacency
        patches = trimesh.graph.connected_components(adjacent[steep[adjacent].all(axis=1)],
                                                     nodes=np.flatnonzero(steep))
        spans = []
        for patch in patches:
            # Bound the roof footprint in both bed axes.
            xyz = mesh.vertices[mesh.faces[patch]].reshape(-1, 3)
            span_xy = np.ptp(xyz[:, :2], axis=0)
            spans.append(round(float(max(span_xy)), 3))
        maximum_span = max(spans, default=0)
        assert maximum_span <= 10.01, (path, maximum_span)
        report[path.name] = {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "size_mm": [round(float(length), 3) for length in mesh.extents],
            "watertight_solids": len(components),
            "largest_projected_steep_patch_mm": maximum_span,
        }
    assert len(report) == 6
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=HERE / "parameters.toml")
    parser.add_argument("--out", type=Path, default=HERE / "out")
    parser.add_argument("--report", type=Path, default=HERE / "geometry-results.json")
    parser.add_argument("--assembly", type=Path, help="export the assembly with the PCB as STEP")
    args = parser.parse_args()
    case = load_case(args.config)
    base, shell = case.base(), case.shell()
    ring = case.assembled_clamp(case.clamp())
    rod = case.assembled_rod(case.light_rod())
    report = verify_assembly(case, base, shell, ring, rod)
    report["print_meshes"] = verify_print_files(args.out)
    report["wall_thickness_samples_mm"] = measure_walls(case, base, shell)
    if args.assembly:
        pcb = case.board.source.moved(case.board.translation)
        usb = case.board.usb_envelope()
        for part, label in [(base, "Base tray"), (shell, "Top shell"),
                            (ring, "Speaker clamp"), (usb, "J1 USB-C envelope")]:
            part.label = label
        assembly = Compound(label="Soundboard enclosure", children=[base, shell, ring, pcb, usb])
        assert export_step(assembly, args.assembly)
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
