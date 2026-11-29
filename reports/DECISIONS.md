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
| EMC RP-001: signal vias without a GND return via within 1 mm | **Mitigated** | `route.py` places GND vias beside signal vias (45 added on the current board). 6 error/warning-level findings remain on dense nets (I2S_LRCLK, I2S_BCLK, I2S_DOUT, SD_CS, SD_CLK, USB_DN). Recommend a manual tidy of those vias in a human layout pass. |
| EMC CK-003: I2S_BCLK within 4 mm of J5 | Accepted | The lamp lead carries DC/5 kHz PWM. BCLK runs over the solid In1 GND plane. Keep the lamp wires twisted and short. |
| EMC ES-001: U6 far from J2 | Measurement artefact | The analyzer measures to J2's footprint origin. U6 sits beside J2's contact row. |
| EMC GP-001 (SPK_P/N, BTN_EXT), CK-003 (LRCLK near J3), DC-001/003, SW-001 | Accepted / info | These are low-frequency or ferrite-filtered nets. The buck harmonics are noted for later EMC testing. Nothing here is a certification claim. |
| Thermal | Skipped by the tool | It has no power data. Manual estimate: U2 dissipates about 0.25 W at 2 W out (TQFN EP with thermal vias); U3 about 0.05 W. |

kicad-happy is a second reviewer, not an electrical authority. A clean run doesn't prove the design is safe.

## Reproducibility

The full pipeline was re-run from a clean clone on 2026-11-28 and passed every gate (ERC 0, DRC 0 / 0 unconnected / 0 parity).
`hardware/soundboard.kicad_sch` regenerates byte-identical. **Freerouting is not deterministic**: the same
inputs gave 490 track segments where the board committed then had 486 (the current board, with the button lamp, has 530 segments and 160 vias). Treat the **committed**
`hardware/soundboard.kicad_pcb` + `manufacturing/` (with `SHA256SUMS`) as the release candidate. Re-running
`scripts/route.py` creates a new candidate that has to be reviewed again before ordering.
