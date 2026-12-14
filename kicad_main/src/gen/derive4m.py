# -*- coding: utf-8 -*-
"""work/stage1.kicad_pcb + work/geom.json = the routed rev 4 board (kicad4/popnio-ts2ppm-r4.kicad_pcb) + the main pcb changes (KiCad python).

  "C:/Program Files/KiCad/10.0/bin/python.exe" gen/derive4m.py

  1. footprints: removed / moved / replaced / new (front connectors at fixed places, new back-side SMD parts placed automatically
     near a target point on free back area)
  2. old copper: nets that no longer exist, everything in the way of a moved or new pad or of a new screw keep-out, the hand-routed
     In1 lines that start at a moved part
  3. new hand-routed In1 lines (mode switch, VBUS)
  4. geometry + job list for gen/router4m.py (F / B auto-router): FULL nets are routed from scratch, PARTIAL pads are joined to the
     copper their net still has
"""
import sys, os, math, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REPO = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(REPO, "kicad2", "gen")); sys.path.insert(0, os.path.join(REPO, "kicad4", "gen")); sys.path.insert(0, HERE)
import pcbnew, model4m
import gen_pcb2 as g2
SRC = os.path.join(REPO, "kicad4", "popnio-ts2ppm-r4.kicad_pcb")
OUT = os.path.join(ROOT, "work", "stage1.kicad_pcb")
NETLIST = os.path.join(ROOT, "ts2ppm-r4-main.xml")
mm = pcbnew.VECTOR2I_MM
def f(v): return v / 1e6
LN = {pcbnew.F_Cu: "F", pcbnew.B_Cu: "B", pcbnew.In1_Cu: "In1", pcbnew.In2_Cu: "In2"}
LAYER = {"F": pcbnew.F_Cu, "I1": pcbnew.In1_Cu, "I2": pcbnew.In2_Cu, "B": pcbnew.B_Cu}

# ---------------------------------------------------------------- fixed places (front side)
FRONT_NEW = {            # ref: (x, y, rot) of pad 1
    "J_SWBUS1": (3.5, 21.5, 0),        # PHD 2x6, top left: next to M3 / PKL / PKR, whose switch lines it shares
    "J_LEDBUS1": (20.0, 32.5, 0),      # PHD 2x10 under PKL / PKR (the pop-kun output cells sat here): 24 V arrives over 15 mm, not 66
    "J_PKL1": (23.7, 21.5, 0), "J_PKR1": (36.9, 21.5, 0),   # XH 2 pin. The four connectors here keep about 5 mm between their bodies (r0.3 rule for the XH rows): fingers and plugs need it
    "J_DCIN1": (14.04, 41.0, 0),       # barrel jack, opening on the left board edge, between the screw (H3) and USB
}
SHIFT_X = dict(model4m.SHIFT_X); SHIFT_X["J_PWR24"] = 3.8     # 3.8 keeps the VL pad clear of C_24V1
# top row: the mode switch leaves it (0.85 mm from M3 and touching the corner screw head otherwise) and M3 / M4 / M9 spread out:
# bodies M3 17.5..50.0, M4 54.4..84.4, M9 86.5..111.5 -> 4.4 mm and 2.1 mm between them, 1.75 mm to the screw head of H6
SHIFT_X.pop("SW_MODE1"); SHIFT_X.update({"J_M3": -3.0, "J_M4": -3.5, "J_M9": -6.3})
MOVE_XY = {"SW_MODE1": (8.4, 12.5)}     # under M3, left: body x 1.95..14.85, y 10.25..14.75 ; 4.5 mm above the Extend-Key connector
# parts with a fixed place: ref -> (x, y, side, pad, direction). The rotation is the one that puts that pad on the N / S / E / W side
# of the part ; (pad, dir, pad2, dir2) when one pad does not settle it. None = keep the rotation the part has.
FIXED = {
    # 24 V feed of the LED bus + jack input: front side, right of the jack. Same-net pads face each other (hand tracks below)
    "F_LB1": (19.7, 41.5, "F", "2", "N"),        # +24V_BUS up to pins 1 / 2, +24V_LB down
    "D_LB1": (19.7, 51.5, "F", "1", "N"),        # +24V_LB up, +24V_RAW down (over F1 pad 1 on the back)
    "D_LB2": (26.6, 50.8, "F", "1", "N"),        # +24V_LB up, +24V_JK down
    "F5":    (28.0, 59.0, "F", "1", "W"),        # +24V_JK left, +24V_JF right
    "D_RP2": (35.0, 59.2, "F", "2", "N"),        # +24V_JF right (under F5 pad 2), +24V left
    "D_TVS3": (19.6, 40.3, "B", "1", "N"), "C_LBP1": (18.0, 33.5, "B", "1", "S"), "R_EN1": (23.2, 38.2, "B", "2", "N"),
    # LED logic: connector <- clamp <- 100R <- buffer, straight down from the data pins (x 24..38)
    # buffer on the front, right beside MCU pins 34..41: inputs (pins 2..9, LD0 on top) face the MCU, outputs leave to the east where both sides are free
    "U_LB1": (72.0, 50.0, "F", "1", "W", "1", "N"),      # x 72: clear of the crystal line (XIN) and of the USB series resistors on the back
}
FIXED.update({"R_LB%d" % i: (24.0 + 2 * i, 42.7, "F", "2", "N") for i in range(8)})
FIXED.update({"U_ESD%d" % (k + 2): (25.0 + 4 * k, 38.9, "F", "2", "S", "1", "W") for k in range(4)})
# buffer supply capacitors beside VCC (pin 20) ; the 555 moves 1 mm left so a GND via fits under each clamp
FIXED.update({"DZ_BUF1": (60.0, 58.75, "F", "2", "N"), "C_BUF1": (75.6, 45.6, "F", "1", "W"), "U_BLK1": (33.0, 41.0, "B", None, None)})
# mode circuit: its old place is under the jack now -> the 12 small parts go beside the LED bus connector, the 3 transistors under the mode switch
_MODE12 = ["R_UPD1", "R_HID1", "R_KBD1", "R_QB1", "R_BOOT1", "C_RST1", "R_RSTE1", "R_RSTB1", "R_REDB1", "R_LEDR1", "R_LEDG1", "R_LEDB1"]
FIXED.update({r: (8.3 + 2.5 * (i % 4), 30.4 + 3.4 * (i // 4), "B", None, None) for i, r in enumerate(_MODE12)})     # 2.5 mm apart: a via fits between two of them
FIXED.update({"Q_BOOT1": (31.6, 11.3, "B", None, None), "Q_RST1": (31.6, 14.8, "B", None, None), "Q_RED1": (31.6, 18.3, "B", None, None)})
# the mode switch now stands where the two pop-kun input cells were (back side): they go to x 19..28.3, right above PKL / PKR ; status LED beside the switch
for _k, _x in (("13", 19.0), ("14", 23.7)):
    FIXED.update({"R" + _k: (_x + 0.8, 12.1, "B", None, None), "RP" + _k: (_x + 3.4, 12.1, "B", None, None), "C" + _k: (_x + 0.8, 16.1, "B", None, None), "DZ" + _k: (_x + 3.4, 16.1, "B", None, None)})
FIXED["D_RGB1"] = (17.6, 12.5, "F", None, None)
# new / moved back-side SMD parts placed automatically: ref -> (target x, y, allowed rotations, max courtyard bottom y or None)
BACK = [
    ("D_BUF1", 65.5, 58.8, (0, 180), None), ("C_BUF2", 79.5, 45.6, (0, 180), None),
    ("D_TVS5", 100.0, 77.0, (0, 90, 180, 270), None), ("F6", 81.0, 69.5, (0, 90), None),
    # the 7 small parts of the 12 V buck that sat 1.6 mm from the bottom edge (JLC rail V-cut): at least 4 mm from the edge now
    ("C_BOOT1", 35.5, 70.5, (0, 90), 76.0), ("R_RT1", 33.5, 64.0, (0, 90), 76.0), ("R_FB1", 45.5, 62.0, (0, 90), 76.0), ("R_FB2", 45.5, 64.0, (0, 90), 76.0),
    ("R_COMP1", 45.5, 66.0, (0, 90), 76.0), ("C_COMP1", 45.5, 68.0, (0, 90), 76.0), ("C_COMP2", 45.5, 70.0, (0, 90), 76.0),
]
FULL = {"/JOYL", "/JOYR", "/BK1_BOOT", "/BK1_RT", "/BK1_FB", "/BK1_COMP", "/BK1_CZ", "/WOOFER_R", "/WOOFER_G", "/WOOFER_B"} | {"/LAMP%d" % i for i in range(1, 10)}
BIG = {"/GND", "/+3V3", "/+12V", "/+12V_CAB", "/+24V", "/+24V_RAW", "/+24V_F", "/VBUS", "/VBUS_F", "/+5V_M10", "/+12V_OUT", "/+5V", "/+12V_B2", "/+1V1", "/BK1_SW"}
HAND_I1 = {"/SW_UPD", "/SW_HID", "/SW_KBD", "/VBUS"}          # In1 lines re-drawn below
# power hand tracks on the outer layers: (net, width, layer, points) ; a point is (x, y) or "REF.pad" (pad centre) ; PVIAS: (net, x, y)
PWR = [
    ("+24V_BUS", 2.0, "F", ["F_LB1.2", (20.0, 36.4), "J_LEDBUS1.2"]), ("+24V_BUS", 1.4, "F", ["J_LEDBUS1.2", "J_LEDBUS1.1"]),
    ("+24V_BUS", 1.4, "B", ["J_LEDBUS1.1", "J_LEDBUS1.2", (20.0, 36.9), "D_TVS3.1"]), ("+24V_BUS", 1.0, "B", ["C_LBP1.1", "J_LEDBUS1.2"]),
    ("+24V_LB", 2.0, "F", ["F_LB1.1", "D_LB1.1"]), ("+24V_LB", 2.0, "F", ["D_LB1.1", "D_LB2.1"]),
    ("+24V_JK", 1.6, "F", ["J_DCIN1.1", (14.5, 43.2), (14.5, 50.5), (15.5, 51.5), (22.9, 51.5), (23.9, 52.5), (23.9, 53.6), (25.2, 54.6), "D_LB2.2"]),
    ("+24V_JK", 1.6, "F", ["D_LB2.2", (25.6, 55.6), (24.8, 56.6), "F5.1"]),
    ("+24V_JF", 1.6, "F", ["F5.2", (33.2, 57.2), "D_RP2.2"]),
    ("+24V_RAW", 1.6, "F", ["D_LB1.2", (19.7, 57.9)]), ("+24V_RAW", 1.0, "F", [(18.5, 57.9), (20.9, 57.9)]),
    ("+24V_RAW", 2.0, "B", ["F1.1", (19.7, 54.6), (19.7, 57.9)]), ("+24V_RAW", 1.0, "B", [(18.5, 57.9), (20.9, 57.9)]),
]
# LED data, connector side: pin -> clamp (both pads of the channel) -> 100R, straight down on the front
PWR += [("LBR%d" % i, 0.25, "F", ["J_LEDBUS1.%d" % (6 + 2 * i), "U_ESD%d.%s" % (i // 2 + 2, "64"[i % 2]), "U_ESD%d.%s" % (i // 2 + 2, "13"[i % 2]), "R_LB%d.2" % i]) for i in range(8)]
# GND of the new front-side parts: a via to the plane right at the pin (the pour cannot reach in between the fine pads)
PWR += [("GND", 0.25, "F", ["U_LB1.1", (70.2, 47.075), (70.7, 47.6)]), ("GND", 0.25, "F", ["U_LB1.10", (70.2, 52.925), (70.7, 52.4)]),
        ("GND", 0.25, "F", ["U_LB1.19", (73.8, 47.725), (73.3, 48.3)]),
        ("GND", 0.25, "F", ["DZ_BUF1.2", (60.3, 56.1)]), ("GND", 0.3, "F", ["C_BUF1.2", (77.4, 45.6)]),
        ("+5V_BUF", 0.3, "F", ["C_BUF1.1", "U_LB1.20"]),
        # C_IO5 / C_IO6 lost their links when the track in front of pins 34..41 went: each pad gets its own via to its plane, 1.1 mm east
        ("+3V3", 0.25, "B", ["C_IO5.1", (61.3, 50.675)]), ("+3V3", 0.25, "B", ["C_IO4.1", (58.3, 47.375)]), ("GND", 0.25, "B", ["C_IO5.2", (61.3, 49.125)]), ("GND", 0.25, "B", ["C_IO6.2", (61.3, 52.425)])]
PWR += [("GND", 0.25, "F", ["U_ESD%d.2" % (k + 2), (25.0 + 4 * k, 41.55)]) for k in range(4)]
# jack diode -> +24V on the back (buck input capacitor C_IN1): 1.8 mm track and three vias, the jack can feed the whole board
PWR += [("+24V", 1.8, "F", ["D_RP2.1", (34.6, 63.7)]), ("+24V", 1.0, "F", [(33.4, 63.5), (35.2, 63.9)]), ("+24V", 1.0, "B", [(33.4, 63.5), (35.2, 63.9)]),
        ("+24V", 1.4, "B", [(34.3, 63.9), (33.4, 64.6), "C_IN1.1"])]
GVIAS = [(70.7, 47.6), (70.7, 52.4), (73.3, 48.3), (77.4, 45.6), (60.3, 56.1), (61.3, 49.125), (61.3, 52.425)] + [(25.0 + 4 * k, 41.55) for k in range(4)]      # all clear of the crystal line (XIN runs on the back from (63.85, 49.1) down to (59.25, 55.6))
PVIAS = [("GND", x, y, 0.6, 0.3) for (x, y) in GVIAS] + [("+3V3", 61.3, 50.675, 0.6, 0.3), ("+3V3", 58.3, 47.375, 0.6, 0.3), ("+24V", 33.4, 63.5, 0.8, 0.4), ("+24V", 34.3, 63.9, 0.8, 0.4), ("+24V", 35.2, 63.9, 0.8, 0.4), ("+24V_RAW", 18.5, 57.9, 0.8, 0.4), ("+24V_RAW", 19.7, 57.9, 0.8, 0.4), ("+24V_RAW", 20.9, 57.9, 0.8, 0.4)]
FRESH = "--fresh" in sys.argv       # gen/fresh4m.py places every part anew and deletes all copper: no hand copper here
if FRESH: PWR, PVIAS = [], []
TRACKS = [   # (net, width, layer, points) - hand-routed In1 lines
    ("VBUS", 0.5, "I1", [(13.0, 63.0), (19.6, 69.6), (19.6, 76.4), (22.0, 78.8), (27.7, 78.8), (28.9, 77.6), (42.6, 77.6), (43.3, 78.5), (44.9, 78.5), (45.8, 77.6), (92.3, 77.6)]),
]
HOLE_XY, KEEP_F, KEEP_B, KEEP_IN = model4m.HOLE_XY, model4m.KEEP_F, model4m.KEEP_B, model4m.KEEP_IN
# front silk labels: PKL / PKR follow their connectors (they stood at the old 6-pin places) ; the new connectors get a name
LABEL_AT = {"PKL": (24.95, 27.1), "PKR": (38.15, 27.1), "UPD": (4.8, 16.4), "HID": (8.4, 16.4), "KBD": (12.0, 16.4), "M3": (33.75, 11.6), "M4": (69.4, 11.6), "M9": (99.0, 11.6)}
# the logo (43 filled polygons on the front silk) is scaled down and moved to the free corner over the power section
LOGO_W, LOGO_C = 33.0, (86.75, 65.2)
LABEL_NEW = {"Extend-Key": (8.5, 27.1), "Extend-LED": (29.0, 29.0), "24V IN": (12.0, 49.3), "CENTER +": (12.5, 50.8)}

b = pcbnew.LoadBoard(SRC)
padnets = g2.load_netlist(NETLIST)
parts = {p.ref: p for p in model4m.build()}
nets = {}
def net(name):
    if name not in nets:
        n = b.FindNet(name)
        if n is None:
            n = pcbnew.NETINFO_ITEM(b, name); b.Add(n)
        nets[name] = n
    return nets[name]
fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
tracks = list(b.GetTracks())
kill = []
def bbox_mm(r): return [f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom())]
def pads_of(fp): return [(p.GetNumber(), bbox_mm(p.GetBoundingBox()), p.GetDrillSize().x > 0, p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu)) for p in fp.Pads()]

def add_fp(ref, x, y, rot, back=True):
    part = parts[ref]; d, name = g2.lib_dir(part.fp)
    fp = pcbnew.FootprintLoad(d, name); assert fp, part.fp
    fp.SetReference(ref); fp.SetValue(part.value); fp.SetFPIDAsString(part.fp); fp.SetField("LCSC", part.lcsc)
    for fld in fp.GetFields():
        if fld.GetName() == "LCSC": fld.SetVisible(False); fld.SetLayer(pcbnew.F_Fab)
    b.Add(fp); fp.SetPosition(mm(x, y))
    if back: fp.SetLayerAndFlip(pcbnew.B_Cu)
    fp.SetOrientationDegrees(rot); fp.Reference().SetVisible(False)
    return fp

# ---------------------------------------------------------------- 1. footprints
old_pads = {}                        # (ref, num) -> bbox before the change (moved / replaced parts)
for ref in list(model4m.REMOVED) + ["J_PKL1", "J_PKR1"]:
    for num, bb, tht, onF, onB in pads_of(fps[ref]): old_pads[(ref, num)] = bb
    kill.append(fps.pop(ref))
for ref, (x_, y_) in MOVE_XY.items():
    for num, bb, tht, onF, onB in pads_of(fps[ref]): old_pads[(ref, num)] = bb
    fps[ref].SetPosition(mm(x_, y_))
for ref, dx in SHIFT_X.items():
    fp = fps[ref]
    for num, bb, tht, onF, onB in pads_of(fp): old_pads[(ref, num)] = bb
    fp.SetPosition(mm(f(fp.GetPosition().x) + dx, f(fp.GetPosition().y)))
for h, (x, y) in HOLE_XY.items(): fps[h].SetPosition(mm(x, y))
for ref, (x, y, rot) in FRONT_NEW.items(): fps[ref] = add_fp(ref, x, y, rot, back=False)
# back-side parts that move: note the old pads, they are re-placed below
for (ref, tx, ty, rots, ymax) in BACK:
    if ref in fps:
        for num, bb, tht, onF, onB in pads_of(fps[ref]): old_pads[(ref, num)] = bb
        fps[ref].SetPosition(mm(-50, -50))     # parked off-board until placed
def pad_dir(fp, num):
    ps = [(p.GetPosition().x, p.GetPosition().y) for p in fp.Pads()]; cx = (min(q[0] for q in ps) + max(q[0] for q in ps)) / 2; cy = (min(q[1] for q in ps) + max(q[1] for q in ps)) / 2
    q = [p for p in fp.Pads() if p.GetNumber() == num][0].GetPosition(); dx, dy = q.x - cx, q.y - cy
    return {("N" if dy < -1000 else "S" if dy > 1000 else ""), ("W" if dx < -1000 else "E" if dx > 1000 else "")} - {""}
for ref, spec in FIXED.items():
    x, y, side = spec[:3]; want = [(spec[i], spec[i + 1]) for i in range(3, len(spec), 2) if spec[i]]
    if ref in fps:
        for num, bb, tht, onF, onB in pads_of(fps[ref]): old_pads[(ref, num)] = bb
    else: fps[ref] = add_fp(ref, -50, -50, 0)
    fp = fps[ref]
    if fp.IsFlipped() != (side == "B"): fp.SetLayerAndFlip(pcbnew.B_Cu if side == "B" else pcbnew.F_Cu)
    fp.SetPosition(mm(x, y))
    if want:
        for rot in (0, 90, 180, 270):
            fp.SetOrientationDegrees(rot)
            if all(d in pad_dir(fp, num) for num, d in want): break
        else: raise SystemExit("no rotation for " + ref)
    fp.Reference().SetVisible(False)
# LED data, MCU side. Pins 34..41 (0.4 mm pitch, back side) -> short stubs fanned out downwards -> 8 vias in the strip between the
# chip and its capacitors -> front side -> buffer pins 2..9. Pin 42 (+3V3) is shut in by that fan: it is tied to pin 43 under the chip corner.
def _pad(ref, num): return [p for p in fps[ref].Pads() if p.GetNumber() == num][0]
_y0 = f(_pad("U1", "34").GetPosition().y); _vx = 58.7
HAND_LD = "--nohandld" not in sys.argv and not FRESH   # the fan is drawn by hand: no router got all 8 pins out of the chip with In1 closed
for k in range(8 if HAND_LD else 0):
    pp = _pad("U1", str(34 + k)).GetPosition(); px, py = f(pp.x), f(pp.y); vy = _y0 + 0.76 * k; xk = 58.3 - 0.3 * k      # 0.76: the lowest via stays clear of the XOUT via
    PWR.append(("LD%d" % k, 0.15, "B", [(px, py), (_vx, py)] if k == 0 else [(px, py), (xk, py), (xk, vy), (_vx, vy)]))
    qq = _pad("U_LB1", str(2 + k)).GetPosition(); qx, qy = f(qq.x), f(qq.y); wx = 67.7 if k % 2 == 0 else 66.8      # two via columns: 1.3 mm apart within a column
    PWR.append(("LD%d" % k, 0.15, "F", [(qx, qy), (wx, qy)]))
    PVIAS.append(("LD%d" % k, _vx, vy, 0.6, 0.3)); PVIAS.append(("LD%d" % k, wx, qy, 0.6, 0.3))
_p42, _p43 = _pad("U1", "42").GetPosition(), _pad("U1", "43").GetPosition()
if HAND_LD: PWR.append(("+3V3", 0.2, "B", [(f(_p42.x), f(_p42.y)), (f(_p42.x), f(_p43.y) - 0.1), (f(_p43.x), f(_p43.y) - 0.1)]))
def _pt(q):
    if isinstance(q, str):
        ref, num = q.split("."); pp = _pad(ref, num).GetPosition(); return (f(pp.x), f(pp.y))
    return q
HSEG = []      # (net, layer, a, c, width) of every hand track ; HVIA: (net, x, y, d, drill)
for (n, w, layer, pts) in PWR:
    pts = [_pt(q) for q in pts]
    for a_, c_ in zip(pts, pts[1:]): HSEG.append(("/" + n, layer, a_, c_, w))
HVIA = [("/" + v[0], v[1], v[2]) + (tuple(v[3:5]) if len(v) > 3 else (0.8, 0.4)) for v in PVIAS]
for z in list(b.Zones()):
    if z.GetZoneName().startswith("screw_"): kill.append(z)

# ---------------------------------------------------------------- 2. old copper
valid = set(padnets.values())
def is_via(t): return t.Type() == pcbnew.PCB_VIA_T
def ends(t): return ((f(t.GetStart().x), f(t.GetStart().y)), (f(t.GetEnd().x), f(t.GetEnd().y)))
def vpos(t): return (f(t.GetPosition().x), f(t.GetPosition().y))
def segd(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))
def seg_rect_d(a, c, r):            # distance between segment a-c and rectangle r (0 when touching)
    if r[0] <= a[0] <= r[2] and r[1] <= a[1] <= r[3]: return 0.0
    if r[0] <= c[0] <= r[2] and r[1] <= c[1] <= r[3]: return 0.0
    best = 1e9
    corners = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]
    for i in range(4):
        p, q = corners[i], corners[(i + 1) % 4]
        best = min(best, segd(a[0], a[1], p[0], p[1], q[0], q[1]), segd(c[0], c[1], p[0], p[1], q[0], q[1]),
                   segd(p[0], p[1], a[0], a[1], c[0], c[1]))
        d1 = (q[0] - p[0]) * (a[1] - p[1]) - (q[1] - p[1]) * (a[0] - p[0]); d2 = (q[0] - p[0]) * (c[1] - p[1]) - (q[1] - p[1]) * (c[0] - p[0])
        d3 = (c[0] - a[0]) * (p[1] - a[1]) - (c[1] - a[1]) * (p[0] - a[0]); d4 = (c[0] - a[0]) * (q[1] - a[1]) - (c[1] - a[1]) * (q[0] - a[0])
        if d1 * d2 < 0 and d3 * d4 < 0: return 0.0
    return best
dead = set(); full = set(FULL); hit_big = {}
why_dead = {}
def kill_t(t, why):
    if id(t) not in dead: dead.add(id(t)); why_dead[id(t)] = (why, t.GetNetname(), "via" if t.Type() == pcbnew.PCB_VIA_T else LN.get(t.GetLayer(), "?"))
# 2a. nets that are gone ; nets routed from scratch ; hand-routed In1 lines
for t in tracks:
    n = t.GetNetname()
    if n not in valid: kill_t(t, "gone")
    elif n in HAND_I1 and not is_via(t) and t.GetLayer() == pcbnew.In1_Cu: kill_t(t, "hand")
# 2b. pads that are new, moved or carry another net now: every foreign track / via within clearance goes
chk = []    # (ref, num, net, bbox, tht, onF, onB)
changed_refs = set(FRONT_NEW) | set(SHIFT_X) | set(MOVE_XY) | {"D_IN2"} | set(HOLE_XY) | set(FIXED)
for ref in changed_refs:
    for p in fps[ref].Pads():
        chk.append((ref, p.GetNumber(), padnets.get((ref, p.GetNumber()), ""), bbox_mm(p.GetBoundingBox()), p.GetDrillSize().x > 0, p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu)))
def on_layer(t, tht, onF, onB):
    if is_via(t) or tht: return True
    return (onF and t.GetLayer() == pcbnew.F_Cu) or (onB and t.GetLayer() == pcbnew.B_Cu)
def near_pad(t, bb, clr):
    if is_via(t):
        x, y = vpos(t); r = f(t.GetWidth(pcbnew.F_Cu)) / 2
        return seg_rect_d((x, y), (x, y), bb) < r + clr
    a, c = ends(t); return seg_rect_d(a, c, bb) < f(t.GetWidth()) / 2 + clr
def touch(n):
    hit_big.setdefault(n, 0); hit_big[n] += 1
for t in tracks:
    if id(t) in dead: continue
    n = t.GetNetname()
    for (ref, num, pn, bb, tht, onF, onB) in chk:
        if pn == n and tht and is_via(t) and seg_rect_d(vpos(t), vpos(t), bb) < f(t.GetWidth(pcbnew.F_Cu)) / 2 + 0.3: kill_t(t, "hole2"); break
        if pn == n or not on_layer(t, tht, onF, onB): continue
        if near_pad(t, bb, 0.2): kill_t(t, "pad"); touch(n); break
# a hand track or via must not come near a pad of another net (tracks in the way are pushed off below, pads cannot be)
def check_hand():
    _bad = []
    for ref_, fp_ in fps.items():
        if f(fp_.GetPosition().x) < -10: continue
        for p_ in fp_.Pads():
            pn_ = padnets.get((ref_, p_.GetNumber()), ""); bb_ = bbox_mm(p_.GetBoundingBox()); tht_ = p_.GetDrillSize().x > 0
            for (hn, hl, a_, c_, w) in HSEG:
                if hn != pn_ and (tht_ or p_.IsOnLayer(LAYER[hl])) and seg_rect_d(a_, c_, bb_) < w / 2 + 0.19: _bad.append((hn, hl, a_, c_, ref_ + "." + p_.GetNumber(), pn_))
            for (hn, hx, hy, hd, hdr) in HVIA:
                if hn != pn_ and (p_.IsOnLayer(pcbnew.F_Cu) or p_.IsOnLayer(pcbnew.B_Cu)) and seg_rect_d((hx, hy), (hx, hy), bb_) < hd / 2 + 0.19: _bad.append((hn, "via", (hx, hy), ref_ + "." + p_.GetNumber(), pn_))
    if _bad:
        for x_ in _bad: print("  HAND COPPER TOO CLOSE TO A PAD:", x_)
        raise SystemExit("hand tracks: %d conflicts with pads" % len(_bad))
if not FRESH: check_hand()
# 2b2. hand tracks and hand vias: every foreign track / via within clearance goes
def seg_seg_d(a, c, p, q):
    d1 = (c[0] - a[0]) * (p[1] - a[1]) - (c[1] - a[1]) * (p[0] - a[0]); d2 = (c[0] - a[0]) * (q[1] - a[1]) - (c[1] - a[1]) * (q[0] - a[0])
    d3 = (q[0] - p[0]) * (a[1] - p[1]) - (q[1] - p[1]) * (a[0] - p[0]); d4 = (q[0] - p[0]) * (c[1] - p[1]) - (q[1] - p[1]) * (c[0] - p[0])
    if d1 * d2 < 0 and d3 * d4 < 0: return 0.0
    return min(segd(a[0], a[1], p[0], p[1], q[0], q[1]), segd(c[0], c[1], p[0], p[1], q[0], q[1]), segd(p[0], p[1], a[0], a[1], c[0], c[1]), segd(q[0], q[1], a[0], a[1], c[0], c[1]))
HL = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
for t in tracks:
    if id(t) in dead: continue
    n = t.GetNetname(); hit = False
    if is_via(t):
        x, y = vpos(t); r = f(t.GetWidth(pcbnew.F_Cu)) / 2
        hit = any(hn != n and segd(x, y, a_[0], a_[1], c_[0], c_[1]) < r + w / 2 + 0.2 for (hn, hl, a_, c_, w) in HSEG) or               any(hn != n and math.hypot(x - hx, y - hy) < r + hd / 2 + 0.25 for (hn, hx, hy, hd, hdr) in HVIA)
    else:
        a, c = ends(t); tw = f(t.GetWidth()) / 2
        hit = any(hn != n and HL[hl] == t.GetLayer() and seg_seg_d(a, c, a_, c_) < tw + w / 2 + 0.2 for (hn, hl, a_, c_, w) in HSEG) or               any(hn != n and segd(hx, hy, a[0], a[1], c[0], c[1]) < tw + hd / 2 + 0.2 for (hn, hx, hy, hd, hdr) in HVIA)
    if hit:
        if "--why" in sys.argv and n in ("/XIN", "/XOUT", "/USB_DM", "/RUN", "/JOYR_IN", "/QSPI_SS"): print("   hand2", n, "via" if is_via(t) else (LN[t.GetLayer()], ends(t)), vpos(t) if is_via(t) else "")
        kill_t(t, "hand2"); touch(n)
# 2c. tracks that ended on the old place of a pad that moved away (big nets: only those segments ; others: whole net)
for (ref, num), bb in old_pads.items():
    if ref not in fps: continue
    for t in tracks:
        if id(t) in dead or is_via(t): continue
        n = t.GetNetname()
        if padnets.get((ref, num)) != n: continue
        a, c = ends(t)
        if any(bb[0] - 0.05 <= p[0] <= bb[2] + 0.05 and bb[1] - 0.05 <= p[1] <= bb[3] + 0.05 for p in (a, c)): kill_t(t, "moved"); touch(n)
# 2d. new screw keep-outs
for h, (hx, hy) in HOLE_XY.items():
    for t in tracks:
        if id(t) in dead: continue
        n = t.GetNetname()
        if is_via(t):
            x, y = vpos(t)
            if math.hypot(x - hx, y - hy) < KEEP_B[h] + f(t.GetWidth(pcbnew.F_Cu)) / 2 + 0.05: kill_t(t, "hole"); touch(n)
        else:
            r = {pcbnew.F_Cu: KEEP_F, pcbnew.B_Cu: KEEP_B[h]}.get(t.GetLayer(), KEEP_IN)
            if h == "H1" and t.GetLayer() == pcbnew.F_Cu and n == "/GND": continue
            a, c = ends(t)
            if segd(hx, hy, a[0], a[1], c[0], c[1]) < r + f(t.GetWidth()) / 2 + 0.05: kill_t(t, "hole"); touch(n)
# 2d2. the +3V3 link pin 33 -> pin 42 of the MCU ran as a wall 0.25 mm in front of pins 34..41 (GP22..29, unused until now):
#      it goes, so the 8 LED data lines can leave the chip ; pins 33 / 42 and C_IO5 are joined to +3V3 again by the router
CUT = [("/+3V3", pcbnew.B_Cu, (58.97, 51.405), (59.7, 50.675)), ("/+3V3", pcbnew.B_Cu, (55.893, 52.6), (56.172, 52.321)),
       ("/+3V3", pcbnew.B_Cu, (56.172, 49.297), (55.874, 49.0)), ("/+3V3", pcbnew.B_Cu, (58.97, 52.228), (56.172, 52.228)),
       ("/+3V3", pcbnew.B_Cu, (56.172, 52.321), (56.172, 52.228)), ("/+3V3", pcbnew.B_Cu, (59.7, 50.675), (58.962, 49.937)),
       ("/+3V3", pcbnew.B_Cu, (58.97, 52.228), (58.97, 51.405)), ("/+3V3", pcbnew.B_Cu, (56.172, 52.228), (56.172, 49.297))]
for (n, L, a_, c_) in CUT:
    hit = [t for t in tracks if not is_via(t) and id(t) not in dead and t.GetNetname() == n and t.GetLayer() == L
           and any(math.hypot(e[0][0] - a_[0], e[0][1] - a_[1]) < 0.01 and math.hypot(e[1][0] - c_[0], e[1][1] - c_[1]) < 0.01 for e in (ends(t), ends(t)[::-1]))]
    assert len(hit) <= 1, (n, a_, c_, len(hit))      # 0: a hand track already pushed it away
    if hit: kill_t(hit[0], "cut")
# 2e. prune what dangles on the big nets that were touched (a free end = no pad, via or other segment of the net there)
allpads = []
for ref, fp in fps.items():
    for p in fp.Pads():
        if f(p.GetPosition().x) < -10: continue
        allpads.append((padnets.get((ref, p.GetNumber()), ""), bbox_mm(p.GetBoundingBox()), p.GetDrillSize().x > 0, p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu)))
def prune(n):
    removed = 0
    while True:
        live = [t for t in tracks if id(t) not in dead and t.GetNetname() == n]
        segs = [t for t in live if not is_via(t)]; vias = [t for t in live if is_via(t)]
        drop = []
        for t in segs:
            for p in ends(t):
                ok = False
                for (pn, bb, tht, onF, onB) in allpads:
                    if pn == n and bb[0] - 0.02 <= p[0] <= bb[2] + 0.02 and bb[1] - 0.02 <= p[1] <= bb[3] + 0.02 and (tht or (onF and t.GetLayer() == pcbnew.F_Cu) or (onB and t.GetLayer() == pcbnew.B_Cu)): ok = True; break
                if not ok:
                    for v in vias:
                        if math.hypot(vpos(v)[0] - p[0], vpos(v)[1] - p[1]) < f(v.GetWidth(pcbnew.F_Cu)) / 2 + 0.02: ok = True; break
                if not ok:
                    for u in segs:
                        if u is t or u.GetLayer() != t.GetLayer(): continue
                        a, c = ends(u)
                        if segd(p[0], p[1], a[0], a[1], c[0], c[1]) < f(u.GetWidth()) / 2 + 0.02: ok = True; break
                if not ok: drop.append(t); break
        if not drop: break
        for t in drop: dead.add(id(t)); removed += 1
    return removed
pruned = {n: prune(n) for n in sorted(hit_big) if n != "/GND"}
kill += [t for t in tracks if id(t) in dead]
if "--why" in sys.argv:
    import collections
    cw = collections.Counter((w, n, L) for (w, n, L) in why_dead.values() if w != "gone")
    for k in sorted(cw): print("   killed", k, cw[k])
_xt = sorted({(w, n) for (w, n, L) in why_dead.values() if n in ("/XIN", "/XOUT")})
if _xt and not FRESH: raise SystemExit("crystal lines must stay as they are, but copper of them is in the way of a new part or hand track: %s" % _xt)
print("tracks", len(tracks), "deleted", len(dead), "| nets touched", len(hit_big), "pruned", sum(pruned.values()))

# ---------------------------------------------------------------- 1b. automatic placement of the back-side parts
AVOID = {}; SIDES = {"C_BUF2": "F", "D_BUF1": "F"}
occ = {"B": [], "F": []}                # occupied rectangles per side: courtyards of the parts that stay, THT pads, screw head / boss
for ref, fp in fps.items():
    if f(fp.GetPosition().x) < -10: continue
    for side, L in (("B", pcbnew.B_CrtYd), ("F", pcbnew.F_CrtYd)):
        c = fp.GetCourtyard(L)
        if c.OutlineCount(): occ[side].append(bbox_mm(c.BBox()))
    for p in fp.Pads():
        if p.GetDrillSize().x > 0:
            bb = bbox_mm(p.GetBoundingBox())
            for side in "BF": occ[side].append([bb[0] - 0.3, bb[1] - 0.3, bb[2] + 0.3, bb[3] + 0.3])
for h, (hx, hy) in HOLE_XY.items():
    occ["B"].append([hx - KEEP_B[h], hy - KEEP_B[h], hx + KEEP_B[h], hy + KEEP_B[h]]); occ["F"].append([hx - KEEP_F, hy - KEEP_F, hx + KEEP_F, hy + KEEP_F])
copper = {"B": [], "F": []}            # (net, a, c, halfwidth) of what is left on that layer + all vias
for t in tracks:
    if id(t) in dead: continue
    if is_via(t):
        x, y = vpos(t)
        for side in "BF": copper[side].append((t.GetNetname(), (x, y), (x, y), f(t.GetWidth(pcbnew.F_Cu)) / 2))
    elif t.GetLayer() in (pcbnew.B_Cu, pcbnew.F_Cu):
        a, c = ends(t); copper["B" if t.GetLayer() == pcbnew.B_Cu else "F"].append((t.GetNetname(), a, c, f(t.GetWidth()) / 2))
for (hn, hl, a_, c_, w) in HSEG: copper[hl].append((hn, a_, c_, w / 2))
for (hn, hx, hy, hd, hdr) in HVIA:
    for side in "BF": copper[side].append((hn, (hx, hy), (hx, hy), hd / 2))
for side in "BF": occ[side].append([75.7, 46.5, 79.5, 53.6])     # the 8 outputs of U_LB1 leave here (vias)
occ["F"].append([56.0, 48.8, 61.1, 55.8])                        # LD lines on the front
def ov(a, c, m=0.0): return a[0] - m < c[2] and c[0] - m < a[2] and a[1] - m < c[3] and c[1] - m < a[3]
placed = {}
def try_place(ref, x, y, rot, ymax, side):
    fp = fps[ref]
    if fp.IsFlipped() != (side == "B"): fp.SetLayerAndFlip(pcbnew.B_Cu if side == "B" else pcbnew.F_Cu)
    fp.SetPosition(mm(x, y)); fp.SetOrientationDegrees(rot)
    cy = bbox_mm(fp.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd).BBox())
    if cy[0] < 1.0 or cy[1] < 1.0 or cy[2] > model4m.BOARD_W - 1.0 or cy[3] > (ymax if ymax else model4m.BOARD_H - 3.5): return False
    if any(ov(cy, o, 0.1) for o in occ[side]): return False
    if any(math.hypot((cy[0] + cy[2]) / 2 - ax, (cy[1] + cy[3]) / 2 - ay) < ar for (ax, ay, ar) in AVOID.get(ref, [])): return False
    for p in fp.Pads():
        bb = bbox_mm(p.GetBoundingBox()); pn = padnets.get((ref, p.GetNumber()), "")
        for (n, a, c, hw) in copper[side]:
            if n != pn and seg_rect_d(a, c, bb) < hw + 0.2: return False
    occ[side].append(cy); return True
for (ref, tx, ty, rots, ymax) in BACK:
    if ref not in fps: fps[ref] = add_fp(ref, -50, -50, 0)
    done = False; sides = SIDES.get(ref, "B")
    plan = {"BF": [("B", 10.0), ("F", 25.0), ("B", 40.0), ("F", 40.0)], "FB": [("F", 12.0), ("B", 25.0), ("F", 40.0)], "F": [("F", 40.0)], "B": [("B", 40.0)]}[sides]
    for side, rmax in plan:
        for rad in [i * 0.5 for i in range(0, int(rmax * 2) + 1)]:
            ring = [(tx, ty)] if rad == 0 else [(tx + rad * math.cos(a * math.pi / 12), ty + rad * math.sin(a * math.pi / 12)) for a in range(24)]
            for (x, y) in ring:
                for rot in rots:
                    if try_place(ref, round(x * 4) / 4, round(y * 4) / 4, rot, ymax, side): done = True; placed[ref] = (round(x * 4) / 4, round(y * 4) / 4, rot, side, rad); break
                if done: break
            if done: break
        if done: break
    if not done: print("  NOT PLACED", ref); fps[ref].SetPosition(mm(tx, ty))
print("placed", {k: v for k, v in placed.items()})
def _boxes(side):
    out = []
    for ref, fp in fps.items():
        c = fp.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd)
        if c.OutlineCount() and fp.IsFlipped() == (side == "B"): out.append((ref, bbox_mm(c.BBox())))
        for p in fp.Pads():
            if p.GetDrillSize().x > 0 and not (c.OutlineCount() and fp.IsFlipped() == (side == "B")):
                bb = bbox_mm(p.GetBoundingBox()); out.append((ref + ".pin", [bb[0] - 0.2, bb[1] - 0.2, bb[2] + 0.2, bb[3] + 0.2]))
    return out
nbad = 0
for side in "FB":
    bx = _boxes(side)
    for i, (r1, a_) in enumerate(bx):
        for (r2, c_) in bx[i + 1:]:
            if r1.split(".")[0] == r2.split(".")[0]: continue
            if not (r1.split(".")[0] in FIXED or r2.split(".")[0] in FIXED or r1.split(".")[0] in FRONT_NEW or r2.split(".")[0] in FRONT_NEW): continue
            if ov(a_, c_, -0.02): print("  OVERLAP[%s] %s %s x %s %s" % (side, r1, [round(v, 2) for v in a_], r2, [round(v, 2) for v in c_])); nbad += 1
        if r1.split(".")[0] in FIXED or r1.split(".")[0] in FRONT_NEW:
            for h, (hx, hy) in HOLE_XY.items():
                rr = KEEP_B[h] if side == "B" else KEEP_F
                if ov(a_, [hx - rr, hy - rr, hx + rr, hy + rr], -0.02) and seg_rect_d((hx, hy), (hx, hy), a_) < rr: print("  SCREW[%s] %s x %s" % (side, r1, h)); nbad += 1
print("courtyard check of the new places:", "OK" if not nbad else "%d problems" % nbad)
if FRESH:                            # 11-20: parts new in the model (over-voltage cut-off, UVLO) come in here ; fresh4m places them
    for ref in sorted(set(parts) - set(fps)): fps[ref] = add_fp(ref, -50, -50, 0, back=True)
assert set(fps) == set(parts), (set(fps) ^ set(parts))
for ref in list(fps):
    if FRESH and fps[ref].GetFPIDAsString() != parts[ref].fp:      # 11-20: a part whose footprint changed (F3 1812 -> 2920) comes in anew ; fresh4m places it
        old = fps[ref]; kill.append(old); fps[ref] = add_fp(ref, -50, -50, 0, back=old.IsFlipped())
for ref, fp in fps.items():
    part = parts[ref]
    assert fp.GetFPIDAsString() == part.fp, (ref, fp.GetFPIDAsString(), part.fp)
    fp.SetValue(part.value); fp.SetField("LCSC", part.lcsc)
    for pad in fp.Pads():
        n = padnets.get((ref, pad.GetNumber()))
        pad.SetNet(net(n) if n else b.FindNet(""))

# ---------------------------------------------------------------- 2z. +24V_BUS on In1: via beside F_LB1 pad 2 -> In1 (1.0 mm) -> J_LEDBUS1 pins 1 / 2
#   In1 carries only the +3V3 plane and a few hand-routed lines, so the 3 A trunk crosses the board there instead of fighting
#   the signal layers. Grid A* (0.25 mm): obstacles = every via and THT pin of another net, In1 tracks, screw keep-outs, board edge.
import heapq
def in1_route(netname, start_xy, goal_pads, width, extra_avoid=()):
    G = 0.25; NX, NY = int(model4m.BOARD_W / G) + 1, int(model4m.BOARD_H / G) + 1
    blk = bytearray(NX * NY)
    def stamp(x, y, r):
        r += width / 2 + 0.25; n = int(r / G) + 1; cx, cy = int(round(x / G)), int(round(y / G))
        for iy in range(max(cy - n, 0), min(cy + n, NY - 1) + 1):
            for ix in range(max(cx - n, 0), min(cx + n, NX - 1) + 1):
                if math.hypot(ix * G - x, iy * G - y) <= r: blk[iy * NX + ix] = 1
    def stamp_seg(a, c, r):
        L = math.hypot(c[0] - a[0], c[1] - a[1]); n = max(int(L / (G / 2)), 1)
        for i in range(n + 1): stamp(a[0] + (c[0] - a[0]) * i / n, a[1] + (c[1] - a[1]) * i / n, r)
    for t in b.GetTracks():
        if t in kill or id(t) in dead: continue
        if is_via(t):
            if t.GetNetname() != netname: x, y = vpos(t); stamp(x, y, f(t.GetWidth(pcbnew.F_Cu)) / 2)
        elif t.GetLayer() == pcbnew.In1_Cu and t.GetNetname() != netname:
            a, c = ends(t); stamp_seg(a, c, f(t.GetWidth()) / 2)
    for (n, w, layer, pts) in TRACKS:
        if layer == "I1":
            for a, c in zip(pts, pts[1:]): stamp_seg(a, c, w / 2)
    for fp in b.GetFootprints():
        if f(fp.GetPosition().x) < -10 or fp in kill: continue
        for p in fp.Pads():
            if p.GetDrillSize().x > 0 and padnets.get((fp.GetReference(), p.GetNumber()), "") != netname:
                bb = bbox_mm(p.GetBoundingBox()); stamp((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2, max(bb[2] - bb[0], bb[3] - bb[1]) / 2)
    for h, (hx, hy) in HOLE_XY.items(): stamp(hx, hy, KEEP_IN + 0.1)
    for (ax, ay, ar) in extra_avoid: stamp(ax, ay, ar)
    for iy in range(NY):
        for ix in range(NX):
            if ix * G < 1.0 + width / 2 or ix * G > model4m.BOARD_W - 1.0 - width / 2 or iy * G < 1.0 + width / 2 or iy * G > model4m.BOARD_H - 1.0 - width / 2: blk[iy * NX + ix] = 1
    goals = set()
    for (gx, gy) in goal_pads:
        cx, cy = int(round(gx / G)), int(round(gy / G))
        for iy in range(cy - 3, cy + 4):
            for ix in range(cx - 3, cx + 4):
                if math.hypot(ix * G - gx, iy * G - gy) <= 0.6: blk[iy * NX + ix] = 0; goals.add(iy * NX + ix)
    sx, sy = int(round(start_xy[0] / G)), int(round(start_xy[1] / G)); s0 = sy * NX + sx; blk[s0] = 0
    gx0, gy0 = goal_pads[0]
    def h(i): return math.hypot((i % NX) * G - gx0, (i // NX) * G - gy0) / G
    dist = {s0: 0.0}; par = {s0: (-1, 0)}; heap = [(h(s0), s0)]; end = None
    NB = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]
    while heap:
        fcost, i = heapq.heappop(heap)
        if i in goals: end = i; break
        if fcost - h(i) > dist[i] + 1e-9: continue
        ix, iy = i % NX, i // NX; pd = par[i][1]
        for k, (dx, dy, cst) in enumerate(NB):
            nx, ny = ix + dx, iy + dy
            if nx < 0 or ny < 0 or nx >= NX or ny >= NY: continue
            j = ny * NX + nx
            if blk[j]: continue
            if dx and dy and (blk[iy * NX + nx] or blk[ny * NX + ix]): continue
            nd = dist[i] + cst + (0.6 if (k + 1) != pd and pd else 0.0)     # a little cost per bend
            if nd < dist.get(j, 1e18): dist[j] = nd; par[j] = (i, k + 1); heapq.heappush(heap, (nd + h(j), j))
    if end is None: return None
    cells = []; i = end
    while i != -1: cells.append(i); i = par[i][0]
    cells.reverse(); pts = [((c % NX) * G, (c // NX) * G) for c in cells]
    out = [pts[0]]
    for a, c in zip(pts[1:], pts[2:]):
        p0 = out[-1]
        if abs((a[0] - p0[0]) * (c[1] - a[1]) - (a[1] - p0[1]) * (c[0] - a[0])) > 1e-9: out.append(a)
    out.append(pts[-1]); return out
def free_via_spot(near, netname, d=0.8):
    best = None
    for rad in [i * 0.25 for i in range(4, 40)]:
        for a in range(24):
            x, y = round((near[0] + rad * math.cos(a * math.pi / 12)) * 4) / 4, round((near[1] + rad * math.sin(a * math.pi / 12)) * 4) / 4
            ok = True
            for t in b.GetTracks():
                if t in kill or id(t) in dead: continue
                if is_via(t):
                    vx, vy = vpos(t)
                    if math.hypot(vx - x, vy - y) < d / 2 + f(t.GetWidth(pcbnew.F_Cu)) / 2 + 0.3: ok = False; break
                elif t.GetNetname() != netname:
                    aa, cc = ends(t)
                    if segd(x, y, aa[0], aa[1], cc[0], cc[1]) < d / 2 + f(t.GetWidth()) / 2 + 0.2: ok = False; break
            if not ok: continue
            for fp in b.GetFootprints():
                if f(fp.GetPosition().x) < -10: continue
                for p in fp.Pads():
                    bb = bbox_mm(p.GetBoundingBox())
                    if seg_rect_d((x, y), (x, y), bb) < d / 2 + 0.25: ok = False; break
                if not ok: break
            if ok and all(math.hypot(x - hx, y - hy) > KEEP_B[h] + d / 2 + 0.1 for h, (hx, hy) in HOLE_XY.items()): return (x, y)
    return None
IN1_EXTRA = []; VIA_EXTRA = [(n[1:], x, y, d_, dr_) for (n, x, y, d_, dr_) in HVIA]
for (n, layer, a_, c_, w) in HSEG:
    t = pcbnew.PCB_TRACK(b); t.SetStart(mm(*a_)); t.SetEnd(mm(*c_)); t.SetWidth(pcbnew.FromMM(w)); t.SetLayer(LAYER[layer]); t.SetNet(net(n)); b.Add(t)
for (n, w, pts) in IN1_EXTRA:
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(mm(*a)); t.SetEnd(mm(*c)); t.SetWidth(pcbnew.FromMM(w)); t.SetLayer(pcbnew.In1_Cu); t.SetNet(net("/" + n)); b.Add(t)
for (n, x, y, d, dr) in VIA_EXTRA:
    v = pcbnew.PCB_VIA(b); v.SetPosition(mm(x, y)); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(d)); v.SetDrill(pcbnew.FromMM(dr)); v.SetNet(net("/" + n)); b.Add(v)

# ---------------------------------------------------------------- 3. hand-routed In1 lines, screw keep-outs
for (n, w, layer, pts) in TRACKS:
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(mm(*a)); t.SetEnd(mm(*c)); t.SetWidth(pcbnew.FromMM(w)); t.SetLayer(LAYER[layer]); t.SetNet(net("/" + n)); b.Add(t)
for h, (hx, hy) in HOLE_XY.items():
    for layer, r in (("F", KEEP_F), ("B", KEEP_B[h]), ("I1", KEEP_IN), ("I2", KEEP_IN)):
        if h == "H1" and layer == "F": continue
        z = pcbnew.ZONE(b); z.SetLayer(LAYER[layer]); z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        z.SetZoneName("screw_%s_%s" % (h, layer))
        o = z.Outline(); o.NewOutline(); R = r / math.cos(math.pi / 36)
        for i in range(36):
            a = 2 * math.pi * i / 36; o.Append(pcbnew.FromMM(hx + R * math.cos(a)), pcbnew.FromMM(hy + R * math.sin(a)))
        b.Add(z)
for t in b.GetDrawings():      # mode switch labels follow the switch
    if isinstance(t, pcbnew.PCB_TEXT) and "type.K Rev.2" in t.GetText(): t.SetText("ts2ppm rev.4 main pcb" + chr(10) + "2026-11-20")
    if isinstance(t, pcbnew.PCB_TEXT) and t.GetText() in LABEL_AT and t.GetLayer() == pcbnew.F_SilkS: t.SetPosition(mm(*LABEL_AT[t.GetText()])); _tmpl = t
_lg = [d_ for d_ in b.GetDrawings() if isinstance(d_, pcbnew.PCB_SHAPE) and d_.GetLayer() == pcbnew.F_SilkS and d_.GetShape() == pcbnew.SHAPE_T_POLY]
_bx = [d_.GetBoundingBox() for d_ in _lg]; _l, _t, _r, _b = min(r_.GetLeft() for r_ in _bx), min(r_.GetTop() for r_ in _bx), max(r_.GetRight() for r_ in _bx), max(r_.GetBottom() for r_ in _bx)
_k = pcbnew.FromMM(LOGO_W) / (_r - _l)
for d_ in _lg:
    d_.Scale(_k); d_.Move(pcbnew.VECTOR2I(int(pcbnew.FromMM(LOGO_C[0]) - _k * (_l + _r) / 2), int(pcbnew.FromMM(LOGO_C[1]) - _k * (_t + _b) / 2)))
print("logo: %d polygons, %.1f x %.1f mm -> %.1f x %.1f mm" % (len(_lg), f(_r - _l), f(_b - _t), LOGO_W, f(_b - _t) * _k))
for txt, (x, y) in LABEL_NEW.items():        # names of the new connectors, same lettering as PKL / PKR
    nt = pcbnew.PCB_TEXT(b); nt.SetText(txt); nt.SetLayer(pcbnew.F_SilkS); nt.SetTextSize(_tmpl.GetTextSize()); nt.SetTextThickness(_tmpl.GetTextThickness()); nt.SetPosition(mm(x, y)); b.Add(nt)
    if isinstance(t, pcbnew.PCB_TEXT) and t.GetText() == "FG": t.SetPosition(mm(HOLE_XY["H1"][0] + 3.6, HOLE_XY["H1"][1] - 3.6))
for it in kill: b.Remove(it)

# ---------------------------------------------------------------- 4. geometry + jobs for the router
# connectivity of every net as the copper stands now: the component with the most pads is the base, every other component that
# has pads becomes one job (join one of its pads to the base). +3V3: vias and THT pins sit on the In1 plane = base.
PLANE = {"/+3V3"}
class UF:
    def __init__(s): s.p = {}
    def find(s, x):
        s.p.setdefault(x, x)
        while s.p[x] != x: s.p[x] = s.p[s.p[x]]; x = s.p[x]
        return x
    def union(s, a, c): s.p[s.find(a)] = s.find(c)
items = {}       # net -> {"pads": [...], "segs": [...], "vias": [...]}
for fp in b.GetFootprints():
    for p in fp.Pads():
        n = p.GetNetname()
        if not n or n == "/GND" or n.startswith("unconnected"): continue
        items.setdefault(n, {"pads": [], "segs": [], "vias": []})["pads"].append((fp.GetReference() + "." + str(p.GetNumber()), bbox_mm(p.GetBoundingBox()), p.GetDrillSize().x > 0, p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu)))
tlist = list(b.GetTracks())
for i, t in enumerate(tlist):
    n = t.GetNetname()
    if n not in items: continue
    if is_via(t): items[n]["vias"].append((i, vpos(t), f(t.GetWidth(pcbnew.F_Cu))))
    else: items[n]["segs"].append((i, ends(t), f(t.GetWidth()), t.GetLayer()))
comp_of_track = {}; jobs = {}; floating = []
for n, it in items.items():
    uf = UF()
    for (k, bb, tht, onF, onB) in it["pads"]:
        uf.find(("p", k))
        if n in PLANE and tht: uf.union(("p", k), "plane")
    for (i, pos, d) in it["vias"]:
        uf.find(("t", i))
        if n in PLANE: uf.union(("t", i), "plane")
        for (k, bb, tht, onF, onB) in it["pads"]:
            if bb[0] <= pos[0] <= bb[2] and bb[1] <= pos[1] <= bb[3]: uf.union(("t", i), ("p", k))
    for (i, (a, c), w, L) in it["segs"]:
        uf.find(("t", i))
        for (k, bb, tht, onF, onB) in it["pads"]:
            if (tht or (onF and L == pcbnew.F_Cu) or (onB and L == pcbnew.B_Cu)) and seg_rect_d(a, c, bb) < 0.01: uf.union(("t", i), ("p", k))
        for (j, pos, d) in it["vias"]:
            if segd(pos[0], pos[1], a[0], a[1], c[0], c[1]) < d / 2 + 0.01: uf.union(("t", i), ("t", j))
        for (j, (a2, c2), w2, L2) in it["segs"]:
            if j <= i or L2 != L: continue
            if min(segd(a[0], a[1], a2[0], a2[1], c2[0], c2[1]), segd(c[0], c[1], a2[0], a2[1], c2[0], c2[1]),
                   segd(a2[0], a2[1], a[0], a[1], c[0], c[1]), segd(c2[0], c2[1], a[0], a[1], c[0], c[1])) < (w + w2) / 4 + 0.01: uf.union(("t", i), ("t", j))
    groups = {}
    for (k, bb, tht, onF, onB) in it["pads"]:
        g = groups.setdefault(uf.find(("p", k)), {"pads": [], "tht": []}); g["pads"].append(k); g["tht"].append(tht)
    if not groups: continue
    plane_root = uf.find("plane") if n in PLANE else None
    base = plane_root if (plane_root in groups) else max(groups, key=lambda r: len(groups[r]["pads"]))
    cid = {base: 0}
    for r_ in groups:
        if r_ not in cid: cid[r_] = len(cid)
    for (i, _, _) in it["vias"]: comp_of_track[i] = cid.get(uf.find(("t", i)), -1)
    for (i, _, _, _) in it["segs"]: comp_of_track[i] = cid.get(uf.find(("t", i)), -1)
    for (k, bb, tht, onF, onB) in it["pads"]: comp_of_track[("p", k)] = cid[uf.find(("p", k))]
    for r_, g in groups.items():
        if r_ == base: continue
        k = next((kk for kk, th in zip(g["pads"], g["tht"]) if th), g["pads"][0])
        jobs.setdefault(n, []).append({"pad": k, "comp": cid[r_], "pads": g["pads"]})
    floating += [i for (i, _, _) in it["vias"] if comp_of_track[i] == -1] + [i for (i, _, _, _) in it["segs"] if comp_of_track[i] == -1]
for i in floating: b.Remove(tlist[i])        # copper that no pad hangs on any more
print("floating copper removed", len(floating), "| nets with something to join", len(jobs), "| joins", sum(len(v) for v in jobs.values()))
out = {"w": model4m.BOARD_W + 0.1, "h": model4m.BOARD_H + 0.1, "x0": -0.05, "y0": -0.05, "pads": [], "vias": [], "tracks": [], "block": [], "full": [], "partial": jobs}
out["netclass"] = {"/" + n: "main" for n in model4m.NETS_MAIN}
out["netclass"].update({"/" + n: "v12" for n in model4m.NETS_12V})
for fp in b.GetFootprints():
    for p in fp.Pads():
        layers = []
        if p.IsOnLayer(pcbnew.F_Cu): layers.append("F")
        if p.IsOnLayer(pcbnew.B_Cu): layers.append("B")
        npth = not layers
        if npth and p.GetDrillSize().x <= 0: continue
        if layers and p.GetDrillSize().x > 0: layers.append("I")          # THT: also on In1
        r = p.GetBoundingBox(); key = fp.GetReference() + "." + str(p.GetNumber())
        out["pads"].append({"ref": fp.GetReference(), "num": str(p.GetNumber()), "net": p.GetNetname(), "layers": layers, "comp": comp_of_track.get(("p", key), 0),
                            "x0": f(r.GetLeft()), "y0": f(r.GetTop()), "x1": f(r.GetRight()), "y1": f(r.GetBottom()),
                            "cx": f(p.GetPosition().x), "cy": f(p.GetPosition().y), "drill": f(p.GetDrillSize().x), "fx": f(fp.GetPosition().x), "fy": f(fp.GetPosition().y), "npth": npth})
fl = set(floating)
for i, t in enumerate(tlist):
    if i in fl: continue
    cp = comp_of_track.get(i, 0)
    if t.Type() == pcbnew.PCB_VIA_T:
        out["vias"].append({"net": t.GetNetname(), "x": f(t.GetPosition().x), "y": f(t.GetPosition().y), "d": f(t.GetWidth(pcbnew.F_Cu)), "drill": f(t.GetDrill()), "comp": cp})
    elif t.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu):
        out["tracks"].append({"net": t.GetNetname(), "layer": LN[t.GetLayer()], "w": f(t.GetWidth()), "x1": f(t.GetStart().x), "y1": f(t.GetStart().y), "x2": f(t.GetEnd().x), "y2": f(t.GetEnd().y), "comp": cp})
    elif t.GetLayer() == pcbnew.In1_Cu:
        out["tracks"].append({"net": t.GetNetname(), "layer": "I", "w": f(t.GetWidth()), "x1": f(t.GetStart().x), "y1": f(t.GetStart().y), "x2": f(t.GetEnd().x), "y2": f(t.GetEnd().y), "comp": cp})
for h, (hx, hy) in HOLE_XY.items():
    out["block"].append({"kind": "tF", "x1": hx, "y1": hy, "x2": hx, "y2": hy, "r": KEEP_F + 0.05})
    out["block"].append({"kind": "tB", "x1": hx, "y1": hy, "x2": hx, "y2": hy, "r": KEEP_B[h] + 0.05})
    out["block"].append({"kind": "tI", "x1": hx, "y1": hy, "x2": hx, "y2": hy, "r": KEEP_IN + 0.05})
    out["block"].append({"kind": "v", "x1": hx, "y1": hy, "x2": hx, "y2": hy, "r": KEEP_B[h] + 0.05})
json.dump(out, open(os.path.join(ROOT, "work", "geom.json"), "w"))
pcbnew.SaveBoard(OUT, b)
print("saved", OUT, "footprints", len(fps))
for n in sorted(jobs): print("  join", n, [j["pad"] for j in jobs[n]])
