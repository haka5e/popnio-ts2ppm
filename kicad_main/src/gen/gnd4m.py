# -*- coding: utf-8 -*-
"""tie every piece of the outer GND pours to the GND plane (In2) (KiCad python).   gnd4m.py board.kicad_pcb [--rounds 3]
A piece of the F.Cu / B.Cu GND fill that holds no GND via and no through-hole GND pin hangs in the air (DRC: "missing connection
between zone and zone"). For each such piece a spot is searched where a 0.6 / 0.3 via fits: inside the piece with clearance, and clear
of every other net on all layers, of other holes, of the board edge and of the screw keep-outs. Pieces without such a spot and GND
pads that touch no fill at all are listed.
"""
import sys, os, math, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "kicad2", "gen")); sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "kicad4", "gen"))
import model4m
brd = sys.argv[1]; ROUNDS = int(sys.argv[sys.argv.index("--rounds") + 1]) if "--rounds" in sys.argv else 3
b = pcbnew.LoadBoard(brd); gnd = b.FindNet("/GND"); mm = pcbnew.VECTOR2I_MM
def f(v): return v / 1e6
def segd(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))
def rect_d(px, py, r):
    dx = max(r[0] - px, 0, px - r[2]); dy = max(r[1] - py, 0, py - r[3]); return math.hypot(dx, dy)
filler = pcbnew.ZONE_FILLER(b); filler.Fill(b.Zones())
VR, CLR = 0.3, 0.16
# 11-20 round 4: power nets (class main, 0.3 mm board rule) are kept 0.32 mm from ; rule areas (inductor / neck keep-outs) get no via
_PW = {"/" + n for n in model4m.NETS_MAIN}
def clr_of(n2, base): return max(base, 0.32) if n2 in _PW else base
def in_rule_area(x, y, r):
    return any(z.GetIsRuleArea() and z.GetDoNotAllowVias() and z.Outline().Collide(pcbnew.VECTOR2I_MM(x, y), pcbnew.FromMM(r)) for z in b.Zones())
total = 0
for rnd in range(ROUNDS):
    zones = {L: [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == "/GND" and z.IsOnLayer(L)][0] for L in (pcbnew.F_Cu, pcbnew.B_Cu)}
    tr = list(b.GetTracks())
    gvia = [(f(t.GetPosition().x), f(t.GetPosition().y)) for t in tr if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "/GND"]
    holes = [(f(t.GetPosition().x), f(t.GetPosition().y), f(t.GetDrill()) / 2) for t in tr if t.Type() == pcbnew.PCB_VIA_T]
    segs = [(f(t.GetStart().x), f(t.GetStart().y), f(t.GetEnd().x), f(t.GetEnd().y), f(t.GetWidth()) / 2, clr_of(t.GetNetname(), CLR)) for t in tr if t.Type() != pcbnew.PCB_VIA_T and t.GetNetname() != "/GND"]
    fvia = [(f(t.GetPosition().x), f(t.GetPosition().y), f(t.GetWidth(pcbnew.F_Cu)) / 2, clr_of(t.GetNetname(), CLR)) for t in tr if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() != "/GND"]
    pads = []; gtht = []
    for fp in b.GetFootprints():
        for p in fp.Pads():
            r = p.GetBoundingBox(); bb = (f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom()))
            if p.GetDrillSize().x > 0:
                holes.append((f(p.GetPosition().x), f(p.GetPosition().y), max(f(p.GetDrillSize().x), f(p.GetDrillSize().y)) / 2))
                if p.GetNetname() == "/GND":       # the pin joins every piece its pad touches: centre + points just outside the pad
                    cx, cy = f(p.GetPosition().x), f(p.GetPosition().y); gtht.append((cx, cy))
                    for k in range(16):
                        an = k * math.pi / 8; gtht.append((cx + ((bb[2] - bb[0]) / 2 + 0.3) * math.cos(an), cy + ((bb[3] - bb[1]) / 2 + 0.3) * math.sin(an)))
            if p.GetNetname() != "/GND": pads.append(bb + (clr_of(p.GetNetname(), CLR),))
    def spot_ok(x, y):
        if x < 1.0 or y < 1.0 or x > model4m.BOARD_W - 1.0 or y > model4m.BOARD_H - 1.0: return False
        if any(math.hypot(x - hx, y - hy) < model4m.KEEP_B[h] + VR + 0.1 for h, (hx, hy) in model4m.HOLE_XY.items()): return False
        if any(math.hypot(x - hx, y - hy) < hr + 0.15 + 0.5 for hx, hy, hr in holes): return False
        if in_rule_area(x, y, VR + 0.05): return False
        if any(rect_d(x, y, bb[:4]) < VR + bb[4] for bb in pads): return False
        if any(math.hypot(x - vx, y - vy) < VR + vr + c_ for vx, vy, vr, c_ in fvia): return False
        return all(segd(x, y, s[0], s[1], s[2], s[3]) >= VR + s[4] + s[5] for s in segs)
    new = []; stuck = []
    for L, z in zones.items():
        ps = z.GetFilledPolysList(L)
        for i in range(ps.OutlineCount()):
            if any(ps.Contains(mm(x, y), i) for x, y in gvia + gtht + new): continue
            bb = ps.Outline(i).BBox(); x0, y0, x1, y1 = f(bb.GetLeft()), f(bb.GetTop()), f(bb.GetRight()), f(bb.GetBottom())
            found = None; y = y0 + 0.3
            while y < y1 and not found:
                x = x0 + 0.3
                while x < x1:
                    if all(ps.Contains(mm(x + dx, y + dy), i) for dx, dy in ((0, 0), (0.42, 0), (-0.42, 0), (0, 0.42), (0, -0.42), (0.3, 0.3), (-0.3, 0.3), (0.3, -0.3), (-0.3, -0.3))) and spot_ok(x, y):
                        found = (round(x, 3), round(y, 3)); break
                    x += 0.2
                y += 0.2
            if found: new.append(found); holes.append((found[0], found[1], 0.15))
            else: stuck.append((b.GetLayerName(L), round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)))
    for (x, y) in new:
        v = pcbnew.PCB_VIA(b); v.SetPosition(mm(x, y)); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(0.6)); v.SetDrill(pcbnew.FromMM(0.3)); v.SetNet(gnd); b.Add(v)
    total += len(new)
    filler.Fill(b.Zones())
    print("round", rnd + 1, ": vias added", len(new), "| pieces without room for a via", len(stuck), stuck[:12])
    if not new: break
pcbnew.SaveBoard(brd, b)
print("GND tie vias added in all:", total)
