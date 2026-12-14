# -*- coding: utf-8 -*-
"""checks of ts2ppm-r4-main.kicad_pcb that DRC does not make (KiCad python).   check4m.py [board] [rev4 board]
  1. no track on In2 (solid GND plane)
  2. new 24 V nets: narrowest track, vias (a 0.4 mm via is taken as 1.5 A, a 0.5 mm via as 2 A)
  3. LED data: length and via count per line
  4. USB data lines between the series resistors and the MCU (re-routed here): length now / in rev 4
  5. zone pieces of the planes: In2 GND must be one piece, In1 +3V3 pieces are listed
  6. pad nets = netlist (every pad of the netlist is on the board with that net)
"""
import sys, os, json, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REPO = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(REPO, "kicad2", "gen")); sys.path.insert(0, os.path.join(REPO, "kicad4", "gen")); sys.path.insert(0, HERE)
import model4m, gen_pcb2 as g2
A = [x for x in sys.argv[1:] if not x.startswith("--")]
brd = A[0] if A else os.path.join(ROOT, "ts2ppm-r4-main.kicad_pcb"); old = A[1] if len(A) > 1 else os.path.join(REPO, "kicad4", "popnio-ts2ppm-r4.kicad_pcb")
# 11-20 round 4: +12V sense branches (milliamps: FB divider, 12 V cut-off sense / gate clamp) are routed thin on purpose - a narrow
# +12V segment whose ends both lie within 4.5 mm of one of these pads is not counted as a narrow power segment
SENSE = {"/+12V": ("R_FB1.1", "R_SNS12.1")}
def stats(path):
    b = pcbnew.LoadBoard(path); st = {}; in2 = 0
    sp = {}
    for n, refs in SENSE.items():
        for rp in refs:
            r_, k_ = rp.split("."); fp_ = b.FindFootprintByReference(r_)
            if fp_ is None: continue                      # the old rev 4 board (--old) has none of them
            q_ = [p for p in fp_.Pads() if p.GetNumber() == k_][0].GetPosition()
            sp.setdefault(n, []).append((q_.x / 1e6, q_.y / 1e6))
    import place4m as _p4
    hl = [(("/" + h[0]), [q for q in h[3]]) for h in _p4.HAND if h[1] <= 0.6 and h[0] in ("+12V", "+24V")]     # hand-routed sense lines
    def on_hand(t):
        for n_, pts_ in hl:
            if n_ != t.GetNetname(): continue
            P_ = [q for q in pts_ if not isinstance(q, str)]
            if all(any(abs(e.x / 1e6 - x) < 0.05 and abs(e.y / 1e6 - y) < 0.05 for (x, y) in P_) or not P_ for e in (t.GetStart(), t.GetEnd())): return True
            if len(P_) >= 2 and all(min(abs((e.x / 1e6 - a[0]) * (c[1] - a[1]) - (e.y / 1e6 - a[1]) * (c[0] - a[0])) / max(1e-9, ((c[0] - a[0]) ** 2 + (c[1] - a[1]) ** 2) ** 0.5) for a, c in zip(P_, P_[1:])) < 0.05 for e in (t.GetStart(), t.GetEnd())): return True
        return False
    def sense(t):
        if t.GetWidth() <= pcbnew.FromMM(0.61) and on_hand(t): return True
        pts = sp.get(t.GetNetname(), [])
        return pts and all(min(((e.x / 1e6 - x) ** 2 + (e.y / 1e6 - y) ** 2) ** 0.5 for x, y in pts) < 4.5 for e in (t.GetStart(), t.GetEnd()))
    for t in b.GetTracks():
        d = st.setdefault(t.GetNetname(), {"len": 0.0, "minw": 99.0, "vias": [], "layers": set(), "narrow": 0.0})
        if t.Type() == pcbnew.PCB_VIA_T: d["vias"].append(round(t.GetDrill() / 1e6, 2))
        else:
            d["len"] += t.GetLength() / 1e6; d["layers"].add(b.GetLayerName(t.GetLayer()))
            if sense(t): d["sense"] = d.get("sense", 0.0) + t.GetLength() / 1e6; continue
            d["minw"] = min(d["minw"], t.GetWidth() / 1e6)
            if t.GetWidth() < pcbnew.FromMM(0.999): d["narrow"] = d.get("narrow", 0.0) + t.GetLength() / 1e6
            if t.GetLayer() == pcbnew.In2_Cu: in2 += 1
    return b, st, in2
bad = 0
SENS = ("/USB_DP", "/USB_DM", "/USB_DP_C", "/USB_DM_C", "/XIN", "/XOUT", "/QSPI_SCLK", "/QSPI_SD0", "/QSPI_SD1", "/QSPI_SD2", "/QSPI_SD3")
# the old board first: pcbnew is not safe with two boards alive, so it is read in a child process
import subprocess
if "--old" in sys.argv:
    b, st, in2 = stats(brd); print(json.dumps({n: round(st[n]["len"], 1) for n in SENS if n in st})); sys.exit(0)
r = subprocess.run([sys.executable, os.path.abspath(__file__), old, "--old"], capture_output=True, text=True)
oldlen = json.loads([l for l in r.stdout.split(chr(10)) if l.startswith("{")][-1])
b, st, in2 = stats(brd)
print("1. tracks on In2:", in2); bad += in2 > 0
print("2. power nets (24 V, 12 V, M10 5 V)")
for n in ("/+24V_RAW", "/+24V_JK", "/+24V_JF", "/+24V_LB", "/+24V_BUS", "/+24V", "/+12V", "/+12V_P", "/+12V_CAB", "/+12V_OUT", "/+5V_PRE", "/+5V_M10"):     # 11-20 round 4: + the 12 V / M10 power nets
    d = st.get(n)
    if not d: print("   %-10s no copper" % n); bad += 1; continue
    amps = sum(2.0 if v >= 0.5 else 1.5 if v >= 0.4 else 1.0 for v in d["vias"])
    print("   %-10s narrowest track %.2f mm, %5.1f mm of track, vias %s%s" % (n, d["minw"], d["len"], sorted(d["vias"]), "  (+ %.1f mm of thin sense line)" % d["sense"] if d.get("sense") else ""))
    if n in ("/+5V_PRE", "/+5V_M10") and d["minw"] >= 0.9: continue      # M10 5 V, 2 A at most: 0.9 mm is enough (it runs 0.95 mm beside the M11 pins)
    if n != "/+24V" and d["minw"] < 1.0:
        neck = d["narrow"]       # mm of track under 1.0 mm
        if d["minw"] < 0.75 or neck > 2.0: print("      ! narrower than 1.0 mm over %.1f mm (narrowest %.2f)" % (neck, d["minw"])); bad += 1
        else: print("      (a %.1f mm neck at %.2f mm: short enough to ignore, 11-20 rule: < 1.0 mm allowed up to 2 mm and down to 0.75 mm)" % (neck, d["minw"]))
print("3. LED data lines (length mm / vias)")
for grp in ("LD", "LB", "LBR"):
    print("   " + grp + ": " + "  ".join("%d: %.0f/%d" % (i, st.get("/%s%d" % (grp, i), {"len": 0})["len"], len(st.get("/%s%d" % (grp, i), {"vias": []})["vias"])) for i in range(8)))
print("4. sensitive lines, track length mm now / in rev 4 (crystal <= 12 mm, flash <= 40 mm)")
for n in SENS:
    now = round(st.get(n, {"len": 0})["len"], 1); was = oldlen.get(n, 0)
    lim = {"/XIN": 12.0, "/XOUT": 12.0}.get(n, 40.0 if n.startswith("/QSPI") else 999)       # 11-19 night: fresh layout, absolute limits
    flag = "   ! LONG (limit %.0f)" % lim if now > lim else ""
    if flag.strip().startswith("!"): bad += 1
    print("   %-11s %6.1f / %6.1f%s" % (n, now, was, flag))
print("5. plane pieces")
for z in b.Zones():
    if z.GetIsRuleArea(): continue
    for l in z.GetLayerSet().Seq():
        if l in (pcbnew.In1_Cu, pcbnew.In2_Cu):
            fp = z.GetFilledPolysList(l); n = fp.OutlineCount()
            ar = sorted((round(abs(fp.Outline(i).Area()) / 1e12, 1) for i in range(n)), reverse=True)
            print("   %s %s: %d piece(s), mm2 %s" % (b.GetLayerName(l), z.GetNetname(), n, ar[:8]))
            # 11-20 round 5: inner thermal reliefs on through-hole GND pins leave slivers (< 10 mm2) between connector pins, fed by that
            # pin's spokes - GND copper hanging on a GND pin, not a split of the plane. Only pieces of 10 mm2 or more count.
            if l == pcbnew.In2_Cu and sum(1 for a in ar if a >= 10) != 1: bad += 1
padnets = g2.load_netlist(os.path.join(ROOT, "ts2ppm-r4-main.xml")); have = {}
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetNumber(): have[(fp.GetReference(), p.GetNumber())] = p.GetNetname()
diff = [(k, v, have.get(k)) for k, v in padnets.items() if have.get(k) != v]
print("6. pads of the netlist with another net on the board:", len(diff), diff[:5]); bad += len(diff) > 0
import place4m, math
def _sd(px, py, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]; L = dx * dx + dy * dy; t = 0 if L == 0 else max(0, min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / L))
    return math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)
pk = [p for p in b.FindFootprintByReference("D_IN2").Pads() if p.GetNumber() == "1"][0]
pr = pk.GetBoundingBox(); px0, py0, px1, py1 = pr.GetLeft() / 1e6, pr.GetTop() / 1e6, pr.GetRight() / 1e6, pr.GetBottom() / 1e6
kx0, ky0 = min(q[0] for q in place4m.NECK_KEEP), min(q[1] for q in place4m.NECK_KEEP); kx1, ky1 = max(q[0] for q in place4m.NECK_KEEP), max(q[1] for q in place4m.NECK_KEEP)
at_pad, foreign = [], []
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        x, y = t.GetPosition().x / 1e6, t.GetPosition().y / 1e6; r = t.GetWidth(pcbnew.F_Cu) / 2e6
        if t.GetNetname() == "/+12V_B2" and px0 - r <= x <= px1 + r and py0 - r <= y <= py1 + r: at_pad.append("via")
        if t.GetNetname() != "/+12V_B2" and kx0 - r < x < kx1 + r and ky0 - r < y < ky1 + r: foreign.append(t.GetNetname() + " via")
        continue
    a, c = (t.GetStart().x / 1e6, t.GetStart().y / 1e6), (t.GetEnd().x / 1e6, t.GetEnd().y / 1e6); hw = t.GetWidth() / 2e6
    def hits(x0, y0, x1, y1): return any(x0 - hw <= a[0] + (c[0] - a[0]) * i / 40 <= x1 + hw and y0 - hw <= a[1] + (c[1] - a[1]) * i / 40 <= y1 + hw for i in range(41))
    if t.GetNetname() == "/+12V_B2" and t.GetLayer() in (pcbnew.B_Cu, pcbnew.F_Cu) and pk.IsOnLayer(t.GetLayer()) and hits(px0, py0, px1, py1): at_pad.append(b.GetLayerName(t.GetLayer()))
    if t.GetNetname() != "/+12V_B2" and t.GetLayer() == pcbnew.B_Cu and hits(kx0, ky0, kx1, ky1): foreign.append(t.GetNetname())
print("7. 5 V buck neck: copper at D_IN2 cathode", at_pad, "(must be the neck alone) | other nets in the neck area", foreign)
if len(at_pad) != 1 or foreign: bad += 1
# 8. design rules of the two cut-off circuits (11-21 round 6: the three errors of round 5 would each have failed here)
mp = {p.ref: p for p in model4m.build()}; r8 = []
def kohm(v): return float(v[:-1]) * (1e3 if v[-1] == "k" else 1e6) if v[-1] in "kM" else float(v)
for u, pre in (("U_OVP1", "OVP"), ("U_OVP12", "OVP12")):
    if mp[u].pins != {"1": pre + "_R", "2": pre + "_K", "3": "GND"} or mp[u].sym != "TL432DBZ": r8.append(u + ": CJ431 (C3113) is 1 = REF, 2 = K, 3 = A")
for r_ in ("R_OVPBE1", "R_OVP12BE1"):
    if kohm(mp[r_].value) > 680: r8.append(r_ + ": above 680R the 431's below-threshold current (up to 1 mA) can turn the PNP on")
q3 = mp["Q_OVP3"].pins
if not (q3["5"] == "+12V" and q3["1"] == "+12V_P" and mp["R_OVP12G1"].pins == {"1": "+24V", "2": "OVP12_G"} and mp["DZ_OVP12G1"].pins == {"1": "OVP12_G", "2": "+12V_P"}):
    r8.append("Q_OVP3 must be the N-MOSFET with D = +12V, S = +12V_P, gate pulled up from +24V and clamped to the source")
if [mp["J_12V1"].pins[str(i)] for i in range(1, 7)] != ["+12V_OUT"] * 3 + ["GND"] * 3: r8.append("J_12V1 must be 1-3 = +12V_OUT, 4-6 = GND")
def trip(rt, rb, rh, vref=2.495):
    rb1 = rb * rh / (rb + rh); rt1 = rt * rh / (rt + rh); return vref * (rt + rb1) / rb1, vref * (rt1 + rb) / rb
t12 = trip(kohm(mp["R_OVP12T1"].value), kohm(mp["R_OVP12D1"].value), kohm(mp["R_OVP12H1"].value)); t5 = trip(kohm(mp["R_OVPT1"].value), kohm(mp["R_OVPD1"].value), kohm(mp["R_OVPH1"].value))
if not (14.0 < t12[0] < 15.2 and 12.8 < t12[1] < 13.6): r8.append("12 V cut-off thresholds %.2f / %.2f" % t12)
if not (5.45 < t5[0] < 5.8 and 5.2 < t5[1] < 5.45): r8.append("M10 cut-off thresholds %.2f / %.2f (FB pin limit 6.0 V)" % t5)
print("8. cut-off design rules: 12 V trips %.2f V / releases %.2f V ; M10 %.2f V / %.2f V ;" % (t12 + t5), r8 or "OK"); bad += len(r8)
# 9. the six polarity marks at the 12V OUT terminal on the FINAL board (silkfit4m moves labels after fresh4m's assertion)
_tp = [(p.GetPosition().x / 1e6, p.GetPosition().y / 1e6, p.GetNetname()) for p in b.FindFootprintByReference("J_12V1").Pads()]; mk = []
for d_ in b.GetDrawings():
    if isinstance(d_, pcbnew.PCB_TEXT) and d_.GetLayer() == pcbnew.F_SilkS and d_.GetText() in ("+", "-"):
        x_, y_ = d_.GetPosition().x / 1e6, d_.GetPosition().y / 1e6
        if min(math.hypot(x_ - px, y_ - py) for px, py, pn in _tp) < 6.5:
            dy_, pn_ = min((abs(y_ - py), pn) for px, py, pn in _tp); mk.append((round(y_, 2), d_.GetText(), round(dy_, 2), (d_.GetText() == "+") == (pn_ == "/+12V_OUT") and dy_ < 1.2))
print("9. 12V OUT polarity marks on the final board (y, mark, mm off its pin row, right):", sorted(mk))
if len(mk) != 6 or not all(m[3] for m in mk): bad += 1
print("check4m:", "OK" if not bad else "%d problem(s)" % bad)
