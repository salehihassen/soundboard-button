# Rev 1 physical bring-up checklist (human gate)

None of this has been done yet. Record the results in `reports/bench/YYYY-MM-DD.md`, with measured values,
card models and firmware commit. Don't mark anything "bench verified" until the step passes.

Equipment: bench supply with current limit (or a USB-C power meter), multimeter, magnifier or microscope.
An oscilloscope helps.
**The speaker output is bridge-tied (BTL). Never connect a grounded scope probe or the ground clip to SPK+ or SPK-.**
Measure differentially, or measure each output against GND with only the probe tip.

## 0. Bare board (before soldering)

- [ ] Visual check against `manufacturing/render-top.png`. Board ID and orientation look correct.
- [ ] Resistance from VBUS, +5V, +3V3 and +5V_AMP (test pads TP1/TP2/TP3/TP13) to GND (TP4): open, no shorts.

## 1. Power stage only (U3, L1, C1-C5, F1, D1, C19, J1)

- [ ] Inspect the solder joints and check for shorts on J1 pins.
- [ ] Supply 5.0 V through J1 (a USB-C breakout or meter) with a **100 mA** current limit.
- [ ] TP2 (+5V) ≈ 5.0 V. TP3 (+3V3) = 3.27-3.33 V. No-load input current < 10 mA.
- [ ] Load +3V3 with 33 Ω (100 mA): the rail stays in spec and U3 stays only slightly warm.

## 2. MCU (U1, C8-C10, R6, R7, SW2, SW3, U5, R1-R4)

- [ ] Current limit 300 mA. Idle current is recorded.
- [ ] The PC enumerates `303a:1001` (USB Serial/JTAG) or `303a:0002` in download mode. Hold BOOT and tap RESET to enter download mode.
- [ ] Flash: `cd firmware && idf.py -p /dev/ttyACM0 flash monitor`. Console boot log appears.
- [ ] EN reset via SW2 works. Recovery flash works from a "bricked" state using BOOT+RESET.

## 3. microSD (J2, U6, R8-R14, C11, C12)

- [ ] With power off, insert a card prepared by `scripts/make_test_card.sh`. Boot. The log shows the mount and the number of files indexed.
- [ ] **Card-detect polarity:** read GPIO14 with and without a card. Set `CONFIG_SB_CARD_DETECT_*` to match and record it.
- [ ] Measure +3V3 droop on card insertion (scope on TP3) and record it.

## 4. Amplifier (U4, C6, C7, R5, R22, U2, C13-C15, R15-R17, FB1, FB2, J3)

- [ ] Before connecting the speaker: TP13 (+5V_AMP) is 0 V until firmware enables it, then rises slowly (about 4 ms).
- [ ] SD_MODE (U2 pin 4) is 0 V idle and about 3.2 V while playing. It must never be high while +5V_AMP is 0.
- [ ] Connect a 4 Ω speaker. Short press: a random sound plays. Listen for pops at boot, start and stop.
- [ ] U2 temperature after 5 minutes of continuous loud playback (finger test / IR thermometer).

## 5. Button and LED (J4, SW1, R19-R21, D2, D3)

- [ ] LED ready/error patterns match `firmware/README.md`.
- [ ] Gestures, with both the onboard SW1 and the offboard button on 1 m leads.

## 6. Acceptance test matrix (handoff §7)

| Test | Target | Result |
|---|---|---|
| Short/long press, rapid presses | Exactly one correct event per gesture; interruption works | |
| 100 random selections | No immediate repeats with >1 valid file; every file plays at least once | |
| 3 FAT32 cards (8-32 GB, different brands) | Mount and play reliably; record card model and latency | |
| Missing favorite / empty folder / corrupt file / no card / card removed while playing | No crash or reboot loop; LED error code; documented recovery | |
| 100 cold boots, 1000 playback events | No hangs or watchdog resets (record the counts) | |
| PC USB port vs 5 V/3 A charger | Volume cap follows the detected class; no brown-out resets at loud playback | |
| Audio | No clipping at the normal cap, no objectionable pop, no excessive heating | |
| Latency | p95 short-release-to-audible ≤ 150 ms; long-threshold-to-audible ≤ 150 ms (phone slow-mo video or scope) | |
| Power | Record idle and peak 5 V current per source class; rails within datasheet limits | |

If a test fails, file the issue against WORK-246 and don't hand out units that failed a safety
test (thermal or power).
