# Soundboard button — engineering handoff

**Date:** 2026-11-28 | **Target:** Rev 0 prototype and Rev 1 custom PCB | **Status:** specification, not a validated circuit

## 1. Mission and operating constraints

Implement a standalone, USB-powered soundboard with a removable microSD card, one large momentary button and a mono speaker. A quick press plays a randomly selected short MP3; holding the button plays a designated favorite. Prioritize reliable playback, reproducible design, low cost and minimal human intervention. Deliver native editable KiCad files, firmware, test evidence and fabrication outputs. Do not order boards, buy parts, modify global user configuration or flash attached hardware without authorization. Inspect the existing repository and preserve unrelated work; if starting fresh, use the structure below. Work incrementally and commit reviewable changes if authorized.

Assumptions to document: USB-C 5 V power, no battery, mono sound, four-layer prototype, separate wired speaker and button permitted, no networking. Mechanical dimensions are provisional until enclosure/button/speaker are selected. Do not claim manufacturing readiness if these interfaces remain unverified.

## 2. Required behavior

```text
microSD (FAT32)
├── favorite.mp3
└── sounds/
    ├── applause.mp3
    ├── airhorn.mp3
    └── surprise.mp3
```

- On startup mount card read-only where practical, index regular `.mp3` files in `sounds/` (case-insensitive extension), ignore hidden/system files, and check favorite separately. Bound memory and number of files (initial target 1,000). Support long filenames and spaces. Do not modify user files.
- Debounce both edges (initial 20 ms); measure held duration using monotonic time. A release before 500 ms triggers random selection when idle (during playback it stops the sound). At 500 ms trigger favorite once, without waiting for release. Release after a long press must not trigger anything. No playback on initial down edge.
- Random selection is uniform over eligible files, excluding the previous random choice when there is more than one; a single file may repeat. Favorite is not part of the random pool by default.
- A new recognized gesture interrupts playback cleanly; no queued stale requests. A short press during playback stops it (the next short press plays a new sound); a long press switches to the favorite. Keep button scanning independent of decoding and card I/O. Handle malformed or unsupported audio, missing favorite, empty folder, missing card and removal without crash or reboot loop. Missing favorite produces an error indication, not an unexpected random sound.
- Use an LED for ready/error indication; define patterns in README. Rescan on card insertion if socket detect is available; otherwise document explicit recovery/reinsert or reboot behavior. Avoid writes to the card.
- Initial supported media: FAT32 microSD/SDHC (test 8–32 GB), MP3 CBR/VBR, mono/stereo, common 44.1/48 kHz sample rates. Test additional formats before claiming support. No exFAT guarantee.
- Targets, not measured results: ready within 2 s for representative cards; p95 short-release-to-audible latency ≤150 ms and long-threshold-to-audible ≤150 ms on a typical healthy card; no audible boot pop where practical. Record actual performance and test conditions.

## 3. Preferred hardware architecture

```mermaid
flowchart TD
  USB[USB-C 5 V] --> PROT[Input protection and power policy]
  PROT --> REG[3.3 V regulator]
  PROT --> AMP[MAX98357A I2S Class D]
  REG --> MCU[ESP32-S3-WROOM-1]
  REG --> SD[microSD socket]
  SD <-->|SPI| MCU
  BTN[Momentary button] --> MCU
  MCU -->|I2S + shutdown control| AMP
  AMP --> SPK[4 ohm speaker]
  USB <-->|USB 2.0 programming| MCU
```

### Starting BOM and design requirements

| Block | Candidate | Requirements |
|---|---|---|
| MCU | ESP32-S3-WROOM-1-N8R8 (candidate) | Module, not bare RF chip; verify exact memory configuration, pin restrictions and stock; 8 MB flash/PSRAM is convenient, not mandatory |
| Amplifier | MAX98357A, TQFN variant | I2S variant, not MAX98357B; verify exact orderable suffix and exposed pad |
| Card socket | Reputable push-push or push-pull microSD socket | 3.3 V signaling, mechanical retention, card detect preferred |
| Regulator | 3.3 V synchronous buck, ≥1 A candidate | Verify worst-case transient current, thermal design, input/output caps and inductor using manufacturer reference |
| Speaker | 4 Ω, nominal 3 W or higher | Confirm enclosure, power derating and loudness; firmware volume limit |
| USB | USB-C USB 2.0 receptacle | Power + native USB programming, ESD, current policy |
| Controls | Momentary normally-open switch, LED, reset/boot | Connector or footprint to suit enclosure; test pads |

Do not finalize exact MPNs without checking manufacturer datasheets, distributor availability, assembly support, lifecycle and footprint. Maintain BOM with MPN, supplier SKU, value, tolerance, package, quantity, price date, stock and approved alternates. Target roughly $15–20 components excluding PCB, assembly, enclosure, cable and SD; this is a planning target, not a quote.

### Electrical requirements

**Power/USB:** use separate 5.1 kΩ Rd resistors on CC1/CC2; do not tie CC pins together. Rd alone does not authorize high-current draw. Design for a 5 V / 2 A or greater source only where advertised/negotiated; implement a Type-C sink/current detection policy or limit load to the available current (including USB default current and enumeration constraints). A compliant high-current standalone supply may be the primary usage mode, but USB programming on a PC must remain safe; mute/limit amplifier as necessary. Document source modes and peak/idle current budgets. Include suitable VBUS protection, ESD on exposed interfaces, controlled inrush, regulator decoupling and amplifier local bulk capacitance. Respect USB capacitance requirements; isolate downstream bulk if needed. Use 5 V for amp and 3.3 V for module/card; no 5 V on GPIO. No backfeeding from programming fixtures. Route USB D+/D− with board-house stackup impedance target 90 Ω differential; join duplicated receptacle USB2 contacts per reference. Verify GPIO19/20 USB assignment and recovery programming.

**MCU:** follow Espressif module reference schematic and antenna keepout on all layers, including enclosure metal and speaker magnet placement considerations. Provide EN/reset RC, boot strap access, native USB and optional UART test pads. Avoid GPIO0/3/45/46 straps for peripherals unless justified; avoid reserved flash/PSRAM and module-specific pins. Disable radios in firmware. Do not reuse a dev-board pinout blindly.

**SD:** SPI mode, local bypass/bulk caps, appropriate pull-ups on CMD/DAT lines per Espressif/card requirements (including unused DAT lines as required); CS idle high, clock routing short, provision optional series damping, ESD at exposed socket and card-detect handling. Validate supply droop on insertion. If hot insertion is unsupported, explicitly document power-off insertion rather than claiming hot-swap support.

**Audio:** MAX98357A accepts BCLK/LRCLK/DIN without MCLK. Implement datasheet-correct SD_MODE and GAIN configuration; ensure shutdown at reset, deterministic mono output (software downmix or documented hardware mode) and no floating control pins. Check logic thresholds and exposed pad. Output is bridge-tied: neither speaker terminal is ground; never connect to a grounded oscilloscope clip or common-ground audio jack. Keep switching output loop short and away from card/USB/antenna; consider manufacturer-recommended EMI filter footprints for longer speaker leads. Maximum advertised 3.2 W at 5 V/4 Ω is at substantial distortion; design for lower clean output and speaker rating.

**Button:** active-low GPIO with pull-up, firmware debounce, ESD and optional RC footprint for offboard wiring. Provide connector strain relief. LED with resistor sized for current. Include test points for 5 V, 3.3 V, ground, EN, boot, SD CS and I2S signals.

### Candidate pin allocation (not a released pinout)

| Signal | GPIO candidate |
|---|---|
| SD SCK / MOSI / MISO / CS | 12 / 11 / 13 / 10 |
| I2S BCLK / LRCLK / DOUT | 4 / 5 / 6 |
| Amplifier control | 7 |
| Button / LED / card detect | 8 / 9 / 14 |
| Native USB D− / D+ | 19 / 20 |

Validate against exact module variant, reference schematic and ESP-IDF peripheral routing before generating schematic. Keep a single machine-readable pin-map shared by hardware and firmware.

## 4. Firmware implementation

Use ESP-IDF stable release compatible with pinned Espressif audio components. Start with official `esp_player` / `esp_audio_codec` examples; confirm licensing, memory use, component availability and ability to emit PCM to standard I2S without a proprietary board dependency. If player abstraction is excessive, use decoder component directly with FATFS and I2S driver. Do not write a new MP3 decoder. Pin SDK, component versions and lockfile.

Architecture: input/debounce task → gesture events → playback controller → bounded SD reads → MP3 decode → PCM buffer → I2S DMA. Keep filesystem access and playback lifecycle serialized; cancellation must close streams and flush buffers safely. Configure mono downmix, sample rate changes, volume cap, muted idle and controlled start/stop. Handle watchdog and errors with bounded retries. Use deterministic injected clock/RNG for unit tests. Avoid radio initialization and unnecessary network permissions.

Test on host where possible: 20/499/500/501 ms timing, bounce, repeated holds, gesture during playback, empty/one/multiple files, favorite absent, cancellation, corrupted files, file index bounds and no-repeat behavior. Use generated or properly licensed MP3 fixtures only. Build firmware with warnings reviewed; document flash and monitor commands.

## 5. EDA and agent tooling

Pin **KiCad 10.0.8** (or explicitly justified newer stable 10.x patch after compatibility test). It is a verified stable release. Use native KiCad schematic/PCB/project files. KiCad 10 IPC is not assumed headless; prefer deterministic native-file generation and CLI validation. Legacy pcbnew Python bindings may be useful for layout generation; test exact interpreter/version compatibility. Do not assume the IPC API can edit all schematic elements.

**Only endorsed agent skill candidate: [kicad-happy](https://github.com/aklofas/kicad-happy).** GitHub reported ~1.8k stars and 161 forks at research time; there is a public community discussion and independent technical write-up. It is primarily a review/analysis suite, not a turnkey schematic author or autorouter. Independent controlled evidence of successful manufactured boards is limited; use it as an additional reviewer, not as an electrical authority. No other AI skill met the evidence bar in this handoff. Read its install guidance and scripts, pin a release/commit, install at project scope if supported, and avoid exposing secrets or enabling procurement actions. Run schematic, layout, BOM, datasheet, EMC and Gerber review as appropriate. If skill unavailable, continue using direct CLI and datasheet checks.

**Routing tool (not an AI skill): [Freerouting](https://github.com/freerouting/freerouting).** Use pinned release and documented CLI/DSN/SES flow. Route critical nets first with constraints; preserve fixed routes, then autoroute remaining nets and import session. Verify every result. Never accept routing solely because the router reports success. Use scripted/manual deterministic placement/routing when automatic routing fails. Do not adopt tiny unreviewed MCP/skill repositories as dependencies.

### Reproducible environment

Prefer a project-local Nix flake/devShell with KiCad + matching libraries, Python/bindings where needed, Java/Freerouting, ESP-IDF toolchain or separately pinned container, and test utilities. Record versions and hashes. If Nix packaging lacks 10.0.8, use an isolated pinned distribution/container or documented alternative. Do not modify daily-driver NixOS or Home Manager configuration. No secrets in git. Avoid global installs and unnecessary network access.

```text
soundboard/
  AGENTS.md
  README.md
  flake.nix / flake.lock
  hardware/
    SPEC.md
    pinmap.json
    soundboard.kicad_pro
    soundboard.kicad_sch
    soundboard.kicad_pcb
    libraries/  (only required custom symbols/footprints)
    bom.csv
    datasheets/  (source manifest; respect licenses)
  firmware/
  scripts/  (generate, route, validate, export)
  tests/
  reports/  (review, ERC/DRC, test results, decisions)
  manufacturing/  (release outputs)
```

Choose one authoritative design source: native KiCad files or generator plus checked-in generated files. If generated, document regeneration and prohibit silent manual drift. Provide readable schematic with labeled functional blocks, reference designators, power symbols, explicit NC markers and consistent net names. Verify symbols/pads against datasheet independently; never invent pin numbers or footprint geometries.

## 6. PCB design and layout

Default 4 layers: top components/signals, inner 1 continuous ground, inner 2 power/limited signals, bottom signals/ground. Confirm board-house stackup and design rules before routing. Initial conservative constraints: 0.25 mm general trace/clearance, 0.3 mm drill/0.6 mm via where feasible; adapt to component pitch and fab capabilities. Size power and speaker traces from actual current/temperature calculations. Prefer common assembly packages and no unnecessary fine-pitch parts. Preserve return paths; do not route fast signals across plane splits. Place antenna at board edge with specified keepout; SD/socket/USB at accessible edges; regulator/amp decoupling at pins; separate switching noise from sensitive signals. Include mounting holes, courtyard/connector insertion clearance, silkscreen polarity and board revision. Document provisional mechanical outline and STEP model.

## 7. Execution stages and gates

1. **Bootstrap:** inspect repo, establish versioned toolchain, smoke-test CLI and any generator against a tiny known circuit; document tool limitations. Select provisional parts and capture datasheet evidence.
2. **Rev 0:** develop firmware against ESP32-S3 dev board, reputable SD breakout (3.3 V compatible) and MAX98357A breakout. Produce wiring diagram and test instructions. If physical hardware unavailable, complete build and host tests, explicitly mark bench tests pending; continue Rev 1 design provisionally.
3. **Rev 1 schematic:** implement all blocks, cross-check every IC pin/power component and generate BOM. Run ERC, export schematic PDF and independently review datasheet compliance. Document current budget, USB policy, regulator stability, thermal assumptions and any unresolved mechanical inputs.
4. **Rev 1 layout:** place mechanical items and critical blocks first, route USB/power/audio/SD with constraints, autoroute remainder if beneficial, refill planes and run DRC. Render top/bottom/inner layers and inspect clearance, return paths, labels, exposed pads and connector orientation.
5. **Independent review:** run kicad-happy if installed plus separate checklist review. Resolve findings or record exact waiver with rationale and evidence. No unexplained unconnected nets or rule violations. Confirm schematic/PCB parity and firmware pin map.
6. **Fabrication candidate:** export Gerbers, plated/nonplated drills, assembly BOM and CPL/position files, board PDF/STEP and readme with stackup; inspect Gerbers independently, verify polarity and assembly rotation against vendor preview. Produce checksums and a tagged release candidate. Stop before purchasing.
7. **Bench acceptance (requires human/hardware):** current-limited initial power-up, inspect shorts and rail voltages, test programming/recovery, verify speaker waveform using suitable differential measurement, run media/gesture tests and collect latency/current measurements. Do not call hardware validated until these tests pass.

### CLI validation baseline

```bash
kicad-cli version
kicad-cli sch erc --exit-code-violations -o reports/erc.rpt hardware/soundboard.kicad_sch
kicad-cli pcb drc --schematic-parity --exit-code-violations -o reports/drc.rpt hardware/soundboard.kicad_pcb
```

Check `--help` on pinned version before scripting additional export flags. Run on clean checkout in CI, archive logs, fail on violations, verify zone fills and report unconnected nets. Never hide failures by suppressing rules indiscriminately. ERC/DRC are necessary but do not establish circuit correctness. Run firmware build and unit tests in CI as separate jobs.

### Physical test matrix

| Test | Acceptance target |
|---|---|
| Short/long press, rapid presses | Exactly one correct event per gesture; a short press during playback stops it, a long press switches to the favorite |
| 100 random selections | No immediate repeats with >1 valid file; all files eligible |
| 3 representative FAT32 cards | Mount/play reliably; record card type and latency |
| Missing/corrupt/removed media | No crash; understandable indication; documented recovery |
| 100 cold boots and 1,000 playback events | No hangs or watchdog resets (record actual counts) |
| USB PC and rated charger modes | Current policy respected; no resets during loud playback |
| Audio | No clipping at configured normal volume, objectionable pop or sustained excessive heating |
| Thermal/power | Rails within datasheet bounds under worst tested load; document ambient and peak current |

## 8. Definition of done and agent reporting

Deliver implementation files, reproducible environment, exact BOM/footprints, source references, firmware build/test logs, ERC/DRC and independent review, manufacturing candidate outputs and physical bring-up instructions. Include a status table separating **implemented**, **automatically verified**, **bench verified**, and **blocked**. Record every significant assumption and deviation. Ask the owner only when an irreversible decision, purchase, missing mechanical constraint or physical test genuinely requires them; otherwise make reversible decisions and document them. Do not fabricate test evidence or claim that a review skill proves safety.

## Appendix A — Hardware alternatives

| Alternative | Advantages | Drawbacks / when to choose |
|---|---|---|
| Genuine DFRobot DFPlayer Mini (DFR0299) + MCU | SD, decoder and amplifier integrated; quick prototype | UART/indexing behavior, limited file control, clone variability; choose genuine module if speed matters more than flexibility |
| VLSI VS1053B-L + MCU + amp | Dedicated documented hardware decoding, offloads MCU | Additional SPI/control circuitry, power rails and analog output/amp; consider if software decoder fails requirements |
| ESP32-C3 + I2S amp | Lower BOM and simpler MCU option | Less CPU/RAM headroom; validate worst-case decoding and responsiveness first |
| ESP32-S3 dev board + SD and amp breakouts | Fastest way to validate firmware without PCB spend | Larger and less polished; preferred Rev 0 implementation |
| Two-layer PCB | Potential cost savings | Harder return-path and EMI design; revisit after four-layer prototype works |
| Battery-powered revision | Portable | Adds charging/protection/power-path design and safety validation; explicitly out of Rev 1 scope |

## Appendix B — EDA alternatives and evidence policy

KiCad 9 is acceptable if 10 tooling is unavailable, with explicit migration plan; KiCad 11 development features should not be a dependency for this release. Direct native-file scripting, documented PCB bindings, and deterministic routing are preferred over experimental agent-specific MCP servers. Do not install unreviewed skills just because their README promises autonomous layout. For any newly proposed skill, require meaningful adoption (initial screening guideline ≥100 GitHub stars), maintained code, inspectable implementation, relevant public user feedback and a local smoke test. Stars alone are not quality evidence. No low-traction skills are recommended here.

## Appendix C — References

- [KiCad 10.0.8 release](https://www.kicad.org/blog/2026/10/KiCad-10.0.8-Release/) and [KiCad 10 CLI manual](https://docs.kicad.org/10.0/en/cli/cli.html).
- [Espressif ESP32-S3 hardware design guidelines](https://documentation.espressif.com/esp-hardware-design-guidelines/en/latest/esp32s3/index.html) and [technical documents](https://www.espressif.com/en/support/documents/technical-documents/esp32-).
- [Espressif audio player example](https://components.espressif.com/components/espressif/esp_player/examples/audio_player).
- [Analog Devices MAX98357A product/datasheet](https://www.analog.com/en/products/max98357a.html) and [TQFN evaluation board](https://www.analog.com/en/resources/evaluation-hardware-and-software/evaluation-boards-kits/max98357devtqfn.html) (if moved, locate via product page).
- [DFRobot DFPlayer Mini](https://www.dfrobot.com/product-1121.html/); [VLSI VS1053 product page](https://www.vlsi.fi/en/products/vs1053.html).
- [kicad-happy repository](https://github.com/aklofas/kicad-happy), [community discussion](https://www.reddit.com/r/KiCad/comments/1rotq1f/claude_code_skill_for_full_kicad_design_reviews/), [independent technical write-up](https://hysenlabs.com/projects/aklofas-kicad-happy).
- [Freerouting](https://github.com/freerouting/freerouting).

Before finalizing component values, retrieve current manufacturer datasheets and record revision/page references in the design review. This handoff does not establish actual stock, electrical measurements, PCB validation or manufacturing success.
