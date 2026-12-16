# AC REC-tap board v2.0 (ESP32-C3-WROOM-02)

A single 23 x 43.3 mm two-layer board: ESP32-C3 module, 5 V to 3.3 V supply, USB-C, and the REC-line
interface from v1. It replaces the v1 "balcony" carrier and the ESP32-C3 SuperMini dev board.

> [!WARNING]
> **Verified in software only. Not built yet.** ERC: 0 items. DRC (with schematic parity): 0 errors,
> 0 unconnected items, 2 cosmetic warnings (the USB-C outline on the silkscreen reaches the board edge,
> because the connector overhangs it by 0.2 mm). Build a small batch and run the
> [bring-up checklist](#bring-up-checklist) before selling any.

| Top | Bottom | 3D |
|---|---|---|
| ![top](docs/img/pcb-top.png) | ![bottom](docs/img/pcb-bottom.png) | ![iso](docs/img/pcb-iso.png) |

## What changed from v1

| v1 carrier + SuperMini | v2 single board | Why |
|---|---|---|
| SuperMini dev board in two sockets, 8.5 mm above the carrier | ESP32-C3-WROOM-02 soldered flat | The SuperMini's antenna and RF layout are the range problem. The WROOM-02 is a certified module with a proper PCB antenna, and it is assembled by JLC. |
| No antenna option | Same pads take **WROOM-02U** (U.FL) | External antenna through the AC's shell when the unit is far from the router. Only U1 changes in the BOM: no resistor or jumper. |
| No EN pin, so the load switch was the only clean power-up | Load switch kept, **plus** EN RC (10k/1u) | Belt and braces: the module sees a clean 3V3 ramp and a delayed EN. |
| USB on the SuperMini could back-feed the AC's 5 V | **D3/D4 Schottky OR** between the AC supply and USB VBUS | USB and the AC can be connected at the same time without feeding each other. GND is still common, so the install guide keeps "no PC on USB while the AC is powered". |
| 5 V straight to the SuperMini's own LDO | **AP2112K-3.3** (600 mA) on the board | 3V3 for the module, 0.25 V dropout. |
| | BOOT button, status LED (GPIO10), test pads | Recovery flashing and diagnosis without opening the module. |

The firmware does not change: GPIO4 = `remote_receiver`, GPIO5 = `remote_transmitter`, board
`esp32-c3-devkitm-1` (4 MB flash, same as the SuperMini).

## Schematic

[PDF](docs/ac-rec-tap-board-schematic.pdf) · ![schematic](docs/img/schematic.svg)

```
AC 5V ─J1.1─┬─ C2 10µ ─ C5 100n ─► U2 TPS22918 ─► +5V_SW ─► D3 ─┐
            └─► U3 APX809 (4.38 V, 240 ms) ─► U2 ON            ├─► +5V_SYS ─ C1 22µ ─► U4 AP2112 ─► +3V3 ─► U1 WROOM-02
USB VBUS ───────────────────────────────────────────────► D4 ─┘                        C6 10µ, C7 100n
USB D+/D- ─► U1 GPIO19/18 (native USB Serial/JTAG)      CC1/CC2: 5k1 to GND (sink)
EN: R4 10k to 3V3, C9 1µ to GND, TP6     GPIO9: SW1 BOOT     GPIO2/GPIO8: 10k pull-ups     GPIO10: R8 + green LED

REC (J1.2) ─┬─ D2 PESD5V0S1BA to GND (ESD)
            ├─|◄─ D1 BAT54WS ─ GPIO4 (RX), R1 10k to 3V3
            └─ Q1 2N7002 drain; gate: R2 100R from GPIO5 (TX), R3 10k to GND
```

### Design numbers

| Item | Value | Source |
|---|---|---|
| U3 release threshold / delay | 4.38 V (4.25-4.50 V), 240 ms typ. (140 ms min) | APX809 / LM809 datasheet |
| U2 rise time, CT = 2.2 nF at 5 V | about 5.4 ms | TPS22918 datasheet, table 2 |
| Inrush into C1 22 µF + U4 input | 22 µF x 5 V / 5.4 ms ≈ 20 mA | |
| D3 drop at 350 mA | about 0.35-0.4 V | B5819W datasheet curve |
| U4 headroom at 4.6 V in, 350 mA | 4.6 - 0.4 (D3) - 0.25 (AP2112) ≈ 3.95 V min. for 3.3 V out → OK down to ~4.0 V on the AC's rail | AP2112 datasheet |
| EN delay | R4 x C9 = 10 ms | |
| USB-C | 5k1 on CC1/CC2: a USB-C source supplies 5 V; D+/D- straight to GPIO19/18 | ESP32-C3 datasheet, USB Type-C spec |

## Layout

| | |
|---|---|
| Size | 23.0 x 43.3 mm, 1.6 mm, 2 layers, 1 mm corner radius |
| Antenna | The module's antenna end is flush with the top edge. Espressif's keep-out (no copper, tracks or vias) covers the whole board area beside and under the antenna. |
| Parts | All on top; the only through-hole part is J1. Passives 0402, except 10/22 µF (0805) and CT (0603). |
| Copper | GND pours on both layers (solid pad connections), ~40 stitching vias, 9 vias under the module's ground pad. 0.4 mm power tracks, 0.25 mm signals, 0.2 mm clearance, 0.6/0.3 mm vias, all tented. |
| Test pads (bottom) | TP1 REC · TP2 3V3 · TP3 TXD0 · TP4 RXD0 · TP5 GND · TP6 EN |
| Coordinates | Fab files use the bottom-left board corner as origin. In the scripts the origin is the module's centre, +y away from the antenna. |

The board is routed by `tools/autoroute.py`, a small grid router (0.05 mm grid, A*, two layers),
with KiCad's DRC as the final check. Placement is in `tools/place_v2.py`.

## Files

| Path | What |
|---|---|
| `kicad/ac-rec-tap-board.kicad_pro/.kicad_sch/.kicad_pcb` | KiCad 10 project (generated, but opens and edits normally) |
| `fab/ac-rec-tap-board-gerbers.zip` | Gerbers + Excellon drill, upload as is |
| `fab/ac-rec-tap-board-bom-jlc.csv` | JLC BOM, PCB-antenna module |
| `fab/ac-rec-tap-board-bom-jlc-ufl.csv` | JLC BOM, U.FL module |
| `fab/ac-rec-tap-board-cpl-jlc.csv` | JLC placement (CPL). SOT-23 parts already carry JLC's +180° offset |
| `BOM.md` | Parts with LCSC numbers, stock and price on 2026-12-16 |
| `3d/ac-rec-tap-board.step` | Full board with all parts, for an enclosure |
| `docs/` | Schematic PDF, top assembly PDF, renders |
| `tools/` | Everything that generates the above: `build.sh` runs it all |

## Ordering at JLCPCB

1. PCB: upload the Gerber zip. 2 layers, 1.6 mm, lead-free HASL (or ENIG), any colour.
2. PCB Assembly: top side, **Standard** PCBA (the module and several parts are Extended parts, so
   Economic is not available). Upload the BOM (PCB or U.FL variant) and the CPL.
3. Check every part in JLC's placement preview. The SOT-23 rotations already carry the usual
   KiCad→JLC offset. The USB-C connector, the diodes (cathode bar) and the LED are the ones to check.
4. J1 (XH-3A, C2316) is through-hole. Let JLC fit it, or delete it from the BOM and solder it by hand.

## Bring-up checklist

Before the first power-up:

- [ ] Inspect U1's castellated pads and J2's fine-pitch pads for bridges.
- [ ] Resistance +5V_IN to GND, +5V_SYS to GND, +3V3 to GND: not a short. A few kΩ to MΩ, rising while the caps charge.

USB only (J1 not connected):

- [ ] +3V3 at TP2: 3.25-3.35 V.
- [ ] The PC sees a USB Serial/JTAG device (`303a:1001`). Flash ESPHome.
- [ ] BOOT held while plugging in enters download mode.
- [ ] With `status_led: GPIO10`, the LED shows the network state.

AC supply only (USB not connected), from a 5 V bench supply on J1 first:

- [ ] Ramp the bench supply slowly from 0 to 5 V. U2 turns on only above about 4.4 V, and 240 ms later.
- [ ] +5V_SYS ≈ 4.6 V, +3V3 3.3 V, under Wi-Fi load (scope: no resets).
- [ ] J1.1 with USB also connected: no current flows into the bench supply's output from USB (D3/D4).

On the AC (see the install guide):

- [ ] REC idle ≈ 5 V; GPIO4 idle ≈ 3.3 V; GPIO5 idle 0 V.
- [ ] The original remote still works.
- [ ] Received frames in the ESPHome log; commands from HA work.
- [ ] RSSI compared with the SuperMini in the same place.

## Known limits and open points

- **Not built.** Every number above is from datasheets and software checks.
- **Certification:** the module itself is FCC/CE certified. A product sold to others still needs its
  own conformity (CE RED, and the Israeli Ministry of Communications rules for a radio device). The
  module's certification makes this much easier, but it is not automatic.
- **U4 is a TECH PUBLIC AP2112K-3.3**, a second-source part. The Diodes original (C51118) was out of stock.
- **U3 APX809-44 stock was 362** on the snapshot date: enough for prototypes, check before a large batch.
  LM809M3X-4.38 is pin-compatible.
- No ESD protection on the USB data lines: USB is for the bench, not for the installed unit.
- GPIO2 and GPIO8 pull-ups follow Espressif's strapping guidance. They are harmless if a datasheet
  revision no longer needs them.

## Rebuilding

Needs KiCad 10 (per-user install path is the default; override with `KICAD_DIR`) and Python 3 with numpy.

```bash
bash hardware/tools/build.sh             # everything: schematic, ERC, place, route, DRC, fab files, renders, BOM
bash hardware/tools/build.sh --no-export # stop after the checks
```

## Cost estimate, 10 boards (2026-12-16)

The PCB price is from JLCPCB's online quote (23 x 43.3 mm, 2 layers, 1.6 mm, green, HASL, qty 10). The
assembly lines are estimates from JLC's published fee structure: the exact figure appears only after the
Gerbers, BOM and CPL are uploaded.

| Item | USD |
|---|---|
| PCB, 10 pcs (quoted) | 5.20 |
| Standard PCBA setup + stencil (est.) | ~27 |
| Extended-part loading fee, 9 parts x $3 (est.) | 27 |
| Components, 10 sets + attrition (BOM.md) | ~42 |
| J1 through-hole soldering (est.) | ~4 |
| Shipping UPS Express Saver DDP (quoted for the bare PCB, 0.16 kg; more with assembly) | ~25-35 |
| **Total** | **~130, about $13 per board** |
