# -*- coding: utf-8 -*-
"""GND via arrays at the ground pads that carry amps or surges (KiCad python, after routing).   gndvia4m.py board.kicad_pcb
11-20 round 5 (layout review): D_CAT1's anode (the 12 V buck's freewheel current, ~2.5 A average) sat on a back GND island tied to the
planes by ONE 0.3 mm via; D_TVS2, C_12V3, C_5V2, C_LBP1 had one each. Next to each listed GND pad up to N vias go in (around the pad,
0.25 mm from its edge), each tied to the pad by a short track, wherever the via and the tie keep 0.31 mm to power copper / 0.2 mm to
other copper, 0.5 mm between holes, stay off every pad (no via in a pad) and out of the rule areas. What stays short is listed."""
import os, sys, math, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "kicad2", "gen")); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "kicad4", "gen"))
import model4m
# ref -> (wanted GND vias at its GND pad, via diameter, drill)
WANT = {"D_CAT1": (6, 0.8, 0.4), "D_TVS1": (4, 0.8, 0.4), "D_TVS2": (4, 0.8, 0.4), "D_TVS3": (4, 0.8, 0.4), "D_TVS5": (3, 0.8, 0.4),
        "D_FW12": (3, 0.8, 0.4), "D_FW5": (2, 0.6, 0.3), "C_IN0": (2, 0.6, 0.3), "C_IN1": (3, 0.6, 0.3), "C_IN2": (3, 0.6, 0.3),
        "C_12V1": (3, 0.6, 0.3), "C_12V2": (3, 0.6, 0.3), "C_12V3": (4, 0.8, 0.4), "C_24V1": (3, 0.8, 0.4), "C_IN3": (2, 0.6, 0.3),
        "C_IN4": (2, 0.6, 0.3), "C_IN5": (2, 0.6, 0.3), "C_5V1": (3, 0.6, 0.3), "C_5V2": (3, 0.6, 0.3), "C_5V3": (2, 0.6, 0.3),
        "C_LBP1": (2, 0.6, 0.3), "C_12VP1": (2, 0.6, 0.3), "C_BUF1": (2, 0.6, 0.3), "C_BUF2": (2, 0.6, 0.3)}
PW = {"/" + n for n in model4m.NETS_MAIN}
HOLE, EDGE = 0.5, 0.8
f = lambda v: v / 1e6
def segd(px, py, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]; L = dx * dx + dy * dy; t = 0 if L == 0 else max(0, min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / L))
    return math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)
def ss(a, c, p, q):
    def cr(o, u, v): return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    if cr(a, c, p) * cr(a, c, q) < 0 and cr(p, q, a) * cr(p, q, c) < 0: return 0.0
    return min(segd(a[0], a[1], p, q), segd(c[0], c[1], p, q), segd(p[0], p[1], a, c), segd(q[0], q[1], a, c))
def rect_d(px, py, r): return math.hypot(max(r[0] - px, 0, px - r[2]), max(r[1] - py, 0, py - r[3]))
def seg_rect(a, c, r):
    n = max(2, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.05))
    return min(rect_d(a[0] + (c[0] - a[0]) * i / n, a[1] + (c[1] - a[1]) * i / n, r) for i in range(n + 1))
V12 = {"/" + n for n in model4m.NETS_12V}
def cl(n2): return 0.31 if n2 in PW else 0.21 if n2 in V12 else 0.2
b = pcbnew.LoadBoard(sys.argv[1]); BW, BH = model4m.BOARD_W, model4m.BOARD_H
tr = list(b.GetTracks())
segs = [(t.GetNetname(), t.GetLayer(), (f(t.GetStart().x), f(t.GetStart().y)), (f(t.GetEnd().x), f(t.GetEnd().y)), f(t.GetWidth())) for t in tr if t.Type() != pcbnew.PCB_VIA_T]
vias = [(t.GetNetname(), f(t.GetPosition().x), f(t.GetPosition().y), f(t.GetWidth(pcbnew.F_Cu)) / 2, f(t.GetDrill()) / 2) for t in tr if t.Type() == pcbnew.PCB_VIA_T]
pads = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        r = p.GetBoundingBox(); hole = f(p.GetDrillSize().x) / 2 if p.GetDrillSize().x > 0 else 0
        pads.append((p.GetNetname(), (f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom())), p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu), hole, (f(p.GetPosition().x), f(p.GetPosition().y))))
keep = [(z.GetLayerSet(), z.Outline()) for z in b.Zones() if z.GetIsRuleArea() and (z.GetDoNotAllowVias() or z.GetDoNotAllowTracks())]
def in_keep(x, y, r, L=None): return any((L is None or ls.Contains(L)) and ol.Collide(pcbnew.VECTOR2I_MM(x, y), pcbnew.FromMM(r)) for ls, ol in keep)
def via_ok(x, y, R, DR, own):
    if min(x, y, BW - x, BH - y) < R + EDGE or in_keep(x, y, R): return False
    for (n2, x2, y2, r, dr) in vias:
        if math.hypot(x - x2, y - y2) < DR + dr + HOLE: return False
        if n2 != "/GND" and math.hypot(x - x2, y - y2) < R + r + cl(n2): return False
    for (n2, L2, a2, c2, w2) in segs:
        if n2 != "/GND" and segd(x, y, a2, c2) < R + w2 / 2 + cl(n2): return False
    for (n2, r, onF, onB, hole, pc) in pads:
        if hole and math.hypot(x - pc[0], y - pc[1]) < DR + hole + HOLE: return False
        if rect_d(x, y, r) < R + (cl(n2) if n2 != "/GND" else 0.1): return False             # no via in or touching any pad
    return True
def tie_ok(L, a, c, w, own_rect):
    for (n2, L2, a2, c2, w2) in segs:
        if n2 != "/GND" and L2 == L and ss(a, c, a2, c2) < w / 2 + w2 / 2 + cl(n2): return False
    for (n2, x2, y2, r, dr) in vias:
        if n2 != "/GND" and segd(x2, y2, a, c) < w / 2 + r + cl(n2): return False
    for (n2, r, onF, onB, hole, pc) in pads:
        if n2 == "/GND" or not (hole or (onF and L == pcbnew.F_Cu) or (onB and L == pcbnew.B_Cu)): continue
        if seg_rect(a, c, r) < w / 2 + cl(n2): return False
    return True
added, short = 0, []
for ref, (need, D, DR) in WANT.items():
    fp = b.FindFootprintByReference(ref)
    if fp is None: continue
    gp = [p for p in fp.Pads() if p.GetNetname() == "/GND" and p.GetDrillSize().x == 0]
    if not gp: continue
    p = gp[0]; L = pcbnew.B_Cu if p.IsOnLayer(pcbnew.B_Cu) else pcbnew.F_Cu
    r = p.GetBoundingBox(); rr = (f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom())); cx, cy = f(p.GetPosition().x), f(p.GetPosition().y)
    have = sum(1 for (n2, x2, y2, rv, dr) in vias if n2 == "/GND" and rect_d(x2, y2, rr) < rv + 1.6)
    if have >= need: continue
    hw, hh = (rr[2] - rr[0]) / 2, (rr[3] - rr[1]) / 2
    cands = []
    for ring in (0.25, 0.25 + D + 0.3):                     # just outside the pad, then a second ring further out
        for k in range(24):
            an = k * math.pi / 12; ux, uy = math.cos(an), math.sin(an)
            s_ = min(hw / abs(ux) if abs(ux) > 1e-6 else 1e9, hh / abs(uy) if abs(uy) > 1e-6 else 1e9)   # pad edge along that ray
            d = s_ + ring + D / 2; cands.append((ring, round(cx + ux * d, 3), round(cy + uy * d, 3)))
    placed = []
    for ring, x, y in cands:
        if have >= need: break
        if any(math.hypot(x - px, y - py) < D + 0.3 for px, py in placed): continue
        if not via_ok(x, y, D / 2, DR / 2, ref): continue
        w = min(0.6, 2 * min(hw, hh))
        if not tie_ok(L, (cx, cy), (x, y), w, rr): continue
        v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I_MM(x, y)); v.SetWidth(pcbnew.FromMM(D)); v.SetDrill(pcbnew.FromMM(DR)); v.SetNet(b.FindNet("/GND")); b.Add(v)
        t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I_MM(cx, cy)); t.SetEnd(pcbnew.VECTOR2I_MM(x, y)); t.SetWidth(pcbnew.FromMM(w)); t.SetLayer(L); t.SetNet(b.FindNet("/GND")); b.Add(t)
        vias.append(("/GND", x, y, D / 2, DR / 2)); segs.append(("/GND", L, (cx, cy), (x, y), w)); placed.append((x, y)); have += 1; added += 1
    if have < need: short.append("%s %d/%d" % (ref, have, need))
if added: pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)
print("GND vias added at power pads:", added, "| short of their count:", short)
