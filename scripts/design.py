"""Authoritative electrical design for the soundboard Rev C board.

Every component, its library symbol/footprint, orderable part and pin-to-net
connections live here. scripts/gen_schematic.py turns this into the native
KiCad schematic; the PCB is built from the netlist KiCad exports from that
schematic, so schematic and board cannot drift silently.

MCU pin nets come from hardware/pinmap.json.

Datasheet references (see hardware/datasheets/MANIFEST.md):
  MAX98357A (Maxim 19-6779 Rev 7): pin table p15, SD_MODE Tables 5/6 p19, gain Table 8,
    abs max BCLK/LRCLK/DIN -0.3..+6V, other pins -0.3..VDD+0.3V
  LDL1117 (ST DocID030319): SOT-223 1 GND / 2,tab VOUT / 3 VIN; suggested CIN 1uF, COUT 4.7uF ceramic;
    stable region characterised for COUT 1-22 uF, ESR ~0.02-10 ohm (Fig. 20); thetaJA 56 C/W
  TPS22917 (TI SLVSDW8B): pins Table 6-1, CT cap to VIN, QOD via external R to VOUT
  ESP32-S3-WROOM-1 datasheet v1.8: pin table; N8R8 uses IO35-37 for octal PSRAM
  ESP32-S3 hardware design guidelines: CHIP_PU RC 10k/1uF, 3V3 22uF+0.1uF
"""

import json
import os
from dataclasses import dataclass, field

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PINMAP = json.load(open(os.path.join(ROOT, "hardware", "pinmap.json")))["pins"]

NC = "NC"  # explicit no-connect marker


@dataclass
class Part:
    ref: str
    lib_id: str
    value: str
    footprint: str
    pins: dict            # pin number -> net name (or NC)
    at: tuple             # schematic (x, y, rotation)
    mpn: str = ""
    manufacturer: str = ""
    lcsc: str = ""
    description: str = ""
    dnp: bool = False
    datasheet: str = ""
    extra: dict = field(default_factory=dict)


R0603 = "Resistor_SMD:R_0603_1608Metric"
R0805 = "Resistor_SMD:R_0805_2012Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"


def R(ref, value, a, b, at, fp=R0603, mpn="", lcsc="", dnp=False, desc=""):
    return Part(ref, "Device:R", value, fp, {"1": a, "2": b}, at, mpn=mpn,
                manufacturer=("Yageo" if mpn.startswith("RC") else "UNI-ROYAL") if mpn else "", lcsc=lcsc, dnp=dnp,
                description=desc or f"Resistor {value} 1% 0603")


def C(ref, value, a, b, at, fp=C0603, mpn="", lcsc="", dnp=False, desc=""):
    return Part(ref, "Device:C", value, fp, {"1": a, "2": b}, at, mpn=mpn,
                manufacturer="Samsung" if mpn.startswith("CL") else "", lcsc=lcsc,
                dnp=dnp, description=desc or f"Capacitor {value} X7R/X5R")


def gpio(name):
    return PINMAP[name]["gpio"]


def mcu_pins():
    """ESP32-S3-WROOM-1 symbol pin number -> net, derived from pinmap.json."""
    # Symbol pin number for each GPIO (KiCad RF_Module:ESP32-S3-WROOM-1,
    # matches Espressif module datasheet pin layout table).
    gpio_to_pin = {4: "4", 5: "5", 6: "6", 7: "7", 15: "8", 16: "9", 17: "10",
                   18: "11", 8: "12", 19: "13", 20: "14", 3: "15", 46: "16",
                   9: "17", 10: "18", 11: "19", 12: "20", 13: "21", 14: "22",
                   21: "23", 47: "24", 48: "25", 45: "26", 0: "27", 35: "28",
                   36: "29", 37: "30", 38: "31", 39: "32", 40: "33", 41: "34",
                   42: "35", 44: "36", 43: "37", 2: "38", 1: "39"}
    pins = {p: NC for p in gpio_to_pin.values()}
    pins.update({"1": "GND", "40": "GND", "41": "GND", "2": "+3V3", "3": "EN"})
    for name, info in PINMAP.items():
        net = {"USB_DN": "USB_DN", "USB_DP": "USB_DP"}.get(name, name)
        pins[gpio_to_pin[info["gpio"]]] = net
    return pins


PARTS = [
    # ---------------- USB-C input and protection ----------------
    Part("J1", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C",
         "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
         {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND",
          "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS",
          "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP",
          "A7": "USB_DN", "B7": "USB_DN", "A8": NC, "B8": NC, "SH": "GND"},
         (40.64, 60.96, 0), mpn="TYPE-C-31-M-12", manufacturer="Korean Hroparts",
         lcsc="C165948", description="USB-C 2.0 receptacle, 16P, SMD+THT shell"),
    R("R1", "5.1k", "CC1", "GND", (68.58, 99.06, 0), mpn="0603WAF5101T5E", lcsc="C23186",
      desc="CC1 Rd pull-down (UFP sink), 1%"),
    R("R2", "5.1k", "CC2", "GND", (78.74, 99.06, 0), mpn="0603WAF5101T5E", lcsc="C23186",
      desc="CC2 Rd pull-down (UFP sink), 1%"),
    R("R3", "10k", "CC1", "CC1_SENSE", (88.9, 99.06, 0), mpn="RC0603FR-0710KL", lcsc="C98220",
      desc="CC1 sense series resistor to ADC"),
    R("R4", "10k", "CC2", "CC2_SENSE", (99.06, 99.06, 0), mpn="RC0603FR-0710KL", lcsc="C98220",
      desc="CC2 sense series resistor to ADC"),
    Part("U5", "Power_Protection:USBLC6-2SC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6",
         {"1": "USB_DN", "6": "USB_DN", "3": "USB_DP", "4": "USB_DP", "2": "GND", "5": "VBUS"},
         (83.82, 33.02, 0), mpn="USBLC6-2SC6", manufacturer="STMicroelectronics", lcsc="C7519",
         description="USB2.0 D+/D- ESD protection"),
    Part("D1", "Device:D_Zener", "SMF5.0A", "Diode_SMD:D_SOD-123F",
         {"1": "VBUS", "2": "GND"}, (50.8, 99.06, 270), mpn="SMF5.0A", manufacturer="TECH PUBLIC (Littelfuse SMF5.0A equivalent)",
         lcsc="C2905637", description="VBUS TVS, unidirectional 5.0V standoff"),
    C("C19", "100nF", "VBUS", "GND", (119.38, 99.06, 0), mpn="CL10B104KB8NNNC", lcsc="C1591",
      desc="VBUS HF bypass at connector (keeps total VBUS capacitance < 10uF)"),
    Part("F1", "Device:Polyfuse", "1.5A", "Fuse:Fuse_1206_3216Metric",
         {"1": "VBUS", "2": "+5V"}, (109.22, 50.8, 90), mpn="BSMD1206-150-6V", manufacturer="BHFUSE",
         lcsc="C883132", description="PTC resettable fuse 1.5A hold / 3A trip, 6V, 1206 "
         "(Rev C: Littelfuse 1206L150THWR is the Mouser equivalent)"),

    # ---------------- 3.3 V LDO (LDL1117, Rev C) ----------------
    # Rev C: the AP63203 buck went 0-stock everywhere (Mouser lead 224 days, Nov 2026).
    # No radios are enabled, so the 3V3 load is ~250 mA worst case (S3 + PSRAM + SD):
    # (5.0 - 3.3) V x 0.25 A = 0.43 W, fine for SOT-223 with its tab stitched to the
    # In2 +3V3 plane. Removes L1/C3 and the switch node. AMS1117 symbol: same
    # SOT-223 pinout (1 GND, 2/tab VOUT, 3 VIN).
    Part("U3", "Regulator_Linear:AMS1117-3.3", "LDL1117S33R", "Package_TO_SOT_SMD:SOT-223-3_TabPin2",
         {"1": "GND", "2": "+3V3", "3": "+5V"},
         (55.88, 157.48, 0), mpn="LDL1117S33R", manufacturer="STMicroelectronics", lcsc="C435835",
         description="1.2A LDO, fixed 3.3V, 18V max in, ceramic-cap stable"),
    C("C1", "10uF", "+5V", "GND", (20.32, 160.02, 0), fp=C0805, mpn="CL21A106KAYNNNE", lcsc="C15850",
      desc="LDO input 10uF 25V X5R 0805 (keeps VBUS bulk under USB 10uF limit after DC bias)"),
    C("C2", "100nF", "+5V", "GND", (30.48, 160.02, 0), mpn="CL10B104KB8NNNC", lcsc="C1591",
      desc="LDO input HF bypass"),
    # LDL1117 stability is characterised for COUT 1-22 uF (DocID030319 Fig. 20/21). With C8 22u and
    # C11 10u already on the rail, C4 is 10u and C5 is DNP: ~42 uF nominal, ~25 uF at 3.3 V bias.
    C("C4", "10uF", "+3V3", "GND", (111.76, 160.02, 0), fp=C0805, mpn="CL21A106KAYNNNE", lcsc="C15850",
      desc="LDO output 10uF 25V X5R 0805, at the LDO"),
    C("C5", "22uF", "+3V3", "GND", (119.38, 160.02, 0), fp=C0805, mpn="CL21A226MAQNNNE", lcsc="C45783",
      dnp=True, desc="DNP: extra LDO output cap, only if bench shows droop and stays stable"),

    # ---------------- Amplifier load switch (TPS22917) ----------------
    Part("U4", "Power_Management:TPS22917DBV", "TPS22917DBVR", "Package_TO_SOT_SMD:SOT-23-6",
         {"1": "+5V", "2": "GND", "3": "AMP_PWR_EN", "4": "CT_AMP", "5": "QOD_AMP", "6": "+5V_AMP"},
         (58.42, 215.9, 0), mpn="TPS22917DBVR", manufacturer="Texas Instruments", lcsc="C2681320",
         description="5.5V 2A load switch, adjustable slew; isolates amplifier bulk cap from USB inrush"),
    C("C6", "1nF", "CT_AMP", "+5V", (30.48, 228.6, 0), mpn="CL10B102KB8NNNC", lcsc="C1588",
      desc="TPS22917 CT slew cap (to VIN per datasheet); ~4 ms rise"),
    C("C7", "1uF", "+5V", "GND", (20.32, 208.28, 0), mpn="CL10A105KB8NNNC", lcsc="C15849",
      desc="Load switch input bypass"),
    R("R22", "100R", "QOD_AMP", "+5V_AMP", (104.14, 226.06, 0), mpn="0603WAF1000T5E", lcsc="C22775",
      desc="QOD external resistor: discharges amp rail (~57uF) in ~15 ms when switched off"),
    R("R5", "100k", "AMP_PWR_EN", "GND", (88.9, 226.06, 0), mpn="0603WAF1003T5E", lcsc="C25803",
      desc="Load switch ON pull-down (amp rail off during reset)"),

    # ---------------- MCU ----------------
    Part("U1", "RF_Module:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1-N8R8", "RF_Module:ESP32-S3-WROOM-1",
         mcu_pins(), (180.34, 99.06, 0), mpn="ESP32-S3-WROOM-1-N8R8", manufacturer="Espressif",
         lcsc="C2913201", description="ESP32-S3 module, 8MB flash, 8MB octal PSRAM, PCB antenna"),
    C("C8", "22uF", "+3V3", "GND", (139.7, 50.8, 0), fp=C0805, mpn="CL21A226MAQNNNE", lcsc="C45783",
      desc="Module 3V3 bulk (Espressif reference)"),
    C("C9", "100nF", "+3V3", "GND", (147.32, 50.8, 0), mpn="CL10B104KB8NNNC", lcsc="C1591",
      desc="Module 3V3 bypass"),
    R("R6", "10k", "+3V3", "EN", (139.7, 154.94, 0), mpn="RC0603FR-0710KL", lcsc="C98220",
      desc="CHIP_PU pull-up (RC delay, Espressif HW guide)"),
    C("C10", "1uF", "EN", "GND", (147.32, 154.94, 0), mpn="CL10A105KB8NNNC", lcsc="C15849",
      desc="CHIP_PU RC delay"),
    R("R7", "10k", "+3V3", "BOOT", (157.48, 154.94, 0), mpn="RC0603FR-0710KL", lcsc="C98220",
      desc="GPIO0 boot strap pull-up"),
    Part("SW2", "Switch:SW_Push", "RESET", "Button_Switch_SMD:SW_SPST_PTS810",
         {"1": "EN", "2": "GND"}, (144.78, 175.26, 0), mpn="PTS810 SJM 250 SMTR LFS",
         manufacturer="C&K", lcsc="C116501", description="Reset tact switch"),
    Part("SW3", "Switch:SW_Push", "BOOT", "Button_Switch_SMD:SW_SPST_PTS810",
         {"1": "BOOT", "2": "GND"}, (170.18, 175.26, 0), mpn="PTS810 SJM 250 SMTR LFS",
         manufacturer="C&K", lcsc="C116501", description="Boot (download mode) tact switch"),

    # ---------------- microSD (SPI mode) ----------------
    Part("J2", "Connector:Micro_SD_Card_Det_Hirose_DM3AT", "microSD",
         "Connector_Card:microSD_HC_Hirose_DM3AT-SF-PEJM5",
         {"1": "SD_DAT2", "2": "SD_CS", "3": "SD_MOSI", "4": "+3V3", "5": "SD_CLK",
          "6": "GND", "7": "SD_MISO", "8": "SD_DAT1", "10": "SD_DET", "9": "GND", "SH": "GND"},
         (378.46, 66.04, 0), mpn="DM3AT-SF-PEJM5", manufacturer="Hirose", lcsc="C114218",
         description="microSD push-push socket with card detect"),
    R("R8", "33R", "SD_SCK", "SD_CLK", (325.12, 25.4, 90), mpn="0603WAF330JT5E", lcsc="C23140",
      desc="SD clock series damping"),
    R("R9", "10k", "+3V3", "SD_CS", (299.72, 101.6, 0), mpn="RC0603FR-0710KL", lcsc="C98220",
      desc="SD DAT3/CS pull-up (CS idle high)"),
    R("R10", "10k", "+3V3", "SD_MOSI", (307.34, 101.6, 0), mpn="RC0603FR-0710KL", lcsc="C98220",
      desc="SD CMD pull-up"),
    R("R11", "10k", "+3V3", "SD_MISO", (314.96, 101.6, 0), mpn="RC0603FR-0710KL", lcsc="C98220",
      desc="SD DAT0 pull-up"),
    R("R12", "10k", "+3V3", "SD_DAT1", (322.58, 101.6, 0), mpn="RC0603FR-0710KL", lcsc="C98220",
      desc="SD DAT1 pull-up (unused in SPI mode)"),
    R("R13", "10k", "+3V3", "SD_DAT2", (330.2, 101.6, 0), mpn="RC0603FR-0710KL", lcsc="C98220",
      desc="SD DAT2 pull-up (unused in SPI mode)"),
    R("R14", "10k", "+3V3", "SD_DET", (337.82, 101.6, 0), mpn="RC0603FR-0710KL", lcsc="C98220",
      desc="Card-detect pull-up"),
    C("C11", "10uF", "+3V3", "GND", (350.52, 101.6, 0), fp=C0805, mpn="CL21A106KAYNNNE", lcsc="C15850",
      desc="SD socket bulk (insertion droop)"),
    C("C12", "100nF", "+3V3", "GND", (358.14, 101.6, 0), mpn="CL10B104KB8NNNC", lcsc="C1591",
      desc="SD socket bypass"),
    Part("U6", "Power_Protection:SRV05-4", "SRV05-4", "Package_TO_SOT_SMD:SOT-23-6",
         {"1": "SD_CS", "3": "SD_MOSI", "4": "SD_CLK", "6": "SD_MISO", "5": "+3V3", "2": "GND"},
         (312.42, 63.5, 0), mpn="SRV05-4-P-T7", manufacturer="ProTek Devices", lcsc="C85364",
         description="4-line ESD array for exposed SD socket (USBLC6-4SC6 pin-compatible alternate)"),

    # ---------------- Audio ----------------
    Part("U2", "Audio:MAX98357A", "MAX98357AETE+T",
         "Package_DFN_QFN:TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm_ThermalVias",
         {"1": "I2S_DOUT", "16": "I2S_BCLK", "14": "I2S_LRCLK", "4": "AMP_SD_MODE",
          "2": "AMP_GAIN", "7": "+5V_AMP", "8": "+5V_AMP", "3": "GND", "11": "GND", "15": "GND",
          "17": "GND", "9": "SPK_P_AMP", "10": "SPK_N_AMP",
          "5": NC, "6": NC, "12": NC, "13": NC},
         (355.6, 208.28, 0), mpn="MAX98357AETE+T", manufacturer="Analog Devices", lcsc="C910544",
         description="I2S Class-D mono amp, 3.2W/4ohm, TQFN-16 3x3"),
    R("R15", "1k", "AMP_SD", "AMP_SD_MODE", (307.34, 190.5, 90), mpn="0603WAF1001T5E", lcsc="C21190",
      desc="SD_MODE series (left-channel mode, ~3.27V with 100k internal PD)"),
    R("R16", "100k", "AMP_SD", "GND", (294.64, 213.36, 0), mpn="0603WAF1003T5E", lcsc="C25803",
      desc="Keeps amp in shutdown while GPIO7 floats at reset"),
    R("R17", "0R", "AMP_GAIN", "+5V_AMP", (307.34, 231.14, 0), mpn="0603WAF0000T5E", lcsc="C21189",
      desc="GAIN_SLOT to VDD -> 6dB (Table 8)"),
    R("R18", "0R", "AMP_GAIN", "GND", (317.5, 231.14, 0), mpn="0603WAF0000T5E", lcsc="C21189",
      dnp=True, desc="DNP: GAIN_SLOT to GND -> 12dB option"),
    C("C13", "10uF", "+5V_AMP", "GND", (322.58, 177.8, 0), fp=C0805, mpn="CL21A106KAYNNNE",
      lcsc="C15850", desc="Amp VDD decoupling (datasheet 10uF)"),
    C("C14", "100nF", "+5V_AMP", "GND", (330.2, 177.8, 0), mpn="CL10B104KB8NNNC", lcsc="C1591",
      desc="Amp VDD HF bypass (datasheet 0.1uF)"),
    C("C15", "47uF", "+5V_AMP", "GND", (314.96, 177.8, 0), fp=C1206, mpn="CL31A476MPHNNNE",
      lcsc="C96123", desc="Amp bulk 47uF 10V 1206, behind load switch"),
    Part("FB1", "Device:FerriteBead_Small", "220R@100M", "Inductor_SMD:L_0805_2012Metric",
         {"1": "SPK_P_AMP", "2": "SPK_P"}, (383.54, 177.8, 0), mpn="BLM21PG221SN1D",
         manufacturer="Murata", lcsc="C85840", description="Speaker EMI ferrite 220R@100MHz 2A (fit 0R if not needed)"),
    Part("FB2", "Device:FerriteBead_Small", "220R@100M", "Inductor_SMD:L_0805_2012Metric",
         {"1": "SPK_N_AMP", "2": "SPK_N"}, (396.24, 177.8, 0), mpn="BLM21PG221SN1D",
         manufacturer="Murata", lcsc="C85840", description="Speaker EMI ferrite 220R@100MHz 2A"),
    C("C16", "1nF", "SPK_P", "GND", (383.54, 231.14, 0), mpn="CL10B102KB8NNNC", lcsc="C1588",
      dnp=True, desc="DNP: speaker EMI filter cap"),
    C("C17", "1nF", "SPK_N", "GND", (396.24, 231.14, 0), mpn="CL10B102KB8NNNC", lcsc="C1588",
      dnp=True, desc="DNP: speaker EMI filter cap"),
    Part("J3", "Connector_Generic:Conn_01x02", "SPEAKER",
         "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal",
         {"1": "SPK_P", "2": "SPK_N"}, (403.86, 205.74, 0), mpn="S2B-PH-K-S", manufacturer="JST",
         lcsc="C173752", description="Speaker connector (BTL output: neither pin is ground)"),

    # ---------------- Button, LED, ESD ----------------
    Part("J4", "Connector_Generic:Conn_01x02", "BUTTON",
         "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal",
         {"1": "BTN_EXT", "2": "GND"}, (205.74, 215.9, 0), mpn="S2B-PH-K-S", manufacturer="JST",
         lcsc="C173752", description="Off-board momentary button"),
    # PESD3V3S1UL is SOD882 (review F-01); PESD3V3L1BA is the SOD-323 part.
    Part("D3", "Device:D_TVS", "PESD3V3L1BA", "Diode_SMD:D_SOD-323",
         {"1": "BTN_EXT", "2": "GND"}, (226.06, 231.14, 270), mpn="PESD3V3L1BA,115", manufacturer="Nexperia",
         lcsc="C54334012", description="Button line ESD, bidirectional 3.3 V, SOD-323"),
    R("R19", "1k", "BTN_EXT", "BUTTON", (238.76, 210.82, 90), mpn="0603WAF1001T5E", lcsc="C21190",
      desc="Button series protection"),
    R("R20", "10k", "+3V3", "BUTTON", (254.0, 198.12, 0), mpn="RC0603FR-0710KL", lcsc="C98220",
      desc="Button pull-up"),
    C("C18", "100nF", "BUTTON", "GND", (264.16, 226.06, 0), mpn="CL10B104KB8NNNC", lcsc="C1591",
      dnp=True, desc="DNP: optional hardware debounce for long button leads"),
    # Pins as drawn in the hand-maintained schematic (pin 1 GND). The PCB footprint is
    # rotated 180 deg so pin 2's pads sit where pin 1's were: same copper either way.
    Part("SW1", "Switch:SW_Push", "PLAY", "Button_Switch_SMD:SW_SPST_PTS810",
         {"1": "GND", "2": "BUTTON"}, (254.0, 241.3, 0), mpn="PTS810 SJM 250 SMTR LFS",
         manufacturer="C&K", lcsc="C116501", description="On-board play button (parallel to J4)"),
    R("R21", "1k", "LED", "LED_A", (205.74, 254.0, 90), mpn="0603WAF1001T5E", lcsc="C21190",
      desc="LED current limit (~1.3mA)"),
    Part("D2", "Device:LED", "GREEN", "LED_SMD:LED_0603_1608Metric",
         {"2": "LED_A", "1": "GND"}, (236.22, 254.0, 180), mpn="KT-0603G", manufacturer="Hubei KENTO",
         lcsc="C12624", description="Status LED, green 0603"),

    # ---------------- Arcade button lamp ----------------
    # Low-side switch: J5 pin 1 = lamp + (LAMP_V via F2 and R27), pin 2 = lamp - (Q1 drain).
    # Lamp supply: fit exactly ONE of R25 (+5V, default) or R26 (+3V3). Fitting both shorts the rails.
    # R27 is 0R by default (bulbs with a built-in resistor); fit a value for bare LEDs or to dim.
    R("R23", "100R", "BTN_LED", "BTN_LED_G", (294.64, 269.24, 90), mpn="0603WAF1000T5E", lcsc="C22775",
      desc="Lamp MOSFET gate series resistor"),
    R("R24", "100k", "BTN_LED_G", "GND", (307.34, 276.86, 0), mpn="0603WAF1003T5E", lcsc="C25803",
      desc="Lamp MOSFET gate pull-down (lamp off while GPIO16 floats at reset)"),
    Part("Q1", "Transistor_FET:AO3400A", "AO3400A", "Package_TO_SOT_SMD:SOT-23",
         {"1": "BTN_LED_G", "2": "GND", "3": "BTN_LED_K"}, (322.58, 269.24, 0), mpn="AO3400A",
         manufacturer="Alpha & Omega", lcsc="C20917",
         description="Lamp low-side N-MOSFET, 30V 5.7A, Rds(on) <48mOhm at Vgs 2.5V"),
    Part("D4", "Device:D_Zener", "SMF5.0A", "Diode_SMD:D_SOD-123F",
         {"1": "BTN_LED_K", "2": "GND"}, (337.82, 276.86, 270), mpn="SMF5.0A", manufacturer="TECH PUBLIC (Littelfuse SMF5.0A equivalent)",
         lcsc="C2905637", description="Lamp wire ESD/transient clamp (off-board lead)"),
    R("R25", "0R", "+5V", "LAMP_V", (347.98, 262.89, 0), mpn="0603WAF0000T5E", lcsc="C21189",
      desc="Lamp supply select: 5 V (default). Fit R25 OR R26, never both"),
    R("R26", "0R", "+3V3", "LAMP_V", (358.14, 262.89, 0), mpn="0603WAF0000T5E", lcsc="C21189", dnp=True,
      desc="DNP: lamp supply select 3.3 V option. Fit R25 OR R26, never both"),
    Part("F2", "Device:Polyfuse", "200mA", "Fuse:Fuse_0805_2012Metric",
         {"1": "LAMP_V", "2": "LAMP_F"}, (373.38, 256.54, 90), mpn="JK-SMD0805-020-30V",
         manufacturer="Jinrui (JK)", lcsc="C516070",
         description="Lamp supply PTC 200mA hold / 500mA trip: a shorted lamp lead trips this, not F1"),
    R("R27", "0R", "LAMP_F", "BTN_LED_PWR", (373.38, 276.86, 90), fp=R0805, mpn="0805W8F0000T5E",
      lcsc="C17477", desc="Lamp series current limit, 0805: 0R for bulbs with built-in resistor; "
      "(Vsupply - Vled)/I for bare LEDs, or higher to dim"),
    Part("J5", "Connector_Generic:Conn_01x02", "BTN LAMP",
         "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal",
         {"1": "BTN_LED_PWR", "2": "BTN_LED_K"}, (396.24, 266.7, 0), mpn="S2B-PH-K-S", manufacturer="JST",
         lcsc="C173752", description="Arcade button lamp: pin 1 + (LAMP_V), pin 2 - (switched)"),
]

# Test points: (ref, net, x, y)
TESTPOINTS = [
    ("TP1", "VBUS"), ("TP2", "+5V"), ("TP3", "+3V3"), ("TP4", "GND"), ("TP5", "EN"),
    ("TP6", "BOOT"), ("TP7", "SD_CS"), ("TP8", "I2S_BCLK"), ("TP9", "I2S_LRCLK"),
    ("TP10", "I2S_DOUT"), ("TP11", "U0TXD"), ("TP12", "U0RXD"), ("TP13", "+5V_AMP"),
]
for i, (ref, net) in enumerate(TESTPOINTS):
    PARTS.append(Part(ref, "Connector:TestPoint", net, "TestPoint:TestPoint_Pad_D1.0mm",
                      {"1": net}, (30.48 + 15.24 * (i % 7), 254.0 + 20.32 * (i // 7), 0),
                      description="Test pad", extra={"Exclude from BOM": True}))

for i in range(4):
    PARTS.append(Part(f"H{i+1}", "Mechanical:MountingHole", "M3",
                      "MountingHole:MountingHole_3.2mm_M3", {},
                      (119.38 + 12.7 * i, 276.86, 0), description="M3 mounting hole",
                      extra={"Exclude from BOM": True}))

# Reviewed ERC waivers: (ref, pin, erc code, rationale). Each is matched to the
# exact pin/power-port pair, so a design change re-raises the violation.
# hardware/soundboard.kicad_sch is laid out by hand in KiCad (owner, 2026-11-29). The
# generator then writes its schematic to build/generated/ and the build checks the hand
# schematic is electrically identical to this file (scripts/check_sch_equiv.py).
# Connectivity changes still start here, then get drawn by hand to match.
SCHEMATIC_HAND_MAINTAINED = True

ERC_WAIVERS = [
    ("U2", "17", "pin_to_pin",
     "MAX98357A exposed pad is 'unspecified' in the stock symbol; datasheet p15 says connect EP to "
     "the ground plane for thermal dissipation (not internally connected)."),
]

# Nets that carry power flags (no power_out pin drives them in the schematic).
# High-current copper paths and the narrowest track each may use end to end
# (scripts/check_dfm.py). Routers neck nets down when space is tight; these must
# not be. Width: 1 oz outer copper, ~10 C rise. 0.4 mm carries ~1.2 A, the
# amplifier's peak. The 0.24 mm path allows the 0.25 mm necks into U2's 0.5 mm-pitch
# VDD pins (gen_pcb.add_fixed_tracks).
POWER_PATHS = [
    # (net, from pads, to pads, min track width mm, what)
    ("VBUS", ["J1.A4", "J1.B9", "J1.A9", "J1.B4"], ["F1.1"], 0.4, "USB-C to fuse"),
    ("+5V", ["F1.2"], ["U4.1"], 0.4, "fuse to amp load switch"),
    ("+5V", ["F1.2"], ["U3.3"], 0.4, "fuse to LDO input"),
    ("/+5V_AMP", ["U4.6"], ["C15.1"], 0.4, "load switch to amp bulk cap"),
    ("/+5V_AMP", ["U4.6"], ["U2.7", "U2.8"], 0.24, "load switch to amp VDD pins"),
    ("/SPK_P", ["FB1.2"], ["J3.1"], 0.4, "speaker +"),
    ("/SPK_N", ["FB2.2"], ["J3.2"], 0.4, "speaker -"),
]

PWR_FLAGS = ["VBUS", "+5V", "GND"]  # +3V3 is driven by the LDO power-output pin (Rev C)

# Power-port nets drawn with KiCad power symbols; all other nets use labels.
POWER_SYMBOLS = {"GND": "power:GND", "+3V3": "power:+3V3", "+5V": "power:+5V",
                 "VBUS": "power:VBUS"}

BLOCKS = [
    # (title, x1, y1, x2, y2)
    ("USB-C INPUT / PROTECTION", 12.7, 12.7, 127.0, 121.92),
    ("3.3V LDO (LDL1117)", 12.7, 127.0, 127.0, 182.88),
    ("AMPLIFIER POWER SWITCH", 12.7, 187.96, 127.0, 243.84),
    ("MCU ESP32-S3-WROOM-1 (keep antenna clear!)", 132.08, 12.7, 279.4, 185.42),
    ("microSD (SPI MODE)", 284.48, 12.7, 407.67, 152.4),
    ("I2S AMPLIFIER MAX98357A (BTL output, no speaker pin is GND)", 284.48, 157.48, 407.67, 245.11),
    ("BUTTON / LED", 185.42, 190.5, 279.4, 284.48),
    ("ARCADE BUTTON LAMP (fit R25=5V or R26=3V3; R27 current limit)", 284.48, 248.92, 407.67, 284.48),
    ("TEST POINTS / MECHANICAL", 12.7, 246.38, 180.34, 284.48),
]
