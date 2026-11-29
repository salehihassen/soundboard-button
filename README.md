# Soundboard button

A USB-powered button that plays MP3s from a microSD card. A **short press** plays a random
file from `/sounds`. **Holding for 500 ms** plays `/favorite.mp3` once. A lit arcade button's
lamp (J5) lights while a sound plays and fades out afterwards.
ESP32-S3-WROOM-1 + MAX98357A I2S amplifier + microSD (SPI) on a 4-layer, 80×60 mm board.

> **Status: fabrication candidate. Not bench validated.** See [reports/STATUS.md](reports/STATUS.md).
> Ticket: Kaneo WORK-246. The original spec is in [docs/HANDOFF.md](docs/HANDOFF.md).

## Quick start

```bash
nix develop                     # KiCad 10.0.8, kicad-python (pcbnew), Freerouting, ESP-IDF v5.5.2
# Firmware
cmake -S tests -B tests/build -G Ninja && cmake --build tests/build && ctest --test-dir tests/build
cd firmware && idf.py set-target esp32s3 build      # flash: idf.py -p /dev/ttyACM0 flash monitor
# Hardware (regenerate -> ERC -> PCB -> route -> DRC -> exports -> kicad-happy -> stock check), ~4 min
./scripts/all.sh
# Checks only, no exports (what CI runs on PRs and pushes to main)
nix develop .#ci -c ./scripts/check_hardware.sh
# Test SD card contents
./scripts/make_test_card.sh /tmp/card
```

`nix develop .#hardware` and `nix develop .#test` are smaller shells.

## Layout

| Path | What |
|---|---|
| `hardware/pinmap.json` | **Single source of truth** for MCU pins (schematic + firmware `pinmap.h`) |
| `scripts/design.py` | **Authoritative electrical design**: every part, MPN, net |
| `hardware/soundboard.kicad_{sch,pcb,pro}` | Generated native KiCad 10 files. Don't hand-edit; regenerate |
| `hardware/SPEC.md`, `STACKUP.md`, `bom.csv`, `datasheets/MANIFEST.md` | Design notes, power budget, BOM, datasheet evidence |
| `firmware/` | ESP-IDF app + `components/sb_core` (portable, host-tested). See [firmware/README.md](firmware/README.md) |
| `tests/` | Host unit tests (CTest) |
| `scripts/` | Generators, router, exports, review, stock check, test-card maker |
| `reports/` | ERC/DRC, build and test logs, kicad-happy review, stock snapshot, STATUS, DECISIONS |
| `manufacturing/` | Gerbers (zip), drills, BOM, CPL, schematic PDF, layer PDFs, STEP, renders, SHA256SUMS |
| `docs/ORDERING.md` | JLCPCB (Global Direct, bare PCB) order plan, supplier split, **Christmas schedule risk** |
| `docs/BRINGUP.md` | Physical bring-up checklist and acceptance matrix (human gate) |
| `docs/REVIEW_BRIEF.md` | Brief for an independent AI or human review |
| `docs/JLCPCB_ASSEMBLY.md` | Optional JLCPCB assembly (PCBA): upload files, order settings, placement checks |
| `docs/TODO.md` | Planned work: **Rev D** (Wi-Fi/BLE, GPIO changes, in-stock buck for the 3V3 rail) |

## Safety notes

- The speaker output is bridge-tied. Neither terminal is ground. Never attach a grounded scope clip.
- Insert or remove the SD card with power off (hot-swap isn't claimed).
- Button lamp supply: fit **either** R25 (5 V) **or** R26 (3.3 V), never both (that shorts the rails).
- Nothing has been ordered or flashed. Physical validation is a human step.
