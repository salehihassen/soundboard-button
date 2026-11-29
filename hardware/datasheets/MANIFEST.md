# Datasheet manifest

PDFs are not committed (publisher copyright). Fetch them from the URLs below and
check the SHA-256 prefix. "Checked" lists what was verified against the design.

| Part | Document / revision | URL | SHA-256 (prefix) | Checked |
|---|---|---|---|---|
| MAX98357A | Maxim 19-6779 Rev 7 (2/16), 38 pp | https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357A-MAX98357B.pdf (mirror used: cdn-shop.adafruit.com/product-files/3006/) | abac92d3522a204f | Pin table p15 (TQFN pins 1-16 + EP) matches the KiCad symbol. SD_MODE thresholds B0/B1/B2 = 0.16/0.77/1.4 V, internal 100k ±8 % pulldown. GAIN_SLOT to VDD gives 6 dB. Abs max: BCLK/LRCLK/DIN to +6 V, SD_MODE to VDD+0.3 V. LRCLK rates 8/16/32/44.1/48/88.2/96 kHz only. |
| LDL1117S33R (Rev C U3) | ST DocID030319 Rev 1, 16 pp | https://datasheet.octopart.com/LDL1117S50R-STMicroelectronics-datasheet-82510909.pdf (st.com blocks scripted fetch) | — | SOT-223: 1 GND, 2/tab VOUT, 3 VIN. CIN 1 µF, COUT 4.7 µF suggested; stable for COUT 1-22 µF, ESR ~0.02-10 Ω (Fig. 20/21). θJA 56 °C/W. Dropout 350 mV typ at 1.2 A. |
| AP63203WU (Rev 1 only, removed) | Diodes DS41326 Rev 3-2, 18 pp | https://www.diodes.com/assets/Datasheets/AP63200-AP63201-AP63203-AP63205.pdf | ef99daa3789d835b | Pins FB/EN/VIN/GND/SW/BST = 1..6 match. Table 2 (3.3 V): L = 3.9 µH, CIN 10 µF, COUT 2x22 µF, CBST 100 nF. EN may tie to VIN. |
| TPS22917 | TI SLVSDW8B (Dec 2021), 29 pp | https://www.ti.com/lit/ds/symlink/tps22917.pdf | 9e428109074d4893 | Pins VIN/GND/ON/CT/QOD/VOUT = 1..6 match. CT cap goes to VIN. QOD gets an external R to VOUT. Abs max VIN 6 V. |
| ESP32-S3-WROOM-1 | Espressif datasheet v1.8, 53 pp | https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf | 27d71971da07c280 | Pin table matches design.mcu_pins(). N8R8 uses IO35-37 for octal PSRAM. Operating range is -40..65 °C. |
| ESP32-S3 HW design guidelines | Espressif (master, fetched 2026-11-28), 42 pp | https://documentation.espressif.com/esp-hardware-design-guidelines/en/latest/esp32s3/esp-hardware-design-guidelines-en-master-esp32s3.pdf | 6c1e2541ebd1765e | CHIP_PU RC 10k/1 µF. 3V3 decoupling 22 µF + 0.1 µF. |
| USBLC6-2SC6 | ST (not retrieved: st.com blocked scripted download) | https://www.st.com/resource/en/datasheet/usblc6-2.pdf | — | **PENDING human check.** Pinout taken from the KiCad stock symbol (I/O1 = 1/6, I/O2 = 3/4, GND 2, VBUS 5). |
| SRV05-4 | ProTek SRV05-4-P-T7 (not retrieved) | LCSC C85364 datasheet link in reports/stock.csv | — | **PENDING.** Pinout from the KiCad SRV05-4 symbol (IO1 1, VN 2, IO2 3, IO3 4, VP 5, IO4 6). |
| DM3AT-SF-PEJM5 | Hirose (not retrieved) | https://www.hirose.com/ (DM3 series) | — | **PENDING.** The card-detect switch polarity is unknown, so firmware makes it Kconfig-selectable. |
| TYPE-C-31-M-12 | HRO (LCSC C165948) | datasheet link in reports/stock.csv | — | **PENDING.** Footprint comes from the KiCad library (Connector_USB). |
| SMF5.0A, PESD3V3L1BA, BSMD1206-150-6V, PTS810, BLM21PG221SN1D | various | see reports/stock.csv | — | Generic parts. Footprints are KiCad library. |
