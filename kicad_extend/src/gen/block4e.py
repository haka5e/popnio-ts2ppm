# -*- coding: utf-8 -*-
"""gen/block12v.json = the 12 V buck + 12 V cut-off block of the main pcb as it is laid out and routed there (KiCad python).

  "C:/Program Files/KiCad/10.0/bin/python.exe" gen/block4e.py        (reads ../kicad4m/ts2ppm-r4-main.kicad_pcb)

The extend pcb carries this block twice (rail A, rail B). Instead of laying it out again, the block is lifted from the main pcb, where
it went through six review rounds: every footprint of the block (place, side, angle), every track and via of the nets that live
entirely inside it, the +24V and GND copper at its pads, the two copper pours at the cut-off switch and the keep-out under the inductor.
Everything is stored relative to U_BK1. gen/gen_pcb4e.py puts it down twice (once turned by 180 degrees) with the nets renamed.
The json is kept in git: the extend board builds from it even if the main pcb changes later (then decide, and run this again).
"""
import os, sys, json, math, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import model4e
SRC = os.path.join(os.path.dirname(ROOT), "kicad4m", "ts2ppm-r4-main.kicad_pcb")
REGION = (54.5, 52.5, 112.0, 82.0)                      # main pcb mm: the block, with the three fuses right of the switch
SLOT_REFS = ("F3", "F2", "F6")                          # their pad 1 = +12V_P: here the terminal PTCs go
f = lambda v: v / 1e6
b = pcbnew.LoadBoard(SRC)
fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
refs = list(model4e.BUCK) + list(model4e.OVP) + ["TP1"]
O = fps["U_BK1"].GetPosition(); ox, oy = f(O.x), f(O.y)
def rel(x, y): return [round(x - ox, 4), round(y - oy, 4)]
def inr(x, y): return REGION[0] <= x <= REGION[2] and REGION[1] <= y <= REGION[3]
LN = {pcbnew.F_Cu: "F", pcbnew.B_Cu: "B", pcbnew.In1_Cu: "I1", pcbnew.In2_Cu: "I2"}
out = {"origin": [ox, oy], "parts": {}, "tracks": [], "vias": [], "zones": [], "keepouts": [], "slots": [], "padclr": {}}
pads = []                                               # (net, bbox) of every block pad
for r in refs:
    fp = fps[r]; p = fp.GetPosition()
    out["parts"][r] = {"at": rel(f(p.x), f(p.y)), "rot": fp.GetOrientationDegrees(), "side": "B" if fp.IsFlipped() else "F", "fp": fp.GetFPIDAsString(),
                       "pads": {q.GetNumber(): rel(f(q.GetPosition().x), f(q.GetPosition().y)) + [q.GetNetname()] for q in fp.Pads() if q.GetNumber()}}
    for q in fp.Pads():
        bb = q.GetBoundingBox(); pads.append((q.GetNetname(), (f(bb.GetLeft()), f(bb.GetTop()), f(bb.GetRight()), f(bb.GetBottom()))))
        if q.GetLocalClearance() is not None and q.GetNumber():
            try: c = q.GetLocalClearance().value() if hasattr(q.GetLocalClearance(), "value") else q.GetLocalClearance()
            except Exception: c = None
            if c: out["padclr"].setdefault(r, {})[q.GetNumber()] = round(f(c), 3)
for r in SLOT_REFS:
    q = [q for q in fps[r].Pads() if q.GetNumber() == "1"][0]; assert q.GetNetname() == "/+12V_P", r
    out["slots"].append({"main": r, "pad1": rel(f(q.GetPosition().x), f(q.GetPosition().y))})
    bb = q.GetBoundingBox(); pads.append(("/+12V_P", (f(bb.GetLeft()), f(bb.GetTop()), f(bb.GetRight()), f(bb.GetBottom()))))
# nets that live entirely in the block (every pad of the net is a block pad or a slot pad)
blocknets = {n for n, _ in pads if n}
own = set()
for n in blocknets:
    allpads = [(fp.GetReference(), q.GetNumber()) for fp in b.GetFootprints() for q in fp.Pads() if q.GetNetname() == n]
    if all(r in refs or (r in SLOT_REFS and num == "1") for r, num in allpads): own.add(n)
shared = blocknets - own
print("own nets:", sorted(own)); print("shared nets (copper at the block only):", sorted(shared))
assert shared == {"/GND", "/+24V"}, shared
def dist_pad(x, y, bb): return math.hypot(max(bb[0] - x, 0, x - bb[2]), max(bb[1] - y, 0, y - bb[3]))
def near(x, y, net, d): return any(n == net and dist_pad(x, y, bb) <= d for n, bb in pads)
trk = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]; via = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
def T(t): return {"net": t.GetNetname(), "layer": LN[t.GetLayer()], "w": round(f(t.GetWidth()), 4), "a": rel(f(t.GetStart().x), f(t.GetStart().y)), "b": rel(f(t.GetEnd().x), f(t.GetEnd().y))}
def V(t): return {"net": t.GetNetname(), "at": rel(f(t.GetPosition().x), f(t.GetPosition().y)), "d": round(f(t.GetWidth(pcbnew.F_Cu)), 3), "drill": round(f(t.GetDrill()), 3)}
for t in trk:
    if t.GetNetname() in own: out["tracks"].append(T(t))
for t in via:
    if t.GetNetname() in own: out["vias"].append(V(t))
# shared nets: the connected copper that starts at a block pad and stays inside the region
for net in sorted(shared):
    segs = [t for t in trk if t.GetNetname() == net and inr(f(t.GetStart().x), f(t.GetStart().y)) and inr(f(t.GetEnd().x), f(t.GetEnd().y))]
    vs = [t for t in via if t.GetNetname() == net and inr(f(t.GetPosition().x), f(t.GetPosition().y))]
    key = lambda x, y: (round(x, 3), round(y, 3))
    keepv = {id(v) for v in vs if near(f(v.GetPosition().x), f(v.GetPosition().y), net, 3.0)}       # thermal vias, via bundles at the pads
    live = {key(f(v.GetPosition().x), f(v.GetPosition().y)) for v in vs if id(v) in keepv}
    keep = set(); grew = True
    def ends(t): return [(f(t.GetStart().x), f(t.GetStart().y)), (f(t.GetEnd().x), f(t.GetEnd().y))]
    while grew:
        grew = False
        for t in segs:
            if id(t) in keep: continue
            e = ends(t)
            if any(near(x, y, net, 0.05) or key(x, y) in live for x, y in e):
                keep.add(id(t)); grew = True
                for x, y in e: live.add(key(x, y))
        for v in vs:
            if id(v) not in keepv and key(f(v.GetPosition().x), f(v.GetPosition().y)) in live: keepv.add(id(v)); grew = True
    out["tracks"] += [T(t) for t in segs if id(t) in keep]; out["vias"] += [V(v) for v in vs if id(v) in keepv]
    print(net, "tracks", len(keep), "of", len(segs), "| vias", len(keepv), "of", len(vs))
for z in b.Zones():
    nm = z.GetZoneName(); o = z.Outline(); pts = [rel(f(o.CVertex(i).x), f(o.CVertex(i).y)) for i in range(o.TotalVertices())]
    if nm.startswith("heat_Q_OVP3"): out["zones"].append({"name": nm, "net": z.GetNetname(), "layer": LN[z.GetLayer()], "pts": pts})
    if nm == "keep_L1_B": out["keepouts"].append({"name": nm, "layer": "B", "pts": pts})
assert len(out["zones"]) == 2 and len(out["keepouts"]) == 1
xs = [p["at"][0] for p in out["parts"].values()]; ys = [p["at"][1] for p in out["parts"].values()]
print("parts", len(out["parts"]), "tracks", len(out["tracks"]), "vias", len(out["vias"]), "| part centres x %.1f..%.1f y %.1f..%.1f rel U_BK1" % (min(xs), max(xs), min(ys), max(ys)))
json.dump(out, open(os.path.join(HERE, "block12v.json"), "w"), indent=0)
print("wrote gen/block12v.json")
