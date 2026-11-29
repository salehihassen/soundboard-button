"""Add callouts to the default exploded render."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("render", type=Path)
    args = parser.parse_args()
    with Image.open(args.render) as original:
        canvas = original.convert("RGB")
    if canvas.size != (1300, 1550):
        raise ValueError("The callout positions use the default 1300 × 1550 render.")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=23)
    color = "#242321"
    callouts = [
        ((808, 186), (871, 154), "60 mm lit button", "right"),
        ((1035, 505), (1082, 469), "Top shell", "right"),
        ((454, 718), (230, 706), "Front grille", "left"),
        ((665, 966), (788, 956), "40 mm speaker and clamp", "right"),
        ((933, 1099), (1008, 1071), "80 x 60 mm PCB", "right"),
        ((506, 1225), (219, 1167), "USB-C on left", "left"),
        ((929, 1279), (1065, 1251), "microSD on right", "right"),
        ((884, 1409), (980, 1431), "Base tray", "right"),
    ]
    for (x, y), (elbow_x, elbow_y), label, side in callouts:
        end_x = elbow_x + (18 if side == "right" else -18)
        draw.line([(x, y), (elbow_x, elbow_y), (end_x, elbow_y)], fill=color, width=2)
        draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill=color)
        offset = 8 if side == "right" else -8
        anchor = "lm" if side == "right" else "rm"
        draw.text((end_x + offset, elbow_y), label, font=font, fill=color, anchor=anchor)
    canvas.save(args.render, optimize=True)


if __name__ == "__main__":
    main()
