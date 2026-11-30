# Status (2026-11-28)

Legend: **Implemented**: exists in the repo. **Auto-verified**: checked by a tool run whose log is in `reports/`.
**Bench-verified**: measured on real hardware. **Blocked/Pending**: needs a human, hardware or a decision.

| Item | Implemented | Auto-verified | Bench-verified | Notes |
|---|---|---|---|---|
| Nix toolchain (KiCad 10.0.8, pcbnew Python, Freerouting 2.6.0, ESP-IDF v5.5.2) | ✅ | ✅ `nix develop` evaluates; tools report their versions | n/a | `reports/kicad-version.txt` |
| Firmware core logic (gesture, random, index, power policy, audio rate plan, controller, button lamp) | ✅ | ✅ 9/9 CTest entries, ASan+UBSan, `-Werror` (`reports/host-tests.log`) | ❌ | |
| Firmware build (esp32s3) | ✅ | ✅ zero warnings in project code, 406 KB app (`reports/firmware-build.log`) | ❌ | Rev 0 overlay builds too |
| Arcade button lamp (J5, Q1, GPIO16 PWM; 5 V / 3.3 V select, R27 limit) | ✅ | ✅ in ERC/DRC/parity; fade logic unit-tested | ❌ | BRINGUP 5b. Lamp polarity and current are bulb-specific |
| SD mount/scan, MP3 decode, I2S, LED, CC sensing, latency | ✅ code | ❌ | ❌ | Needs hardware: docs/BRINGUP.md / firmware/README.md bench procedure |
| Schematic (native KiCad 10) | ✅ | ✅ ERC 0 violations, 1 documented waiver (`reports/erc.rpt`) | n/a | `manufacturing/soundboard-schematic.pdf` |
| Datasheet cross-check | ✅ MAX98357A, TPS22917, ESP32-S3 module + HW guide; LDL1117 (Rev C) pinout/caps from ST's summary only, full PDF not fetched | partial | n/a | USBLC6-2, SRV05-4, DM3AT, HRO USB-C use library pinouts: **pending human check** (`hardware/datasheets/MANIFEST.md`) |
| PCB layout 4-layer, autorouted | ✅ | ✅ DRC 0 violations / 0 unconnected / 0 parity issues, no exclusions (`reports/drc.rpt`) | ❌ | Autorouted: a human layout review is recommended (see DECISIONS) |
| Independent review (kicad-happy v3.0.2) | ✅ | ✅ run; findings triaged in `reports/DECISIONS.md` | n/a | |
| Independent review (Gemini Neon, `reports/review-gemini-neon.md`) | ✅ | ✅ 12 findings, all triaged and fixed or accepted in `reports/DECISIONS.md` | n/a | Board re-routed after the fixes. Re-review is optional |
| BOM with MPN / LCSC / stock | ✅ `hardware/bom.csv`, `manufacturing/soundboard-bom.csv`, `reports/stock.csv` | ✅ LCSC lookup 2026-11-28 | n/a | Rev C: every part at LCSC. AP63203 buck replaced by LDL1117S33R LDO (AP63203 had no stock anywhere) |
| Gerbers, drills, CPL, PDF, STEP, renders, checksums | ✅ `manufacturing/` | ✅ produced from the DRC-clean board, `SHA256SUMS` | n/a | **Inspect in JLC's Gerber viewer before paying** |
| Ordering | plan in docs/ORDERING.md | n/a | n/a | **Blocked on owner approval**: nothing ordered |
| Enclosure / mechanical fit | ❌ | ❌ | ❌ | Button, speaker and enclosure not chosen; the outline is provisional |
| Physical acceptance matrix (handoff §7) | checklist written | ❌ | ❌ | **Human gate** |

Overall: **fabrication candidate. Not validated.** Don't call the hardware validated until the BRINGUP matrix passes.
