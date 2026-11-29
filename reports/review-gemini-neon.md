# Independent Hardware & Firmware Review — Soundboard Button Rev 1

- **Reviewer:** Gemini Neon (independent read-only audit)
- **Date:** 2026-11-28
- **Repository state reviewed:** Committed Rev 1 fabrication candidate (`hardware/soundboard.kicad_{sch,pcb,pro}`, `scripts/design.py`, `hardware/pinmap.json`, `manufacturing/` verified against `SHA256SUMS`, `firmware/`, `tests/`, `reports/`)
- **Scope:** Schematic, datasheet/pinout/footprint verification, 4-layer PCB layout and Gerbers, firmware-to-hardware parity and behavioral compliance (`docs/HANDOFF.md` §2), and BOM/sourcing for the 2–3 week Christmas 2026 hand-assembly schedule.

---

## Executive Summary of Findings

| ID | Severity | Area | Target | Summary |
|---|---|---|---|---|
| **F-01** | **BLOCKER** | BOM / Footprint | `D3` (`PESD3V3S1UL,315`) | Wrong package for footprint: `PESD3V3S1UL` is leadless **SOD882 (DFN1006-2, 1.0 × 0.6 mm)**, not `D_SOD-323` (~2.1 mm pad pitch); part falls between the pads. Fixable via BOM-only MPN swap if keeping SOD-323. |
| **F-02** | **MAJOR** | Layout / Rules | `hardware/design_rules.json` (`/SW_3V3`, `/+5V_AMP`, `/SPK_*`, `/USB_D*`) | Netclass patterns omit KiCad's leading `/` on root-sheet local nets; buck SW node, 1.2 A amp rail, and BTL speaker nets were all routed at **0.25 mm** Default width with 0.3 mm vias instead of 0.60 / 0.80 mm. |
| **F-03** | **MAJOR** | Layout | `U2`, `C13`, `C14`, `C15` | Amp VDD decoupling (`C13`/`C14`) sits on the opposite side of `U2` from pins 7–8; 100 nF HF bypass `C14` routes ~17 mm over a 0.25 mm trace through two 0.3 mm vias. |
| **F-04** | **MAJOR** | Mechanical / Layout | `J1` (`TYPE-C-31-M-12`) | USB-C receptacle front face (`X=100.35 mm`) is recessed **0.35 mm inside** the left board edge (`X=100.00 mm`); thick USB-C cable overmolds can hit the FR-4 edge before fully latching. |
| **F-05** | **MAJOR** | Hand-Assembly / Safety | `R25`, `R26`, `TP1–TP13`, `J5` | 73 of 87 refdes moved off silkscreen onto Fab layers. `R25` (+5V) and `R26` (+3V3, DNP) sit 0.55 mm pad-to-pad with **no top silkscreen labels**, creating a high-risk +5V/+3V3 rail-short hazard during hand soldering. `TP1–TP13` have zero bottom silkscreen labels. |
| **F-06** | **MAJOR** | Firmware | `sb_led.c`, `player.c`, `main.c` | Calling `led_flash()` with `SB_LED_NO_CARD` or `SB_LED_CARD_ERROR` (`repeats = 0`, infinite) permanently locks the LED overlay forever—even after inserting a valid card and playing audio. |
| **F-07** | **MAJOR** | Firmware | `audio_out.c`, `player.c` | `audio_out_end()` mutes `AMP_SD` before draining the 6-buffer DMA ring (clipping the last 30–180 ms of every sound) and then blocks 30–180 ms writing zeros while muted (hurting interruption latency, exceeding 150 ms at 8 kHz). |
| **F-08** | **MINOR** | HW / FW Sequencing | `U4`, `C6`, `board.c` | `AMP_SD_MODE_SETTLE_MS = 5` is right on the edge of `TPS22917`'s ~4.0 ms typical `t_ON` with `CT = 1 nF` (worst-case tolerance can exceed 5 ms). |
| **F-09** | **MINOR** | Layout | `C8`/`C9`, `C11`/`C12`, `U3` FB, `U2` EP | `J2` decoupling `C11`/`C12` is ~15 mm from pin 4; `U1` 100 nF `C9` is farther than 22 µF `C8`; `U3` `FB` taps plane at input side; `U2` paste pads sit directly over 4 untented-top 0.2 mm thermal vias. |
| **F-10** | **MINOR** | Firmware / HW Parity | `lamp.c`, `player.c`, `DM3AT` | `DM3AT-SF-PEJM5` card-detect switch verified **Normally Open** (matches active-low default); `lamp.c` 10-bit max duty `1023` leaves a 1/1024 low glitch at "100%"; exact-4096-byte files skip `eos=true`; decode errors briefly blip the button lamp. |
| **F-11** | **MINOR** | BOM / Sourcing | `D1`/`D4`, `L1`, `F2`, `J1` | Manufacturer mismatches (`D1`/`D4` Littelfuse vs LCSC TECH PUBLIC; `L1` Sunlord vs APV with only 10 in stock); `F2` `R_1max = 4.5 Ω` drop on 3.3 V lamps; `J1` rear shield stakes (~0.9 mm) are short for 1.6 mm PCB. |
| **F-12** | **NIT** | Schematic | `soundboard-schematic.pdf` | The `ARCADE BUTTON LAMP` schematic block overlaps the A3 title block in the bottom-right corner. |

---

## Detailed Findings

### Priority 1: Critical / First-Spin Electrical, Pinout & Footprint Checks

#### [F-01] BLOCKER — `D3` (`PESD3V3S1UL,315`) MPN package is SOD882 (1.0 × 0.6 mm), incompatible with `Diode_SMD:D_SOD-323` footprint
- **Location:** `scripts/design.py:245-247`, `manufacturing/soundboard-bom.csv:10`, `hardware/bom.csv:12`, `hardware/soundboard.kicad_pcb` (`D3`)
- **What is wrong:** `D3` is specified as Nexperia `PESD3V3S1UL,315` assigned to `Diode_SMD:D_SOD-323`. The `PESD3V3S1UL` is packaged in **SOD882 (DFN1006-2)**—a 1.0 × 0.6 mm leadless DFN—not SOD-323. On the PCB, `D3`'s `D_SOD-323` pads are centered at `local=(-1.05, 0)` and `(+1.05, 0)` (2.10 mm center-to-center, ~1.4 mm copper-to-copper gap). A 1.0 mm-long `PESD3V3S1UL` literally drops into the gap between the pads and cannot be soldered.
- **Evidence:**
  - `scripts/design.py:245-247`: `Part("D3", "Device:D_Zener", "PESD3V3S1UL", "Diode_SMD:D_SOD-323", {"1": "BTN_EXT", "2": "GND"}, ..., mpn="PESD3V3S1UL,315", manufacturer="Nexperia")`.
  - Nexperia `PESD3V3S1UL` datasheet (Package outline / Quick reference data): package **SOD882** (1.0 × 0.6 × 0.48 mm leadless plastic package).
  - `hardware/soundboard.kicad_pcb` (`D3`): `Diode_SMD:D_SOD-323`, pads at `(-1.05, 0)` and `(+1.05, 0)`.
- **Concrete fix:** Keep the hand-solderable `Diode_SMD:D_SOD-323` footprint and change the BOM MPN to a true **SOD-323** 3.3 V ESD diode—e.g. **Nexperia `PESD3V3L1BA,115`** (bidirectional, 3.3 V standoff, SOD-323, IEC 61000-4-2 ±30 kV, active and widely stocked at DigiKey/Mouser/LCSC) or a unidirectional SOD-323 3.3 V TVS (respecting pad 1 = K = `BTN_EXT`, pad 2 = A = `GND`). Note: if you only change the BOM MPN to a SOD-323 part, this does not require re-routing the PCB.

#### Pinout, Footprint & Circuit Verification Matrix (Priority 1)

| Ref | Part / MPN | Schematic Pins & Footprint Checked | Status | Notes / Evidence |
|---|---|---|---|---|
| `U1` | `ESP32-S3-WROOM-1-N8R8` (`RF_Module:ESP32-S3-WROOM-1`) | Pins 1–41 vs Espressif datasheet v1.8; strapping pins `GPIO0` (pin 27, 10k PU + SW3), `GPIO3`/`45`/`46` (NC); octal PSRAM `GPIO35–37` (NC); USB `D-`=GPIO19 (pin 13), `D+`=GPIO20 (pin 14); `EN` 10k/1 µF RC + SW2 | **PASS** | No strapping misuse (`GPIO3` floating is safe when `EFUSE_STRAP_JTAG_SEL=0`, factory default), no flash/PSRAM conflict, USB D+/D- not swapped. |
| `U2` | `MAX98357AETE+T` (`TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm_ThermalVias`) | Pins 1–16 + EP vs Maxim 19-6779 Rev 7 p. 15; `GAIN_SLOT` to `+5V_AMP` via `R17` 0R = 6 dB (Table 8); `SD_MODE` via `R15` 1k + `R16` 100k PD -> ~3.27 V (>1.4 V = Left channel, Table 5); BCLK/LRCLK/DIN abs max +6 V independent of VDD; EP = 1.10 mm nom / 1.25 mm max (Maxim T1633+4) fits 1.23 mm pad | **PASS** (layout issue in F-03, sequencing margin in F-08) | `R18` DNP -> 12 dB option. Ensure `R17` and `R18` are never both fitted (shorts `+5V_AMP` to `GND`). |
| `U3` | `AP63203WU-7` (`TSOT-23-6`) | 1=FB (`+3V3`), 2=EN (`+5V`), 3=IN (`+5V`), 4=GND, 5=SW (`/SW_3V3`), 6=BST (`/BST_3V3`) vs Diodes DS41326; Table 2 (3.3 V): `L1`=3.9 µH, `C1`=10 µF, `C4`/`C5`=2×22 µF, `C3`=100 nF; `VIN min = 3.8 V` OK with 5 V − F1 drop (~4.8 V) | **PASS** (routing issue in F-02, stock in ORDERING.md) | `CL21A226MAQNNNE` verified 25 V X5R 0805. |
| `U4` | `TPS22917DBVR` (`SOT-23-6`) | 1=VIN (`+5V`), 2=GND, 3=ON (`AMP_PWR_EN`, `R5` 100k PD), 4=CT (`C6` 1 nF to `VIN`), 5=QOD (`R22` 100R to `+5V_AMP`), 6=VOUT (`+5V_AMP`) vs TI SLVSDW8 | **PASS** (timing margin in F-08) | Confirmed `CT` cap goes to **`VIN`** (not GND) in TPS22917; abs max 6 V on all pins. |
| `U5` | `USBLC6-2SC6` (`SOT-23-6`) | 1/6=`USB_DN`, 3/4=`USB_DP`, 2=`GND`, 5=`VBUS` vs ST datasheet | **PASS** | Both `USB_DP` and `USB_DN` route cleanly through `U5` (1→6 and 3→4, no bypassed stubs). |
| `U6` | `SRV05-4-P-T7` (`SOT-23-6`) | 1=`SD_CS`, 2=`GND`, 3=`SD_MOSI`, 4=`SD_CLK` (card side of `R8` 33R), 5=`+3V3`, 6=`SD_MISO` vs ProTek SRV05-4 datasheet | **PASS** | All 4 I/O pins are symmetric steering diodes clamping to `VP`/`VN`. |
| `J1` | `TYPE-C-31-M-12` (`USB_C_Receptacle_HRO_TYPE-C-31-M-12`) | 16P single-row: A1/B12 & B1/A12=`GND`, A4/B9 & B4/A9=`VBUS`, A5=`CC1`, B5=`CC2`, A6/B6=`USB_DP`, A7/B7=`USB_DN`, A8/B8=`NC`, SH=`GND`; separate 5.1k `R1`/`R2` Rd; 10k `R3`/`R4` to ADC | **PASS electrically** / **FAIL edge placement (F-04)** | **UNVERIFIED:** Exact pad-to-pad coordinate overlay of KiCad stock footprint against HRO mechanical PDF drawing (raw PDF not downloaded). |
| `J2` | `DM3AT-SF-PEJM5` (`microSD_HC_Hirose_DM3AT-SF-PEJM5`) | Pins 1–8 SPI + 10k pull-ups on CS/MOSI/MISO/DAT1/DAT2/DET + 33R `R8` on CLK; pins 9=`GND`, 10=`SD_DET` (Normally Open switch, closes to GND on insert); mouth faces right (`+X`), card protrudes ~4.2 mm past right edge (`X=184.22`) | **PASS** (decoupling in F-09) | **UNVERIFIED:** Exact pad-to-pad mechanical coordinate overlay against Hirose DM3AT PDF drawing. No `F.Cu` signal traces violate `J2` keepouts. |
| `Q1` | `AO3400A` (`SOT-23`) | 1=Gate (`BTN_LED_G` via `R23` 100R, `R24` 100k PD to GND), 2=Source (`GND`), 3=Drain (`BTN_LED_K`) vs AOS AO3400A datasheet | **PASS** | Logic-level (`Rds(on) < 48 mΩ @ 2.5 V`), 30 V / 5.7 A. |
| `D1`, `D4` | `SMF5.0A` (`D_SOD-123F`) | Pin 1=K (`VBUS` / `BTN_LED_K`), Pin 2=A (`GND`); `F.SilkS` cathode bar aligns with pad 1; `V_RWM=5.0 V`, `V_BR=6.4–7.0 V`, `V_C=9.2 V @ I_PP` | **PASS** (BOM mfr in F-11) | `D4` leakage at 5 V through an LED (Vf ≥ 1.8 V -> ≤ 3.2 V across D4) is negligible. |
| `D2` | `KT-0603G` (`LED_0603_1608Metric`) | Pin 1=K (`GND`, left pad with silk bar), Pin 2=A (`LED_A` via `R21` 1k -> ~1.3 mA) | **PASS** | Green marking on KT-0603G indicates cathode; verify with multimeter diode test before soldering. |
| `SW1–3` | `PTS810 SJM 250 SMTR LFS` (`SW_SPST_PTS810`) | KiCad pads: top pair (`Y=-1.07`) both `1`, bottom pair (`Y=+1.07`) both `2` (4.2 mm long axis horizontal) | **UNVERIFIED (mechanical pin-pair confirmation)** | C&K PTS810 datasheet summary confirms 1–2 common and 3–4 common along the 4.2 mm axis, matching KiCad's stock `SW_SPST_PTS810`, **but verify continuity across opposite pads of the physical switch with a multimeter before reflow** since rotated 90° would permanently short EN/BOOT/BUTTON to GND. |
| `J3–J5` | `S2B-PH-K-S` (`JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal`) | Bottom edge, openings face downward (`+Y`), front face at `Y=157.25 mm` (2.75 mm inside `Y=160.00`). Pin 1 = left (square pad), Pin 2 = right | **PASS** (silkscreen clarity in F-05) | `J5` pin 1 = `BTN_LED_PWR` (`+`), pin 2 = `BTN_LED_K` (`-`). |
| `F1`, `F2` | `1206L150THYR`, `JK-SMD0805-020-30V` | `F1`: 1.5 A hold / 3.0 A trip, 8 V max, `R_1max = 0.12 Ω`. `F2`: 200 mA hold / 500 mA trip, 30 V max, `R_1max = 4.5 Ω` | **PASS** (F2 voltage drop note in F-11) | `F1` drop at 1.4 A peak is ~0.17 V; `F2` isolates lamp shorts from `F1`. |
| `L1` | `SWPA4030S3R9MT` (`L_Sunlord_SWPA4030S`) | 3.9 µH, 4×4×3 mm, `Isat = 3.0 A`, `Irms = 2.1 A`, `DCR max = 74 mΩ` | **PASS** (stock in F-11) | Exceeds AP63203 2 A rating with margin. |

---

### Priority 2: PCB Layout, Routing & Hand-Assembly Risks

#### [F-02] MAJOR — `hardware/design_rules.json` netclass patterns fail to match root-sheet `/` nets; power, buck SW, and speaker nets routed at 0.25 mm
- **Location:** `hardware/design_rules.json:59-68`, `hardware/soundboard.kicad_pcb`
- **What is wrong:** KiCad prefixes root-sheet local nets with `/` (e.g., `/+5V_AMP`, `/SW_3V3`, `/SPK_P`, `/USB_DP`), whereas global power symbols have no leading `/` (`VBUS`, `+5V`, `+3V3`, `GND`). Because `design_rules.json` lists patterns without `/`, Freerouting assigned only `Default` rules (0.25 mm track, 0.6/0.3 mm via) to:
  - `/+5V_AMP`: 49.36 mm total, **24/24 segments at 0.25 mm**, 3× 0.3 mm vias (intended: `Power` 0.60 mm / 0.4 mm vias; carries up to ~1.2 A peak Class-D current).
  - `/SW_3V3`: 6.93 mm total, **4/4 segments at 0.25 mm** (intended: `Power` 0.60 mm; buck switch node between `U3` pin 5 and `L1` pad 1).
  - `/SPK_P_AMP` (5.05 mm), `/SPK_N_AMP` (8.48 mm), `/SPK_P` (15.97 mm), `/SPK_N` (21.04 mm, 1× 0.3 mm via): **all 0.25 mm** (intended: `Speaker` 0.80 mm / 0.4 mm vias). In addition, `/SPK_P` and `/SPK_N` branch ~9 mm off to the DNP filter caps `C16`/`C17`, adding stubs and lengthening `/SPK_N` to 21 mm.
  - `/USB_DP` and `/USB_DN`: 0.25 mm instead of `USB` 0.20 mm (acceptable for Full Speed).
  - Lamp power nets (`/LAMP_V`, `/LAMP_F`, `/BTN_LED_PWR`, `/BTN_LED_K`): not in `Power` netclass; routed at 0.25 mm (up to 500 mA fault current before `F2` trips).
- **Evidence:**
  - `hardware/design_rules.json:62,64,66,67`: `"pattern": "+5V_AMP"`, `"pattern": "SW_3V3"`, `"pattern": "SPK_*"`, `"pattern": "USB_D*"`.
  - `hardware/soundboard.kicad_pcb`: verified every segment width on `/+5V_AMP`, `/SW_3V3`, `/SPK_*` is `0.25`.
- **Concrete fix:** Update `hardware/design_rules.json` patterns to `/+5V_AMP`, `/SW_3V3`, `/SPK_*`, `/USB_D*` (and add `/LAMP_*`, `/BTN_LED_PWR`, `/BTN_LED_K` to `Power` or a 0.5 mm class), then re-route—or manually widen `/SW_3V3`, `/+5V_AMP`, and `/SPK_*` in KiCad and record the manual polish in `reports/DECISIONS.md`. Note that the `U3` input hot loop itself (`U3` pins 3/4 ↔ `C1` at `(108.0, 149.4)`) *did* match `+5V`/`GND` at 0.60 mm and is tightly placed (~2.5 mm × 2.0 mm), which is good.

#### [F-03] MAJOR — `U2` (MAX98357A) decoupling capacitors placed on opposite side of IC from VDD pins
- **Location:** `scripts/gen_pcb.py:66-68`, `hardware/soundboard.kicad_pcb` (`U2`, `C13`, `C14`, `C15`, `/+5V_AMP`)
- **What is wrong:** `U2` VDD pins 7 & 8 sit on the bottom edge of the TQFN (`(160.25, 146.44)` and `(160.75, 146.44)`), while `C14` (100 nF) and `C13` (10 µF) sit above `U2` (`(157.5, 140.0)` and `(155.0, 140.0)`). The routed `/+5V_AMP` connection from `C14` to `U2` pin 7 runs left to `C13`, down through a 0.3 mm via at `(153.25, 141.06)`, diagonally across `B.Cu`, and back up through a second 0.3 mm via at `(160.25, 147.17)`—roughly **17 mm of 0.25 mm trace and two vias** between the 100 nF HF bypass capacitor and the Class-D supply pins.
- **Evidence:**
  - `scripts/gen_pcb.py:66-68`: `"U2": (160.0, 145.0)`, `"C13": (155.0, 140.0)`, `"C14": (157.5, 140.0)`, `"C15": (152.0, 145.0)`.
  - `hardware/soundboard.kicad_pcb`: `/+5V_AMP` segments & vias `(153.2473, 141.0641)` and `(160.25, 147.1748)`.
  - MAX98357A datasheet (Maxim 19-6779 Rev 7, Power Supplies / Layout): bypass VDD with 0.1 µF and 10 µF as close to pins 7 & 8 as possible.
- **Concrete fix:** Move `C14` (100 nF) and `C13` (10 µF) to the south side of `U2` (near `X=160–162, Y=148.5–151`, shifting `R15`/`R16` slightly left) so `C14`/`C13` tie directly to pins 7–8 on `F.Cu` with a wide short trace and adjacent GND vias.

#### [F-04] MAJOR — `J1` (USB-C) front face recessed 0.35 mm inside the left board edge
- **Location:** `scripts/gen_pcb.py:44`, `hardware/soundboard.kicad_pcb` (`J1`)
- **What is wrong:** `J1` is placed at `X=104.00 mm` (rot 270°). Its `F.Fab` body spans `X=[100.35, 107.65]`, leaving the front mating face **0.35 mm behind** the left board edge (`X=100.00 mm`)—potentially 0.55 mm recessed with ±0.2 mm board-outline tolerance. Because a USB-C plug's plastic overmold extends ~1.5–2.0 mm below the metal barrel (below the top PCB surface), cables with bulky or flush collars will hit the PCB edge before fully latching.
- **Evidence:**
  - `scripts/gen_pcb.py:44`: `"J1": (104.0, 121.0, 270, "F")`, `X0 = 100.0`.
  - `hardware/soundboard.kicad_pcb`: `J1` `F.Fab` front line at `X=100.35`, front `SH` through-hole slots at `X=102.95` (pad left edge `102.15`, `2.15 mm` from edge).
- **Concrete fix:** Move `J1` left to `X=103.00 mm` (front shell overhangs by `0.65 mm`; front shield slot pads stay `1.15 mm` inside the edge, well clear of DRC copper-to-edge rules).

#### [F-05] MAJOR — Hand-assembly rail-short hazard on unlabeled `R25`/`R26` and missing silkscreen labels on `TP1–TP13` and `J5`
- **Location:** `scripts/gen_pcb.py:93,97,279-280,293`, `manufacturing/board-layers/soundboard-F_Silkscreen.pdf`, `manufacturing/board-layers/soundboard-B_Silkscreen.pdf`
- **What is wrong:**
  1. `scripts/gen_pcb.py:279-280` moves 73 of 87 reference designators onto `F.Fab`/`B.Fab` (not printed on the PCB). Despite the `B.SilkS` warning `"LAMP: R25=5V OR R26=3V3, NOT BOTH"`, **`R25` and `R26` have no labels on `F.SilkS`** and sit in a vertical stack of four identical 0603 footprints (`R23`, `R24`, `R25`, `R26`).
  2. `R25` (`+5V`) and `R26` (`+3V3`, DNP) are spaced only `1.50 mm` center-to-center (`0.55 mm` copper pad-to-pad gap, `0.04 mm` courtyard gap). A hand-soldering bridge or populating the wrong unlabeled footprint shorts `+5V` directly to `+3V3`, destroying `U1` (3.6 V abs max) and any inserted SD card. (Partially disagrees with `reports/DECISIONS.md` "0R links are... easy to hand-solder": the 0R link concept is sound, but the tight 0.55 mm spacing without top silkscreen undermines its safety.)
  3. All 13 bottom test pads (`TP1–TP13`) have **zero silkscreen labels** on `B.SilkS` (`manufacturing/render-bottom.png`) despite ample open space, slowing down and risking probing mistakes during `docs/BRINGUP.md`.
  4. `J5 LAMP +-` (`F.SilkS`, centered at `X=149.0`) places both `+` and `-` to the right of pin 2 rather than aligning `+` under pin 1 (`X=148`) and `-` under pin 2 (`X=150`).
- **Evidence:**
  - `scripts/gen_pcb.py:94,97`: `R23..R26` at `X=142.6`, `Y=143.8, 145.4, 147.4, 148.9`.
  - `scripts/gen_pcb.py:279-280`: hides silkscreen refs for `R*`, `C*`, `Q*`, `D*`, `FB*`, `TP*`, `U3`, `F2`, `J5`.
  - Visual verification of `soundboard-F_Silkscreen.pdf` and `soundboard-B_Silkscreen.pdf`.
- **Concrete fix:** Separate `R25` and `R26` to ≥2.5 mm pitch and print `R25 5V` / `R26 3V3` on `F.SilkS`; add concise net/TP labels beside `TP1–TP13` on `B.SilkS`; place `+` at `X=148` and `-` at `X=150` below `J5`.

#### [F-09] MINOR — Secondary layout improvements (`J2`/`U1` decoupling, `U3` FB tap, `U2` via-in-pad)
- **Location:** `scripts/gen_pcb.py:38,54-58,82`, `hardware/soundboard.kicad_pcb`
- **What is wrong:**
  1. **`J2` decoupling (`C11`, `C12`):** Placed 14.6–15.0 mm away from `J2` pin 4 (`+3V3` at `(162.78, 117.53)`). Space is open directly left of `J2` pads (`X≈157–160, Y≈114–120`).
  2. **`U1` decoupling (`C8`, `C9`):** 100 nF HF cap `C9` (`6.8 mm` from `U1` pin 2) sits farther out than 22 µF bulk cap `C8` (`4.3 mm`).
  3. **`U3` `FB` tap:** `U3` pin 1 (`FB`) drops to the `In2.Cu` `+3V3` plane at `(106.07, 144.26)` on the input side of `U3` rather than sensing at output caps `C4`/`C5` (`X=118.6–121.0`). Acceptable at ~150 mA over a solid inner plane, but Kelvin-routing to `C5` is better per Diodes DS41326.
  4. **`U2` thermal vias:** Four 0.2 mm drill / 0.5 mm pad thermal vias (`±0.365 mm`, tented on `B.Cu`, open on `F.Mask`) sit directly beneath the four 0.53×0.53 mm `F.Paste` squares (`±0.31 mm`). On a bare JLCPCB board without plugged/capped VIPPO, slight paste wicking into the 0.2 mm vias is expected (usually benign at 0.2 mm drill, but inspect after hot-air reflow).
- **Other layout items checked and OK:** Antenna keepout on `U1` is completely clear of copper/vias/traces on all 4 layers (`F_Cu`, `In1_Cu`, `In2_Cu`, `B_Cu` verified visually). `In1.Cu` GND and `In2.Cu` `+3V3` are single unbroken planes (`filled_polygons=1` each). M3 mounting holes `H1–H4` have ≥7.7 mm clearance to the nearest component (ample for 5.5–6.0 mm M3 screw heads). No courtyard overlaps exist (verified DRC clean; `U1` T-shaped courtyard clears surrounding parts).

---

### Priority 3 & 4: Firmware–Hardware Parity & Behavior (`docs/HANDOFF.md` §2)

#### [F-06] MAJOR — `led_flash()` with `SB_LED_NO_CARD` or `SB_LED_CARD_ERROR` permanently locks the LED overlay forever
- **Location:** `firmware/components/sb_core/src/sb_led.c:24-25,68,106-116`, `firmware/main/player.c:402-405`, `firmware/main/main.c:33`
- **What is wrong:** `SB_LED_NO_CARD` (1 blink) and `SB_LED_CARD_ERROR` (5 blinks) are defined with `repeats = 0` (infinite). When a user presses the button with no card present (or a failed card), `player.c:404` calls `led_flash(a.error)`, setting `s->overlay = SB_LED_NO_CARD` (or `SB_LED_CARD_ERROR`). Because `sb_led_level()` only sets `*done = true` when `p->repeats != 0`, `s->overlay` **never expires**. Even after inserting a healthy SD card—when `player.c` sets base to `SB_LED_READY` and `SB_LED_PLAYING`—the status LED stays stuck blinking 1-blink (`NO_CARD`) or 5-blink (`CARD_ERROR`) forever until reboot or another finite overlay overwrites it. `tests/test_controller.c:265-272` only tested `sb_led_flash` with `SB_LED_DECODE_ERROR` (`repeats = 2`), so host tests missed it.
- **Evidence:**
  - `firmware/components/sb_core/src/sb_led.c:24-25`: `[SB_LED_NO_CARD] = {STEPS(s_code1), 0, false}`, `[SB_LED_CARD_ERROR] = {STEPS(s_code5), 0, false}`.
  - `firmware/components/sb_core/src/sb_led.c:68,108-115`: `if (p->repeats != 0 && elapsed_ms >= period * p->repeats)` -> `done` stays `false` whenever `repeats == 0`.
  - `firmware/main/player.c:402-405`: `if (a.kind == SB_ACTION_ERROR) { ... led_flash(a.error); return; }`.
- **Concrete fix:** In `sb_led_state_level()`, treat any overlay with `p->repeats == 0` as a finite flash (e.g., 2 repeats), and/or clear `s->overlay` in `sb_led_set_base()` when switching to a healthy base state (`SB_LED_READY` / `SB_LED_PLAYING`). Add a regression test in `tests/test_controller.c`.

#### [F-07] MAJOR — `audio_out_end()` clips the final 30–180 ms of every sound and adds 30–180 ms of blocking latency on cancellation
- **Location:** `firmware/main/audio_out.c:13-14,92-101`, `firmware/main/player.c:369-371`
- **What is wrong:** The I2S DMA ring holds `6 × 240 = 1440` frames (`30 ms` at 48 kHz, `32.7 ms` at 44.1 kHz, `180 ms` at 8 kHz). `audio_out_end()` calls `board_amp_mute()` **first** and then synchronously writes 6 full zero buffers:
  1. On normal completion (`PLAY_DONE`), muting first cuts off the last 30–180 ms of decoded audio still queued in DMA.
  2. On gesture interruption (`PLAY_CANCELLED`), synchronously writing 6 zero buffers stalls the player task for 30 ms (48 kHz) up to **180 ms (8 kHz)** before it can even open the new file—directly violating `docs/HANDOFF.md` §2's ≤150 ms latency target for low-rate files and noticeably hurting snappy mash-to-interrupt feel at 44.1/48 kHz.
- **Evidence:**
  - `firmware/main/audio_out.c:92-101`: `board_amp_mute(); for (int i = 0; i < DMA_DESC_NUM; i++) { i2s_channel_write(s_tx, s_zeros, ...); }`.
  - `docs/HANDOFF.md:28`: `p95 short-release-to-audible latency <=150 ms and long-threshold-to-audible <=150 ms`.
- **Concrete fix:** Change `audio_out_end(bool drain)`: on `PLAY_DONE` (`drain = true`), push zeros (breaking early on `slot_pending()`) *before* `board_amp_mute()`; on `PLAY_CANCELLED`/errors (`drain = false`), call `board_amp_mute()` then `i2s_channel_disable(s_tx)` + `i2s_channel_enable(s_tx)` to flush the DMA ring in <1 ms (`auto_clear = true` keeps idle output zeroed).

#### [F-08] MINOR — `AMP_SD_MODE_SETTLE_MS = 5 ms` has minimal margin over `TPS22917` `t_ON` with `C6 = 1 nF`
- **Location:** `firmware/main/board.c:13,129-140`, `hardware/SPEC.md:59`
- **What is wrong:** Per TI `TPS22917` (`SLVSDW8B`), `CT = 1000 pF` at `5 V` gives a typical turn-on time `t_ON ≈ 4.0 ms` (delay + rise to 90%). With capacitor (±10%) and IC tolerances, worst-case `t_ON` can exceed 5 ms, risking `AMP_SD` (3.3 V) rising before `+5V_AMP` reaches 3.0 V (MAX98357A `SD_MODE` abs max is `VDD + 0.3 V`; `R15 = 1 kΩ` limits fault current to <3.3 mA). At boot, SD mount/scan provides >100 ms of natural delay, so this does not fail today, but `board_amp_unmute()`'s own guard is too tight if `board_amp_power()` is ever toggled dynamically.
- **Concrete fix:** Increase `AMP_SD_MODE_SETTLE_MS` in `firmware/main/board.c:13` from `5` to `15` or `20` ms.

#### [F-10] MINOR — Firmware edge cases (`lamp.c` 100% duty, `player.c` 4096-byte EOS & error blip) and card-detect confirmation
- **Location:** `firmware/main/lamp.c:16`, `firmware/main/player.c:291,415`, `hardware/SPEC.md:106`
- **Details:**
  1. **Card detect confirmed:** Hirose `DM3AT-SF-PEJM5` card-detect switch (pins 9–10) is **Normally Open**, closing to `GND` on insertion—confirming `hardware/pinmap.json:17` and `CONFIG_SB_CARD_DETECT_ACTIVE_LOW=y` are right.
  2. **`lamp.c:16` 100% duty:** `LAMP_DUTY_MAX = ((1u << 10) - 1u)` (`1023`) produces ~99.9% duty (a ~195 ns low glitch at 5 kHz) on ESP32-S3 LEDC rather than true DC 100% (`1u << 10 = 1024`), slightly conflicting with `firmware/README.md:220` ("set brightness to 100% so the lamp is only ever fully on or off"). Change to `(1u << 10)`.
  3. **`player.c:291` exact-multiple-of-4096 file size:** `.eos = n < sizeof s_in` never passes `eos = true` when an MP3's exact size is a multiple of 4096 bytes (`fread` returns 0 on the next iteration and breaks), potentially dropping the last cached frame.
  4. **`player.c:415` lamp blip on error:** `lamp_set_playing(true)` fires before `play_file()` verifies the file opens and decodes, briefly flashing the lamp on corrupt/unsupported files.
- **Other firmware checks verified and PASS:**
  - `hardware/pinmap.json` ↔ `firmware/main/pinmap.h` ↔ `hardware/soundboard.kicad_sch` ↔ `hardware/soundboard.kicad_pcb`: 100% exact match on all 19 signals and active levels.
  - Gestures (`sb_gesture.c`): 20 ms both-edge debounce, <500 ms release = SHORT, exact 500 ms hold = LONG without waiting for release, silent release after LONG, no down-edge trigger, held-at-boot ignored until released.
  - Random (`sb_random.c`): unbiased rejection sampling, no immediate repeat when `count > 1`, single file repeats, favorite excluded from random pool.
  - Latest-wins (`sb_controller.c`, `player.c`, `input.c`): core-0 1 ms input task isolated from core-1 player/SD/decode task; single-slot overwrite mailbox prevents stale queues.
  - No SD writes (`storage.c`, `player.c`): `format_if_mount_failed = false`, `"rb"` only, FatFs `f_stat`/`f_opendir`/`f_readdir` only; bounded 1000-file index / 10,000-entry scan cap; skips `.` prefix, `AM_DIR`, `AM_HID`, `AM_SYS`; missing favorite returns `SB_LED_NO_FAVORITE` (never random).
  - CC thresholds (`sb_power.h`, `power_sense.c`): 200 / 660 / 1230 mV match USB Type-C Spec Table 4-36 sink comparators across 5.1k Rd; 12 dB ADC1 attenuation covers 150–2500 mV linearly.
  - `sdkconfig.defaults`: 8 MB QIO flash + 8 MB Octal PSRAM + USB-Serial/JTAG console + `MINIMAL_BUILD` (no Wi-Fi/BT) match `ESP32-S3-WROOM-1-N8R8`.

---

### Priority 5: BOM, Sourcing & 2–3 Week Schedule

#### [F-11] MINOR — BOM discrepancies, low-stock inductor, PTC drop, and USB-C hand-soldering notes
- **Location:** `scripts/design.py:110,130,276,283`, `manufacturing/soundboard-bom.csv`, `reports/stock.csv:20,24,26`, `docs/ORDERING.md`
- **Details:**
  1. **`D3` (`PESD3V3S1UL,315`)** — **BLOCKER** (see F-01); replace with SOD-323 part (`PESD3V3L1BA,115`) on the DigiKey/Mouser order.
  2. **`U3` (`AP63203WU-7`)** — LCSC stock is `0` (already flagged in `docs/ORDERING.md:46`). **UNVERIFIED:** Live DigiKey/Mouser stock was not checked; confirm stock *before* paying for the PCB, since an out-of-stock buck would force a layout respin.
  3. **`L1` (`SWPA4030S3R9MT`)** — LCSC `C5363796` is actually **APV** `APSWPA4030S3R9MTF` with only **10 units in stock** (`reports/stock.csv:24`). Add genuine Sunlord `SWPA4030S3R9MT` (or pin-compatible shielded 4×4×3 mm 3.9 µH, Isat ≥ 2.5 A) to the DigiKey/Mouser order as backup.
  4. **`D1`, `D4` (`SMF5.0A`)** — `design.py` lists manufacturer `Littelfuse`, while LCSC `C2905637` is `TECH PUBLIC` (drop-in equivalent SOD-123FL/F unidirectional 5 V TVS; update BOM manufacturer field to avoid confusion).
  5. **`F2` (`JK-SMD0805-020-30V`)** — `R_1max = 4.5 Ω`. Fine for 20 mA bulbs (~90 mV drop), but can drop up to ~0.68 V if a 150 mA 3.3 V lamp is fitted via `R26`; note this in `docs/BRINGUP.md` 5b.
  6. **`J1` (`TYPE-C-31-M-12`) mechanical soldering on 1.6 mm PCB** — Rear shield stakes extend only ~0.9 mm below the housing, so they do not protrude through a 1.6 mm board. Flood the plated shield slots thoroughly from both sides with a soldering iron after hot-air reflowing the 16 SMD pins so plugging/unplugging does not lift the connector.
  7. **Manufacturing checksums & Gerbers:** `sha256sum -c manufacturing/SHA256SUMS` passes 100%; `soundboard-gerbers.zip` contains all 4 copper layers, 2 masks, 2 pastes, 2 silks, `Edge_Cuts`, `.gbrjob`, and separate `PTH.drl` (0.2/0.3/0.4/0.6/0.75 mm) and `NPTH.drl` (0.65/3.2 mm).

---

### Cosmetic / Documentation

#### [F-12] NIT — Schematic block overlaps title block
- **Location:** `manufacturing/soundboard-schematic.pdf`, `scripts/design.py:263-292,336`
- **What is wrong:** The `ARCADE BUTTON LAMP` block (`X=284.48..407.67, Y=248.92..284.48`) overlaps the KiCad A3 title block at the bottom-right corner, obscuring `R24`, `Q1`, `D4`, `R25`, `R26`, `F2`, and `R27` in the PDF.
- **Concrete fix:** Move the lamp block up/left or switch the schematic paper size to A2 in `scripts/gen_schematic.py` / `scripts/design.py`.

---

## Verdict

**No — do not order this PCB completely as-is, though the electrical design is fundamentally sound and only needs a short, targeted fix pass (~1–2 hours) before ordering.** Every core IC pinout, power rail, strapping pin, USB D+/D- polarity, and firmware pin assignment checks out cleanly, so the schematic has no "dead board" wiring errors—the lone hard blocker (`F-01`, `D3` `PESD3V3S1UL` SOD882 MPN on a SOD-323 footprint) is even solvable in the BOM alone by ordering a SOD-323 diode such as `PESD3V3L1BA,115`. However, before sending Gerbers to JLCPCB, you **must** fix four layout issues that would otherwise compromise audio quality, USB plug fit, and hand-assembly safety on a one-shot Christmas spin: (1) add the leading `/` to `hardware/design_rules.json` netclass patterns so `/+5V_AMP`, `/SW_3V3`, and `/SPK_*` route at 0.60/0.80 mm instead of 0.25 mm (`F-02`); (2) move `C13`/`C14` directly to the south side of `U2` pins 7–8 (`F-03`); (3) shift `J1` left by ~1.0 mm so the USB-C shell overhangs rather than sits 0.35 mm recessed inside the PCB edge (`F-04`); and (4) widen the gap between `R25` (+5V) and `R26` (+3V3) and add `F.SilkS`/`B.SilkS` labels for `R25`/`R26`, `J5` `+/-`, and `TP1–TP13` (`F-05`). Confirm live DigiKey/Mouser stock for `AP63203WU-7`, `PESD3V3L1BA,115`, `1206L150THYR`, and a backup `L1` *before* submitting the JLCPCB order (and keep the Rev 0 breadboard fallback in parallel for the 2–3 week deadline); firmware fixes (`F-06` stuck LED overlay, `F-07` `audio_out_end` tail clip / cancel stall, `F-08` 15–20 ms amp settle) can land after the PCB is ordered.
