# -*- coding: utf-8 -*-
"""power tracks back to their class width where the router necked them down (KiCad python).   widen4m.py board.kicad_pcb
Freerouting narrows a track to pass a tight spot (e.g. +12V_OUT came out 0.38 mm for 10 mm). Each such segment gets the widest
width up to its target (WIDE below, else main 1.0 mm / v12 0.5 mm, 0.05 mm steps) that keeps 0.16 mm (0.31 mm next to a power net)
to every pad, track and via of another net on its layer and to every hole, 0.6 mm to the edge and stays out of the rule areas. What stays narrower is listed with its length.
"""
import os, sys, math, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "kicad2", "gen")); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "kicad4", "gen"))
import model4m
def f(v): return v / 1e6
def segd(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))
def ss(a, c, p, q):
    d1 = (c[0] - a[0]) * (p[1] - a[1]) - (c[1] - a[1]) * (p[0] - a[0]); d2 = (c[0] - a[0]) * (q[1] - a[1]) - (c[1] - a[1]) * (q[0] - a[0])
    d3 = (q[0] - p[0]) * (a[1] - p[1]) - (q[1] - p[1]) * (a[0] - p[0]); d4 = (q[0] - p[0]) * (c[1] - p[1]) - (q[1] - p[1]) * (c[0] - p[0])
    if d1 * d2 < 0 and d3 * d4 < 0: return 0.0
    return min(segd(a[0], a[1], p[0], p[1], q[0], q[1]), segd(c[0], c[1], p[0], p[1], q[0], q[1]), segd(p[0], p[1], a[0], a[1], c[0], c[1]), segd(q[0], q[1], a[0], a[1], c[0], c[1]))
def seg_rect(a, c, r):
    n = max(2, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.05))
    return min(math.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3])) for x, y in ((a[0] + (c[0] - a[0]) * i / n, a[1] + (c[1] - a[1]) * i / n) for i in range(n + 1)))
CL = 0.16
b = pcbnew.LoadBoard(sys.argv[1])
want = {"/" + n: 1.0 for n in model4m.NETS_MAIN}; want.update({"/" + n: 0.5 for n in model4m.NETS_12V})
# 11-20 round 4 (layout review: 24 V input at 1.0 mm carried up to ~6 A): the router lays power at 1.0 mm, here each segment grows to
# the width its current wants wherever there is room (1 oz outer copper, ~20 C rise: 2.0 mm ~5 A, 1.5 mm ~4 A)
WIDE = {"+24V_RAW": 2.0, "+24V_F": 2.0, "+24V": 2.0, "+24V_JK": 2.0, "+24V_JF": 2.0, "+24V_LB": 2.5, "+24V_BUS": 2.0,
        "+12V": 2.0, "+12V_P": 2.0, "+12V_CAB": 2.0, "+12V_OUT": 2.0, "BK1_SW": 1.5, "+5V": 1.5, "+5V_PRE": 1.5, "+5V_M10": 1.5}
want.update({"/" + n: w for n, w in WIDE.items()})
MAIN = {"/" + n for n in model4m.NETS_MAIN}
V12 = {"/" + n for n in model4m.NETS_12V}
def cl(n, n2): return 0.31 if (n in MAIN or n2 in MAIN) else 0.21 if (n in V12 or n2 in V12) else CL          # class main 0.3 mm, v12 0.2 mm (board rules)
EDGE = 0.6
keep = []                                    # rule areas that forbid tracks: (layer set, outline)
for z in b.Zones():
    if z.GetIsRuleArea() and z.GetDoNotAllowTracks(): keep.append((z.GetLayerSet(), z.Outline()))
BW, BH = model4m.BOARD_W, model4m.BOARD_H
tr = list(b.GetTracks())
segs = [(t, t.GetNetname(), t.GetLayer(), (f(t.GetStart().x), f(t.GetStart().y)), (f(t.GetEnd().x), f(t.GetEnd().y))) for t in tr if t.Type() != pcbnew.PCB_VIA_T]
vias = [(t.GetNetname(), f(t.GetPosition().x), f(t.GetPosition().y), f(t.GetWidth(pcbnew.F_Cu)) / 2, f(t.GetDrill()) / 2) for t in tr if t.Type() == pcbnew.PCB_VIA_T]
pads = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        r = p.GetBoundingBox(); pads.append((p.GetNetname(), (f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom())), p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu), p.GetDrillSize().x > 0))
width = {id(t): f(t.GetWidth()) for (t, *_r) in segs}
def ok(t, n, L, a, c, w):
    for x, y in (a, c):
        if min(x, y, BW - x, BH - y) < w / 2 + EDGE: return False
    nn = max(2, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.2))
    for (ls, ol) in keep:
        if ls.Contains(L) and any(ol.Collide(pcbnew.VECTOR2I_MM(a[0] + (c[0] - a[0]) * i / nn, a[1] + (c[1] - a[1]) * i / nn), pcbnew.FromMM(w / 2)) for i in range(nn + 1)): return False
    for (t2, n2, L2, a2, c2) in segs:
        if n2 != n and L2 == L and ss(a, c, a2, c2) < w / 2 + width[id(t2)] / 2 + cl(n, n2): return False
    for (n2, x, y, r, dr) in vias:
        if n2 != n and segd(x, y, a[0], a[1], c[0], c[1]) < w / 2 + r + cl(n, n2): return False
    for (n2, r, onF, onB, tht) in pads:
        if n2 == n: continue
        if not (tht or (onF and L == pcbnew.F_Cu) or (onB and L == pcbnew.B_Cu)): continue
        if seg_rect(a, c, r) < w / 2 + cl(n, n2): return False
    return True
done = 0; left = []
for (t, n, L, a, c) in sorted(segs, key=lambda s: -math.hypot(s[4][0] - s[3][0], s[4][1] - s[3][1])):
    if n not in want or width[id(t)] >= want[n] - 0.005: continue
    w0 = width[id(t)]; best = w0; w = want[n]
    while w > w0 + 0.001:
        if ok(t, n, L, a, c, w): best = w; break
        w = round(w - 0.05, 3)
    if best > w0: t.SetWidth(pcbnew.FromMM(best)); width[id(t)] = best; done += 1
    if best < want[n] - 0.005: left.append((n, round(best, 2), round(math.hypot(c[0] - a[0], c[1] - a[1]), 2), b.GetLayerName(L), (round(a[0], 1), round(a[1], 1))))
if done: pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)
print("necked power segments widened", done, "| still narrower than their class", len(left))
tot = {}
for (n, w, l, L, p) in left: tot.setdefault(n, [0.0, 9.0]); tot[n][0] += l; tot[n][1] = min(tot[n][1], w)
for n, (l, w) in sorted(tot.items(), key=lambda kv: -kv[1][0]): print("   %-10s %.1f mm of track, narrowest %.2f mm" % (n, l, w))
