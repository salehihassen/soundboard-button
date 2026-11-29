"""Slice the exports using the official MK4 profile bundled with PrusaSlicer."""

import argparse
import configparser
import json
import os
import re
import subprocess
from pathlib import Path

from model import HERE


def inherited_profile(bundle, kind, name):
    section = bundle[f"{kind}:{name}"]
    options = {}
    for parent in section.get("inherits", "").split(";"):
        if parent.strip():
            options.update(inherited_profile(bundle, kind, parent.strip()))
    options.update({key: value for key, value in section.items() if key != "inherits"})
    return options


def statistics(gcode):
    summary = {}
    roles = set()
    for line in gcode.read_text().splitlines():
        if line.startswith(";TYPE:"):
            roles.add(line.removeprefix(";TYPE:"))
        for pattern, key, parse in [
            (r"; filament used \[g\] = ([\d.]+)", "grams", float),
            (r"; estimated printing time \(normal mode\) = (.*)", "time", str),
        ]:
            if found := re.fullmatch(pattern, line):
                summary[key] = parse(found[1])
    assert "grams" in summary and "time" in summary
    assert not any(role.startswith("Support material") for role in roles), roles
    return summary | {"cost_usd": round(summary["grams"] * 0.05, 2),
                      "support_extrusions": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path, help="scratch directory for G-code and profiles")
    parser.add_argument("--out", type=Path, default=HERE / "out", help="STL directory")
    parser.add_argument("--report", type=Path, default=HERE / "slice-results.json")
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    bundle = configparser.ConfigParser(interpolation=None, delimiters=("=",), strict=False)
    profile_path = Path(os.environ["SOUNDBOARD_PRUSA_PROFILES"])
    with profile_path.open() as source:
        bundle.read_file(source)

    profiles = {
        "printer": "Original Prusa MK4 0.4 nozzle",
        "print": "0.20mm QUALITY @MK4 0.4",
        "filament": "Prusament PLA @PG",
    }
    settings = {}
    for kind, name in profiles.items():
        settings.update(inherited_profile(bundle, kind, name))
    settings.update({
        **{f"{kind}_settings_id": name for kind, name in profiles.items()},
        "fill_density": "18%",
        "perimeters": "3",
        "support_material": "0",
        "support_material_auto": "0",
        "binary_gcode": "0",
        "gcode_comments": "1",
        "thumbnails": "",
    })
    assert settings["layer_height"] == "0.2" and settings["nozzle_diameter"] == "0.4"
    config = args.work / "mk4.ini"
    config.write_text("".join(f"{key} = {value}\n" for key, value in sorted(settings.items())))

    report = {"slicer": subprocess.check_output(["prusa-slicer", "--help"], text=True).splitlines()[0],
              "profiles": profiles, "layer_mm": 0.2, "infill_percent": 18, "perimeters": 3,
              "jobs": {}}
    for name in ("mk4-single-set", "top-shell", "base-tray", "speaker-clamp",
                 "button-test-coupon", "d2-light-pipe"):
        gcode = args.work / f"{name}.gcode"
        extra = ["--brim-width", "5"] if name == "d2-light-pipe" else []
        result = subprocess.run(
            ["prusa-slicer", "--export-gcode", "--load", str(config), "--threads", "4",
             "--loglevel", "3", "--output", str(gcode),
             *extra, str(args.out / f"{name}.stl")],
            check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        print(result.stdout, end="")
        messages = list(dict.fromkeys(
            re.sub(r"^\[[^\]]+\] \[[^\]]+\] ", "", line.strip())
            for line in result.stdout.splitlines()
            if re.search(r"warn|floating|unprintable", line, flags=re.I)
        ))
        assert not any("print stability issues" in message for message in messages), messages
        job = statistics(gcode) | {"messages": messages}
        report["jobs"][name] = job
        print(f"{name}: {job}", flush=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
