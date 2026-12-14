# -*- coding: utf-8 -*-
"""geometry + open connections of any board of this project -> geom.json for gen/router4m.py (KiCad python).
  geom4m.py board.kicad_pcb out.json
Same code as the last part of gen/derive4m.py: every net is split into its connected pieces as the copper stands, each piece
that is not the biggest becomes one job. Used to finish what Freerouting left open.
"""
import sys, os, math, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REPO = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(REPO, "kicad2", "gen")); sys.path.insert(0, os.path.join(REPO, "kicad4", "gen")); sys.path.insert(0, HERE)
import pcbnew, model4m
def f(v): return v / 1e6
LN = {pcbnew.F_Cu: "F", pcbnew.B_Cu: "B", pcbnew.In1_Cu: "In1", pcbnew.In2_Cu: "In2"}
HOLE_XY, KEEP_F, KEEP_B, KEEP_IN = model4m.HOLE_XY, model4m.KEEP_F, model4m.KEEP_B, model4m.KEEP_IN
b = pcbnew.LoadBoard(sys.argv[1]); OUTJ = sys.argv[2]
fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
def bbox_mm(r): return [f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom())]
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
# ---------------------------------------------------------------- 4. geometry + jobs for the router
# connectivity of every net as the copper stands now: the component with the most pads is the base, every other component that
# has pads becomes one job (join one of its pads to the base). +3V3: vias and THT pins sit on the In1 plane = base.
PLANE = {"/+3V3"}
# pieces of the In1 +3V3 fill: a via or through-hole pin is tied to the piece it stands in ; only the biggest piece is "the plane"
_pz = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "/+3V3" and z.IsOnLayer(pcbnew.In1_Cu)]
_pp = _pz[0].GetFilledPolysList(pcbnew.In1_Cu) if _pz else None
_big = max(range(_pp.OutlineCount()), key=lambda i: abs(_pp.Outline(i).Area())) if _pp and _pp.OutlineCount() else -1
def plane_node(x, y):
    if _pp is None or not _pp.OutlineCount(): return "plane"        # not filled (stage board): one plane assumed
    for i in range(_pp.OutlineCount()):
        if _pp.Contains(pcbnew.VECTOR2I_MM(x, y), i, pcbnew.FromMM(0.35)): return "plane" if i == _big else "piece%d" % i
    return None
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
        if n in PLANE and tht:
            pn_ = plane_node((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
            if pn_: uf.union(("p", k), pn_)
    for (i, pos, d) in it["vias"]:
        uf.find(("t", i))
        if n in PLANE:
            pn_ = plane_node(pos[0], pos[1])
            if pn_: uf.union(("t", i), pn_)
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
floating = []        # nothing is removed here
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
# 11-20 round 4: rule areas (inductor keep-outs, the neck) block the finishing router too: a rectangle = a path along its long axis
for z in b.Zones():
    if not (z.GetIsRuleArea() and z.GetDoNotAllowTracks()): continue
    r_ = z.Outline().BBox(); x0, y0, x1, y1 = f(r_.GetLeft()), f(r_.GetTop()), f(r_.GetRight()), f(r_.GetBottom()); w_, h_ = x1 - x0, y1 - y0
    seg = (x0 + h_ / 2, (y0 + y1) / 2, x1 - h_ / 2, (y0 + y1) / 2, h_ / 2) if w_ >= h_ else ((x0 + x1) / 2, y0 + w_ / 2, (x0 + x1) / 2, y1 - w_ / 2, w_ / 2)
    kinds = [k for k, L in (("tF", pcbnew.F_Cu), ("tB", pcbnew.B_Cu)) if z.IsOnLayer(L)] + (["v"] if z.GetDoNotAllowVias() else [])
    for k in kinds: out["block"].append({"kind": k, "x1": seg[0], "y1": seg[1], "x2": seg[2], "y2": seg[3], "r": seg[4]})
json.dump(out, open(OUTJ, "w"))
for n in sorted(jobs): print("  join", n, [j["pad"] for j in jobs[n]])
