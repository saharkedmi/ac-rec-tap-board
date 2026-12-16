# ------------------------------------------------------------------ board outline
# 23 x 43.3 mm. The module's antenna end is flush with the top edge (no copper
# under or around the antenna: the footprint carries Espressif's keep-out area);
# everything else sits in the 23 mm below the module.
BX0, BX1 = -11.5, 11.5
BY0, BY1 = -13.3, 30.0
CORNER = 1.0

# ------------------------------------------------------------------ placement (x, y, rotation deg, side)
PLACE = {
    "U1": (0.0, 0.0, 0, "F"),
    # connectors on the bottom edge: AC cable left, USB-C right
    "J1": (-8.0, 26.3, 0, "F"),
    "J2": (5.6, 26.5, 0, "F"),
    # AC 5 V front end (left column): J1 -> C2/C5 -> U2 (U3 enables it) -> D3
    "C2": (-9.6, 22.4, 0, "F"),
    "C5": (-9.4, 20.75, 0, "F"),
    "U2": (-8.6, 18.1, 90, "F"),
    "C4": (-6.0, 17.7, 270, "F"),
    "U3": (-4.9, 21.6, 0, "F"),
    "D3": (-10.1, 13.6, 270, "F"),
    # 5V_SYS reservoir and the 3V3 regulator
    "C1": (-7.2, 13.4, 0, "F"),
    "U4": (-6.6, 10.6, 0, "F"),
    "C6": (-3.5, 9.9, 90, "F"),
    "C7": (-1.9, 9.9, 90, "F"),
    # REC interface (centre-left)
    "D2": (-1.9, 21.7, 90, "F"),
    "Q1": (-2.6, 17.0, 0, "F"),
    "R3": (-4.6, 14.2, 90, "F"),
    "R2": (-3.4, 14.2, 90, "F"),
    "D1": (-1.4, 13.6, 90, "F"),
    "R1": (-3.5, 12.5, 0, "F"),
    # USB side and the module's support parts (right)
    "D4": (1.6, 18.8, 270, "F"),
    "R9": (4.35, 20.25, 90, "F"),
    "R10": (7.8, 20.25, 90, "F"),
    "SW1": (9.6, 16.0, 90, "F"),
    "R4": (2.0, 8.0, 0, "F"),
    "C9": (2.0, 9.4, 0, "F"),
    "R5": (5.0, 8.0, 0, "F"),
    "R6": (5.0, 9.4, 0, "F"),
    "R8": (10.4, 8.6, 90, "F"),
    "D5": (10.4, 11.4, 90, "F"),
    # test pads (bottom)
    "TP1": (-0.6, 19.5, 0, "B"),
    "TP2": (1.5, 12.0, 0, "B"),
    "TP3": (10.6, 2.6, 0, "B"),
    "TP4": (10.6, 4.9, 0, "B"),
    "TP5": (1.5, 14.0, 0, "B"),
    "TP6": (3.5, 12.0, 0, "B"),
}

# GND vias replacing the module footprint's 0.2 mm thermal vias (JLC standard: 0.3 mm)
THERMAL_VIAS = [(x, y) for x in (-0.14, 0.96, 2.06) for y in (-0.9, 0.2, 1.3)]

SILK = r'''
text("AC REC-TAP v2.0", 0, -4.0, 1.0, bold=True)
text("J1: 1=5V 2=REC 3=GND", 0, -2.2, 0.8)
'''
