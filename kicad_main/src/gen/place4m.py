# -*- coding: utf-8 -*-
"""ts2ppm rev.4 main pcb - placement of every part (used by gen/fresh4m.py).

11-19 night: laid out anew in blocks on 120 x 80.  11-20: board 140 x 95. The blocks are written below in the
120 x 80 coordinates they were drawn in and spread onto the bigger board:
  - a free part goes to T(x, y) = (x * SX, y * SY)
  - a rigid group (MCU with its decoupling and crystal, each buck, USB + LDO, jack path, LED chain, ...) keeps its inside
    distances and only its anchor goes to T ; groups at the left edge keep their x, the 5 V buck keeps its distance to the corner
  - rows of cells keep the cell, the pitch grows by SX
Rules
  front = connectors, mode switch, status LED, jack, 12 V terminal only ; every SMD part on the back
  back, top to bottom:  connector row 1 | input cells, RS-232 | connector row 2 | output cells, mode circuit, 555 |
                        MCU block, PCA, LED chain | power, left to right
Coordinates: board mm, origin top left, seen from the front. Entry: ref -> (x, y, side, rotation in degrees).
Connectors: (x, y) of pad 1.
"""
W0, H0 = 120.0, 80.0
W, H = 140.0, 95.0
SX, SY = W / W0, H / H0
DY = -8.0            # 11-20 (edges): every band from the output cells down goes 8 mm up, into the room the middle connector row left
_dy = 0.0
def T(x, y): return (x * SX, y * SY + _dy)
P = {}
_grp = None          # (old anchor, new anchor, rotation) of the open group
def group(old, new=None, rot=0):
    """parts put after this keep their offset from `old` (turned by rot: 0 or 180), which lands on `new` (default T(old))"""
    global _grp; _grp = (old, new if new is not None else T(*old), rot)
def free(): global _grp; _grp = None
def L(x, y):         # old -> new coordinates under the open group (or T)
    if _grp is None: return T(x, y)
    (ox, oy), (nx, ny), r = _grp; k = -1 if r == 180 else 1
    return (nx + k * (x - ox), ny + k * (y - oy))
def put(ref, x, y, side="B", rot=0):
    x, y = L(x, y); P[ref] = (round(x, 3), round(y, 3), side, (rot + (_grp[2] if _grp else 0)) % 360)
def at(ref, x, y, side="F", rot=0): P[ref] = (round(x, 3), round(y, 3), side, rot)        # board coordinates as they are
def row(refs, x0, y, dx, side="B", rot=0):
    for i, r in enumerate(refs): put(r, x0 + i * dx, y, side, rot)
def left(x, y): return (x, y * SY)                       # left-edge group: x stays
def corner(x, y): return (W - (W0 - x), H - (H0 - y))    # bottom-right group: distance to the corner stays

# ---------------------------------------------------------------- front: every connector at a board edge (11-20, like the official BIO boards)
# top    : M3 M4 M9 M6           (cabinet harness ; the input cells sit right under it), 5 mm between bodies
# right  : M10 (by the RS-232 chip), 12 V OUT terminal, M11
# bottom : PKL PKR | Extend-LED Extend-Key (side by side) | M7
# left   : mode switch + status LED, DC jack, USB, 24 V terminal (as before)
# connectors: (x, y) of pad 1, worked out from the courtyards so that the bodies line up at the edge (XH: pad 1 is 2.99 from the left
# end of the body, 2.89 from its top ; PHD 2x10 2.49 / 2.05 ; PHD 2x6 2.5 / 2.04)
YT, YB = 7.12, 89.55                                  # pad-1 rows of the top / bottom XH connectors (bodies 4.23..11.07 / 86.66..93.5)
at("J_M3", 12.24, YT); at("J_M4", 50.74, YT); at("J_M9", 86.74, YT); at("J_M6", 117.74, YT)
at("J_M10", 135.65, 28.26, rot=90); at("J_M11", 135.65, 82.3, rot=90)                 # right edge, running along it
at("J_PKL1", 52.24, YB); at("J_PKR1", 65.74, YB); at("J_M7", 127.24, YB)
at("J_SWBUS1", 106.75, 89.45)                                                          # Extend-Key, 5 mm right of Extend-LED
group((8.9, 15.5), left(8.9, 15.5)); put("SW_MODE1", 8.9, 15.5, "F"); put("D_RGB1", 18.0, 15.5, "F")
group((14.04, 41.0), left(14.04, 41.0)); put("J_DCIN1", 14.04, 41.0, "F")
group((10.8, 71.2), left(10.8, 71.2)); put("J_PWR24", 10.8, 71.2, "F")
group((3.69, 56.35), left(3.69, 56.35)); put("J_USB1", 3.69, 56.35, "B", 90)
free()

# ---------------------------------------------------------------- input cells, pitch 4.8 -> 5.6: JOYL JOYR SW1..9 TEST SERVICE COIN
for i, k in enumerate(["13", "14"] + ["%02d" % n for n in range(1, 13)]):
    x0, y0 = 17.0 + 4.8 * i, 10.4
    group((x0, y0))
    put("R" + k, x0 + 0.8, y0 + 1.6, "B", 90); put("RP" + k, x0 + 3.4, y0 + 1.6, "B", 90)
    put("C" + k, x0 + 0.8, y0 + 6.0, "B", 90); put("DZ" + k, x0 + 3.4, y0 + 6.0, "B", 90)
# RS-232, right
group((100.5, 13.5)); put("U_232", 100.5, 13.5, "B", 90)
free(); row(["R_TX1"], 93.5 + 5 * 3.5, 19.4, 3.5)
# 11-20 round 5 (layout review: charge-pump caps 5-14 mm from their pins, VCC cap 9.9 mm): each cap right at its pins, board mm
at("C_232_1", 120.43, 20.7, "B", 180); at("C_232_2", 117.25, 20.7, "B", 180); at("C_232_4", 113.9, 20.7, "B", 0)   # C1 (1/3), C2 (4/5), V- (6)
at("C_232_3", 120.43, 22.6, "B", 0)                                                                                     # V+ (2), between the C1 pads
at("C_232_5", 121.0, 11.0, "B", 180)                                                                                    # VCC (16) / GND (15), above the chip

_dy = DY
# ---------------------------------------------------------------- output cells, pitch 4.4 -> 5.13: LAMP1..9 WOOFER R G B COUNTER BLOCKER
for i in range(14):
    k = "%02d" % (i + 1); x0, y0 = 44.5 + 4.4 * i, 28.0
    group((x0, y0))
    put("Q" + k, x0 + 2.0, y0 + 1.8, "B", 0); put("RG" + k, x0 + 1.0, y0 + 5.4, "B", 90); put("RD" + k, x0 + 3.1, y0 + 5.4, "B", 90)
free(); group((102.6, 38.0)); put("D13", 102.6, 37.4, "B", 0); put("D14", 102.6, 41.8, "B", 0); free()                           # flyback diodes, right end under the cells

# ---------------------------------------------------------------- mode circuit, left: 3 transistors, 12 small parts in one row, the 555 block
row(["Q_BOOT1", "Q_RST1", "Q_RED1"], 11.0, 29.8, 4.5)
row(["R_UPD1", "R_HID1", "R_KBD1", "R_QB1", "R_BOOT1", "R_RSTB1", "R_RSTE1", "C_RST1", "R_REDB1", "R_LEDR1", "R_LEDG1", "R_LEDB1"], 9.5, 33.6, 2.0, rot=90)
group((38.0, 30.5)); put("U_BLK1", 38.0, 30.5)
row(["C_BLK1", "R_BLKA1", "R_BLKB1", "C_BLKT1", "C_BLKCV1"], 34.5, 35.0, 2.0, rot=90)

# ---------------------------------------------------------------- MCU block: one rigid group around U1
group((50.0, 50.0))
put("U1", 50.0, 50.0); put("U2", 35.4, 50.0)                                                      # flash left: QSPI pins are bottom left
put("Y1", 49.6, 42.4); put("C_X1", 45.8, 42.4, rot=90); put("C_X2", 53.4, 42.4, rot=90)           # crystal right above XIN / XOUT (pins 20 / 21)
put("C_DV1", 55.4, 42.4, rot=90); put("C_DV2", 57.4, 42.4, rot=90)                                # +1V1 (pin 23)
put("C_IO6", 42.9, 45.0)
put("C_IO1", 40.9, 47.4, rot=90); put("C_IO2", 40.9, 50.6, rot=90); put("C_IO3", 40.9, 53.8, rot=90)      # 11-20: 4.4 mm left of the pins (was 2.9): room for the 12 input lines to turn
put("C_IO4", 58.3, 46.2); put("C_IO5", 58.3, 53.8)                                                # 11-20: 1.5 mm farther out, room for the 8 LED lines
row(["C_ADC1", "C_VR1", "C_VR2", "C_USB1", "C_IO7"], 44.4, 56.3, 3.2)
put("C_FL1", 35.4, 54.6); put("R_RUN1", 35.4, 56.6); put("R_SS1", 35.4, 58.6)
put("R_USB1", 39.4, 57.6); put("R_USB2", 39.4, 59.4)

# ---------------------------------------------------------------- USB corner + 3V3 regulator: with the USB socket (left edge)
group((3.69, 56.35), left(3.69, 56.35))
put("R_CC1", 12.0, 53.0, rot=90); put("R_CC2", 14.3, 53.0, rot=90); put("U_ESD1", 13.2, 57.5); put("FB1", 13.0, 61.2, rot=90)
put("C_VB1", 18.3, 56.5, rot=90); put("U_LDO1", 22.0, 56.5); put("C_LDO3", 25.4, 56.5, rot=90); put("C_LDO4", 27.6, 56.5, rot=90)
put("C_VB2", 18.3, 59.8)

# ---------------------------------------------------------------- 24 V jack path: with the jack (left edge)
group((14.04, 41.0), left(14.04, 41.0))
put("D_LB2", 22.5, 38.8); put("F5", 22.5, 46.0); put("D_RP2", 22.5, 51.4)

# ---------------------------------------------------------------- PCA9685 + its 4 small parts
group((63.5, 41.0)); put("U_PCA1", 63.5, 41.0, rot=90)
for i, r in enumerate(["R_OE1", "R_SCL1", "R_SDA1", "C_PCA1"]): put(r, 70.2, 38.0 + 2.0 * i)

# ---------------------------------------------------------------- LED chain
# buffer + 100R (source side) stay right of the MCU ; the Extend-LED connector goes to the bottom edge turned by 180 degrees (data row
# facing the board), and takes with it what belongs at the plug: the clamps between its data pins, the bus fuse, EN, bulk cap, TVS
group((80.0, 38.5))
put("U_LB1", 78.0, 51.8)
put("DZ_BUF1", 90.0, 53.6); put("D_BUF1", 97.5, 53.6)
group((80.0, 38.5), (96.76, 91.45), 180)              # body 76.25..99.25 x 87.41..93.5
put("J_LEDBUS1", 80.0, 38.5, "F")
put("F_LB1", 75.4, 41.7, rot=90)
# 11-20 review: connector -> 100R -> clamp -> buffer. The 100R sit right at the data pins (two rows: even-row pins 6 / 10 / 12 / 16 nearest,
# odd-row pins 5 / 9 / 11 / 15 behind), the clamps behind them ; the long run goes from the clamps to the buffer.
# 11-20 round 4 (layout review): the front row of the two sat 0.67 mm from the connector's through-hole pins (soldered on this side) ->
# one row of 9 (data in pin-column order, EN in its column) 3.4 mm from the pins, the bulk cap beside it
_c = {0: 81.6, 1: 83.4, 2: 87.0, 3: 88.8, 4: 90.6, 5: 92.4, 6: 94.2, 7: 96.0}       # x of each 100R, columns 3 3 | 5 5 6 6 | 8 8
# 11-20 round 5: 2 mm lower (old y 44.1): the LED lines come down on the front and drop to the back through a via row between clamps and 100R
for i in range(8): put("R_LB%d" % i, _c[i], 44.1, rot=90)
put("C_LBP1", 79.6, 44.1, rot=270); put("R_EN1", 85.2, 44.1, rot=90)                         # EN = column 4
for k, x in enumerate((83.0, 87.2, 91.2, 95.2)): put("U_ESD%d" % (k + 2), x, 49.7, rot=90)   # data pairs of columns 3, 5, 6, 8
put("D_TVS3", 102.6, 46.4)
LED_G = _grp

# ---------------------------------------------------------------- power, left to right along the bottom
# VL input: with the 24 V input connector (left edge)
group((10.8, 71.2), left(10.8, 71.2))
put("F1", 27.0, 64.3); put("D_RP1", 27.0, 69.66); put("D_LB1", 27.0, 75.4); put("D_TVS1", 34.0, 64.8, rot=90)      # 11-20 round 5: D_RP1 is SMB now
VL_OLD, VL_NEW, _r = _grp
free(); put("C_24V1", 41.0, 69.0, rot=90)
# 12 V buck: one rigid group (switching loop stays as drawn)
group((56.4, 65.0), (T(56.4, 65.0)[0], T(56.4, 65.0)[1] - 2.5))     # 11-20: 2.5 mm up, room for the LED clamp row
put("C_IN1", 48.0, 64.4, rot=90); put("C_IN2", 50.8, 64.4, rot=90); put("U_BK1", 56.4, 65.0); put("D_CAT1", 62.5, 65.0, rot=90)
put("L1", 70.5, 67.6, rot=90)
# 11-20 round 4 (layout review): boot cap 6 mm away and the FB / COMP / RT / EN parts in a row under the chip, next to the switch node
# (FB came within 0.17 mm of a SW via). Now the boot cap sits right under the chip between BOOT (pin 1) and SW (pin 8), and the quiet
# parts in a row above it at their pins (EN / RT left, FB / COMP right), away from SW, D_CAT1 and L1 (all below / right)
put("C_BOOT1", 56.4, 69.11)
row(["R_UV1", "R_UV2", "R_RT1", "C_COMP2"], 49.2, 59.71, 2.0, rot=90)
put("R_FB1", 57.2, 59.71, rot=270); put("R_FB2", 59.2, 59.71, rot=90); put("R_COMP1", 61.2, 59.71, rot=90); put("C_COMP1", 63.2, 59.71, rot=90)
put("C_12V1", 77.4, 63.0, rot=90); put("C_12V2", 80.2, 63.0, rot=90); put("C_12V3", 80.0, 71.4, rot=90); put("D_TVS2", 84.6, 62.6, rot=90)
# 12 V distribution: cabinet, 12 V terminal, 5 V buck
free(); put("F3", 89.5, 59.2, rot=90); put("F2", 89.5, 66.2, rot=90); put("F6", 89.5, 72.6, rot=90)
# 5 V buck + 12 V terminal: bottom-right corner, as far from USB and the crystal as the board allows
group((120.0, 80.0), (W, H + DY))
put("J_12V1", 109.75, 56.6, "F", 90)
put("D_IN2", 95.0, 60.4, rot=180); put("D_TOP1", 97.0, 76.0)
# 11-20 round 4: the 100n (high-frequency loop) right at VIN / GND, the 10u behind it ; the neck comes in at the far one
put("C_IN3", 104.0, 58.8); put("C_IN4", 104.0, 61.0); put("C_IN5", 104.0, 63.2)
put("U_BK2", 104.0, 66.6); put("C_BST2", 107.4, 66.6, rot=90)
free()
# 11-20 round 5 (layout review: the 5 V switch node went through a 0.3 mm via and 13 mm of 0.5 mm line to L2 on the far side of the chip):
# L2 now right under the chip, its SW pad below SW / BST (pin 5 -> C_BST2 -> down to L2 on the back, no via), the 5 V output caps at
# its other pad, then FB2 -> C_5V3 -> D_TVS5 / switch Q_OVP1 to the left in the room L2 left ; the M10 sense parts in a column on the right
at("L2", 125.6, 79.3, "B", 180)              # pad 1 (SW) on the right, under C_BST2 / pin 5
at("C_5V1", 119.8, 78.2, "B", 90); at("C_5V2", 117.3, 78.2, "B", 90)
at("FB2", 114.9, 78.6, "B", 90); at("C_5V3", 112.9, 78.6, "B", 90); at("R_SNS5", 111.0, 78.6, "B", 90)
at("D_TVS5", 113.0, 73.0, "B", 90); at("Q_OVP1", 117.5, 72.5, "B", 0); at("DZ_OVPG1", 120.7, 72.0, "B", 90)
# 11-21 round 6: the column sat 0.8 mm from the J_M11 pins (soldered on this side). SOT-23s above the pins' rows, chips in a narrow
# column 2.9 mm from the pins, the rest in a row under L2 ; every SMD pad is now >= 1.6 mm from a through-hole pad
at("R_OVPBE1", 128.6, 67.5, "B", 0); at("R_OVPZ1", 131.7, 67.5, "B", 0)
at("Q_OVP2", 131.9, 70.3, "B", 0); at("U_OVP1", 131.9, 73.9, "B", 0)
at("C_OVPR1", 131.4, 77.5, "B", 90); at("R_OVPT1", 131.4, 80.6, "B", 90); at("R_OVPD1", 131.4, 83.7, "B", 90)
at("R_OVPH1", 131.6, 86.75, "B", 0); at("R_OVPG1", 125.6, 85.0, "B", 0); at("R_OVPX1", 128.7, 85.0, "B", 0)
at("TP2", 123.0, 91.6, "B", 0)
# 12 V over-voltage cut-off (11-20 round 4), board mm: the switch in the free gap between the buck output caps (C_12V3) and the fuse
# column (S side left = buck, D side right = F2 / F6, up to F3) ; its sense parts in the gap above / right of D_TVS2
at("Q_OVP3", 97.5, 70.95, "B", 180); at("C_12VP1", 100.4, 77.45, "B", 0)      # 11-21 round 6: N-MOSFET, D (5-8) left / S (1-3) right
at("Q_OVP4", 98.9, 62.6, "B", 0); at("R_OVP12BE1", 98.9, 65.7, "B", 0)
# the sense side (+12V_S: Q_OVP4 emitter, R_OVP12BE1, gate clamp) leaves +12V through a 0R link right at D_TVS2's +12V pad, so it is
# routed as a thin signal (milliamps) and not as the 2 mm power class, which cannot reach those small pads (11-20: 3 sense pads left open)
at("R_SNS12", 97.9, 67.3, "B", 0)
# 11-20 round 5: TL431 comparator and divider left of D_TVS2 (under the LED buffer), the test pad where the zener was
at("U_OVP12", 89.6, 56.9, "B", 0); at("R_OVP12T1", 85.0, 57.0, "B", 90); at("R_OVP12D1", 86.6, 57.0, "B", 90)
at("R_OVP12H1", 86.2, 60.2, "B", 0); at("R_OVP12Z1", 89.8, 60.2, "B", 0); at("TP1", 82.5, 57.0, "B", 0); at("C_OVP12R1", 83.0, 60.2, "B", 0)
at("D_FW12", 109.25, 62.3, "B", 90); at("C_BUF1", 94.0, 55.62, "B", 0); at("C_BUF2", 94.0, 57.2, "B", 0)                            # +12V_P clamp, right of F3 (pad 1 = +12V_P)
# 11-21 round 6: gate clamp beside the gate pin ; gate pull-up at the buck input (beside R_UV1) ; NPN + its
# resistors + the 0R cut link in the row above D_TVS2
at("DZ_OVP12G1", 98.2, 75.4, "B", 0); at("R_OVP12G1", 56.6, 61.398, "B", 90)      # gate pull-up beside R_UV1, on the same +24V tap
at("Q_OVP5", 99.0, 57.3, "B", 0); at("R_OVP12N2", 93.4, 59.5, "B", 0); at("R_OVP12N1", 98.6, 59.95, "B", 0); at("R_OVP12X1", 98.1, 54.3, "B", 0)
# USB fallback fuse for M10: at the USB socket, beside FB1 (the fuse then also covers the long run to D_TOP1)
at("F_TOP1", 13.0, 75.4, "B", 0)
# M10 5 V decoupling at the M10 connector itself (11-20: beside the cut-off switch it sat among the +5V_PRE copper and was left open)
at("C_5V4", 132.4, 24.5, "B", 90)            # 11-20 round 5: 1.5 mm from the M10 pins (was 0.43)
at("D_FW5", 131.0, 30.0, "B", 90)              # +5V_M10 clamp at the M10 connector
at("C_IN0", 61.2, 70.8, "B", 270)             # 12 V buck VIN 100n, beside pin 2

# ---------------------------------------------------------------- hand-routed copper: (net, width, layer, points) ; a point is (x, y) or "REF.pad"
# +24V_LB (LED feed, up to 3 A): both OR diodes -> F_LB1 on the front, on a fixed path that leaves the busy middle free:
# down the left (beside the jack), along a line over the power section, up to the fuse. Vias: 0.8 / 0.4 at each end.
def _jk(x, y): return (round(x, 3), round(y - 41.0 + 41.0 * SY, 3))                    # jack group
def _vl(x, y): return (round(x, 3), round(y - 71.2 + 71.2 * SY, 3))                    # 24 V input group
def _ld(x, y): return (round(LED_G[1][0] - (x - LED_G[0][0]), 3), round(LED_G[1][1] - (y - LED_G[0][1]), 3))   # Extend-LED group (turned 180)
YL = round(60.0 * SY + DY, 3)       # the line over the power section ; 11-20: up with the power section (the 12 V buck thermal vias sat under it)
# 11-20 review: up to 4 A here -> 2.5 mm front trunk, 6 vias (1.0 / 0.5) at every layer change (was 2-3 x 0.8 / 0.4 and 1.6 mm)
def _grid(xs, ys): return [(round(x, 3), round(y, 3)) for y in ys for x in xs]
VJK = _grid((13.7, 15.2, 16.7), (42.6, 44.1))                 # jack OR diode D_LB2: above the jack centre pin, left of D_LB2
VVL = _grid((20.6, 22.0), (85.6, 87.0, 88.4))                 # VL OR diode D_LB1: left of it, 0.55 mm clear of the J_PWR24 GND pin (3.6 mm pad)
_f = _ld(75.4, 46.9)                                           # F_LB1 pad 1 side
# 11-20 round 4: 2 x 2 left of the fuse pad, 0.5 mm clear of F6 pad 1 (+12V_P) on the right (the 3 x 2 grid of 2.5 mm loops touched it)
VFL = _grid((_f[0] - 1.96, _f[0] - 0.46), (_f[1] - 1.6, _f[1] - 0.1))
# 11-20 round 5: the front trunk no longer crosses the power section (it blocked the LED lines, which then ran through the 12 V buck):
# from the jack vias up and right along y 39.0 above the crystal / buffer, down at XD right of the fuse column onto the F_LB1 vias ; the VL feed
# goes straight up to it
XD = 103.5
YT2 = 39.0                          # 11-20 round 5: y 44.1 ran over the crystal and pushed Y1's GND via onto XIN
HAND = [("+24V_LB", 2.5, "B", ["D_LB2.1", VJK[5]]), ("+24V_LB", 2.5, "B", [VJK[0], VJK[2], VJK[5], VJK[3], VJK[0]]),
        ("+24V_LB", 2.5, "F", [VJK[0], VJK[2], VJK[5], VJK[3], VJK[0]]),
        ("+24V_LB", 2.5, "F", [VJK[5], (18.6, VJK[5][1]), (18.6, YT2), (XD, YT2), (XD, VFL[1][1]), VFL[1]]),
        ("+24V_LB", 2.5, "F", [VVL[0], (VVL[0][0], YT2)]),
        ("+24V_LB", 2.5, "F", [VVL[0], VVL[4], VVL[5], VVL[1], VVL[0]]), ("+24V_LB", 2.5, "B", [VVL[0], VVL[4], VVL[5], VVL[1], VVL[0]]),
        ("+24V_LB", 2.5, "B", ["D_LB1.1", VVL[3]]),
        ("+24V_LB", 2.5, "B", ["F_LB1.1", VFL[3], VFL[1], VFL[0], VFL[2], VFL[3]]),
        ("+24V_LB", 2.5, "F", [VFL[3], VFL[1], VFL[0], VFL[2], VFL[3]]),
        ("+24V_BUS", 2.0, "B", ["F_LB1.2", "J_LEDBUS1.1"])]
HVIAS = [("+24V_LB",) + p + (1.0, 0.5) for p in VJK + VVL + VFL]
# +24V_BUS between the two +24 V columns of Extend-LED (pins 1 / 19): 1.5 mm on the back, outside the odd pin row, 1.85 mm below it
# (11-20: Freerouting put 0.75 mm there for 3 A)
YBUS = round(LED_G[1][1] + 2.05, 3)      # 11-20 round 5: 1.6 mm on BOTH sides (the front runs under the connector body): 0.55 mm to the odd pin row, 0.7 mm to the edge (2.0 mm on the back alone sat 0.4 mm from the edge)
HAND.append(("+24V_BUS", 1.6, "B", ["J_LEDBUS1.1", (LED_G[1][0], YBUS), (LED_G[1][0] - 18.0, YBUS), "J_LEDBUS1.19"]))
HAND.append(("+24V_BUS", 1.6, "F", ["J_LEDBUS1.1", (LED_G[1][0], YBUS), (LED_G[1][0] - 18.0, YBUS), "J_LEDBUS1.19"]))
# +12V_OUT (F2 -> 12 V OUT terminal pins 1-3, 2 A): 1.5 mm on the free front, two 0.8 / 0.4 vias beside F2 (11-20: autorouted it was 0.38 mm)
_f2 = P["F2"]; V12A, V12B = (round(_f2[0] + 2.8, 3), round(_f2[1] - 2.7, 3)), (round(_f2[0] + 2.8, 3), round(_f2[1] - 1.5, 3))
HAND += [("+12V_OUT", 1.0, "B", ["F2.2", V12A]), ("+12V_OUT", 1.0, "B", [V12A, V12B]), ("+12V_OUT", 1.0, "F", [V12A, V12B]),
         ("+12V_OUT", 2.0, "F", [V12A, (125.5, V12A[1]), "J_12V1.1", "J_12V1.2", "J_12V1.3"])]      # 11-20: terminal pins 1-3 = +, 4-6 = GND like the original box
# crystal (11-20: autorouted XOUT came out 21 mm in one run) - fixed short paths on the back, U1 pins 20 / 21 straight up to Y1 and its caps.
# XIN keeps left of the GND pad 4 of Y1, XOUT goes right ; both stay off every other pin.
def _u(dx, dy): return (round(P["U1"][0] + dx, 3), round(P["U1"][1] + dy, 3))
HAND += [("XOUT", 0.15, "B", ["U1.21", _u(-0.2, -5.375), "Y1.3"]), ("XOUT", 0.15, "B", ["Y1.3", "C_X2.1"]),
         ("XIN", 0.15, "B", ["U1.20", _u(-0.6, -5.075), _u(-2.53, -5.075), _u(-2.53, -8.075), "Y1.1"]), ("XIN", 0.15, "B", [_u(-2.53, -6.825), "C_X1.1"])]
# U1 pin 19 (GND) straight into the exposed GND pad under the chip instead of a via above it (that via stub crossed XIN)
HAND += [("GND", 0.2, "B", ["U1.19", _u(-1.0, -1.175)])]
# 12 V buck output (up to 5 A) by hand: L1 -> output caps, 2 mm, kept above L1's keep-out ; the FB divider senses at L1's output pad
# (11-20: the autorouter left L1 -> caps open once ; the most important path is no longer left to it)
_l1 = P["L1"]
HAND += [("+12V", 2.0, "B", ["L1.2", (round(_l1[0] + 4.6, 3), round(_l1[1] - 3.69, 3)), "C_12V1.1"])]      # L1 pad 2 is 4.75 above its centre
# 11-20 round 5 (layout review: the switch node went D_CAT1 -> 3 vias -> 1 mm front line -> 3 vias -> L1 because LED lines blocked the
# back): pin 8 -> D_CAT1 cathode -> L1 pad 1, all on the back, 2 mm, below L1's keep-out
HAND += [("BK1_SW", 0.8, "B", ["U_BK1.8", (70.0, 68.7), "D_CAT1.1"]), ("BK1_SW", 2.0, "B", ["D_CAT1.1", (71.9, 72.9), "L1.1"])]
HAND += [("+12V", 0.3, "B", ["R_FB1.1", (P["R_FB1"][0], round(P["R_FB1"][1] - 1.8, 3)), (_l1[0], round(P["R_FB1"][1] - 1.8, 3)), "L1.2"])]
# M7 +12V from M11 pin 2 on the front (11-20: twice the autorouter boxed M7 pin 1 in behind the M10 5 V lines): left of M11's
# pin column, down, along above M7
_m11 = P["J_M11"]; _m7 = P["J_M7"]
HAND += [("+12V_CAB", 1.5, "F", ["J_M11.2", (round(_m11[0] - 2.45, 3), round(_m11[1] - 2.5, 3)), (round(_m11[0] - 2.45, 3), round(_m7[1] - 2.55, 3)),
                                 (round(_m7[0] + 1.36, 3), round(_m7[1] - 2.55, 3)), "J_M7.1"])]
HAND += [("+5V_M10", 1.0, "B", ["C_5V4.1", "J_M10.2"]), ("GND", 0.8, "B", ["C_5V4.2", "J_M10.3"])]
HAND += [("+12V", 2.0, "B", ["C_12V1.1", "C_12V2.1", "D_TVS2.1"])]
HAND += [("+12V", 2.0, "B", ["D_TVS2.1", (94.0, 72.9)]), ("+12V", 1.2, "B", ["Q_OVP3.8", "Q_OVP3.5"]),          # 11-21: bar over the four drain pins (x 95.03)
         ("+12V", 2.0, "B", ["C_12V3.1", (92.2, P["C_12V3"][1] + 2.7), (94.0, 74.0), (94.0, 72.9)])]                          # the 12 V output caps tied together (the LED lines go round them)
HAND += [("+12V", 0.6, "B", ["D_TVS2.1", "R_SNS12.1"])]                       # 12 V cut-off sense link (see R_SNS12)
# UVLO divider top (R_UV1, microamps): straight down between the GND pads of C_IN1 / C_IN2 onto C_IN2's +24V pad (11-20: the router
# boxed its pad in with the EN line)
_xm = round((P["C_IN1"][0] + P["C_IN2"][0]) / 2, 3)
# 11-21 round 6: it now goes round the LEFT of C_IN1 so that the two capacitors' GND pads can be tied together (C_IN2's sat on an island)
_xl = round(P["C_IN1"][0] - 1.65, 3)
HAND += [("+24V", 0.4, "B", ["R_UV1.1", "R_OVP12G1.1", (_xl, round(P["R_UV1"][1] + 1.6, 3)), (_xl, round(P["C_IN1"][1] + 1.475, 3)), "C_IN1.1"])]      # + the 12 V switch gate pull-up
# 11-20 round 5 (layout review: 6 of the 8 LED lines ran through the 12 V buck, 0.3 mm from its switch node, and split D_CAT1's ground):
# each LED line drops from its buffer pin to a via under the buffer (two staggered columns), runs on the FRONT only (Freerouting class
# "led" = F.Cu, gen/fr_prep4m.py; two solid GND layers between it and the bucks on the back) and comes back to the back through a via
# row between the clamps and the 100R: clamp pin (top) -> clamp pin (bottom) -> via -> 100R.
# vias in a staircase right of the buffer (LB0 top-right ... LB7 bottom-left), lanes straight down on the front, nested L turns to the
# via row: no two lines cross (11-20 round 5: with two via columns under the chip the router could not finish 4 of them on one layer)
_ub = P["U_LB1"]; LED_VIAS = []; _top = []
for _k in range(8):
    _vy = round(_ub[1] - 2.925 + 0.65 * _k, 3); _vx = round(100.3 - 0.7 * _k, 3)
    HAND.append(("LB%d" % _k, 0.15, "B", ["U_LB1.%d" % (11 + _k), (_vx, _vy)])); LED_VIAS.append(("LB%d" % _k, _vx, _vy)); _top.append((_vx, _vy))
_vrow = round(P["R_LB0"][1] - 2.5, 3)
for _k in range(8):
    _e = P["U_ESD%d" % (_k // 2 + 2)]; _xl = round(_e[0] + (0.95 if _k % 2 == 0 else -0.95), 3)
    _pt, _pb = ("3", "4") if _k % 2 == 0 else ("1", "6")
    _u = "U_ESD%d" % (_k // 2 + 2)
    HAND.append(("LB%d" % _k, 0.2, "B", [_u + "." + _pt, _u + "." + _pb, (_xl, _vrow), "R_LB%d.1" % _k])); LED_VIAS.append(("LB%d" % _k, _xl, _vrow))
    _yt = round(79.5 - 0.5 * _k, 3)                               # LB0 turns lowest, LB7 highest
    HAND.append(("LB%d" % _k, 0.15, "F", [_top[_k], (_top[_k][0], _yt), (_xl, _yt), (_xl, _vrow)]))
# clamp supply pins (+5V_BUF, pin 5, bottom middle) down between the LED vias to a via each, tied on the front below the via row
_v5 = round(P["R_LB0"][1] - 1.75, 3); _x5 = [P["U_ESD%d" % n][0] for n in (5, 4, 3, 2)]
for n in (2, 3, 4, 5):
    HAND.append(("+5V_BUF", 0.2, "B", ["U_ESD%d.5" % n, (P["U_ESD%d" % n][0], _v5)])); LED_VIAS.append(("+5V_BUF", P["U_ESD%d" % n][0], _v5))
HAND.append(("+5V_BUF", 0.25, "F", [(x, _v5) for x in _x5]))
HVIAS += [(n, x, y, 0.6, 0.3) for (n, x, y) in LED_VIAS]
# 12 V buck input capacitors: GND pads tied together (C_IN2's sat on an island with one via)
HAND.append(("GND", 1.0, "B", ["C_IN1.2", "C_IN2.2"]))
# Extend-LED bulk cap straight onto pin 2 (11-21: the autorouter left it open once)
HAND.append(("+24V_BUS", 1.0, "B", ["C_LBP1.1", "J_LEDBUS1.2"]))
# +12V_P negative clamp D_FW12 straight from F3 pad 1
HAND.append(("+12V_P", 1.5, "B", ["F3.1", "D_FW12.1"]))
NO_FANOUT = {"U1.19"}
HVIAS += [("+12V_OUT",) + V12A + (1.0, 0.5), ("+12V_OUT",) + V12B + (1.0, 0.5)]

# the neck (spec: "5 V 벅 끊는 목"): the only copper from D_IN2's cathode to the 5 V buck. Cut it with a knife and the 5 V buck is off
# (as r0.3 with its input cut). 0.5 mm on B.Cu, no pour around it (rule area), two brackets on the back silk mark the stretch to cut.
NECK = ("+12V_B2", 0.5, "B", ["D_IN2.1", (121.6, 75.4 + DY), "C_IN3.1"])
HAND.append(NECK)
NECK_KEEP = [(x, y + DY) for (x, y) in [(118.3, 73.6), (121.4, 73.6), (121.4, 77.2), (118.3, 77.2)]]
NECK_SILK = [(a, b + DY, c, d + DY) for (a, b, c, d) in [(119.0, 74.4, 120.6, 74.4), (119.0, 76.4, 120.6, 76.4), (119.0, 74.4, 119.0, 74.75), (120.6, 74.4, 120.6, 74.75), (119.0, 76.4, 119.0, 76.05), (120.6, 76.4, 120.6, 76.05)]]

# MCU escapes: every signal pin on the two 0.4 mm sides that carry the 14 inputs (left) and the 8 LED lines (right) leaves straight
# out by 1.3 mm before the autorouter starts (11-20: Freerouting kept boxing single pins in). (ref, pins, dx)
ESCAPES = [("U1", [2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14], -1.3), ("U1", list(range(34, 42)), 1.3)]

# ---------------------------------------------------------------- vias that belong to a footprint (exposed pads)
THERMAL = [("U1", dx, dy) for dx in (-0.8, 0.8) for dy in (-0.8, 0.8)] + [("U_BK1", dx, dy) for dx in (-0.7, 0.7) for dy in (-1.5, -0.5, 0.5, 1.5)]   # 11-20: 8 (was 4), 12 V 3 A buck

# ---------------------------------------------------------------- front silk: label centre, given as (connector, dx, dy from its pad 1)
LABELS = {"M3": ("J_M3", 13.75, 5.0), "M4": ("J_M4", 12.5, 5.0), "M9": ("J_M9", 10.0, 5.0), "M6": ("J_M6", 5.0, 5.0),
          "PKL": ("J_PKL1", 1.25, -4.0), "PKR": ("J_PKR1", 1.25, -4.0), "M7": ("J_M7", 1.25, -4.0),
          "M11": ("J_M11", -5.0, -2.5), "M10": ("J_M10", -5.0, -7.5),
          "UPD": ("SW_MODE1", -3.6, 3.5), "HID": ("SW_MODE1", 0.0, 3.5), "KBD": ("SW_MODE1", 3.6, 3.5),
          "Extend-Key": ("J_SWBUS1", 5.0, -3.6), "Extend-LED": ("J_LEDBUS1", -9.0, -5.4),
          "24V IN": ("J_DCIN1", -2.04, 8.3), "CENTER +": ("J_DCIN1", -1.54, 9.8)}
# rev 4 texts that are not unique (several "+" / "-"): (text, x, y on the stage board) -> (connector, dx, dy from its pad 1) ; "FG" beside H1
LABELS_AT = {("+", 4.0, 68.0): ("J_PWR24", -5.2, 0.0), ("-", 16.0, 68.0): ("J_PWR24", 11.6, 0.0), ("24V", 10.1, 63.0): ("J_PWR24", 3.1, 6.45)}
FG_AT = (8.5, H - 2.0)
# 11-21 round 6: new texts (text, x, y, side). Test pads had no name on the board ; the two 0R cut links get a name on the back
CUT_LINKS = ["R_OVP12X1", "R_OVPX1"]
NEW_LABELS = [("TP 12V", 82.5, 59.6, "F"), ("TP 5V", 121.8, 86.0, "F"), ("X12", 98.1, 52.15, "B"), ("X5", 128.7, 86.9, "B")]
LOGO_W, LOGO_C = 33.0, T(60.0, 47.0)
YSPLIT = round(61.3 * SY, 2)      # In1: +3V3 plane above, GND under the power section ; left of XSPLIT (USB + LDO stay where they were)
YSPLIT_R, XSPLIT = round(61.3 * SY + DY - 2.5, 2), 40.5     # right of it 8 mm higher (the power section moved up)
def ysplit(x): return YSPLIT if x < XSPLIT else YSPLIT_R
TITLE_AT = (W / 2, 60.5)
HIDE_REF = ["J_M7", "J_M10", "J_M11", "J_M3", "J_M4", "J_M9", "J_M6", "J_PWR24"]   # 11-20: every front connector shows its name label only      # their reference text would sit on the M7 / M10 / M11 label

if __name__ == "__main__":
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "kicad2", "gen"))
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "kicad4", "gen"))
    import model4m
    refs = {p.ref for p in model4m.build()} - set(model4m.HOLE_XY)
    print("placed", len(P), "| missing", sorted(refs - set(P)), "| unknown", sorted(set(P) - refs))
