# ----------------------------------------------------------------- the design
# (ref, lib_id, value, footprint, x, y, rot, {pin: net}, extra fields)
# "LCSC" = the JLCPCB/LCSC part number used for assembly (checked for stock 2026-12-16).
PARTS = [
    # --- power entry and clean power-up (same front end as the v1 carrier)
    ("J1", "Connector_Generic:Conn_01x03", "AC tap", "Connector_JST:JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical", 30.48, 63.5, 180,
     {"1": "+5V_IN", "2": "REC", "3": "GND"}, {"MPN": "XH-3A (JST B3B-XH-A compatible)", "LCSC": "C2316", "Note": "1=+5V 2=REC 3=GND"}),
    ("C2", "Device:C", "10u", "Capacitor_SMD:C_0805_2012Metric", 50.8, 63.5, 0, {"1": "+5V_IN", "2": "GND"},
     {"MPN": "CL21A106KAYNNNE", "LCSC": "C15850"}),
    ("C5", "Device:C", "100n", "Capacitor_SMD:C_0402_1005Metric", 60.96, 63.5, 0, {"1": "+5V_IN", "2": "GND"},
     {"MPN": "CL05B104KO5NNNC", "LCSC": "C1525"}),
    ("U3", "Power_Supervisor:LM809", "APX809-44", "Package_TO_SOT_SMD:SOT-23", 78.74, 63.5, 0,
     {"1": "GND", "2": "PWR_EN", "3": "+5V_IN"}, {"MPN": "APX809-44SAG-7 (alt: LM809M3X-4.38)", "LCSC": "C460663",
                                                  "Note": "push-pull active-low RESET, 4.38 V, 240 ms"}),
    ("U2", "ac-rec-tap-board:TPS22918DBV", "TPS22918DBV", "Package_TO_SOT_SMD:SOT-23-6", 127.0, 63.5, 0,
     {"1": "+5V_IN", "2": "GND", "3": "PWR_EN", "4": "CT", "6": "+5V_SW"}, {"MPN": "TPS22918DBVR", "LCSC": "C131941"}),
    ("C4", "Device:C", "2n2", "Capacitor_SMD:C_0603_1608Metric", 101.6, 83.82, 0, {"1": "CT", "2": "GND"},
     {"MPN": "0603B222K500NT", "LCSC": "C1604", "Note": "CT: ~5.4 ms rise at 5 V"}),
    # --- power OR-ing: AC side and USB side can never feed each other
    ("D3", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", 154.94, 58.42, 180, {"1": "+5V_SYS", "2": "+5V_SW"},
     {"MPN": "B5819W SL", "LCSC": "C8598"}),
    ("D4", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", 154.94, 78.74, 180, {"1": "+5V_SYS", "2": "VBUS"},
     {"MPN": "B5819W SL", "LCSC": "C8598"}),
    ("C1", "Device:C", "22u", "Capacitor_SMD:C_0805_2012Metric", 177.8, 63.5, 0, {"1": "+5V_SYS", "2": "GND"},
     {"MPN": "CL21A226MAQNNNE", "LCSC": "C45783", "Note": "reservoir; inrush limited by U2 soft start"}),
    ("U4", "Regulator_Linear:AP2112K-3.3", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5", 205.74, 63.5, 0,
     {"1": "+5V_SYS", "2": "GND", "3": "+5V_SYS", "5": "+3V3"}, {"MPN": "AP2112K-3.3TRG1", "LCSC": "C23380830", "Note": "600 mA LDO"}),
    ("C6", "Device:C", "10u", "Capacitor_SMD:C_0805_2012Metric", 231.14, 63.5, 0, {"1": "+3V3", "2": "GND"},
     {"MPN": "CL21A106KAYNNNE", "LCSC": "C15850"}),
    ("C7", "Device:C", "100n", "Capacitor_SMD:C_0402_1005Metric", 241.3, 63.5, 0, {"1": "+3V3", "2": "GND"},
     {"MPN": "CL05B104KO5NNNC", "LCSC": "C1525"}),
    # --- USB-C (flashing / bench power), native USB of the ESP32-C3
    ("J2", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", 40.64, 142.24, 0,
     {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "SH": "GND", "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS",
      "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM", "B7": "USB_DM"},
     {"MPN": "HRO TYPE-C-31-M-12", "LCSC": "C165948"}),
    ("R9", "Device:R", "5k1", "Resistor_SMD:R_0402_1005Metric", 76.2, 132.08, 0, {"1": "CC1", "2": "GND"},
     {"MPN": "0402WGF5101TCE", "LCSC": "C25905"}),
    ("R10", "Device:R", "5k1", "Resistor_SMD:R_0402_1005Metric", 86.36, 132.08, 0, {"1": "CC2", "2": "GND"},
     {"MPN": "0402WGF5101TCE", "LCSC": "C25905"}),
    # --- MCU
    ("U1", "RF_Module:ESP32-C3-WROOM-02", "ESP32-C3-WROOM-02-N4", "ac-rec-tap-board:ESP32-C3-WROOM-02_JLC", 279.4, 142.24, 0,
     {"1": "+3V3", "2": "EN", "3": "RX", "4": "TX", "7": "IO8", "8": "BOOT", "9": "GND", "19": "GND", "10": "LED",
      "11": "RXD0", "12": "TXD0", "13": "USB_DM", "14": "USB_DP", "16": "IO2"},
     {"MPN": "ESP32-C3-WROOM-02-N4 (external antenna: ESP32-C3-WROOM-02U-N4, LCSC C2926676)", "LCSC": "C2934560",
      "Note": "GPIO4 = remote_receiver, GPIO5 = remote_transmitter"}),
    ("R4", "Device:R", "10k", "Resistor_SMD:R_0402_1005Metric", 231.14, 116.84, 0, {"1": "+3V3", "2": "EN"},
     {"MPN": "0402WGF1002TCE", "LCSC": "C25744"}),
    ("C9", "Device:C", "1u", "Capacitor_SMD:C_0402_1005Metric", 231.14, 134.62, 0, {"1": "EN", "2": "GND"},
     {"MPN": "CL05A105KA5NQNC", "LCSC": "C52923", "Note": "EN delay ~10 ms"}),
    ("R5", "Device:R", "10k", "Resistor_SMD:R_0402_1005Metric", 335.28, 116.84, 0, {"1": "+3V3", "2": "IO8"},
     {"MPN": "0402WGF1002TCE", "LCSC": "C25744", "Note": "strap: GPIO8 high"}),
    ("R6", "Device:R", "10k", "Resistor_SMD:R_0402_1005Metric", 347.98, 116.84, 0, {"1": "+3V3", "2": "IO2"},
     {"MPN": "0402WGF1002TCE", "LCSC": "C25744", "Note": "strap: GPIO2 high"}),
    ("SW1", "Switch:SW_Push", "BOOT", "Button_Switch_SMD:SW_SPST_TS-1088-xR020", 335.28, 147.32, 90, {"1": "BOOT", "2": "GND"},
     {"MPN": "TS-1088-AR02016", "LCSC": "C720477", "Note": "hold while plugging USB = download mode"}),
    ("R8", "Device:R", "1k", "Resistor_SMD:R_0402_1005Metric", 360.68, 134.62, 0, {"1": "LED", "2": "LED_A"},
     {"MPN": "0402WGF1001TCE", "LCSC": "C11702"}),
    ("D5", "Device:LED", "green", "LED_SMD:LED_0603_1608Metric", 360.68, 160.02, 90, {"1": "GND", "2": "LED_A"},
     {"MPN": "KT-0603G", "LCSC": "C12624", "Note": "status LED, GPIO10 high = on"}),
    # --- REC interface (unchanged from v1)
    ("D2", "Device:D_TVS", "PESD5V0S1BA", "Diode_SMD:D_SOD-323", 30.48, 205.74, 90, {"1": "REC", "2": "GND"},
     {"MPN": "PESD5V0S1BA", "LCSC": "C2827694", "Note": "ESD on the wire that leaves the board"}),
    ("D1", "Device:D_Schottky", "BAT54WS", "Diode_SMD:D_SOD-323", 63.5, 198.12, 180, {"1": "REC", "2": "RX"},
     {"MPN": "BAT54WS", "LCSC": "C22629", "Note": "cathode on REC: never loads the line"}),
    ("R1", "Device:R", "10k", "Resistor_SMD:R_0402_1005Metric", 83.82, 193.04, 0, {"1": "+3V3", "2": "RX"},
     {"MPN": "0402WGF1002TCE", "LCSC": "C25744"}),
    ("Q1", "Transistor_FET:2N7002", "2N7002", "Package_TO_SOT_SMD:SOT-23", 58.42, 223.52, 0,
     {"1": "GATE", "2": "GND", "3": "REC"}, {"MPN": "2N7002", "LCSC": "C8545", "Note": "open-drain injection on REC"}),
    ("R2", "Device:R", "100", "Resistor_SMD:R_0402_1005Metric", 91.44, 223.52, 90, {"1": "GATE", "2": "TX"},
     {"MPN": "0402WGF1000TCE", "LCSC": "C25076"}),
    ("R3", "Device:R", "10k", "Resistor_SMD:R_0402_1005Metric", 43.18, 233.68, 0, {"1": "GATE", "2": "GND"},
     {"MPN": "0402WGF1002TCE", "LCSC": "C25744", "Note": "Q1 off while the ESP boots"}),
    # --- test pads (bottom side, not assembled)
    ("TP1", "Connector:TestPoint", "REC", "TestPoint:TestPoint_Pad_D1.0mm", 254.0, 210.82, 0, {"1": "REC"}, {}),
    ("TP2", "Connector:TestPoint", "3V3", "TestPoint:TestPoint_Pad_D1.0mm", 269.24, 210.82, 0, {"1": "+3V3"}, {}),
    ("TP3", "Connector:TestPoint", "TXD0", "TestPoint:TestPoint_Pad_D1.0mm", 284.48, 210.82, 0, {"1": "TXD0"}, {}),
    ("TP4", "Connector:TestPoint", "RXD0", "TestPoint:TestPoint_Pad_D1.0mm", 299.72, 210.82, 0, {"1": "RXD0"}, {}),
    ("TP5", "Connector:TestPoint", "GND", "TestPoint:TestPoint_Pad_D1.0mm", 314.96, 210.82, 0, {"1": "GND"}, {}),
    ("TP6", "Connector:TestPoint", "EN", "TestPoint:TestPoint_Pad_D1.0mm", 330.2, 210.82, 0, {"1": "EN"}, {}),
    # --- ERC power flags
    ("#FLG01", "power:PWR_FLAG", "PWR_FLAG", "", 25.4, 38.1, 0, {"1": "+5V_IN"}, {}),
    ("#FLG02", "power:PWR_FLAG", "PWR_FLAG", "", 38.1, 38.1, 0, {"1": "GND"}, {}),
    ("#FLG03", "power:PWR_FLAG", "PWR_FLAG", "", 50.8, 38.1, 0, {"1": "+5V_SYS"}, {}),
]

FIELDS = {  # ref: (ref dx, dy, value dx, dy, justify) relative to the symbol
    "U1": (5.08, -30.48, 5.08, -27.94, "left"),
    "J2": (0, -27.94, 0, -25.4, None),
    "U2": (0, -8.89, 0, -6.35, None),
    "U4": (0, -10.16, 0, -7.62, None),
    "U3": (6.35, -5.08, 6.35, 5.08, "left"),
    "Q1": (5.08, -1.27, 5.08, 1.27, "left"),
    "D2": (-6.35, -1.27, -10.16, 1.27, None),
    **{f"TP{i}": (2.54, -1.27, 2.54, 1.27, "left") for i in range(1, 7)},
}
NC_PINS = {"U1", "U2", "U4", "J2"}  # U2 pin 5 (QOD) open = quick discharge disabled; U4 pin 4 NC; J2 SBU unused

NOTES = [
    (20.32, 25.4, "Power entry: J1 is wired to the AC's indoor-unit board (+5V, REC, GND).\n"
                  "U3 keeps U2 off until +5V_IN > 4.38 V for 240 ms, then U2 ramps +5V_SW in ~5 ms (soft start).\n"
                  "D3/D4 OR the AC supply with USB VBUS: USB can never back-feed the AC, and the AC never feeds the USB host.\n"
                  "U4 makes 3V3 for the module. The module's EN has its own RC delay (R4/C9); TP6 = EN (short to GND to reset)."),
    (20.32, 109.22, "USB-C: native USB Serial/JTAG of the ESP32-C3 (GPIO18/19), no USB-UART chip.\n"
                    "5k1 on CC1/CC2 = sink, so USB-C chargers and PCs supply 5 V."),
    (213.36, 101.6, "MCU: ESP32-C3-WROOM-02 (PCB antenna). Same footprint and pinout: WROOM-02U (U.FL for an external antenna).\n"
                    "Strapping: GPIO2 and GPIO8 pulled high, GPIO9 = BOOT button. GPIO10 = status LED.\n"
                    "Firmware pins are the same as on the SuperMini: GPIO4 = RX (receiver), GPIO5 = TX (transmitter)."),
    (20.32, 251.46, "REC interface (same as v1). Idle: TX low, Q1 off, D1 reverse-biased -> the AC cannot see the board.\n"
                    "RX: REC low pulls GPIO4 to ~0.35 V through D1; REC high leaves GPIO4 at 3V3 via R1.\n"
                    "TX: GPIO5 high turns Q1 on and pulls REC low (baseband, no carrier)."),
    (243.84, 195.58, "Test pads on the bottom side: REC, 3V3, UART0 TX/RX (fallback flashing), GND, EN."),
]
