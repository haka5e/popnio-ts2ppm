# -*- coding: utf-8 -*-
"""work/stage1.kicad_pcb + work/tracks.json (gen/router4m.py) -> ts2ppm-r4-main.kicad_pcb : tracks in, zones filled, GND stitching
vias (same rule as kicad4/gen/fill4.py), filled again (KiCad python).

  "C:/Program Files/KiCad/10.0/bin/python.exe" gen/apply4m.py [tracks.json]
"""
import os, sys, json, math, pcbnew
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = [x for x in sys.argv[1:] if not x.startswith("--")]
src = A[1] if len(A) > 1 else os.path.join(ROOT, "work", "stage1.kicad_pcb"); dst = A[2] if len(A) > 2 else os.path.join(ROOT, "ts2ppm-r4-main.kicad_pcb")
tj = A[0] if A else os.path.join(ROOT, "work", "tracks.json")
NOFILL = "--nofill" in sys.argv
d = json.load(open(tj))
if d.get("replace"):          # old copper of the re-routed nets goes first, in a process of its own (gen/strip4m.py)
    import subprocess
    tmp = os.path.join(ROOT, "work", "stripped.kicad_pcb")
    subprocess.run([sys.executable, os.path.join(ROOT, "gen", "strip4m.py"), src, tj, tmp], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); src = tmp
b = pcbnew.LoadBoard(src)
L = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu, "I": pcbnew.In1_Cu}
mm = pcbnew.VECTOR2I_MM
nrm = "-"
n = 0
for t in d["tracks"]:
    s = pcbnew.PCB_TRACK(b); s.SetStart(mm(t["x1"], t["y1"])); s.SetEnd(mm(t["x2"], t["y2"]))
    s.SetWidth(pcbnew.FromMM(t["w"])); s.SetLayer(L[t["layer"]]); s.SetNet(b.FindNet(t["net"])); b.Add(s); n += 1
have = {(round(t.GetPosition().x / 1e6, 2), round(t.GetPosition().y / 1e6, 2)) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T}
nv = 0
for v in d["vias"]:
    k = (round(v["x"], 2), round(v["y"], 2))
    if k in have: continue
    have.add(k)
    s = pcbnew.PCB_VIA(b); s.SetPosition(mm(v["x"], v["y"])); s.SetViaType(pcbnew.VIATYPE_THROUGH); s.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    s.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(v["d"])); s.SetDrill(pcbnew.FromMM(v["drill"])); s.SetNet(b.FindNet(v["net"])); b.Add(s); nv += 1
for z in b.Zones():
    if not z.GetIsRuleArea(): z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
filler = pcbnew.ZONE_FILLER(b)
if not NOFILL: filler.Fill(b.Zones())
new = []
if "--nostitch" not in sys.argv and not NOFILL:
    zf = [z for z in b.Zones() if z.GetNetname() == "/GND" and z.IsOnLayer(pcbnew.F_Cu)][0]
    zb = [z for z in b.Zones() if z.GetNetname() == "/GND" and z.IsOnLayer(pcbnew.B_Cu)][0]
    gnd = zf.GetNet()
    inner = [(t.GetStart().x / 1e6, t.GetStart().y / 1e6, t.GetEnd().x / 1e6, t.GetEnd().y / 1e6, t.GetWidth() / 1e6) for t in b.GetTracks()
             if t.Type() != pcbnew.PCB_VIA_T and t.GetLayer() in (pcbnew.In1_Cu, pcbnew.In2_Cu)]
    vias = [(t.GetPosition().x / 1e6, t.GetPosition().y / 1e6) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    holes = [(p.GetPosition().x / 1e6, p.GetPosition().y / 1e6, max(p.GetDrillSize().x, p.GetDrillSize().y) / 2e6) for fp in b.GetFootprints() for p in fp.Pads() if p.GetDrillSize().x > 0]
    def seg_d(px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1; LL = dx * dx + dy * dy
        t = 0 if LL == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / LL))
        return math.hypot(px - x1 - t * dx, py - y1 - t * dy)
    R = 0.85; ring = [(0, 0)] + [(R * math.cos(a * math.pi / 6), R * math.sin(a * math.pi / 6)) for a in range(12)]
    # 11-20 review: not under a front silk label (a tented via breaks the print) ; the grid covers the whole board (it stopped at 120 x 80)
    labels = [(d.GetBoundingBox().GetLeft() / 1e6 - 0.5, d.GetBoundingBox().GetTop() / 1e6 - 0.5, d.GetBoundingBox().GetRight() / 1e6 + 0.5, d.GetBoundingBox().GetBottom() / 1e6 + 0.5)
              for d in b.GetDrawings() if isinstance(d, pcbnew.PCB_TEXT) and d.GetLayer() == pcbnew.F_SilkS]
    import model4m as _m
    BW, BH = _m.BOARD_W, _m.BOARD_H
    def pour(z, layer, x, y): return all(z.HitTestFilledArea(layer, mm(x + dx, y + dy)) for dx, dy in ring)
    # 11-20 round 4: power copper keeps 0.3 mm (+ margin) to a stitching via, and no via in a rule area (inductor / neck keep-outs)
    _PW = {"/" + n for n in _m.NETS_MAIN}
    pwr = [(t.GetStart().x / 1e6, t.GetStart().y / 1e6, t.GetEnd().x / 1e6, t.GetEnd().y / 1e6, t.GetWidth() / 1e6) for t in b.GetTracks()
           if t.Type() != pcbnew.PCB_VIA_T and t.GetNetname() in _PW]
    pwr += [(t.GetPosition().x / 1e6, t.GetPosition().y / 1e6, t.GetPosition().x / 1e6, t.GetPosition().y / 1e6, t.GetWidth(pcbnew.F_Cu) / 1e6) for t in b.GetTracks()
            if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() in _PW]
    pwrpad = [(p.GetBoundingBox().GetLeft() / 1e6, p.GetBoundingBox().GetTop() / 1e6, p.GetBoundingBox().GetRight() / 1e6, p.GetBoundingBox().GetBottom() / 1e6)
              for fp in b.GetFootprints() for p in fp.Pads() if p.GetNetname() in _PW]
    keepz = [z for z in b.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
    allpad = [(p.GetBoundingBox().GetLeft() / 1e6, p.GetBoundingBox().GetTop() / 1e6, p.GetBoundingBox().GetRight() / 1e6, p.GetBoundingBox().GetBottom() / 1e6)
              for fp in b.GetFootprints() for p in fp.Pads()]
    def clear_of_power(x, y):
        if any(z.Outline().Collide(mm(x, y), pcbnew.FromMM(0.35)) for z in keepz): return False
        # 11-20 round 5: never in a pad (a grid via landed in D_CAT1 / C_24V1 / D_TVS3 / C_12V3 GND pads: solder wicks into the hole)
        if any(math.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3])) < 0.45 for r in allpad): return False
        if any(seg_d(x, y, *s[:4]) < 0.3 + 0.35 + s[4] / 2 for s in pwr): return False
        return all(math.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3])) >= 0.65 for r in pwrpad)
    y = 2.5
    while y < BH - 1:
        x = 2.5
        while x < BW - 1:
            if (pour(zf, pcbnew.F_Cu, x, y) and pour(zb, pcbnew.B_Cu, x, y)
                    and all(seg_d(x, y, *s[:4]) > 1.1 + s[4] / 2 for s in inner) and all(math.hypot(x - vx, y - vy) > 1.5 for vx, vy in vias + new)
                    and all(math.hypot(x - hx, y - hy) > hr + 0.15 + 0.5 for hx, hy, hr in holes)
                    and not any(l[0] < x < l[2] and l[1] < y < l[3] for l in labels) and clear_of_power(x, y)):
                new.append((x, y))
            x += 2.5
        y += 2.5
    for (x, y) in new:
        v = pcbnew.PCB_VIA(b); v.SetPosition(mm(x, y)); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(0.6)); v.SetDrill(pcbnew.FromMM(0.3)); v.SetNet(gnd); b.Add(v)
    filler.Fill(b.Zones())
pcbnew.SaveBoard(dst, b)
print("old tracks of re-routed nets removed", nrm, "| tracks", n, "vias", nv, "GND stitching vias added", len(new), "| unrouted by the router:", len(d.get("unrouted", [])), "| saved", dst)
