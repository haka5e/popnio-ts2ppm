# -*- coding: utf-8 -*-
"""work/stage1.kicad_pcb (gen/derive4m.py --fresh) -> work/fresh.kicad_pcb : every part at its place from gen/place4m.py,
all copper gone, exposed-pad vias, silk labels and logo moved, courtyard check (KiCad python).

  "C:/Program Files/KiCad/10.0/bin/python.exe" gen/fresh4m.py
"""
import os, sys, math, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import place4m, model4m
mm = pcbnew.VECTOR2I_MM
def f(v): return v / 1e6
def bb(r): return [f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom())]
b = pcbnew.LoadBoard(os.path.join(ROOT, "work", "stage1.kicad_pcb"))
fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
drawings = list(b.GetDrawings())
kill = list(b.GetTracks())          # pcbnew: removing invalidates its lists, so the old copper goes at the very end
W, H = model4m.BOARD_W, model4m.BOARD_H
def _p1(ref): q = [p for p in fps[ref].Pads() if p.GetNumber() == "1"][0].GetPosition(); return (f(q.x), f(q.y))
T12_OLD = _p1("J_12V1")
for ref, (x, y, side, rot) in place4m.P.items():
    fp = fps[ref]
    if fp.IsFlipped() != (side == "B"): fp.SetLayerAndFlip(pcbnew.B_Cu if side == "B" else pcbnew.F_Cu)
    fp.SetOrientationDegrees(rot)
    p1 = [p for p in fp.Pads() if p.GetNumber() == "1"]
    if ref.startswith("J_") and ref != "J_USB1" and p1:          # connectors: (x, y) is pad 1
        fp.SetPosition(mm(x, y)); d = p1[0].GetPosition(); fp.SetPosition(pcbnew.VECTOR2I(fp.GetPosition().x + (pcbnew.FromMM(x) - d.x), fp.GetPosition().y + (pcbnew.FromMM(y) - d.y)))
    else:
        fp.SetPosition(mm(x, y))
for h, (x, y) in model4m.HOLE_XY.items(): fps[h].SetPosition(mm(x, y))
for ref in place4m.HIDE_REF: fps[ref].Reference().SetVisible(False)
T12_D = (_p1("J_12V1")[0] - T12_OLD[0], _p1("J_12V1")[1] - T12_OLD[1])
# ---- board outline and the copper pours follow the board size ; In1 = +3V3 above YSPLIT, GND below
for d in drawings:
    if isinstance(d, pcbnew.PCB_SHAPE) and d.GetLayer() == pcbnew.Edge_Cuts:
        for get, set_ in ((d.GetStart, d.SetStart), (d.GetEnd, d.SetEnd)):
            q = get(); set_(mm(W if f(q.x) > 1 else 0.0, H if f(q.y) > 1 else 0.0))
def _poly(z, pts):
    o = z.Outline(); o.RemoveAllContours(); o.NewOutline()
    for (x, y) in pts: o.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
def _rect(z, x0, y0, x1, y1): _poly(z, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
S1, S2, XS = place4m.YSPLIT, place4m.YSPLIT_R, place4m.XSPLIT
for z in list(b.Zones()):
    if z.GetIsRuleArea():
        if z.GetZoneName() == "cut_neck_B":
            o = z.Outline(); o.RemoveAllContours(); o.NewOutline()
            for (x, y) in place4m.NECK_KEEP: o.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
        continue
    if z.GetLayer() == pcbnew.In1_Cu and z.GetNetname() == "/+3V3": _poly(z, ((0.5, 0.5), (W - 0.5, 0.5), (W - 0.5, S2), (XS, S2), (XS, S1), (0.5, S1)))
    elif z.GetLayer() == pcbnew.In1_Cu: _poly(z, ((0.5, S1 + 0.5), (XS + 0.5, S1 + 0.5), (XS + 0.5, S2 + 0.5), (W - 0.5, S2 + 0.5), (W - 0.5, H - 0.5), (0.5, H - 0.5)))
    else: _rect(z, 0.5, 0.5, W - 0.5, H - 0.5)
# 11-20 round 4 (layout review):
#  - outer GND pours: SMD pads solid (the GND pads of D_CAT1, the buck caps and the TVSs carry amps; 0.3 mm spokes did not),
#    thermal spokes (0.5 mm) for through-hole pins only so they can still be hand-soldered
for z in b.Zones():
    if not z.GetIsRuleArea():          # 11-20 round 5: the inner planes too (through-hole GND pins were solid there: poor barrel fill)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL); z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.5))
#  - nothing but the inductor's own pads under L1 / L2: no track or via of any net between their pads on the back (their side)
#    (LED data lines ran under L1). The GND pour stays.
nkeep = 0
for ref in ("L1", "L2"):
    fp = fps[ref]; pb = [bb(p.GetBoundingBox()) for p in fp.Pads()]; cy = bb(fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd).BBox())
    pb.sort(key=lambda r: (r[1], r[0]))
    if abs(pb[0][1] - pb[1][1]) > abs(pb[0][0] - pb[1][0]):        # pads above each other
        x0, x1, y0, y1 = cy[0], cy[2], pb[0][3] + 0.35, pb[1][1] - 0.35
    else:
        pb.sort(key=lambda r: r[0]); x0, x1, y0, y1 = pb[0][2] + 0.35, pb[1][0] - 0.35, cy[1], cy[3]
    for lay in (pcbnew.B_Cu,):      # the inductor's own side ; the front is shielded by both inner GND planes (11-20: an F keep-out too squeezed all 8 LED lines between the 12 V caps)
        z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False); z.SetDoNotAllowZoneFills(False); z.SetLayer(lay); z.SetZoneName("keep_%s_%s" % (ref, "F" if lay == pcbnew.F_Cu else "B"))
        _rect(z, x0, y0, x1, y1); b.Add(z); nkeep += 1
print("inductor keep-outs:", nkeep)
#  (11-21: a keep-out under the USB-C shell was tried and dropped: the socket's 12 pads then cannot be fanned out - CC1 stayed open. Tracks under the shell are as on r0.3.)
#  - the TPS54560 land pattern has its exposed pad (GND) 0.2 mm from pins 2 (+24V) and 8 (SW): those three pads carry a 0.2 mm local
#    clearance, otherwise the 0.3 mm power class flags the footprint against itself (kicad-cli does not read a .kicad_dru here)
for p in fps["U_BK1"].Pads():
    if p.GetNumber() in ("2", "8", "9"): p.SetLocalClearance(pcbnew.FromMM(0.2))
#  - the USB-C socket's VBUS pads sit ~0.2 mm from its GND pads by its land pattern (VBUS is in the 0.25 mm 12 V class since round 5)
for p in fps["J_USB1"].Pads():
    if p.GetNetname() in ("/VBUS", "/GND"): p.SetLocalClearance(pcbnew.FromMM(0.15))
for ref, dx, dy in place4m.THERMAL:
    fp = fps[ref]; v = pcbnew.PCB_VIA(b); v.SetPosition(mm(f(fp.GetPosition().x) + dx, f(fp.GetPosition().y) + dy)); v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(0.6)); v.SetDrill(pcbnew.FromMM(0.3)); v.SetNet(b.FindNet("/GND")); b.Add(v)
LYR = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu}
def _pt(q):
    if isinstance(q, str):
        r_, n_ = q.split("."); pp = [p for p in fps[r_].Pads() if p.GetNumber() == n_][0].GetPosition(); return (f(pp.x), f(pp.y))
    return q
for (n, w, layer, pts) in place4m.HAND:
    pts = [_pt(q) for q in pts]
    for a_, c_ in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(mm(*a_)); t.SetEnd(mm(*c_)); t.SetWidth(pcbnew.FromMM(w)); t.SetLayer(LYR[layer]); t.SetNet(b.FindNet("/" + n)); b.Add(t)
for (ref, pins, dx) in place4m.ESCAPES:
    for p in fps[ref].Pads():
        if p.GetNumber().isdigit() and int(p.GetNumber()) in pins:
            q = p.GetPosition(); t = pcbnew.PCB_TRACK(b); t.SetStart(q); t.SetEnd(pcbnew.VECTOR2I(q.x + pcbnew.FromMM(dx), q.y)); t.SetWidth(pcbnew.FromMM(0.15))
            t.SetLayer(pcbnew.B_Cu if fps[ref].IsFlipped() else pcbnew.F_Cu); t.SetNet(p.GetNet()); b.Add(t)
for hv in place4m.HVIAS:
    n, x, y = hv[:3]; d_, dr_ = hv[3:5] if len(hv) > 3 else (0.8, 0.4)
    v = pcbnew.PCB_VIA(b); v.SetPosition(mm(x, y)); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(d_)); v.SetDrill(pcbnew.FromMM(dr_)); v.SetNet(b.FindNet("/" + n)); b.Add(v)
# ---- silk
old_bsilk = [d for d in drawings if isinstance(d, pcbnew.PCB_SHAPE) and d.GetLayer() == pcbnew.B_SilkS]       # the rev 4 neck brackets
for (x1, y1, x2, y2) in place4m.NECK_SILK:
    sh = pcbnew.PCB_SHAPE(b); sh.SetShape(pcbnew.SHAPE_T_SEGMENT); sh.SetStart(mm(x1, y1)); sh.SetEnd(mm(x2, y2)); sh.SetLayer(pcbnew.B_SilkS); sh.SetWidth(pcbnew.FromMM(0.15)); b.Add(sh)
moved = 0
for t in drawings:
    if not isinstance(t, pcbnew.PCB_TEXT) or t.GetLayer() != pcbnew.F_SilkS: continue
    tx = t.GetText(); x, y = f(t.GetPosition().x), f(t.GetPosition().y)
    k_ = [v for (tt, ox, oy), v in place4m.LABELS_AT.items() if tt == tx and abs(ox - x) < 0.05 and abs(oy - y) < 0.05]
    if k_:
        r_, dx_, dy_ = k_[0]; t.SetPosition(mm(place4m.P[r_][0] + dx_, place4m.P[r_][1] + dy_)); moved += 1
    elif tx == "FG": t.SetPosition(mm(*place4m.FG_AT)); moved += 1
    elif tx.startswith("ts2ppm rev.4 main pcb"): t.SetPosition(mm(*place4m.TITLE_AT)); moved += 1
    elif tx in place4m.LABELS:
        r_, dx_, dy_ = place4m.LABELS[tx]; t.SetPosition(mm(place4m.P[r_][0] + dx_, place4m.P[r_][1] + dy_)); moved += 1
    elif tx in ("12V OUT", "+", "-") and x > 100 and 38 < y < 70 and not k_: t.SetPosition(mm(x + T12_D[0], y + T12_D[1])); moved += 1
# 11-20 round 4: the 12 V OUT terminal is now 1-3 +, 4-6 GND (was alternating): each "+" / "-" beside it says the net of its nearest pin
_tp = [(f(p.GetPosition().x), f(p.GetPosition().y), p.GetNetname()) for p in fps["J_12V1"].Pads()]; pm = 0
for t in drawings:
    if not isinstance(t, pcbnew.PCB_TEXT) or t.GetLayer() != pcbnew.F_SilkS or t.GetText() not in ("+", "-"): continue
    x, y = f(t.GetPosition().x), f(t.GetPosition().y); d_, n_ = min((math.hypot(x - px, y - py), pn) for (px, py, pn) in _tp)
    if d_ < 6.0:
        # 11-21 round 6: the mark belongs to the pin in ITS ROW (the terminal runs along y ; the marks sit beside it), not to the
        # nearest pin by distance - pin 4 (GND) had got a "+"
        dy_, n_ = min((abs(y - py), pn) for (px, py, pn) in _tp); assert dy_ < 1.0, ("12V OUT mark not in a pin row", x, y)
        t.SetText("+" if n_ == "/+12V_OUT" else "-"); pm += 1; _marks = globals().setdefault("_marks", []); _marks.append((round(y, 2), t.GetText()))
print("12 V OUT polarity marks set from the pin nets:", pm, "(6 expected)", sorted(globals().get("_marks", [])))
assert pm == 6 and sorted(m[1] for m in _marks) == ["+", "+", "+", "-", "-", "-"], "12V OUT marks must be 3 x + and 3 x -"
for (y_, m_) in _marks:
    assert m_ == ("+" if min((abs(y_ - py), pn) for (px, py, pn) in _tp)[1] == "/+12V_OUT" else "-")
# a silk box on the back round each cut link, so that the right 0603 is crushed (11-22 re-audit: X5 was as near to two other resistors)
for ref_ in getattr(place4m, "CUT_LINKS", []):
    r_ = bb(fps[ref_].GetCourtyard(pcbnew.B_CrtYd).BBox())
    sh = pcbnew.PCB_SHAPE(b); sh.SetShape(pcbnew.SHAPE_T_RECT); sh.SetStart(mm(r_[0] + 0.12, r_[1] + 0.12)); sh.SetEnd(mm(r_[2] - 0.12, r_[3] - 0.12)); sh.SetLayer(pcbnew.B_SilkS); sh.SetWidth(pcbnew.FromMM(0.15)); b.Add(sh)
# new labels (test pads on the front, cut links on the back)
for (tx_, x_, y_, side_) in getattr(place4m, "NEW_LABELS", []):
    t = pcbnew.PCB_TEXT(b); t.SetText(tx_); t.SetPosition(mm(x_, y_)); t.SetLayer(pcbnew.F_SilkS if side_ == "F" else pcbnew.B_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I_MM(1.0, 1.0)); t.SetTextThickness(pcbnew.FromMM(0.15)); t.SetMirrored(side_ == "B"); b.Add(t)
# 11-20 round 4: no front text under 1.0 mm / 0.15 mm (JLC minimum for legible print; UPD / HID / KBD / 12V OUT / 24V were 0.8-0.9)
for t in drawings:
    if isinstance(t, pcbnew.PCB_TEXT) and t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and t.GetTextHeight() < pcbnew.FromMM(1.0):
        t.SetTextSize(pcbnew.VECTOR2I_MM(1.0, 1.0)); t.SetTextThickness(pcbnew.FromMM(0.15))
lg = [d for d in drawings if isinstance(d, pcbnew.PCB_SHAPE) and d.GetLayer() == pcbnew.F_SilkS and d.GetShape() == pcbnew.SHAPE_T_POLY]
bx = [d.GetBoundingBox() for d in lg]; l_, t_, r_, b_ = min(r.GetLeft() for r in bx), min(r.GetTop() for r in bx), max(r.GetRight() for r in bx), max(r.GetBottom() for r in bx)
k = pcbnew.FromMM(place4m.LOGO_W) / (r_ - l_)
for d in lg:
    d.Scale(k); d.Move(pcbnew.VECTOR2I(int(pcbnew.FromMM(place4m.LOGO_C[0]) - k * (l_ + r_) / 2), int(pcbnew.FromMM(place4m.LOGO_C[1]) - k * (t_ + b_) / 2)))
print("silk labels moved", moved, "| logo", len(lg), "polygons at", place4m.LOGO_C)
# ---- courtyard check per side: courtyards of the parts on that side, through-hole pads (+0.2) on both, screw keep-outs, board edge
boxes = {"F": [], "B": []}
for ref, fp in fps.items():
    side = "B" if fp.IsFlipped() else "F"
    c = fp.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd)
    if c.OutlineCount() and not ref.startswith("H"): boxes[side].append((ref, bb(c.BBox())))
    other = "F" if side == "B" else "B"
    for p in fp.Pads():
        if p.GetDrillSize().x > 0 and not ref.startswith("H"):
            q = bb(p.GetBoundingBox()); boxes[other].append((ref + ".pin", [q[0] - 0.2, q[1] - 0.2, q[2] + 0.2, q[3] + 0.2]))
def ov(a, c): return a[0] < c[2] - 0.02 and c[0] < a[2] - 0.02 and a[1] < c[3] - 0.02 and c[1] < a[3] - 0.02
def rd(px, py, r): return math.hypot(max(r[0] - px, 0, px - r[2]), max(r[1] - py, 0, py - r[3]))
bad = 0
for side in "FB":
    L = boxes[side]
    for i, (r1, a) in enumerate(L):
        for (r2, c) in L[i + 1:]:
            if r1.split(".")[0] == r2.split(".")[0]: continue
            if ov(a, c): print("  OVERLAP[%s] %-10s %s x %-10s %s" % (side, r1, [round(v, 2) for v in a], r2, [round(v, 2) for v in c])); bad += 1
        for h, (hx, hy) in model4m.HOLE_XY.items():
            keep = model4m.KEEP_B[h] if side == "B" else model4m.KEEP_F
            if rd(hx, hy, a) < keep - 0.02: print("  SCREW[%s] %s x %s (%.2f mm inside)" % (side, r1, h, keep - rd(hx, hy, a))); bad += 1
        if not r1.startswith(("J_DCIN1", "J_USB1", "SW_MODE1", "J_12V1")) and (a[0] < 0.3 or a[1] < 0.3 or a[2] > W - 0.3 or a[3] > H - 0.3): print("  EDGE[%s] %s %s" % (side, r1, [round(v, 2) for v in a])); bad += 1
# ---- vias put here (exposed-pad vias, hand vias) against the hand-routed copper of another net (11-20: a buck thermal via under the 24 V line)
def _sd(px, py, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]; L = dx * dx + dy * dy; t = 0 if L == 0 else max(0, min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / L))
    return math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)
_v = [(t.GetNetname(), f(t.GetPosition().x), f(t.GetPosition().y), f(t.GetWidth(pcbnew.F_Cu)) / 2) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t not in kill]
_s = [(t.GetNetname(), (f(t.GetStart().x), f(t.GetStart().y)), (f(t.GetEnd().x), f(t.GetEnd().y)), f(t.GetWidth()) / 2) for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and t not in kill]
for (vn, vx, vy, vr) in _v:
    for (sn, a_, c_, hw) in _s:
        if sn != vn and _sd(vx, vy, a_, c_) < vr + hw + 0.15: print("  VIA x HAND %s via (%.2f, %.2f) x %s track" % (vn, vx, vy, sn)); bad += 1
print("courtyard check:", "OK" if not bad else "%d problems" % bad)
for t in kill + old_bsilk: b.Remove(t)
pcbnew.SaveBoard(os.path.join(ROOT, "work", "fresh.kicad_pcb"), b)
print("saved work/fresh.kicad_pcb, footprints", len(fps))
if bad and "--force" not in sys.argv: sys.exit(1)
