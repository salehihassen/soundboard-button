# TODO

## Wi-Fi / Bluetooth + GPIO changes (not started)

Goal: let the ESP32-S3 use its radios, make some GPIO changes (to be decided), and give the 3V3 rail enough power for both.
The Rev D silkscreen update uses Rev C's electrical design (LDL1117 LDO, radios compiled out).

### Why Rev C can't just turn the radios on

- Rev C's 3V3 budget assumes no RF: about 220 mA peak (`hardware/SPEC.md`). Espressif asks for a 3V3 supply that can
  deliver at least 500 mA, and Wi-Fi TX bursts are several hundred mA on their own. Add the SD card and the 3V3 peak is about 0.65 A.
- With the LDO, (5.0 - 3.3) V x 0.65 A is about 1.1 W in bursts, and about 0.3-0.5 W on average while Wi-Fi is connected. The LDL1117
  can technically do this (1.2 A rated, θJA 56 °C/W). It's a poor fit because all that heat sits inside a **PLA enclosure**,
  and PLA softens at about 55-60 °C.
- On a USB port with the default 500 mA budget, a full-volume amp peak plus a Wi-Fi TX burst can exceed what the port allows.

### Recommended power fix: go back to a synchronous buck, chosen for stock this time

Stock checked 2026-11-29 (LCSC search script + Mouser API). Recheck before committing to a part.

| Option | Part | In stock | Notes |
|---|---|---|---|
| **1st choice** | **TI TLV62569DBVR**: 2 A sync buck, SOT-23-5, 2.5-5.5 V in, adjustable (FB divider) | LCSC C141836 **~437k** (~$0.07), Mouser **~27.7k** (~$0.28) | Huge stock at both, easy to hand-solder, and it needs only a 2.2 µH-class inductor plus ceramics. Abs max VIN 6 V, the same limit U2/U4 already have on +5V. |
| 2nd | Diodes AP62200WU-7: 2 A sync buck, TSOT-26, 4.2-18 V in | LCSC C1323282 ~19.6k, Mouser ~287k | Tolerates much more input abuse. Min VIN 4.2 V is tight on a sagging USB port once the F1 drop is included. |
| 3rd | Silergy SY8089AAAC: 2 A sync buck, SOT-23-5 | LCSC C78988 ~35k; not at Mouser | Common on Chinese dev boards. Single-source distribution. |
| Small/1 A | TI TPS62A01DRLR: 1 A, SOT-563 | LCSC ~26k, Mouser ~54k | 1 A is enough, but SOT-563 is harder to hand-solder. |
| Fallback | Keep the LDL1117 LDO | already on the board | Only if Wi-Fi is used briefly (e.g. OTA updates or provisioning), not left connected. Add copper or vias for heat. |

Skip these (no stock or long lead, 2026-11-29): AP63203WU-7 (the Rev 1 part), TPSM82821/82822, MP2145, TPS62A02 (659 left).

**Inductor: source it before designing around it.** This is what went wrong in Rev 1: L1 had only 10 in stock.
- Mouser has Murata DFE252012F-2R2M=P2 (~105k, 2.5x2.0 mm) and Vishay IHLP1616BZER2R2M11 (~7.5k).
  Coilcraft XAL/XFL4020 is sold direct from Coilcraft.
- LCSC's MPN search found none of the usual 2.2 µH 4x4 mm parts, so check LCSC by hand. Order
  the inductor at the same time as the regulator, with spares.
- Use the inductance, saturation current and output capacitance from the TLV62569 datasheet's design example. Don't use these notes for that.

### On/off switch (Rev C has none)

Rev C is on whenever USB is plugged in; unplugging is the only off. Options, cheapest first:

1. **No board change: an inline USB-C cable switch.** It works with Rev C as is.
2. **Firmware soft-off, possible on Rev C.** A long press puts the ESP32 in deep sleep: amp rail off (AMP_PWR_EN low;
   U4 is off thanks to its 100k pulldown) and lamp off. The button wakes it again: GPIO8 is RTC-capable, so it can be an ext0
   wake source. That isn't a true zero: the LDO, pull-ups and the SD card still draw a little. Measure it in bring-up.
3. **Hardware switch for a future electrical revision.** Two choices:
   - A slide switch in series with +5V after F1, rated ≥ 1.5 A, at a board edge that's reachable through the enclosure.
     Check stock before choosing a part.
   - A soft-latch power circuit (press to turn on, hold to turn off) built around a load switch, if a true zero standby draw matters.

- [ ] Decide on an on/off approach (above). If hardware, add the switch to the enclosure CAD (`enclosure/parameters.toml`) and to the power path in `hardware/SPEC.md`.

### Volume control (requested 2026-12-03)

The MAX98357A has no analog volume input, and its gain pin only selects a fixed gain. So volume stays digital in firmware:
the ESP32 scales the samples, and a knob or slider just sets the level. It still sits under the USB power volume cap (`sb_power`).

- **Rotary encoder (recommended).** Panel-mount, on any 2 free digital GPIOs, so ADC pins don't matter. Turning it sets the level.
  If it has a push switch, that could also serve as the soft on/off from the section above.
- **Potentiometer or slide pot.** One analog pin, with the pot across 3V3/GND and its wiper on the pin. The pin must be on ADC1
  (GPIO1-10), because ADC2 stops working once Wi-Fi is on. All of ADC1 is already used except GPIO3, which is a strapping pin, so a pot
  forces pin changes. Plan it alongside the GPIO changes below.
- Board side: an off-board control on a JST-PH connector, like J3/J4/J5, plus an opening in the enclosure (`enclosure/parameters.toml`).
  Check that the panel-mount part's depth clears the button mechanism and speaker.

- [ ] Choose encoder or pot, assign its GPIOs in `hardware/pinmap.json`, add the connector, and add the firmware volume input.

### Avoid leadless amp packages (requested 2026-12-21)

Rev C bring-up showed that U2's TQFN pads stick out only about 0.3 mm past the body. Pins 7, 8 (+5V_AMP) and probably 2 (GAIN)
didn't wet after reflow, and the iron can't reach them. The MAX98357A only comes in TQFN and WLP, so for Rev D:

- Use an I2S class-D amp in a leaded package (SOIC/SOP/MSOP-class) that can be soldered with an iron, or put a pre-assembled
  amp breakout (e.g. a MAX98357A board) on a pin header instead of the bare chip.
- More generally, avoid leadless packages (QFN/DFN/WLP/BGA) whose pads barely clear the body, unless they come on an adapter board.
  The ESP32-S3-WROOM-1 module and the 16-pin USB-C receptacle (J1) were fine to hand-assemble and can stay.

- [ ] Choose the Rev D amp (leaded part or breakout). Check its datasheet and US stock (Mouser/DigiKey), then update
      `hardware/SPEC.md`, `docs/ORDERING.md`, the firmware pin/I2S config if it changes, and the enclosure if a breakout needs room.

### Bigger USB-C shield pads (requested 2026-12-23)

Rev C bring-up: J1's four shield pads (stock `USB_C_Receptacle_HRO_TYPE-C-31-M-12`) are 1.1 mm wide around
0.65 mm slots, so the copper ring is only about 0.2 mm wide. Solder balled up on the connector shell instead of wetting
the pad, and on one board the connector tore off and took the shield pads, one VBUS pad, one GND pad and B6 (USB_DP) with it.
The shield pegs are also shorter than the 1.6 mm board, so they never come out the back.

- [ ] Enlarge J1's shield pads (wider copper ring, both sides) so an iron can heat them and solder can wet them. Keep the stock
      slot sizes and check clearance to the signal pads. The stock footprint can't be edited, so this needs a
      project footprint or an override in `scripts/gen_pcb.py`; record it in `reports/DECISIONS.md`.

### Rev D checklist

- [ ] Verify that every footprint on the final Rev D board has a readable reference designator on its component-side
      silkscreen, including DNP parts, test points, and mounting holes. Place each label close to its footprint
      and align it with a footprint edge or centerline for easy BOM lookup during hand assembly. Review the
      fabrication plots after any placement or routing changes.
- [ ] Decide the GPIO changes and update `hardware/pinmap.json`, which feeds the schematic and `firmware/main/pinmap.h`.
- [ ] Choose the buck and inductor. Re-check LCSC and Mouser stock, download the datasheets into
      `hardware/datasheets/MANIFEST.md`, and size L, CIN, COUT and the FB divider from the datasheet.
- [ ] Layout: tight hot loop (CIN at VIN/GND, short SW node, inductor next to the pin), SW node away from the antenna
      and I2S. Keep the ESP32 antenna keep-out clear, including speaker magnet and metal ≥ 15 mm (`docs/ORDERING.md`).
- [ ] 3V3 bulk: Espressif's guide puts 22 µF + 0.1 µF at the module. Check that the buck's COUT range covers the total.
- [ ] Update the power budget in `hardware/SPEC.md` for RF peaks. Re-check F1 (1.5 A hold): amp peak 1.2 A plus a 3V3 burst
      of about 0.5 A in at 5 V.
- [ ] Power policy (`sb_power`): on a default USB port (no 1.5 A/3 A CC advertisement), limit Wi-Fi TX power or the volume cap, or
      keep radios off, so peaks stay inside 500 mA.
- [ ] Firmware: drop the radio exclusion from `MINIMAL_BUILD` (`firmware/CMakeLists.txt`, `sdkconfig.defaults`), check the
      app partition size (the Wi-Fi/BLE stacks add several hundred KB), and check the brownout threshold.
- [ ] Enclosure: no metal or foil near the antenna end. Check that the PLA shell walls near the module don't detune it badly.
- [ ] The schematic is hand-maintained: draw the changes in KiCad and mirror them in `scripts/design.py`, so that
      `scripts/check_sch_equiv.py` passes (`hardware/SPEC.md`, "Design sources").
- [ ] Bring-up: measure the 3V3 ripple and buck temperature during sustained Wi-Fi TX, and look for audio noise from the SW node.
