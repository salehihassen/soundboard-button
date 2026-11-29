"""Tessellate enclosure CAD and the real PCB for the Blender renders."""

import argparse
import json
from pathlib import Path

from build123d import Plane, Pos, RectangleRounded, extrude

from board import coordinates
from model import HERE, load_case


def cad_mesh(shape, label, material):
    vertices, triangles = shape.tessellate(0.09, 0.16)
    return {"name": label, "material": material,
            "vertices": [list(vertex) for vertex in vertices], "triangles": triangles}


def pcb_meshes(board):
    for component in board.source.children:
        label = component.label
        if label.endswith("_PCB"):
            material = "pcb"
        elif label.startswith(("ESP32", "microSD")):
            material = "steel"
        elif label.startswith("JST_PH"):
            material = "ivory"
        elif label.startswith("SW_"):
            material = "steel"
        elif label.startswith("LED_"):
            material = "cap"
        else:
            material = "charcoal"
        yield cad_mesh(component.moved(board.translation), label, material)

    # Render the J1 shell with its hollow mouth and tongue. J1 is absent
    # from the PCB export, so the render uses the same drawing datums as CAD.
    plane = Plane((board.usb_mouth_x, board.usb_y, board.usb_z),
                  x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    length = board.usb_back_x - board.usb_mouth_x
    shell_profile = RectangleRounded(board.usb_w, board.usb_h, 1.45)
    mouth = RectangleRounded(8.35, 2.56, 1.20)
    connector = extrude(plane * shell_profile, length) - extrude(plane * mouth, length - 0.7)
    tongue = extrude(plane * Pos(0, 0, 0.65) * RectangleRounded(6.6, 0.7, 0.2), length - 0.65)
    yield cad_mesh(connector, "USB-C shell", "steel")
    yield cad_mesh(tongue, "USB-C tongue", "charcoal")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--config", type=Path, default=HERE / "parameters.toml")
    args = parser.parse_args()
    case = load_case(args.config)
    board = case.board
    mesh_groups = {
        "shell": [cad_mesh(case.shell(), "Top shell", "shell")],
        "base": [cad_mesh(case.base(), "Base tray", "base")],
        "clamp": [cad_mesh(case.assembled_clamp(case.clamp()), "Speaker clamp", "base")],
        "pcb": list(pcb_meshes(board)),
    }
    ports = {
        "usb": [board.usb_mouth_x, board.usb_y, board.usb_z, case.usb_face],
        "sd": [board.sd_locked_x, board.sd_y, board.sd_z, case.sd_face, board.sd_ejected_x],
    }
    jst_list = [coordinates(connector) for connector in board.jst]
    jsts = [[(v0.X + v1.X) / 2, v0.Y, v1.Z - 1.5] for v0, v1 in jst_list]
    args.destination.write_text(json.dumps({
        "meshes": mesh_groups, "ports": ports, "pcb_mounts": board.mounts,
        "feet": case.feet, "case": case.case, "button": case.button, "height": case.height,
        "speaker": case.speaker, "speaker_front_y": case.speaker_face,
        "speaker_z": case.speaker_z, "clamp_y": case.clamp_y, "jsts": jsts,
    }))


if __name__ == "__main__":
    main()
