"""Mechanical datums from the released PCB and connector drawings."""

import sys
from pathlib import Path

from build123d import Align, Box, GeomType, Pos, import_step

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
# Use the same KiCad syntax reader as the board generators.
sys.path.insert(0, str(ROOT / "scripts"))
from sexpr import find, find_all, parse

BOTTOM = (Align.CENTER, Align.CENTER, Align.MIN)


def coordinates(shape):
    bounds = shape.bounding_box()
    return bounds.min, bounds.max


class Board:
    def __init__(self, rear_y, bottom_z):
        board_file = ROOT / "hardware/soundboard.kicad_pcb"
        layout, = parse(board_file.read_text())
        self.footprints = {}
        for footprint in find_all(layout, "footprint"):
            reference = next(p[2] for p in find_all(footprint, "property")
                             if p[1] == "Reference")
            self.footprints[reference] = footprint

        self.source = import_step(ROOT / "manufacturing/soundboard.step")
        self.substrate = next(part for part in self.source.children
                              if part.label.endswith("_PCB"))
        lower, upper = coordinates(self.substrate)
        self.origin = lower.X, upper.Y
        self.width, self.depth = upper.X - lower.X, upper.Y - lower.Y
        self.left, self.right = -self.width / 2, self.width / 2
        self.rear_y = rear_y
        self.bottom_z = bottom_z
        self.translation = Pos(self.left - lower.X, rear_y - upper.Y, bottom_z)
        self.top_z = self.source.bounding_box().max.Z + bottom_z
        self.lowest_z = self.source.bounding_box().min.Z + bottom_z
        self.mounts = [self.xy(f"H{i}") for i in range(1, 5)]
        self.drills = [float(find(find(self.footprints[f"H{i}"], "pad"), "drill")[1])
                       for i in range(1, 5)]

        self.sd = next(part for part in self.source.children
                       if part.label.startswith("microSD"))
        sd_min, sd_max = coordinates(self.sd)
        self.sd_mouth_x = sd_max.X + self.translation.position.X
        self.component_plane = bottom_z + sd_min.Z
        self.sd_y, self.sd_z = self.sd_center(sd_min, sd_max)
        # The drawing dimensions use the back edge of the metal shell.
        rear = sd_min.X + self.translation.position.X
        self.sd_pressed_x, self.sd_locked_x, self.sd_ejected_x = (
            rear + offset for offset in (16.75, 17.55, 21.55)
        )

        # The KiCad export has no J1 body. F.Fab supplies the mouth and
        # rear outline; HRO's mechanical drawing gives its 3.21 mm height.
        j1 = self.footprints["J1"]
        _, self.usb_y = self.xy("J1")
        assert abs(float(find(j1, "at")[3])) % 360 in (90, 270)
        outline = [segment for segment in find_all(j1, "fp_line")
                   if find(segment, "layer")[1] == "F.Fab"]
        points = [tuple(map(float, find(segment, end)[1:3]))
                  for segment in outline for end in ("start", "end")]
        local_x, local_y = zip(*points)
        j1_x, _ = self.xy("J1")
        self.usb_mouth_x = j1_x + min(local_y)
        self.usb_back_x = j1_x + max(local_y)
        self.usb_w = max(local_x) - min(local_x)
        self.usb_h = 3.21
        self.usb_z = self.component_plane + self.usb_h / 2

        self.jst = [part.moved(self.translation) for part in self.source.children
                    if part.label.startswith("JST_PH")]
        self.antenna = self.antenna_volume()

    def xy(self, reference):
        x, y = map(float, find(self.footprints[reference], "at")[1:3])
        return self.left + x - self.origin[0], self.rear_y - y - self.origin[1]

    def sd_center(self, lower, upper):
        # HRS DM3 catalog p.3: C/L is 7.35 mm from the +Y shell edge.
        # The STEP's two large internal horizontal faces bound the card.
        planes = sorted(face.center().Z for face in self.sd.faces()
                        if face.geom_type == GeomType.PLANE and face.area > 100
                        and abs(face.normal_at().Z) > 0.99
                        and lower.Z + 0.01 < face.center().Z < upper.Z - 0.01)
        floor, ceiling = planes
        return (upper.Y - 7.35 + self.translation.position.Y,
                (floor + ceiling) / 2 + self.bottom_z)

    def antenna_volume(self):
        # Conservatively include the entire unshielded end of U1's substrate.
        u1 = next(part for part in self.source.children
                  if part.label == "ESP32-S3-WROOM-1").moved(self.translation)
        lower, upper = coordinates(u1)
        antenna_length = 6.5
        return Pos((lower.X + upper.X) / 2, upper.Y - antenna_length / 2, lower.Z) * Box(
            upper.X - lower.X, antenna_length, upper.Z - lower.Z, align=BOTTOM)

    def usb_envelope(self):
        return Pos((self.usb_mouth_x + self.usb_back_x) / 2, self.usb_y,
                   self.component_plane) * Box(self.usb_back_x - self.usb_mouth_x,
                                               self.usb_w, self.usb_h, align=BOTTOM)
