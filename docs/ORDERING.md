# Ordering plan (Christmas 2026 deadline)

The owner wants the PCB from **JLCPCB, shipped Global Direct**, as a **bare board
only**. The owner hand-populates the components, so don't order JLC assembly (PCBA).
Nothing has been ordered. Each order below needs the owner's go-ahead.

## Schedule risk (checked 2026-11-28)

The target is finished gifts before Christmas, 2-3 weeks from now.

| Step | Typical time | Earliest done if started Mon 30 Nov |
|---|---|---|
| JLCPCB 4-layer bare PCB build | 4-5 working days (2-layer is quicker; 4-layer is slower) | ~4-7 Dec |
| Global Direct shipping (to US) | ~6-10 days, varies with peak season | ~11-17 Dec |
| LCSC parts (separate order, pick DHL/FedEx express) | 3-7 days | ~4-8 Dec |
| DigiKey/Mouser parts (US) | 1-3 days | ~2-4 Dec |
| Hand assembly + bring-up (docs/BRINGUP.md) | 2-3 evenings | ~14-20 Dec |

**Flag: the custom PCB fits the deadline only if nothing goes wrong.** Rev 1 has never been built.
If the first spin has a bug, there's no time to order a second one before Christmas.
I recommend running the Rev 0 fallback below in parallel. It uses the same
firmware and ready-made breakout boards that arrive in a few days.

The times above are typical, not quotes. Check JLCPCB's build time and Global Direct
estimate on the order page. In December, pay for faster build or shipping if it's offered.

## Rev 0 fallback (recommended in parallel)

Same firmware (`firmware/sdkconfig.defaults.rev0`). Wiring is in `firmware/README.md` under "Rev 0 breadboard wiring".
These are mainstream boards from US stock (Adafruit, DigiKey, Mouser), usually delivered in 2-5 days:

- ESP32-S3-DevKitC-1-N8R8 (Espressif dev board; any S3 DevKitC with PSRAM works)
- MAX98357A I2S amplifier breakout (e.g. Adafruit product 3006)
- 3.3 V microSD breakout. **It must be 3.3 V logic, not a 5 V-level-shifted Arduino module**
- Speaker, button, wires, and a small perfboard to make it permanent

One set per gift costs roughly $25-35, more than the custom PCB. In exchange it doesn't depend on
an untested board arriving in time. If the Rev C PCB works, the Rev 0 parts become dev hardware.

## Component availability (LCSC snapshot 2026-11-28, `reports/stock.csv`)

The parts cost is about $12 per board at qty-5 LCSC prices, excluding PCB, speaker, button and SD card.

| Part | Status | Action |
|---|---|---|
| **LDL1117S33R** (U3, 3.3 V LDO, SOT-223) | Rev C: LCSC C435835 ~42k, Mouser ~729k (2026-11-29) | fine. It replaces the AP63203WU-7 buck, which had no stock anywhere (Mouser lead time 224 days). The LDO also removed L1 and C3. |
| PTS810 tact switches (SW1-3) | LCSC 857 in stock | fine |
| ESP32-S3-WROOM-1-N8R8 | LCSC ~10k | fine |
| PESD3V3L1BA,115 (D3, SOD-323) | LCSC C54334012 in stock | fine. It replaces PESD3V3S1UL, which is the SOD882 package and wouldn't fit the pads (Gemini review F-01) |
| BSMD1206-150-6V (F1, 1.5 A PTC) | LCSC C883132 ~29k | fine. Rev 1 listed 1206L150THYR, which is not a real Littelfuse part number; the Mouser equivalent is 1206L150THWR (~58k) |
| Lamp parts: AO3400A (Q1), JK-SMD0805-020-30V (F2), 0805 0R (R27) | LCSC in stock (hundreds of thousands) | fine |
| Everything else | LCSC in stock (thousands) | fine |

Rev C: **everything is at LCSC**, so one order covers it (the lcsc column in `manufacturing/soundboard-bom.csv`). Order 2-3 spares of every
0603 passive and of U2 and U3 in case one is lost or damaged during hand assembly.

## Off-board parts (order now; fast shipping)

Exact SKUs haven't been chosen. Check that each one fits the board's specs:

- Speaker: 4 Ω, 3 W or more, wired leads (e.g. a 40-77 mm full-range driver). Crimp or solder a **JST-PH 2-pin** lead.
- Big momentary button: a lit arcade button, **5 V lamp version** (a "12 V" bulb barely lights on 5 V).
  The microswitch's **COM + NO** tabs go to J4 (button). The lamp's two tabs go to J5 (lamp: pin 1 +, pin 2 −).
  Most microswitches take 4.8 mm (.187") female spade terminals; some take 2.8 mm. Check yours.
  For bare LEDs or odd bulbs, see `hardware/SPEC.md` → "Arcade button lamp" (R25/R26 supply select, R27 limit).
- JST-PH 2-pin pigtails (2.0 mm pitch, not JST-XH): **3 per board** (speaker, button, lamp).
- microSD cards: 8-32 GB, FAT32. Format them with the SD Association formatter.
- USB-C power: a 5 V adapter that advertises 1.5 A or 3 A gets a higher volume cap. A PC port gets the default cap.
- Enclosure: not designed yet. Keep metal and the speaker magnet 15 mm or more from the antenna edge.

## Hand-assembly notes (owner populating)

- Use paste with a hotplate or hot air. A stencil is optional: a syringe of paste works for a small batch, and a stencil
  (JLC "SMT stencil") only saves time on bigger batches. Three parts are hard to solder with an iron alone:
  - **U2 MAX98357A TQFN-16, 3×3 mm, 0.5 mm pitch, exposed pad.** The pad must be soldered (GND and heat). Use paste and reflow.
    Run a thin bead of paste across each pin row and put only a few small dots on the center pad: too much paste floats the chip
    and bridges the pins. The two 0.3 mm thermal vias under the pad are open on top, so a little paste wicks into them.
    After reflow, check that U2 sits flat, then clear any pin bridges with flux and wick or a clean iron tip.
  - **J1 USB-C (16 pins, fine pitch).** Reflow, then inspect for bridges. Its rear shield stakes are shorter than the 1.6 mm board
    is thick, so flood all four shield slots with solder from both sides so the connector can't lift when you unplug the cable.
    Do this with the iron after the last hotplate pass: solder on the underside stops the board sitting flat on the plate.
  - **U1's ground pad.** Reflow it (it can't be reached with an iron), then inspect the edge pads for bridges.
- Assembly order: J1, F1, D1, C19, U3, C1, C2, C4 (power; leave C5 empty) → power up and check 3.3 V → U1 → USB enumerate →
  J2, U6, SD passives → U4, U2, amp passives → connectors. See `docs/BRINGUP.md`.
  On a hotplate, group these into at most 3 passes on the first board (power, then U1, then the rest), and do later boards in one
  pass. Every pass reheats the plastic connectors (J1, J2).
- DNP (leave empty): C5, C16, C17, C18, R18, R26. **Fit exactly one of R25 (5 V lamp) or R26 (3.3 V lamp).**

## JLCPCB settings (bare PCB)

Upload `manufacturing/soundboard-gerbers.zip` (written by `scripts/export.sh`; not committed).

| Setting | Value |
|---|---|
| Layers | 4 |
| Dimensions | 80 × 60 mm (auto-detected) |
| Thickness | 1.6 mm |
| Stackup | JLC04161H-7628 (or the default 4-layer). Impedance control isn't required (USB Full-Speed). |
| Min via hole size | **0.3mm/(0.4/0.45mm)** (the default; the board's smallest hole is 0.3 mm) |
| Surface finish | **ENIG** recommended for the fine-pitch TQFN/USB-C pads (HASL lead-free also OK) |
| Copper | outer 1 oz |
| Via covering | Tented (default) |
| Remove order number | Specify a location, or pay to remove it, so it doesn't land on the antenna or silk |
| PCBA | **No** |
| Stencil | Optional (syringe paste works for small batches) |
| Shipping | **Global Direct** |
| Quantity | 5 (JLC minimum) |

Check JLC's Gerber viewer against `manufacturing/render-top.png` before paying.
