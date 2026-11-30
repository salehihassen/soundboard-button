# Independent review brief (e.g. Gemini Neon in Antigravity)

## How to run it

1. In Antigravity, open the folder `~/sideprojects/soundboard-button` on j2 as the workspace.
   Use the latest commit on `main`; everything is committed.
2. Choose Gemini Neon and paste the prompt below as one message.
3. Ask it to save its report as `reports/review-gemini-neon.md`, then bring the report back to Claude
   (or reopen WORK-246) to triage the findings.

The reviewer needs no network access, except to fetch datasheets. It must not edit design files.

## Prompt to paste

```text
You are an independent senior electronics + firmware reviewer. Review this repository read-only,
except for writing your report to reports/review-gemini-neon.md. Do not modify, regenerate, reformat
or "fix" any other file, do not run scripts/all.sh, do not order anything, and do not flash hardware.

Project: a USB-C powered MP3 soundboard button. ESP32-S3-WROOM-1-N8R8, MAX98357A I2S Class-D amp
(TQFN-16), Hirose DM3AT microSD in SPI mode, LDL1117 3.3 V LDO (Rev C; was AP63203 buck), TPS22917 load switch for the amp rail,
4-layer 80x60 mm board (F.Cu signal / In1 GND / In2 +3V3 / B.Cu signal). Arcade button lamp output
J5: AO3400A low-side switch on GPIO16 PWM, supply selected by 0R links R25 (+5V) / R26 (+3V3, DNP),
200 mA PTC F2, series resistor R27 (0R default), SMF5.0A clamp D4. Board was produced by
generators (scripts/design.py -> gen_schematic.py -> gen_pcb.py -> Freerouting via route.py).
The owner will order a bare PCB from JLCPCB and hand-assemble it, aiming to finish gifts within ~3 weeks.
Nothing has been bench tested.

Read first: README.md, hardware/SPEC.md, reports/STATUS.md, reports/DECISIONS.md, docs/HANDOFF.md
(original requirements), hardware/pinmap.json, scripts/design.py (all parts, MPNs, nets).
Design files: hardware/soundboard.kicad_sch, hardware/soundboard.kicad_pcb (KiCad 10 S-expression text),
manufacturing/soundboard-schematic.pdf, manufacturing/board-layers/*.pdf, manufacturing/render-*.png,
manufacturing/gerbers/, manufacturing/soundboard-bom.csv, reports/erc.rpt, reports/drc.rpt,
reports/kicad-happy/*.txt (another tool's findings, already triaged in DECISIONS.md), reports/stock.csv.
Firmware: firmware/README.md, firmware/main/*.c, firmware/components/sb_core/, tests/.

Review for, in priority order:
1. Anything that would make the first PCB spin dead or dangerous: wrong pinouts or footprints vs the
   manufacturer datasheets (especially USB-C HRO TYPE-C-31-M-12, DM3AT, USBLC6-2SC6, SRV05-4,
   MAX98357A TQFN + EP, LDL1117 SOT-223, TPS22917 SOT-23-6, ESP32-S3-WROOM-1 pads 1-41),
   power-path errors, strapping-pin misuse (GPIO0/3/45/46), PSRAM/flash pin conflicts, USB D+/D- swap,
   CC configuration, SD pull-ups/CS, amplifier SD_MODE/GAIN configuration and power sequencing,
   button lamp circuit (AO3400A SOT-23 pinout, gate pull-down, R25/R26 rail-select hazard, F2/D4 ratings).
2. Layout risks: LDO thermal path (tab vias to In2 +3V3), decoupling placement, antenna keepout,
   GND return paths, speaker/BTL routing, thermal pad and vias under U2, connector orientation at the
   board edges (USB-C mouth left, microSD insertion right, JST-PH bottom), hand-solderability.
3. Firmware/hardware mismatches: pinmap.json vs schematic vs firmware/main/pinmap.h, active levels,
   amp enable sequencing (AMP_PWR_EN GPIO15 before AMP_SD GPIO7), card-detect, ADC CC sensing thresholds.
4. Firmware behaviour against docs/HANDOFF.md section 2 (gestures, no-repeat random, latest-wins
   interruption, error handling, no SD writes, unsupported sample rates).
5. BOM / sourcing problems for a 2-3 week deadline (out-of-stock, wrong MPN for footprint, packages
   unrealistic to hand-solder).

For every finding give: severity (BLOCKER / MAJOR / MINOR / NIT), file and reference designator or
net or line, what is wrong, evidence (quote the datasheet section/table/page or the exact file line),
and a concrete fix. Mark anything you could not verify as UNVERIFIED instead of guessing. Do not
repeat items already accepted in reports/DECISIONS.md unless you disagree, and say why.
End with a one-paragraph verdict: is it reasonable to order this PCB now, yes or no, and what must
change first.
```
