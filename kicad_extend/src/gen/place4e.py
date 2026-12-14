# -*- coding: utf-8 -*-
"""ts2ppm rev.4 extend pcb - placement of every part (used by gen/gen_pcb4e.py).

Board 140 x 95, origin top left, mm, seen from the FRONT (the back-side parts too).
  front = connectors only (+ the two rail LEDs) ; every other part on the back, as on the main pcb
  top edge    : nine JST PH 6P headers B1..B9 (button lamps), their drivers right behind them on the back
  left edge   : push-in terminals D1 PK L, D3 TOP, D5 MON (wire holes to the left, pin 1 at the top)
  right edge  : push-in terminals D2 PK R, D4 SPK, D6 PANEL (wire holes to the right, pin 1 at the BOTTOM)
  bottom edge : D7 CAB terminal, LED BUS (PHD 2x10), SW BUS (PHD 2x6)
  back, middle: the two 12 V blocks lifted from the main pcb (gen/block4e.py):
                rail B top right as it is on the main pcb (24 V in on its left, PTCs on its right, at the right terminals),
                rail A below it turned by 180 degrees (PTCs on its left, at the left terminals)
  back, top left    : data buffers (74HCT14 x4), series resistors, clamps, 5 V regulator
  back, bottom right: 24 V input (TVS, soft-start MOSFET, bulk capacitor), EN transistor
Entry: ref -> (x, y, side, rotation). Connectors: (x, y) of pad 1. Back-side angles: see the pad table in kicad4e/README.md
(KiCad flips top-bottom: a part at 0 degrees on the back has pin 1 at the BOTTOM left).
"""
import model4e as M
W, H = M.BOARD_W, M.BOARD_H
P = {}
def at(ref, x, y, side="B", rot=0): P[ref] = (round(x, 3), round(y, 3), side, rot % 360)

# ---------------------------------------------------------------- the two 12 V blocks: rail -> (place of U_BK, turn)
BLOCKS = {"B": ((78.5, 33.5), 0), "A": ((61.5, 63.5), 180)}
# main pcb fuse place -> terminal PTC that sits there (pad 1 = the rail). Rail A is turned: its top place is the main pcb's bottom one.
SLOTS = {"B": {"F3": "F_PKR1", "F2": "F_T4", "F6": "F_T6"}, "A": {"F6": "F_PKL1", "F2": "F_T3", "F3": "F_T5"}}
# parts added to each block, in block coordinates (mm from U_BK1 as on the main pcb, before the turn): ref -> (dx, dy, rot)
BLOCK_EXTRA = {"R_LG{r}1": (42.5, 2.7, 0),                         # right of the middle PTC place, pad 1 towards it
               "R_BL{r}1": (43.32, 5.0, 270)}                      # rail bleeder under R_LG's far pad
# what Freerouting may not use on the back inside a block (block coordinates): the buck with its input / output capacitors, diode,
# inductor, feedback and compensation parts and the cut-off comparator. No foreign track, no via (11-22: a data via landed 0.17 mm
# from the buck's exposed pad). The notch at the top left stays open: the EN line comes in there to R_UV1.
BLOCK_KEEP = [(-11.2, -5.4), (-6.2, -5.4), (-6.2, -13.4), (30.5, -13.4), (30.5, 11.2), (-11.2, 11.2)]
BLOCK_HAND = [("+12V_{r}", 0.4, "B", ["R_LG{r}1.1", "{F2}.1"]),     # {F2} = the PTC on the main pcb's F2 place
              ("V12{r}_L", 0.3, "B", ["R_LG{r}1.2", "R_BL{r}1.1"])]

# ---------------------------------------------------------------- top edge: button headers, drivers behind them
XH0, PITCH, YH = 5.0, 15.0, 3.3
for n in range(1, 10):
    xh = XH0 + PITCH * (n - 1); d = -3.6 if n == 9 else 0.0        # the last driver keeps clear of the screw at the right end
    at("J_B%d" % n, xh, YH, "F", 0)
    at("U_W%d" % n, xh + 8.5 + d, 11.5, "B", 270)                  # OUT R / G / B (pins 1-3) up, under header pins 4-6 ; DIN / DOUT down
    at("R_W%d" % n, xh + 3.9 + d, 11.8, "B", 0); at("C_W%d" % n, xh + 3.9 + d, 14.0, "B", 180)

# ---------------------------------------------------------------- edges: terminals and bus connectors (pad 1)
at("J_PKL1", 10.25, 19.75, "F", 270); at("J_T3", 10.25, 43.75, "F", 270); at("J_T5", 10.25, 60.75, "F", 270)
at("J_PKR1", 129.75, 35.85, "F", 90); at("J_T4", 129.75, 52.85, "F", 90); at("J_T6", 129.75, 69.85, "F", 90)
at("J_T7", 11.25, 84.75, "F", 0)
at("J_BUS1", 60.0, 89.45, "F", 0); at("J_SWOUT1", 88.0, 89.45, "F", 0)

# ---------------------------------------------------------------- top left: buffers. One column per data line 1..7: series resistor,
# clamp under it (its common pin up, at the resistor), then the row of four 74HCT14 (left pins = even channel, right pins = odd)
for k in range(1, 8):
    x = 18.0 + 4.0 * k
    at("R_O%d" % k, x, 21.0, "B", 90)                              # pad 1 (buffer side) down
    at("D_CL%d" % k, x, 27.8, "B", 90)                             # pin 3 (data) up
for c in range(4):
    x = 21.0 + 9.4 * c
    at("U_H%d" % (c + 1), x, 35.5, "B", 0); at("C_H%d" % (c + 1), x + 4.7, 38.4, "B", 90)
    # input series resistors right at the Schmitt inputs (pin 1 bottom left, pin 9 right): the long run from the connector is then the
    # low-impedance side, and the 4.7k sees only the gate (11-22 layout review: at the connector they made 56-109 mm of 4.7k line)
    at("R_S%d" % (2 * c), x - 2.48, 42.0, "B", 90)                 # pad 2 (to pin 1) up
    at("R_S%d" % (2 * c + 1), x + 4.7, 33.2, "B", 90)              # pad 2 (to pin 9) up
at("R_O0", 15.0, 33.0, "B", 90)
# 5 V regulator, right of the buffers
at("U_5V1", 58.0, 31.5, "B", 180); at("C_5VO1", 62.6, 29.4, "B", 0); at("C_5VI1", 59.0, 36.0, "B", 0)
at("D_5V1", 57.0, 39.5, "B", 0); at("DZ_5V1", 57.0, 43.0, "B", 0); at("C_5VO2", 57.0, 45.6, "B", 0)
# button lamp PTC (rail A) beside the top of the rail A block ; D7 terminal PTC under that block
at("F_BTN1", 15.9, 47.0, "B", 90)                                  # pad 1 (rail) down
at("F_T7", 27.0, 80.5, "B", 270)                                   # pad 1 (rail) up

# ---------------------------------------------------------------- bottom: pull-downs above the LED BUS pins, one per data line
for k in range(8): at("R_PD%d" % k, 61.0 + 2.0 * k, 84.4, "B", 90)        # pad 1 (data) down, at the pins ; GND pad up, into the open pour
# (11-22: with the GND pads towards the connector each sat boxed in between two data lines and needed a via in the pad)
# ---------------------------------------------------------------- bottom right: 24 V input, left to right along the bus pins:
# fuse -> soft-start MOSFET (leads down: S left, G right ; drain tab up) -> gate parts (source pads down, at the trunk) -> TVS
at("F_IN1", 86.0, 82.6, "B", 0)                                    # pad 1 (connector) left
at("Q_IN1", 96.0, 77.0, "B", 90)
at("R_ING1", 101.2, 82.6, "B", 90); at("C_ING1", 103.0, 82.6, "B", 90); at("C_ING2", 104.8, 82.6, "B", 90); at("DZ_ING1", 107.0, 82.0, "B", 90)
at("R_ING2", 103.0, 78.4, "B", 0)                                  # gate -> GND, above the gate line
at("D_TVSI1", 111.5, 80.5, "B", 90); at("C_INP1", 114.8, 82.6, "B", 90)      # cathode / + pad down, at the trunk
at("C_BULK1", 81.5, 70.5, "B", 270)                                # + (pad 1) up, at the 24 V trunk
at("R_BLD1", 88.5, 69.2, "B", 270); at("R_BLD2", 90.5, 69.2, "B", 270)       # bleeders under the trunk (pad 1 up)
# EN: input parts in a row, the transistor ; the pull-up at the 24 V trunk ; one clamp transistor at each buck's EN divider
for i, r in enumerate(["R_ENS1", "R_ENPD1", "C_EN1", "R_ENB1", "R_ENBE1"]): at(r, 104.0 + 2.0 * i, 72.5, "B", 90)
at("Q_EN1", 115.5, 72.5, "B", 0); at("R_ENX1", 92.5, 64.3, "B", 90)
at("Q_ENA1", 70.2, 73.0, "B", 0); at("R_ENQA1", 70.2, 76.2, "B", 0)       # in the open notch of the rail A keep-out
at("Q_ENB1", 64.5, 34.0, "B", 0); at("R_ENQB1", 64.5, 37.2, "B", 0)
# rail LEDs on the front, their resistors behind
at("D_PA1", 36.0, 52.0, "F", 0); at("R_PA1", 15.6, 54.0, "B", 90)
at("D_PB1", 104.0, 52.0, "F", 0); at("R_PB1", 124.5, 44.0, "B", 90)

# ---------------------------------------------------------------- hand-routed copper: (net, width, layer, points) ; a point is (x, y) or "REF.pad"
HAND = []
# +24 V pins 1 / 2 and 19 / 20 of the LED BUS tied outside the even pin row on both sides (as on the main pcb)
_yb = P["J_BUS1"][1] + 2.0 + 2.05
for lay in "BF":
    HAND.append(("+24V_IN", 1.6, lay, ["J_BUS1.2", (60.0, _yb), (78.0, _yb), "J_BUS1.20"]))
    HAND.append(("+24V_IN", 1.2, lay, ["J_BUS1.1", "J_BUS1.2"])); HAND.append(("+24V_IN", 1.2, lay, ["J_BUS1.19", "J_BUS1.20"]))
# pins 19 / 20 -> fuse -> trunk along y 85.6 -> source lead of the MOSFET, the gate parts' source pads, TVS, 100 nF
YT = 85.6
HAND.append(("+24V_IN", 2.0, "B", ["J_BUS1.19", (78.0, 86.0), (80.6, P["F_IN1"][1]), "F_IN1.1"]))
HAND.append(("+24V_P", 2.0, "B", ["F_IN1.2", (91.0, YT), (114.8, YT)]))
HAND.append(("+24V_P", 2.0, "B", [(93.72, YT), "Q_IN1.3"]))
HAND.append(("+24V_P", 1.2, "B", [(111.5, YT), "D_TVSI1.1"]))
for r_ in ("R_ING1", "C_ING1", "C_ING2", "DZ_ING1", "C_INP1"): HAND.append(("+24V_P", 0.5, "B", [r_ + ".1", (P[r_][0], YT)]))
HAND.append(("IN_G", 0.3, "B", ["Q_IN1.1", (99.6, 82.04), (99.6, 80.9), (101.2, 80.9), "R_ING1.2"]))
HAND.append(("IN_G", 0.3, "B", [(101.2, 80.9), (104.8, 80.9), "C_ING2.2"])); HAND.append(("IN_G", 0.3, "B", [(103.0, 80.9), "C_ING1.2"]))
HAND.append(("IN_G", 0.3, "B", [(104.8, 80.9), (105.8, 80.35), "DZ_ING1.2"])); HAND.append(("IN_G", 0.3, "B", [(102.175, 80.9), "R_ING2.1"]))
# drain tab -> bulk capacitor -> both buck inputs (rail A to the left, rail B up and round the left of its input capacitors)
YE = 66.8
HAND.append(("+24V_E", 2.0, "B", ["Q_IN1.2", (96.0, YE), "C_BULK1.1"]))
HAND.append(("+24V_E", 2.0, "B", ["C_BULK1.1", (76.0, 64.0), (76.0, 62.63), "C_INA1.1"]))
HAND.append(("+24V_E", 2.0, "B", [(76.0, 64.0), (76.0, 50.5), (67.6, 44.0), (67.6, 37.3), (70.1, 37.3), "C_INB1.1"]))
for r_ in ("R_BLD1", "R_BLD2", "R_ENX1"): HAND.append(("+24V_E", 0.4, "B", [r_ + ".1", (P[r_][0], YE)]))
HVIAS = []
THERMAL = []

# ---------------------------------------------------------------- silk: (text, x, y, size, side, rotation)
TEXTS = [("ts2ppm rev.4 extend pcb", 96.0, 58.0, 1.5, "F", 0), ("2026-11-22", 96.0, 61.0, 1.0, "F", 0),
         ("LED BUS", 69.0, 85.2, 1.2, "F", 0), ("SW BUS", 93.0, 85.2, 1.2, "F", 0),
         ("B1-B9: 1 GND  2 SW  3 +12V  4 R  5 G  6 B", 96.0, 13.6, 1.0, "F", 0),
         ("12V A", 36.0, 49.9, 1.0, "F", 0), ("12V B", 104.0, 49.9, 1.0, "F", 0)]
for n in range(1, 10): TEXTS.append(("B%d" % n, XH0 + PITCH * (n - 1) + 5.0, 8.4, 1.3, "F", 0))
_PIN = ["+12V", "DI", "BI", "GND", "SW", "SW"]
for ch, (ref, name, rail) in M.TERM.items():
    x1, y1, side, rot = P[ref]; n = 6 if ch < 3 else 4; mid = 3.5 * (n - 1) / 2
    if rot == 270:      # left edge, pin 1 at the top
        for k in range(n): TEXTS.append((_PIN[k], 16.6, y1 + 3.5 * k, 1.0, "F", 0))
        TEXTS.append(("D%d %s" % (ch, name), 25.5, y1 + mid - 0.9, 1.3, "F", 0)); TEXTS.append(("12V ONLY", 25.5, y1 + mid + 1.1, 1.0, "F", 0))
    elif rot == 90:     # right edge, pin 1 at the bottom
        for k in range(n): TEXTS.append((_PIN[k], 123.4, y1 - 3.5 * k, 1.0, "F", 0))
        TEXTS.append(("D%d %s" % (ch, name), 113.5, y1 - mid - 0.9, 1.3, "F", 0)); TEXTS.append(("12V ONLY", 113.5, y1 - mid + 1.1, 1.0, "F", 0))
    else:               # bottom edge, pin 1 at the left
        for k in range(n): TEXTS.append((_PIN[k], x1 + 3.5 * k, 79.0, 1.0, "F", 90))
        TEXTS.append(("D%d %s" % (ch, name), 30.5, 86.0, 1.3, "F", 0)); TEXTS.append(("12V ONLY", 30.5, 88.0, 1.0, "F", 0))
HIDE_REF = [r for r in list(P) if r.startswith(("J_", "D_P"))]
SHOW_REF = ()          # no reference texts on the silk: on the back they land on the neighbours' pads and print broken (11-22 layout review).
                       # Where a part is: kicad4e/README.md and the board file
