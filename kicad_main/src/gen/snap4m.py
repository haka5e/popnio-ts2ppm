# -*- coding: utf-8 -*-
"""track ends that stop inside a via of their net but off its centre are moved onto the centre (KiCad python).   snap4m.py board.kicad_pcb
Every track end at that same point moves with it (chains stay joined), and only when every moved segment still keeps 0.15 mm to the
copper of other nets on its layer (tracks, vias, pads, holes) - otherwise that end is left as it is. DRC "track_not_centered_on_via".
(11-20 review: a first version moved 156 ends without this check and made 7 clearance errors.)"""
import sys, os, math, pcbnew
CL = 0.15
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for _d in ("kicad2", "kicad4"): sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), _d, "gen"))
import model4m
_PW = {"/" + n for n in model4m.NETS_MAIN}
_V12 = {"/" + n for n in model4m.NETS_12V}
def cl(n, n2): return 0.31 if (n in _PW or n2 in _PW) else 0.21 if (n in _V12 or n2 in _V12) else CL      # power class 0.3 mm, 12 V class 0.2 mm (round 5)
b = pcbnew.LoadBoard(sys.argv[1]); f = lambda v: v / 1e6
def segd(px, py, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]; L = dx * dx + dy * dy; t = 0 if L == 0 else max(0, min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / L))
    return math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)
def ss(a, c, p, q):
    def cr(o, u, v): return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    if cr(a, c, p) * cr(a, c, q) < 0 and cr(p, q, a) * cr(p, q, c) < 0: return 0.0
    return min(segd(a[0], a[1], p, q), segd(c[0], c[1], p, q), segd(p[0], p[1], a, c), segd(q[0], q[1], a, c))
def seg_rect(a, c, r):
    n = max(2, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.03))
    return min(math.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3])) for x, y in ((a[0] + (c[0] - a[0]) * i / n, a[1] + (c[1] - a[1]) * i / n) for i in range(n + 1)))
tr = list(b.GetTracks())
vias = [(t.GetNetname(), f(t.GetPosition().x), f(t.GetPosition().y), f(t.GetWidth(pcbnew.F_Cu)) / 2) for t in tr if t.Type() == pcbnew.PCB_VIA_T]
segs = [t for t in tr if t.Type() != pcbnew.PCB_VIA_T]
geo = {id(t): [(f(t.GetStart().x), f(t.GetStart().y)), (f(t.GetEnd().x), f(t.GetEnd().y))] for t in segs}
pads = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        r = p.GetBoundingBox(); pads.append((p.GetNetname(), (f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom())), p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu), p.GetDrillSize().x > 0))
def ok(t, a, c):
    n, L, hw = t.GetNetname(), t.GetLayer(), f(t.GetWidth()) / 2
    for t2 in segs:
        if t2 is t or t2.GetNetname() == n or t2.GetLayer() != L: continue
        a2, c2 = geo[id(t2)]
        if ss(a, c, a2, c2) < hw + f(t2.GetWidth()) / 2 + cl(n, t2.GetNetname()): return False
    for (vn, x, y, r) in vias:
        if vn != n and segd(x, y, a, c) < hw + r + cl(n, vn): return False
    for (pn, r, onF, onB, tht) in pads:
        if pn == n or not (tht or (onF and L == pcbnew.F_Cu) or (onB and L == pcbnew.B_Cu)): continue
        if seg_rect(a, c, r) < hw + cl(n, pn): return False
    return True
moved = kept = 0
for (vn, vx, vy, vr) in vias:
    ends = []      # (track, index 0/1) whose end lies inside this via, off centre
    for t in segs:
        if t.GetNetname() != vn: continue
        for k in (0, 1):
            x, y = geo[id(t)][k]; d = math.hypot(x - vx, y - vy)
            if 0.0005 < d < vr: ends.append((t, k))
    if not ends: continue
    pts = {(round(geo[id(t)][k][0], 4), round(geo[id(t)][k][1], 4)) for t, k in ends}
    group = [(t, k) for t in segs if t.GetNetname() == vn for k in (0, 1) if (round(geo[id(t)][k][0], 4), round(geo[id(t)][k][1], 4)) in pts]
    new = {}
    for t, k in group:
        g = list(new.get(id(t), geo[id(t)])); g[k] = (vx, vy); new[id(t)] = g
    if all(ok(t, *new[id(t)]) for t, k in group):
        for t, k in group:
            (t.SetStart if k == 0 else t.SetEnd)(pcbnew.VECTOR2I_MM(vx, vy)); geo[id(t)] = new[id(t)]
        moved += len(group)
    else: kept += len(group)
zero = [t for t in segs if t.GetStart() == t.GetEnd()]          # a segment snapped down to nothing (DRC then calls it "crossing")
for t in zero: b.Remove(t)
if moved or zero: pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)      # pours follow the moved ends
print("track ends moved onto via centres:", moved, "| left (would break a clearance):", kept, "| zero-length segments removed:", len(zero))
