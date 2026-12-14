# -*- coding: utf-8 -*-
"""extra vias next to every power via (KiCad python).   powervia4m.py board.kicad_pcb
11-20 round 4 (layout review): the router changes layer on a power net through one 1.0 / 0.5 mm via (~2 A) while the line carries
up to ~6 A. Next to each such via up to NEED-1 more vias of the same size go in, 1.3 mm away (0.8 mm between the holes), each tied to the
first one by a short track on F and on B as wide as the line on that layer. A spot is used only when the new via and both ties keep
0.31 mm to every other net on F / B (tracks, vias, pads), 0.5 mm between holes, 0.8 mm to the edge and stay out of the rule areas.
What stays short of NEED is listed."""
import os, sys, math, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "kicad2", "gen")); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "kicad4", "gen"))
import model4m
# vias per layer change: one 0.5 mm via ~2 A
NEED = {"+24V_RAW": 3, "+24V_F": 3, "+24V": 4, "+24V_JK": 3, "+24V_JF": 3, "+24V_LB": 3, "+24V_BUS": 3, "+12V": 4, "+12V_P": 4,
        "+12V_CAB": 3, "+12V_OUT": 2, "BK1_SW": 3, "+5V": 2, "+5V_PRE": 2, "+5V_M10": 2}
NEED = {"/" + k: v for k, v in NEED.items()}
CL, HOLE, EDGE, D, DR, STEP = 0.31, 0.5, 0.8, 1.0, 0.5, 1.3
f = lambda v: v / 1e6
def segd(px, py, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]; L = dx * dx + dy * dy; t = 0 if L == 0 else max(0, min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / L))
    return math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)
def ss(a, c, p, q):
    def cr(o, u, v): return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    if cr(a, c, p) * cr(a, c, q) < 0 and cr(p, q, a) * cr(p, q, c) < 0: return 0.0
    return min(segd(a[0], a[1], p, q), segd(c[0], c[1], p, q), segd(p[0], p[1], a, c), segd(q[0], q[1], a, c))
def seg_rect(a, c, r):
    n = max(2, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.05))
    return min(math.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3])) for x, y in ((a[0] + (c[0] - a[0]) * i / n, a[1] + (c[1] - a[1]) * i / n) for i in range(n + 1)))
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
def in_keep(x, y, r, L=None):
    return any((L is None or ls.Contains(L)) and ol.Collide(pcbnew.VECTOR2I_MM(x, y), pcbnew.FromMM(r)) for ls, ol in keep)
def track_ok(n, L, a, c, w):
    for (n2, L2, a2, c2, w2) in segs:
        if n2 != n and L2 == L and ss(a, c, a2, c2) < w / 2 + w2 / 2 + CL: return False
    for (n2, x, y, r, dr) in vias:
        if n2 != n and segd(x, y, a, c) < w / 2 + r + CL: return False
    for (n2, r, onF, onB, hole, pc) in pads:
        if n2 == n or not (hole or (onF and L == pcbnew.F_Cu) or (onB and L == pcbnew.B_Cu)): continue
        if seg_rect(a, c, r) < w / 2 + CL: return False
    nn = max(2, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.2))
    return not any(in_keep(a[0] + (c[0] - a[0]) * i / nn, a[1] + (c[1] - a[1]) * i / nn, w / 2, L) for i in range(nn + 1))
def via_ok(n, x, y):
    if min(x, y, BW - x, BH - y) < D / 2 + EDGE or in_keep(x, y, D / 2): return False
    for (n2, x2, y2, r, dr) in vias:
        if math.hypot(x - x2, y - y2) < DR / 2 + dr + HOLE: return False                  # hole to hole, any net
        if n2 != n and math.hypot(x - x2, y - y2) < D / 2 + r + CL: return False
    for (n2, L2, a2, c2, w2) in segs:
        if n2 != n and segd(x, y, a2, c2) < D / 2 + w2 / 2 + CL: return False          # every layer: a via goes through all four
    for (n2, r, onF, onB, hole, pc) in pads:
        if hole and math.hypot(x - pc[0], y - pc[1]) < DR / 2 + hole + HOLE: return False
        if n2 != n and (onF or onB or hole) and seg_rect((x, y), (x, y), r) < D / 2 + CL: return False
        if seg_rect((x, y), (x, y), r) < D / 2 + 0.1: return False          # 11-20 round 5: no via in any pad, own net too
    return True
added, short = 0, {}
group = {}                                   # vias of one net closer than 2 mm count as one layer change (hand clusters)
for v in vias:
    if v[0] in NEED: group.setdefault(v[0], []).append(v)
for n, vs in group.items():
    done = set()
    for v in vs:
        if id(v) in done: continue
        cluster = [u for u in vs if math.hypot(u[1] - v[1], u[2] - v[2]) < 2.0]; done.update(id(u) for u in cluster)
        have = len(cluster)
        if have >= NEED[n]: continue
        x0, y0 = v[1], v[2]
        wl = {}                              # line width on each layer at this via
        for (n2, L2, a2, c2, w2) in segs:
            if n2 == n and (math.hypot(a2[0] - x0, a2[1] - y0) < v[3] or math.hypot(c2[0] - x0, c2[1] - y0) < v[3]): wl[L2] = max(wl.get(L2, 0), w2)
        if len(wl) < 2: continue            # not a layer change (a via that only touches one layer)
        for k in range(16):
            if have >= NEED[n]: break
            ang = k * math.pi / 8; x, y = round(x0 + STEP * math.cos(ang), 3), round(y0 + STEP * math.sin(ang), 3)
            ties = [(L, min(max(wl.get(L, 1.0), 0.8), D)) for L in (pcbnew.F_Cu, pcbnew.B_Cu)]
            if not via_ok(n, x, y) or not all(track_ok(n, L, (x0, y0), (x, y), w) for L, w in ties): continue
            nv = pcbnew.PCB_VIA(b); nv.SetPosition(pcbnew.VECTOR2I_MM(x, y)); nv.SetWidth(pcbnew.FromMM(D)); nv.SetDrill(pcbnew.FromMM(DR))
            nv.SetNet(b.FindNet(n)); b.Add(nv); vias.append((n, x, y, D / 2, DR / 2))
            for L, w in ties:
                t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I_MM(x0, y0)); t.SetEnd(pcbnew.VECTOR2I_MM(x, y)); t.SetWidth(pcbnew.FromMM(w))
                t.SetLayer(L); t.SetNet(b.FindNet(n)); b.Add(t); segs.append((n, L, (x0, y0), (x, y), w))
            have += 1; added += 1
        if have < NEED[n]: short.setdefault(n, []).append("(%.1f, %.1f) %d/%d" % (x0, y0, have, NEED[n]))
if added: pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)
print("power vias added:", added, "| layer changes still short of their count:", sum(len(v) for v in short.values()))
for n, l in short.items(): print("   %-10s %s" % (n, "  ".join(l)))
