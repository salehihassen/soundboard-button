# Decisions, deviations and waivers

## Tooling

| Decision | Rationale |
|---|---|
| KiCad **10.0.8** from nixpkgs (flake-locked) | This is the handoff's pinned version. `nix develop` provides `kicad-cli`, plus `kicad-python` for `import pcbnew` with the matching CPython. |
| **Generated** native KiCad files (`scripts/design.py` → `gen_schematic.py` → netlist → `gen_pcb.py` → `route.py`) | The handoff allows a generator if its output is checked in. Symbols, footprints and pin numbers are copied from the stock KiCad 10 libraries, never typed by hand. Parity is checked by `kicad-cli pcb drc --schematic-parity`. |
| Freerouting **2.6.0** (nixpkgs), DSN/SES via the pcbnew API | Autorouting is accepted only after KiCad DRC, parity and visual review. Inner layers are plane-type, so GND and +3V3 go to the planes through vias. Outer GND pours are added after routing, which forces every GND pad onto its own via. |
| kicad-happy **v3.0.2 @ 6b9767e** run as plain scripts (`scripts/review_kicad_happy.sh`) | It's the only endorsed agent skill. Running it from a pinned project-local clone avoids a global install. No procurement or API credentials are used. Its LCSC client did the stock check. |
| ESP-IDF **v5.5.2** via mirrexagon/nixpkgs-esp-dev (own nixpkgs pin) | Following our nixpkgs pulled in an insecure python3.14-ecdsa, so esp-dev keeps its own pin. |
| `esp_audio_codec ==2.6.2` | Espressif's decoder, per the handoff. Its licence is limited to Espressif chips. |

## Hardware deviations from the handoff

| Handoff | Rev 1 | Why |
|---|---|---|
| 0.25 mm general clearance | 0.20 mm default, 0.15 mm board minimum | The 0.5 mm-pitch TQFN and USB-C pads have 0.2-0.25 mm gaps. That is still far above JLC's 0.09 mm capability. |
| 0.3 mm minimum drill | 0.2 mm allowed | The stock MAX98357A thermal-via footprint uses 0.2 mm. Routed vias are all 0.3/0.4 mm. |
| USB 90 Ω differential | Not impedance-controlled. 0.2 mm traces, routed as separate nets | ESP32-S3 USB is Full-Speed only (12 Mbit/s), and the run is short. |
| Hardware or software mono | Software: SD_MODE "left" mode, mono written to both slots | This avoids relying on the ±8 % internal pull-down for the (L+R)/2 threshold window. |
| "LCSC-ready BOM" | The owner hand-populates and buys from several suppliers (see docs/ORDERING.md) | Owner instruction 2026-11-28. |
| USBLC6-4SC6 for SD ESD | SRV05-4 (ProTek SRV05-4-P-T7) | Pin-compatible and in stock at LCSC. The USBLC6-4SC6 isn't listed there. |
| 10k UNI-ROYAL 0603WAF1002T5E | Yageo RC0603FR-0710KL | LCSC stock was 0 on 2026-11-28. |
| (initially recalled) LCSC codes | Corrected via LCSC lookup | 10 of the codes I recalled from memory mapped to the wrong parts. `scripts/check_stock.py` now checks MPN against the LCSC code. |

## Arcade button lamp (added 2026-11-28, owner request)

| Decision | Rationale |
|---|---|
| Low-side AO3400A (Q1) on GPIO16, LEDC PWM | Lit arcade buttons have a separate 2-tab lamp, usually a "5V" or "12V" wedge bulb with its own resistor. A GPIO can't supply its ~20 mA, so a logic-level MOSFET switches the lamp's negative lead. GPIO16 is free and not a strapping pin. R24 (100k) keeps the lamp off through reset. |
| Supply select by 0R links: R25 → +5V (fitted), R26 → +3V3 (DNP) | The owner has several button types and asked for a 3.3 V option. 0R links are DRC-clean and easy to hand-solder, unlike a bridged solder-jumper footprint. Fitting both shorts the rails. That hazard is printed on the back silkscreen and covered in BRINGUP 5b. |
| R27 0805 series resistor, 0R default | Adjustable current limit for bare LEDs or over-bright bulbs. Software dimming (`SB_LAMP_MAX_PERCENT`) covers most cases without a soldering iron. |
| F2 200 mA PTC (JK-SMD0805-020-30V), D4 SMF5.0A clamp | The lamp leads leave the board. A short on them trips F2, not the main fuse F1, so playback keeps working. D4 reuses a BOM part to clamp ESD on the switched lead (AO3400A Vds 30 V). |
| Connector GND pins (J3/J4/J5) get a solid zone connection | The re-route left J4's GND pin with a single thermal spoke (`starved_thermal`). A solid connection also helps with wire strain. It's harder to solder by hand, so preheat or use a bigger tip. |
| The board was re-routed | Adding J5 changed the netlist, so the earlier candidate (486 segments) was replaced. The new committed board is the release candidate and needs a fresh human or Gemini Neon review. |

## Rev D silkscreen (2026-12-19)

The owner requested a board-side BOM reference at every footprint for hand assembly.
Rev D uses native KiCad reference fields on the component-side silkscreen, including DNP
footprints, test points, and mounting holes. Each reference is positioned against its
footprint in `scripts/gen_pcb.py`. The front-side test-point key maps TP numbers to signal names.
The silkscreen-only generator preserves the reviewed Rev C placement, routing and schematic.

## Rev C: buck replaced by an LDO (2026-11-29, supply)

The AP63203WU-7 had 0 stock at LCSC, and on 2026-11-29 Mouser showed 0 stock with a 224-day lead time
(the owner found none anywhere). Rev 1 chose it as a familiar low-part-count reference design;
availability was checked only at the end, and the "buy at DigiKey/Mouser" advice wasn't verified. That was the mistake.

- U3 is now ST **LDL1117S33R** (SOT-223, 1.2 A, 18 V max in), LCSC C435835 (~42k) and Mouser (~729k).
  The KiCad `AMS1117-3.3` symbol is used because it has the same pinout (1 GND, 2/tab VOUT, 3 VIN).
- Removed: L1 (the other at-risk part, 10 at LCSC), C3 bootstrap, nets BST_3V3/SW_3V3, the +3V3 PWR_FLAG.
- Why an LDO is acceptable: radios are compiled out, and the 3V3 peak is ~220 mA (SPEC power budget):
  (5.0 - 3.3) V x 0.22 A = 0.38 W. The tab has 3 locked vias to the In2 +3V3 plane. Cost: about 0.2 W more
  heat than the buck at typical load, and no headroom for Wi-Fi TX (revisit before enabling radios).
  Headroom: worst-case VBUS 4.4 V minus the F1 drop leaves about 0.9 V over 3.3 V, above the LDL1117 dropout at this current.
- Datasheet (ST DocID030319 Rev 1, via the Octopart mirror; st.com blocks scripted downloads): θJA 56 °C/W (SOT-223),
  dropout 350 mV typ / 600 mV max at 1.2 A, stability plan characterised for COUT **1-22 µF** with ESR ~0.02-10 Ω (Fig. 20/21).
  At 0.38 W the junction rises about 21 °C over ambient.
- Output capacitance kept inside the characterised range: C4 at the LDO is now 10 µF and C5 (22 µF) is DNP.
  The rail keeps C8 22 µF (Espressif module bulk) and C11 10 µF: ~42 µF nominal, ~25 µF effective at 3.3 V DC bias.
  Bench check (BRINGUP step 1): scope +3V3 for ringing on SD insertion and at boot.
- F1: Rev 1's `1206L150THYR` is not a real part number (the Littelfuse part is 1206L150THWR). Rev C uses
  BHFUSE BSMD1206-150-6V (LCSC C883132, 1.5 A hold / 3 A trip, 6 V, same 1206 footprint).

## Hand-maintained schematic (2026-11-29, owner)

The owner rearranged the schematic in KiCad for readability (Button / LED area). The netlist comparison against
the committed version found one electrical difference: SW1's pins were swapped (pin 1 GND, pin 2 BUTTON).
A push button is symmetric, so the drawing was kept:

- `design.py` SW1 now matches the drawing. In the PCB, SW1's footprint is rotated 180°, which puts pin 2's pads
  exactly where pin 1's were. All tracks and vias are unchanged (checked in pcbnew), and the copper, mask, paste
  and drill Gerbers carry the same geometry, apart from the order of SW1's four pads. Only SW1's silk label moved.
- The generator no longer overwrites the hand schematic (see SPEC "Design sources"). ERC waivers are taken from
  the KiCad-maintained project file, because they are keyed by schematic position.

## JLCDFM report triage (2026-11-29, Rev C intermediate Gerbers)

Thresholds come from JLCPCB's capabilities page (2026-11-29): SMD pad-to-pad 0.15 mm (different nets), pad to silkscreen
0.15 mm, silkscreen line 0.15 mm or wider, plated slot 0.35 mm or wider (multi-layer).

The owner ran JLCPCB's DFM tool on an intermediate export: test points just moved to the front, routed before the
via-in-pad fix. Its Danger items, and what changed:

| JLCDFM item | Verdict | Fix / guard |
|---|---|---|
| Via placed within a pad (50 warnings) | **Real** | Freerouting's fanout put vias in SMD pads; the DSN `via_at_smd` control is ignored. `route.py` now passes `--router.autorouter.via_in_pad=false --router.autorouter.via_touching_pad=false`. Guarded by `check_dfm.py via-in-pad` (allowlist: U3's deliberate tab heat vias). |
| Pad spacing 0.1 mm (1 Danger) | **Real on that export** (same-net pads of different parts, so KiCad clearance ignored it) | Gone after the re-route. Guarded by `check_dfm.py pad-spacing` (any net, different parts, < 0.15 mm). |
| Silkscreen to pad 0.12 mm (25 Danger) | Cosmetic for library silk (the Gerber export subtracts the mask, so silk never prints on a pad) | Our own labels: `check_dfm.py text-pad` error at < 0.15 mm. Library silk: warning only. |
| Silkscreen to hole 0 mm (49 Danger) | Mostly cosmetic (vias under library silk, which the fab clips). Two were **our labels** ("3V3", the back REV C note). | `gen_pcb.add_text` puts a no-via keepout under every label; `check_dfm.py text-hole` errors if one has a hole anyway. Library silk: warning. |
| Slot width 0.6 mm (4 Danger) | **Accepted** | J1's four plated shell slots, as drawn by the stock HRO TYPE-C-31-M-12 footprint. That's the USB-C JLC stocks and assembles, and 0.6 mm is well above JLC's multi-layer minimum plated slot of 0.35 mm (jlcpcb.com/capabilities, checked 2026-11-29). |
| Silkscreen line width 0.12 mm (59 warnings) | Real but cosmetic | `gen_pcb.widen_thin_silk` raises library strokes to 0.15 mm. Board silk defaults and DRC `min_text_thickness` are 0.15 mm. Guarded by `check_dfm.py silk-width`. |
| Annular ring 0.13 mm, pad-to-line 0.14 mm, THT-to-SMD, multi-segment mask openings | Warnings within JLC's 4-layer capability | none |
| Negative soldermask expansion 0.04 mm (50) | Harmless | No pad has a negative mask margin. KiCad exports 1:1 openings and JLC applies its own expansion. |
| PTH without pad (12) | False positive | NPTH mounting holes and J1's locating pegs are unplated on purpose. |

## JLCDFM round 2 and the hobby/strict profile (2026-11-29)

The second JLCDFM run (owner, on the pushed `28e25d0` Gerbers) still showed Dangers. My checks had passed because
I (a) treated library silkscreen as warning-only, (b) skipped same-footprint pads in the spacing check, and (c) never
compared against JLCDFM's own report. Raising silk to 0.15 mm had also moved silk *closer* to pads. Fixes:

| JLCDFM Danger | Cause | Fix (generator) |
|---|---|---|
| Pad spacing 0.02 mm (4) | U2 thermal vias widened to 0.3/0.56 mm poked 0.03 mm out of the 1.23 mm EP | `fit_u2_thermal_vias`: two 0.3/0.6 mm vias on the diagonal, fully inside the EP |
| THT to SMD 1.58 mm (2) | J5 pins 1.58 mm from D4 | D4 moved to (150.0, 146.5), 3.08 mm away |
| Slot width 0.6 mm (4) | JLCDFM wants plated slots >= 0.65 mm and length >= 2x width | `fit_usb_c_slots`: J1 shell slots 0.65 mm, >= 1.3 mm long, 0.225 mm ring |
| Silkscreen to pad / hole (50 / 35) | Library silk within 0.15 mm of pads, vias under silk | `clean_silkscreen` (post-route): trims lines, drops shapes, moves conflicting refs to Fab |
| Silk line width 0.15 (59 warnings) | JLCDFM warns *at* 0.15 | All silk at 0.16 mm |
| Mask exposing trace 0.03 mm (1) | A pad's own exit track bends 0.04 mm past its corner (same, connected net) | Harmless; reported as a warning |

`check_dfm.py` now reproduces every JLCDFM Danger category (it flags the `28e25d0` board the way JLCDFM did).
**Profiles:** by default ("hobby"), cosmetic rules are warnings: silk-pad, silk-hole, silk-width, slot,
tht-smd, mask-trace. JLC trims silk, can make 0.6 mm slots (0.35 mm capability), and THT-to-SMD spacing
matters only for machine through-hole soldering. Real defects stay errors: vias in pads, pad spacing, pad slivers,
power paths, and ERC/DRC/parity. `--strict` / `DFM_PROFILE=strict` makes every Danger fail (use before a
production or JLC-assembly order). The generator keeps the board clean under both profiles.

## Router settings and power-path widths (2026-11-29)

Building the DFM checks turned up a defect in the board pushed as `6c37454`. DRC passed it, but the fuse fed U3 and U4
through a **0.15 mm bottleneck on +5V**: up to ~1.2 A of amp current on a hair-thin track. Freerouting's
default fallback ("continue-auto-neck") reroutes a whole net at 0.15 mm when it won't fit at its net-class
width. Which net it hits varies from route to route (the next route necked VBUS instead).

- `route.py` runs Freerouting with `--router.autorouter.fallback_strategies=continue-no-neck`. Automatic
  neckdown *at pins* stays on (fine-pitch pins need it). The DSN `via_at_smd` control is ignored; vias in pads are
  turned off with `--router.autorouter.via_in_pad=false --router.autorouter.via_touching_pad=false`.
- U2's GND pins 3/11/15 (0.25 mm pads) are tied straight to the GND exposed pad by fixed 0.25 mm tracks and given
  a solid pour connection. Without necking, the router can't reach them at the Power class's 0.6 mm.
- Post-route clean-up: router tee junctions on fixed tracks are split (KiCad only treats track *ends* as
  junctions), and free-ended stubs under 1 mm are removed. Return GND vias now keep their whole ring out of
  no-via zones.
- **Guard:** `design.POWER_PATHS` lists the high-current paths with a minimum width. `check_dfm.py power-path`
  fails if a path only connects through narrower copper, which flags `6c37454`'s two +5V paths. Runs in CI.
- Test points moved to the front (owner preference) as a 5 x 3 grid under the module, labels underneath.

## Gemini Neon review triage (reports/review-gemini-neon.md, 2026-11-28)

Each finding was checked against the files and the KiCad libraries before it was fixed.

| ID | Verdict | Action |
|---|---|---|
| F-01 BLOCKER: D3 PESD3V3S1UL is SOD882, not SOD-323 | **Confirmed** (KiCad's own symbol for it uses `D_SOD-882`) | D3 is now **PESD3V3L1BA,115** (Nexperia, bidirectional 3.3 V, SOD-323, LCSC C54334012). Footprint unchanged. |
| F-02 Netclass patterns missing KiCad's `/` prefix | **Confirmed** (every `/+5V_AMP`, `/SW_3V3`, `/SPK_*` segment was 0.25 mm) | Patterns fixed. The lamp nets were added to Power. Routed widths: +5V_AMP, SW_3V3 and lamp nets 0.6 mm, SPK_P/N 0.8 mm, USB 0.2 mm. `SPK_*_AMP` (amp pin to ferrite, about 5-8 mm) stays 0.25 mm on purpose: the TQFN pads are 0.25 mm wide at 0.5 mm pitch, so a wider track can't leave pins 9/10. At 1.4 A peak that is about 15 mΩ, 0.4 % of a 4 Ω speaker. |
| F-03 U2 decoupling on the wrong side | **Confirmed** | C14 (100 nF) now sits directly under VDD pins 7/8, and C13 (10 µF) is beside it. A fixed fan-out (0.25 mm necks into a 0.6 mm bar) feeds C14, and a fixed 0.6 mm track joins the 47 µF C15, now left of U2. The router keeps fixed tracks, so it can't neck this path down. |
| F-04 USB-C shell 0.35 mm behind the edge | **Confirmed** | J1 moved 1 mm left, so its shell overhangs the edge by 0.65 mm. Body silkscreen past the edge is dropped (F.Fab keeps the outline). |
| F-05 R25/R26 unlabelled and too close; TP and J5 labels | **Confirmed** | R25/R26 are now 3 mm apart, with front silkscreen `5V`, `3V3` and `FIT 1`. `+` and `-` are printed under J5's pins. All 13 test pads have bottom silkscreen names. |
| F-06 Persistent LED pattern flashed as an overlay never ends | **Confirmed**. A new host test fails on the old code. | Overlays of repeat-forever patterns now end after 2 rounds. |
| F-07 Audio tail clipped, and a cancelled sound stalls 30-180 ms | **Confirmed** | `audio_out_end(drain)`: a finished sound plays its queued tail and is then muted. A cancel mutes, then preloads zeros into the DMA ring (under 1 ms). |
| F-08 5 ms amp settle is marginal | Accepted | Now 20 ms. |
| F-09 J2/U1 decoupling distance, U3 FB tap, paste over thermal vias | Partly fixed | C11/C12 moved next to J2 pin 4, and C9 (100 nF) moved closer to U1 than C8. The FB tap stays: the ~150 mA load sits over a solid inner plane, which the reviewer also judged acceptable. Inspect the thermal-via paste after reflow (ORDERING.md). |
| F-10 Lamp 100 % duty, EOS on 4096-byte multiples, lamp blip on bad files | **Confirmed** | Duty max is 2^10 (constant on). The file reader peeks for EOF so the last chunk is flagged. The lamp turns on only once audio starts. |
| F-11 BOM details | Accepted | D1/D4 manufacturer field now names TECH PUBLIC (the LCSC part). The L1 note and a DigiKey/Mouser backup were added. The F2 voltage drop is noted in BRINGUP 5b, and J1 stake soldering in ORDERING. |
| F-12 Lamp block overlaps the A3 title block | **Confirmed** | Schematic paper is now A2. |
| Routing: GND via inside the edge clearance | Found in this pass | Freerouting doesn't apply KiCad's 0.3 mm edge rule. `route.py` now removes GND vias inside it, along with their stubs. The pads they served are connector shells with solid pour connections, and DRC confirms nothing is left unconnected. |

## ERC/DRC waivers

| Check | Item | Rationale |
|---|---|---|
| ERC pin_to_pin (warning) | U2 pin 17 EP ("unspecified") to GND power port | MAX98357A datasheet p15: connect the EP to ground for heat. The exclusion matches this exact pin/port pair (stored in `soundboard.kicad_pro` and generated from `design.ERC_WAIVERS`). |
| none in DRC | | DRC passes with 0 violations, 0 unconnected, 0 parity issues and **no exclusions**. |

## kicad-happy findings triage (reports/kicad-happy/)

| Finding | Verdict | Evidence / action |
|---|---|---|
| VM-001 ×3: I2S 5 V/3.3 V crossing, no level shifter | **False positive** | MAX98357A abs max for BCLK/LRCLK/DIN is -0.3 to +6 V regardless of VDD, with VIH = 1.3 V (Absolute Maximum Ratings and Electrical Characteristics tables). 3.3 V drive is within spec. |
| UC-003 ×2: CC1/CC2 missing 5.1k pull-down | **False positive** | R1/R2 are 5.1k from CC1/CC2 to GND. The analyzer likely gets confused by the extra 10k sense resistors R3/R4. |
| RS-001: SW_3V3 has no declared source | **False positive** | SW_3V3 is the buck switch node (U3 pin 5). |
| UC-004: VBUS decoupling undersized (0.1 µF at J1) | Accepted | 10 µF more sits on +5V just after F1. Total VBUS capacitance is kept below USB's 10 µF on purpose. |
| DS-002: no datasheets dir | Addressed | `hardware/datasheets/MANIFEST.md` lists the sources and hashes. PDFs aren't committed (copyright). |
| EG-001: CC1/CC2 unprotected | **Accepted risk (Rev 1)** | Low-energy sense lines behind 5.1k/10k. Rev 2 could add a 2-line TVS. |
| CC-002: 0.15 mm neck-down on CC2_SENSE, I2S_DOUT | Accepted | Low-current signals, limited by the router near pads. |
| EMC RP-001: signal vias without a GND return via within 1 mm | **Mitigated** | `route.py` places GND vias beside signal vias (37 added on the current board). 8 error/warning-level findings remain on dense signal nets. Recommend a manual tidy of those vias in a human layout pass. |
| EMC CK-003: I2S_BCLK within 4 mm of J5 | Accepted | The lamp lead carries DC/5 kHz PWM. BCLK runs over the solid In1 GND plane. Keep the lamp wires twisted and short. |
| EMC ES-001: U6 far from J2 | Measurement artefact | The analyzer measures to J2's footprint origin. U6 sits beside J2's contact row. |
| EMC GP-001 (SPK_P/N, BTN_EXT), CK-003 (LRCLK near J3), DC-001/003, SW-001 | Accepted / info | These are low-frequency or ferrite-filtered nets. The buck harmonics are noted for later EMC testing. Nothing here is a certification claim. |
| Thermal | Skipped by the tool | It has no power data. Manual estimate: U2 dissipates about 0.25 W at 2 W out (TQFN EP with thermal vias); U3 about 0.05 W. |
| Thermal TS-003/TS-004: U3 LDO 1.09 W, Tj 106 °C, "no thermal vias" (Rev C) | **Heuristic, accepted** | The analyser guesses the LDO load as 100 mA per 10 µF of output capacitance (0.64 A). The SPEC budget with radios off is ~0.22 A (0.38 W, Tj about 61 °C at 40 °C ambient). Even its 0.64 A case stays 19 °C under Tj max. Its via check only looks under exposed pads; the SOT-223 tab has 3 locked vias to the In2 +3V3 plane. |

kicad-happy is a second reviewer, not an electrical authority. A clean run doesn't prove the design is safe.

## Reproducibility

The full pipeline was re-run from a clean clone on 2026-11-28 and passed every gate (ERC 0, DRC 0 / 0 unconnected / 0 parity).
`hardware/soundboard.kicad_sch` regenerates byte-identical. **Freerouting is not deterministic**: the same
inputs gave 490 track segments where the board committed then had 486 (the current board, after the button lamp and the Gemini fixes, has 544 segments and 152 vias). Treat the **committed**
`hardware/soundboard.kicad_pcb` + `manufacturing/` (with `SHA256SUMS`) as the release candidate. Re-running
`scripts/route.py` creates a new candidate that has to be reviewed again before ordering.
