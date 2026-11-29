"""Printable CAD in millimetres. +X is right, +Y is back and +Z is up."""

import argparse
import tomllib
from math import cos, pi, sin, sqrt, tau
from pathlib import Path

from build123d import (
    Align, Box, Compound, Cylinder, Plane, Polygon, Pos, RectangleRounded, Rot,
    SlotOverall, export_step, export_stl, extrude, loft,
)

from board import BOTTOM, Board, coordinates

HERE = Path(__file__).resolve().parent
CUT = 0.02  # extend cutters past coplanar faces


def box(x, y, z, width, depth, height):
    return Pos(x, y, z) * Box(width, depth, height, align=BOTTOM)


def cylinder(x, y, z, diameter, height):
    return Pos(x, y, z) * Cylinder(diameter / 2, height, align=BOTTOM)


def rounded(width, depth, radius, z):
    return Pos(0, 0, z) * RectangleRounded(width, depth, radius)


def prism(points, start, direction, amount):
    """Extrude 2D coordinates on the given plane."""
    plane = Plane(origin=start, x_dir=direction[0], z_dir=direction[1])
    profile = plane * Polygon(*points, align=None)
    return extrude(profile, amount=amount, dir=direction[1])


def side_cut(x, y, z, points, length):
    return prism(points, (x, y, z), ((0, 1, 0), (1, 0, 0)), length)


def front_profile(y, x, z, points, depth):
    # The local second coordinate is -Z.
    return prism([(u, -v) for u, v in points], (x, y, z), ((1, 0, 0), (0, 1, 0)), depth)


def front_cylinder(x, y, z, diameter, depth):
    return Pos(x, y, z) * Rot(-90, 0, 0) * Cylinder(diameter / 2, depth, align=BOTTOM)


def print_at(part, rotation=Rot()):
    part = rotation * part
    low, high = coordinates(part)
    return Pos(-(low.X + high.X) / 2, -(low.Y + high.Y) / 2, -low.Z) * part


class Enclosure:
    def __init__(self, parameters):
        self.case = c = parameters["case"]
        self.button = b = parameters["button"]
        self.button = b["presets"][b["preset"]] | {k: v for k, v in b.items() if k != "presets"}
        self.speaker = parameters["speaker"]
        self.hardware = parameters["fasteners"]
        self.light_pipe = parameters["light_pipe"]
        self.board = Board(c["board_back_y"], c["board_bottom_z"])

        self.half_width = c["width"] / 2
        self.front_y = -c["depth"] / 2
        self.wall = c["wall"]
        self.seam = c["seam_z"]
        self.lip_h = 2.6
        self.lip_wall = 2.2
        self.lip_inset = c["fit_clearance"]
        self.height = max(c["minimum_height"], self.board.top_z + self.button["below_panel"] + 2.0)
        self.panel = self.button["panel_thickness"]
        self.roof_z = self.height - self.panel

        self.speaker_z = self.seam + self.speaker["diameter"] / 2 + 4
        self.grille_inside = self.front_y + self.wall
        self.speaker_face = self.grille_inside + self.speaker["gasket_thickness"]
        self.clamp_y = self.speaker_face + self.speaker["flange_thickness"]
        self.clamp_thickness = 4.0
        self.speaker_pitch = self.speaker["diameter"] + 12

        self.usb_face = self.board.usb_mouth_x - self.wall - 0.55
        self.sd_face = self.board.right + self.wall + 0.35
        self.usb_width, self.usb_height = 12.5, 7.0
        self.sd_width, self.sd_height = 12.4, 2.0
        self.sd_indent = 9.6
        self.fastener_points = [(sx * (self.half_width - 6), sy * (-self.front_y - 9.2))
                                for sx in (-1, 1) for sy in (-1, 1)]
        self.feet = [(sx * (self.half_width - 17), sy * (-self.front_y - 8))
                     for sx in (-1, 1) for sy in (-1, 1)]
        self.light_x, self.light_y = self.board.xy("D2")
        self.light_z = self.board.component_plane + 3.15
        assert min(self.wall, c["floor"], self.panel) >= 2.0
        assert self.board.lowest_z - c["floor"] >= 3.0
        assert self.roof_z > self.speaker_z + self.speaker["diameter"] / 2 + 3.2
        assert 0.2 <= c["fit_clearance"] <= 0.3
        assert self.hardware["pcb_mount"] in ("insert", "self_tap_m25", "self_tap_m3")

    def case_profile(self, inset, z):
        c = self.case
        return rounded(c["width"] - 2 * inset, c["depth"] - 2 * inset,
                       c["corner_radius"] - inset, z)

    def button_bore(self, z, height):
        b = self.button
        bore = cylinder(0, 0, z, b["hole_diameter"], height)
        if b["key_width"] and b["key_depth"]:
            radius = b["hole_diameter"] / 2
            bore += Rot(0, 0, b["key_angle"]) * box(
                radius + (b["key_depth"] - 1) / 2, 0, z,
                b["key_depth"] + 1, b["key_width"], height,
            )
        return bore

    def port_pocket(self, face, y, z, height, inner=False):
        # The inner cavity's extra volume hugs the outer pocket and makes
        # the moulded wings. 45° here is in plan view.
        sign = 1 if face > 0 else -1
        reach = abs(face) - (self.wall if inner else 0)
        neck = 11 + (self.wall * (sqrt(2) - 1) if inner else 0)
        end = self.half_width + 1
        points = [(sign * x, y + dy) for x, dy in
                  ((reach, -neck), (end, -(neck + end - reach)),
                   (end, neck + end - reach), (reach, neck))]
        return prism(points, (0, 0, z), ((1, 0, 0), (0, 0, 1)), height)

    def usb_profile(self):
        w, h = self.usb_width / 2, self.usb_height / 2
        # Full rectangular plug envelope plus a supportless roof.
        shoulder = 2.1
        return [(-w, -h), (w, -h), (w, h),
                (w - shoulder, h + shoulder), (-w + shoulder, h + shoulder), (-w, h)]

    def sd_profile(self):
        w, h = self.sd_width / 2, self.sd_height / 2
        f = self.sd_indent / 2
        top = self.seam + self.lip_h + 1 - self.board.sd_z
        return [(-f, -3.5), (f, -3.5), (w, -h), (w, h),
                (f, h + w - f), (f, top), (-f, top),
                (-f, h + w - f), (-w, h), (-w, -h)]

    def base(self, window=None):
        c, board = self.case, self.board
        inner = self.wall + self.lip_inset + self.lip_wall
        floor = c["floor"]
        bottom_bevel, bottom_bevel_h = 0.6, 0.66
        outside = loft([self.case_profile(bottom_bevel, 0), self.case_profile(0, bottom_bevel_h)])
        outside += extrude(self.case_profile(0, bottom_bevel_h), self.seam - bottom_bevel_h)
        cavity = extrude(self.case_profile(inner, floor), self.seam - floor + 2 * CUT)
        lip = extrude(self.case_profile(self.wall + self.lip_inset, self.seam - CUT), self.lip_h + CUT)
        lip -= extrude(self.case_profile(inner, self.seam - 2 * CUT), self.lip_h + 3 * CUT)
        for face, y in [(self.usb_face, board.usb_y), (self.sd_face, board.sd_y)]:
            outside -= self.port_pocket(face, y, -CUT, self.seam + 2 * CUT)
            cavity -= self.port_pocket(face, y, floor - CUT, self.seam - floor + 3 * CUT, inner=True)
            lip -= self.port_pocket(face, y, self.seam - 2 * CUT, self.lip_h + 3 * CUT, inner=True)
        for x, y in self.fastener_points:
            lip -= box(x, y, self.seam - 2 * CUT, 11.3, 11.3, self.lip_h + 3 * CUT)
        lip -= box(0, self.grille_inside + 0.2, self.seam - 2 * CUT,
                   8.6, 7.0, self.lip_h + 3 * CUT)
        tray = outside - cavity + lip

        for x, y in self.fastener_points:
            tray += cylinder(x, y, floor - CUT, 10.8, self.seam - floor + CUT) & outside
            tray -= cylinder(x, y, -CUT, 3.4, self.seam + 2 * CUT)
            tray -= cylinder(x, y, -CUT, 6.4, 3.4 + CUT)

        for x, y in self.feet:
            tray -= cylinder(x, y, -CUT, c["feet_diameter"], c["feet_recess"] + CUT)

        insert_length = self.hardware["insert_length"]
        pcb_mount = self.hardware["pcb_mount"]
        if pcb_mount == "insert":
            pilot, hole_depth = self.hardware["insert_pilot"], insert_length + 0.4
        else:
            pilot, hole_depth = self.hardware[pcb_mount + "_pilot"], 5.0
        for x, y in board.mounts:
            tray += cylinder(x, y, floor - CUT, 9.0, board.bottom_z - floor + CUT)
            tray -= cylinder(x, y, board.bottom_z - hole_depth, pilot, hole_depth + CUT)

        tray -= side_cut(self.usb_face - CUT, board.usb_y, board.usb_z,
                         self.usb_profile(), self.wall + 2 * CUT)
        tray -= side_cut(self.sd_face - self.wall - CUT, board.sd_y, board.sd_z,
                         self.sd_profile(), self.wall + 2 * CUT)

        # Underside air inlets directly below the amplifier and regulator.
        for ref in ("U2", "U3"):
            x, y = board.xy(ref)
            for dy in (-5, 0, 5):
                tray -= extrude(Pos(x, y + dy, -CUT) * SlotOverall(13, 2.6), floor + 2 * CUT)
        for x in (-23, -2, 19):
            # The twisted pair drops into a 3 mm channel with two 45° lips.
            for sign in (-1, 1):
                points = [(sign * u, v) for u, v in
                          [(1.65, 0), (3.85, 0), (3.85, 4.9),
                           (1.85, 4.9), (0.95, 4.0), (1.65, 3.3)]]
                tray += front_profile(-37, x, floor - CUT, points, 4.2)

        show_window = self.light_pipe["enabled"] if window is None else window
        if show_window:
            # Diamond envelope with 45° roof, just clears the round shaft.
            radius = self.light_pipe["diameter"] / 2 + 0.14
            point = sqrt(2) * radius
            tray -= side_cut(-self.half_width - CUT, self.light_y, self.light_z,
                             [(-point, 0), (0, -point), (point, 0), (0, point)],
                             inner + 2 * CUT)
        return tray.clean()

    def grille(self):
        # Concentric rings of 45° diamonds. The pitch keeps a ≥2 mm
        # ligament even when holes on adjoining rings line up radially.
        pitch, half = 5.2, 1.55
        grille_radius = self.speaker["gasket_inner"] / 2
        centers = [(0, 0)]
        for ring in range(1, int((grille_radius - half - 0.2) / pitch) + 1):
            radius = ring * pitch
            count = int(tau * radius / 5.4)
            for i in range(count):
                angle = tau * i / count + (pi / count if ring % 2 else 0)
                centers.append((radius * cos(angle), radius * sin(angle)))
        for x, dz in centers:
            yield front_profile(self.front_y - CUT, x, self.speaker_z + dz,
                                [(-half, 0), (0, -half), (half, 0), (0, half)],
                                self.wall + 2 * CUT)

    def speaker_mount_points(self):
        return [(-self.speaker_pitch / 2, self.speaker_z), (self.speaker_pitch / 2, self.speaker_z)]

    def shell(self):
        bevel, bevel_h = 0.8, 0.88
        shell = extrude(self.case_profile(0, self.seam), self.height - bevel_h - self.seam)
        shell += loft([self.case_profile(0, self.height - bevel_h),
                       self.case_profile(bevel, self.height)])
        shell -= extrude(self.case_profile(self.wall, self.seam - CUT),
                         self.roof_z - self.seam + CUT)
        shell -= self.button_bore(self.roof_z - CUT, self.panel + 2 * CUT)
        shell -= list(self.grille())

        # The flat 360° land around the grille takes the foam gasket. The
        # side stops and the lower saddle locate the frame while tightening.
        radius = self.speaker["diameter"] / 2 + self.speaker["radial_clearance"]
        for sign in (-1, 1):
            x = sign * radius
            shell += side_cut(min(x, x + sign * 2.2), self.grille_inside, self.speaker_z,
                              [(-CUT, -3), (2.8, -3), (2.8, 0.18), (-CUT, 3)], 2.2)
        shell += side_cut(-4, self.grille_inside, self.speaker_z - radius,
                          [(-CUT, 0), (2.8, -2.82), (2.8, -3.4), (-CUT, -3.4)], 8)

        for x, z in self.speaker_mount_points():
            # Leave a little travel for the clamp to compress the gasket.
            # Keep 2 mm of plastic in front of the blind screw pilot.
            boss_depth = self.clamp_y - self.grille_inside - 0.45
            shell += side_cut(x - 4.2, self.grille_inside, z,
                              [(-CUT, -5), (boss_depth, -5),
                               (boss_depth, 3.4), (-CUT, 3.4 + boss_depth + CUT)], 8.4)
            # The pilot is a teardrop in the upside-down print orientation.
            half = 1.05
            shell -= front_profile(self.front_y + 2.0, x, z,
                                   [(-half, -half), (0, -2 * half), (half, -half),
                                    (half, half), (-half, half)],
                                   self.wall + boss_depth - 2.0 + CUT)

        for x, y in self.fastener_points:
            sign = 1 if x > 0 else -1
            x_in = self.half_width - self.wall
            reach = abs(x) - 5.4
            shell += front_profile(y - 5.4, 0, self.seam,
                                   [(sign * u, v) for u, v in
                                    [(reach, 0), (x_in + CUT, 0),
                                     (x_in + CUT, 7 + x_in - reach), (reach, 7)]], 10.8)
            shell -= cylinder(x, y, self.seam - CUT,
                              self.hardware["insert_pilot"], self.hardware["insert_length"] + 1.2)
        return shell.clean()

    def clamp(self):
        speaker = self.speaker
        flange = speaker["diameter"] + 4
        t = self.clamp_thickness
        ring = cylinder(0, 0, 0, flange, t)
        for sign in (-1, 1):
            x = sign * self.speaker_pitch / 2
            ring += box(x - sign * 3, 0, 0, 7.5, 7.0, t)
            ring += cylinder(x, 0, 0, 8.0, t)
            ring -= cylinder(x, 0, -CUT, 2.9, t + 2 * CUT)
        ring -= cylinder(0, 0, -CUT, speaker["basket_at_flange"] + 0.6, t + 2 * CUT)
        return ring.clean()

    def coupon(self):
        b = self.button
        diameter = max(b["hole_diameter"] + 12, b["mechanism_diameter"] + 2)
        return cylinder(0, 0, 0, diameter, self.panel) - self.button_bore(-CUT, self.panel + 2 * CUT)

    def light_rod(self):
        # Axial rod seated from the left with an external stop. The 45° tip
        # faces the LED. Print it cap-down to keep the long shaft vertical.
        diameter = self.light_pipe["diameter"]
        length = self.half_width + self.light_x + diameter / 2
        rod = cylinder(0, 0, 0, 5.6, 0.9)
        rod += cylinder(0, 0, 0.9 - CUT, diameter, length + CUT)
        rod -= front_profile(-diameter, 0, length + 0.9,
                             [(-diameter, -diameter), (diameter, diameter),
                              (-diameter, diameter)], 2 * diameter)
        return rod.clean()

    def assembled_rod(self, rod):
        return Pos(-self.half_width - 0.9, self.light_y, self.light_z) * Rot(0, 90, 0) * rod

    def assembled_clamp(self, ring):
        return Pos(0, self.clamp_y, self.speaker_z) * Rot(-90, 0, 0) * ring

    def print_parts(self, base, shell, ring, rod):
        return {
            "top-shell": print_at(shell, Rot(180, 0, 0)),
            "base-tray": print_at(base),
            "speaker-clamp": print_at(ring),
            "d2-light-pipe": print_at(rod),
            "button-test-coupon": print_at(self.coupon()),
        }


def plate(parts):
    """Pack two full-size bodies side by side, with the small pieces behind."""
    shell, base = (parts[name] for name in ("top-shell", "base-tray"))
    shell_dims, base_dims = (part.bounding_box().size for part in (shell, base))
    gap = 8
    x_left = (shell_dims.X + gap) / 2
    x_right = (base_dims.X + gap) / 2
    ring = parts["speaker-clamp"]
    coupon = parts["button-test-coupon"]
    y_front = -30
    small_edge = y_front + max(shell_dims.Y, base_dims.Y) / 2 + gap
    plate = Compound(children=[Pos(-x_left, y_front, 0) * shell,
                               Pos(x_right, y_front, 0) * base,
                               Pos(-x_left, small_edge + ring.bounding_box().size.Y / 2, 0) * ring,
                               Pos(x_right, small_edge + coupon.bounding_box().size.Y / 2, 0) * coupon])
    plate = print_at(plate)
    bounds = plate.bounding_box().size
    assert bounds.X <= 240 and bounds.Y <= 200 and bounds.Z <= 215
    return plate


def save(part, stem, step=True):
    assert part.is_valid, f"Invalid B-rep: {stem}"
    assert export_stl(part, stem.with_suffix(".stl"), tolerance=0.035, angular_tolerance=0.09)
    if step:
        assert export_step(part, stem.with_suffix(".step"), timestamp="2026-11-28T00:00:00")


def load_case(config):
    with config.open("rb") as source:
        return Enclosure(tomllib.load(source))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=HERE / "parameters.toml")
    parser.add_argument("--out", type=Path, default=HERE / "out")
    args = parser.parse_args()
    case = load_case(args.config)
    args.out.mkdir(parents=True, exist_ok=True)
    parts = case.print_parts(case.base(), case.shell(), case.clamp(), case.light_rod())
    for name, part in parts.items():
        assert len(part.solids()) == 1, name
        save(part, args.out / name)
    save(plate(parts), args.out / "mk4-single-set", step=False)


if __name__ == "__main__":
    main()
