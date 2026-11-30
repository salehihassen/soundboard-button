# Stackup and fabrication notes (Rev 1 candidate)

| Layer | Use |
|---|---|
| F.Cu (L1) | components, signals, GND pour |
| In1.Cu (L2) | solid GND plane (reference for all L1 signals) |
| In2.Cu (L3) | +3V3 plane |
| B.Cu (L4) | signals, GND pour, test pads |

- 4-layer, 1.6 mm FR-4, 1 oz outer / 0.5 oz inner, ENIG or HASL lead-free, green mask, white silk.
- Intended house: JLCPCB-class 4-layer (e.g. JLC04161H-7628). Confirm the exact stackup on the order page.
- Minimums used: 0.15 mm track and space (0.2 mm default clearance), 0.3 mm via drill / 0.6 mm pad.
  **Smallest hole on the board is 0.3 mm** (JLC's standard via option). The library thermal-via pads under
  U1 and U2 are widened from 0.2 mm by `gen_pcb.widen_small_holes`, and DRC enforces a 0.3 mm minimum.
- USB D+/D-: 0.2 mm wide, 0.15 mm gap was the target. The autorouter did NOT
  enforce coupling or 90 ohm impedance. The ESP32-S3 USB is Full-Speed (12 Mbit/s), so
  impedance is not critical at this length. Re-check with the fab's impedance calculator if
  you order with impedance control.
- Board 80 x 60 mm, 4x M3 holes 4 mm from corners. Antenna keepout (Espressif footprint
  rule area) spans the top edge; keep enclosure metal and the speaker magnet >= 15 mm away.
- Edge connectors: USB-C (left), microSD (right, push-push), speaker + button JST-PH (bottom).
- Gerbers: Protel extensions, X2 attributes. Drill: separate PTH/NPTH Excellon.
