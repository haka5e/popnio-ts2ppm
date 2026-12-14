# -*- coding: utf-8 -*-
"""+3V3 supply path check (KiCad python).   p33_4m.py [board]
The In1 +3V3 fill is cut into pieces by inner-layer tracks. For each consumer pin: the widest "bottleneck" on the way from the
regulator output (U_LDO1 pin 5), counting plane pieces, vias, pads and only the tracks at least that wide."""
import sys, os, math, pcbnew
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
b = pcbnew.LoadBoard(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "ts2ppm-r4-main.kicad_pcb")); N = "/+3V3"
def f(v): return v / 1e6
def segd(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))
z = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == N and z.IsOnLayer(pcbnew.In1_Cu)][0]; ps = z.GetFilledPolysList(pcbnew.In1_Cu)
def piece(x, y):
    for i in range(ps.OutlineCount()):
        if ps.Contains(pcbnew.VECTOR2I_MM(x, y), i, pcbnew.FromMM(0.35)): return i
    return None
pads = []; segs = []; vias = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetNetname() == N:
            r = p.GetBoundingBox(); pads.append((fp.GetReference() + "." + p.GetNumber(), (f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom())), p.GetDrillSize().x > 0, p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu), (f(p.GetPosition().x), f(p.GetPosition().y))))
for t in b.GetTracks():
    if t.GetNetname() != N: continue
    if t.Type() == pcbnew.PCB_VIA_T: vias.append((f(t.GetPosition().x), f(t.GetPosition().y), f(t.GetWidth(pcbnew.F_Cu)) / 2))
    else: segs.append(((f(t.GetStart().x), f(t.GetStart().y)), (f(t.GetEnd().x), f(t.GetEnd().y)), f(t.GetWidth()), t.GetLayer()))
def comps(wmin):
    par = {}
    def find(x):
        par.setdefault(x, x)
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    def uni(a, c): par[find(a)] = find(c)
    S = [(i, s) for i, s in enumerate(segs) if s[2] >= wmin - 1e-6]
    for j, v in enumerate(vias):
        pc = piece(v[0], v[1])
        if pc is not None: uni(("v", j), ("pc", pc))
        for (k, bb, tht, onF, onB, c) in pads:
            if bb[0] <= v[0] <= bb[2] and bb[1] <= v[1] <= bb[3]: uni(("v", j), ("p", k))
    for (k, bb, tht, onF, onB, c) in pads:
        if tht:
            pc = piece(c[0], c[1])
            if pc is not None: uni(("p", k), ("pc", pc))
    for i, (a, c, w, L) in S:
        for (k, bb, tht, onF, onB, pc_) in pads:
            if (tht or (onF and L == pcbnew.F_Cu) or (onB and L == pcbnew.B_Cu)) and any(bb[0] - 0.02 <= q[0] <= bb[2] + 0.02 and bb[1] - 0.02 <= q[1] <= bb[3] + 0.02 for q in (a, c)): uni(("s", i), ("p", k))
        for j, v in enumerate(vias):
            if segd(v[0], v[1], a[0], a[1], c[0], c[1]) < v[2] + 0.01: uni(("s", i), ("v", j))
        for i2, (a2, c2, w2, L2) in S:
            if i2 > i and L2 == L and min(segd(a[0], a[1], a2[0], a2[1], c2[0], c2[1]), segd(c[0], c[1], a2[0], a2[1], c2[0], c2[1]), segd(a2[0], a2[1], a[0], a[1], c[0], c[1]), segd(c2[0], c2[1], a[0], a[1], c[0], c[1])) < 0.03: uni(("s", i), ("s", i2))
    return find
src = "U_LDO1.5"; res = {}
for w in (1.0, 0.5, 0.4, 0.3, 0.25, 0.2, 0.15):
    find = comps(w); r = find(("p", src))
    for (k, *_) in pads:
        if k not in res and find(("p", k)) == r: res[k] = w
print("plane pieces:", ps.OutlineCount())
by = {}
for (k, *_) in pads: by.setdefault(res.get(k, 0), []).append(k)
for w in sorted(by, reverse=True): print("  reached from the regulator through tracks >= %.2f mm: %d pads  %s" % (w, len(by[w]), " ".join(sorted(by[w])[:40])))
# ties between the plane pieces: every piece of track copper (tracks + vias + pads, no plane) that reaches two or more pieces
par = {}
def find(x):
    par.setdefault(x, x)
    while par[x] != x: par[x] = par[par[x]]; x = par[x]
    return x
def uni(a, c): par[find(a)] = find(c)
for j, v in enumerate(vias):
    for (k, bb, tht, onF, onB, c) in pads:
        if bb[0] <= v[0] <= bb[2] and bb[1] <= v[1] <= bb[3]: uni(("v", j), ("p", k))
for i, (a, c, w, L) in enumerate(segs):
    for (k, bb, tht, onF, onB, pc_) in pads:
        if (tht or (onF and L == pcbnew.F_Cu) or (onB and L == pcbnew.B_Cu)) and any(bb[0] - 0.02 <= q[0] <= bb[2] + 0.02 and bb[1] - 0.02 <= q[1] <= bb[3] + 0.02 for q in (a, c)): uni(("s", i), ("p", k))
    for j, v in enumerate(vias):
        if segd(v[0], v[1], a[0], a[1], c[0], c[1]) < v[2] + 0.01: uni(("s", i), ("v", j))
    for i2, (a2, c2, w2, L2) in enumerate(segs):
        if i2 > i and L2 == L and min(segd(a[0], a[1], a2[0], a2[1], c2[0], c2[1]), segd(c[0], c[1], a2[0], a2[1], c2[0], c2[1]), segd(a2[0], a2[1], a[0], a[1], c[0], c[1]), segd(c2[0], c2[1], a[0], a[1], c[0], c[1])) < 0.03: uni(("s", i), ("s", i2))
grp = {}
for j, v in enumerate(vias):
    pc = piece(v[0], v[1])
    if pc is not None: grp.setdefault(find(("v", j)), {"pc": set(), "w": []})["pc"].add(pc)
for (k, bb, tht, onF, onB, c) in pads:
    if tht and piece(c[0], c[1]) is not None: grp.setdefault(find(("p", k)), {"pc": set(), "w": []})["pc"].add(piece(c[0], c[1]))
for i, s in enumerate(segs):
    r = find(("s", i))
    if r in grp: grp[r]["w"].append(s[2])
area = [round(abs(ps.Outline(i).Area()) / 1e12) for i in range(ps.OutlineCount())]
print("piece areas mm2:", {i: a for i, a in enumerate(area)})
for r, g in grp.items():
    if len(g["pc"]) > 1: print("  tie between pieces", sorted(g["pc"]), "| narrowest track in it %.2f mm" % (min(g["w"]) if g["w"] else 0), "| widest %.2f" % (max(g["w"]) if g["w"] else 0))
