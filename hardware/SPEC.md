# Soundboard Rev C: hardware specification

Status: **fabrication candidate. Not bench validated.** For the current state of each item, see
`reports/STATUS.md`. The source requirements are in `docs/HANDOFF.md`.

## Architecture

```
USB-C (J1) ─ VBUS ─┬─ TVS D1, 100n C19, ESD U5 (D+/D-)
                   └─ PTC F1 1.5A ─ +5V ─┬─ LDL1117 LDO U3 ── +3V3 ─ ESP32-S3-WROOM-1 U1, microSD J2
                                         └─ TPS22917 load switch U4 (GPIO15) ─ +5V_AMP ─ MAX98357A U2 ─ FB1/FB2 ─ J3 speaker
CC1/CC2 ─ 5.1k Rd (R1/R2) to GND, plus 10k (R3/R4) to ADC GPIO1/GPIO2 for source-current detection
Button: J4 (offboard) ─ 1k ─ GPIO8, with 10k pull-up. SW1 is an onboard button in parallel. D3 (PESD3V3L1BA, SOD-323) protects the line.
Lamp:   +5V ─ R25 (0R) ─┐                              (fit R25 OR R26, never both)
        +3V3 ─ R26 (DNP) ┴ LAMP_V ─ F2 200mA PTC ─ R27 (0R) ─ J5.1 ─ bulb ─ J5.2 ─ Q1 AO3400A drain (D4 clamp) ─ GND
        GPIO16 ─ R23 100R ─ Q1 gate, R24 100k to GND
```

The pin map is in `hardware/pinmap.json`, which is the single source of truth. The schematic
generator reads it, and so does the firmware, through the generated `firmware/main/pinmap.h`.

## Design sources

`scripts/design.py` is the authoritative connectivity: every part, MPN and pin-to-net connection.
Since 2026-11-29 the schematic drawing (`hardware/soundboard.kicad_sch`) is **laid out by hand in KiCad**
(`design.SCHEMATIC_HAND_MAINTAINED`). The generator writes its own copy to `build/generated/`, and
`scripts/build_hardware.sh` stops unless the hand schematic is electrically identical to it
(`scripts/check_sch_equiv.py`: same parts, fields and pin-to-net nodes; positions are ignored).
The PCB is built from the hand schematic's netlist, and every DRC checks schematic/PCB parity.

- To tidy the drawing: move things freely in KiCad. If `check_sch_equiv` or DRC parity complains, a pin changed.
- To change connectivity: edit `scripts/design.py` **and** draw the same change in KiCad, then run `scripts/all.sh`.
- Quick check without rebuilding: `kicad-cli pcb drc --schematic-parity hardware/soundboard.kicad_pcb`
  must report 0 schematic parity issues.

## Power budget (estimates, not measurements)

| Load | Rail | Typical | Peak | Basis |
|---|---|---|---|---|
| ESP32-S3 (radios off, 240 MHz) + PSRAM | 3V3 | 60 mA | 120 mA | Espressif datasheet ranges, no RF |
| microSD read | 3V3 | 30 mA | 100 mA (+ insertion inrush) | SD spec class. Card dependent |
| LED | 3V3 | 1.3 mA | 1.3 mA | (3.3-2.0)/1k |
| Button lamp (5 V bulb, R25) | 5V | 0 idle | ~20 mA typical, 200 mA max (F2 hold) | bulb dependent; measure in BRINGUP 5b |
| 3V3 total from 5V (LDO: input current = output current) | 5V | ~90 mA | ~220 mA | U3 dissipates (5.0-3.3) V x I: ~0.15 W typ, ~0.38 W peak |
| MAX98357A at the firmware volume cap | 5V_AMP | see below | | |

The amplifier's draw depends on the volume cap, which follows the USB-C source class read on CC.
Firmware owns the policy (`sb_power`).

| Source detected (CC voltage across 5.1k) | Cap | Approx. max output into 4 Ω | Approx. 5V draw (peaks) |
|---|---|---|---|
| Default USB (0.25-0.61 V) | -12 dB | ~0.2 W | ~0.1 A avg / 0.3 A pk |
| 1.5 A (0.70-1.16 V) | -6 dB | ~0.8 W | ~0.25 A avg / 0.6 A pk |
| 3.0 A (1.31-2.04 V) | -1.9 dB | ~2 W | ~0.6 A avg / 1.2 A pk |

The caps are provisional and must be measured on the bench (BRINGUP step 9). Rd alone does not entitle the board to
more than USB default current. Policy: on a PC port the board stays at the default cap.

**Inrush and USB capacitance.** On VBUS/+5V, the total effective capacitance at attach is C19 100 nF + C1 10 µF
(0805 X5R 25 V, about 6 µF at 5 V bias) + C2 100 nF + C7 1 µF + C6 1 nF, which comes to about 7.3 µF, under the 10 µF USB limit.
The 57 µF of amplifier bulk (C13/C14/C15) sits behind U4. U4's slew is set by C6 (CT) to roughly 4 ms, and U4 is enabled
by firmware after boot. R5 holds U4 off during reset.

**Amplifier SD_MODE sequencing.** SD_MODE may not exceed VDD_AMP + 0.3 V, so the order is:
AMP_PWR_EN high, wait 20 ms or more (TPS22917 t_ON is about 4 ms), then AMP_SD high. Power-down runs in reverse. R16 keeps SD_MODE low while
GPIO7 floats during reset, and R15 (1 kΩ) limits current if the sequence is violated.

## Key component decisions

| Item | Choice | Why |
|---|---|---|
| MCU | ESP32-S3-WROOM-1-N8R8 | Native USB (GPIO19/20) and certified module with antenna. N8R8: IO35-37 reserved, -40..65 °C. |
| Amp | MAX98357AETE+T (I2S variant, TQFN-16 + EP) | No MCLK needed. Left-channel mode via a 1 kΩ series resistor; firmware sends mono to both slots. 6 dB gain (GAIN_SLOT to VDD via R17); R18 is a DNP option for 12 dB. |
| 3V3 | LDL1117S33R fixed 3.3 V LDO, 1.2 A, SOT-223 (Rev C) | The Rev 1 AP63203 buck had no stock anywhere (Mouser lead 224 days, Nov 2026). With radios off the 3V3 load is ~220 mA peak, so an LDO costs ~0.2 W extra and removes the inductor, bootstrap cap and switch node. Tab stitched to the In2 +3V3 plane with 3 vias (θJA 56 °C/W, about +21 °C at peak). Output caps kept within ST's 1-22 µF stability plan: C4 10 µF, C5 DNP. If the 3V3 lamp option (R26) is used, a 200 mA lamp adds ~0.34 W in U3; prefer 5 V lamps. Re-evaluate before enabling Wi-Fi (TX peaks ~0.5 A). |
| Amp rail | TPS22917 load switch | Keeps amp bulk off VBUS at attach. Firmware can hard-off the amp. QOD via R22 100 Ω discharges the rail in about 15 ms. |
| SD | Hirose DM3AT push-push with detect, SPI mode | 10k pull-ups on CMD/DAT0-3 (DAT1/DAT2 unused but pulled up). 33 Ω on CLK. SRV05-4 ESD array. |
| USB ESD | USBLC6-2SC6 on D+/D- | CC lines are unprotected (accepted Rev 1 risk, see DECISIONS). |
| VBUS | SMF5.0A TVS + 1.5 A PTC (BHFUSE BSMD1206-150-6V, LCSC C883132; Littelfuse 1206L150THWR is the Mouser equivalent) | SMF5.0A clamps around 9.2 V at Ipp, above the 6 V abs max of U2/U4, so it covers ESD and short transients only. Don't use with non-compliant >5 V supplies. |

## Arcade button lamp

J5 (JST-PH 2-pin, bottom edge between SW1 and J3) powers the lamp of a lit arcade button.
The lamp is switched on its low side, so pin 1 is always at the supply and pin 2 is pulled to ground when it's on.

| Item | Default | Options |
|---|---|---|
| Supply (LAMP_V) | **R25 0R fitted: +5 V** | Move the 0R to R26 for **+3.3 V**. Never fit both: that shorts the 5 V and 3.3 V rails. This is printed on the back silkscreen. |
| Current limit | **R27 0R** (0805): for bulbs with a built-in resistor (the usual "5V" arcade lamp) | Bare LED: R27 = (V_supply − V_f) / I. Over-bright bulb: raise R27 or lower `SB_LAMP_MAX_PERCENT`. |
| Switch | Q1 AO3400A, Vgs = 3.3 V, Rds(on) < 48 mΩ at 2.5 V | 5.7 A rating, far above any lamp |
| Protection | F2 PTC 200 mA hold / 500 mA trip. A short on the lamp leads trips F2, not the main fuse F1, so the board keeps running. D4 (SMF5.0A) clamps ESD and transients on the switched lead. | |
| Reset state | R24 holds Q1 off while GPIO16 floats | |

"12 V" arcade bulbs barely light on 5 V. Buy the 5 V version, or replace the bulb with a 5 V T10/194 LED.
Drawing the lamp from 3.3 V adds load to the 3.3 V supply (U3). F2 limits that to 200 mA, which is within U3's 2 A rating.

## Stackup and rules

See `hardware/STACKUP.md` and `hardware/design_rules.json`.

## Mechanical (provisional)

- Board 80 × 60 × 1.6 mm, four M3 holes 4 mm in from the corners. A STEP model is in `manufacturing/`.
- The antenna is at the top edge, using the Espressif footprint keepout (all layers, 15 mm either side of the antenna).
  Don't put metal, the speaker magnet or the button wiring within 15 mm of the antenna. Radios are disabled in firmware,
  so this only matters if wireless is enabled later.
- USB-C on the left edge, microSD on the right edge (the card inserts from the right), JST-PH speaker and button connectors on the bottom edge.
- The enclosure, button and speaker haven't been chosen. Connector positions are not final until they are.
  **Not manufacturing-ready for an enclosure.**

## Known limitations

- Hot insertion of the SD card is not supported. Insert or remove the card with power off. The card-detect polarity is unverified.
- USB D+/D- were autorouted as separate nets: not impedance-controlled or length-matched. That is acceptable for 12 Mbit/s Full Speed.
- A few signal vias have no adjacent GND return via because of congestion (kicad-happy RP-001, 4 nets). See DECISIONS.
- The board was autorouted (Freerouting) and checked with DRC, plus visual review of renders. It still needs a human layout review.
