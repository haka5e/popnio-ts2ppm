# -*- coding: utf-8 -*-
"""copper around the pads of the parts that get warm (KiCad python, after routing).   heat4m.py board.kicad_pcb
11-20 round 4 (layout review): the input / OR Schottkys pass up to 3-4 A (SS56 at ~0.5 V: 1.5-2 W in an SMA / SMC) on nothing but
their track. Each listed pad gets a pour of its own net on its own layer: the pad grown by GROW mm on every side except the one facing
the other pad of the part (so the two pours of one diode never overlap), priority above the GND pour, solid to the pad, islands removed.
Not on the SW node (D_CAT1 cathode: copper there radiates) and not on D_IN2's cathode (that is the 5 V buck neck, spec)."""
import sys, pcbnew
GROW = 3.0
# 11-20 round 5: cathode side only on the OR diodes - the anode pours joined each diode's heat into its PTC (F1 / F5 pad 2 on the same
# net, 5 mm away), which then trips early ; + both cut-off switches
PADS = [("D_RP1", "1"), ("D_RP2", "1"), ("D_LB1", "1"), ("D_LB2", "1"), ("D_IN2", "2"), ("Q_OVP3", "1"), ("Q_OVP3", "5"), ("Q_OVP1", "2"), ("Q_OVP1", "3")]
f = lambda v: v / 1e6
b = pcbnew.LoadBoard(sys.argv[1]); n = 0
for ref, num in PADS:
    fp = b.FindFootprintByReference(ref)
    if fp is None: print("  no", ref); continue
    pads = [p for p in fp.Pads() if p.GetNumber() == num]
    others = [p for p in fp.Pads() if p.GetNumber() and p.GetNetname() != pads[0].GetNetname()]
    r = pads[0].GetBoundingBox(); x0, y0, x1, y1 = f(r.GetLeft()) - GROW, f(r.GetTop()) - GROW, f(r.GetRight()) + GROW, f(r.GetBottom()) + GROW
    for p in pads[1:]:                               # several pins of one net (SOIC-8): one pour over all of them
        q = p.GetBoundingBox(); x0, y0, x1, y1 = min(x0, f(q.GetLeft()) - GROW), min(y0, f(q.GetTop()) - GROW), max(x1, f(q.GetRight()) + GROW), max(y1, f(q.GetBottom()) + GROW)
    pc = (f(pads[0].GetPosition().x), f(pads[0].GetPosition().y))
    for o in others:                                 # stop at the near edge of every pad of another net of the part
        oc = (f(o.GetPosition().x), f(o.GetPosition().y)); q = o.GetBoundingBox()
        if abs(oc[0] - pc[0]) > abs(oc[1] - pc[1]):
            if oc[0] > pc[0]: x1 = min(x1, f(q.GetLeft()) - 0.5)
            else: x0 = max(x0, f(q.GetRight()) + 0.5)
        else:
            if oc[1] > pc[1]: y1 = min(y1, f(q.GetTop()) - 0.5)
            else: y0 = max(y0, f(q.GetBottom()) + 0.5)
    z = pcbnew.ZONE(b); z.SetLayer(pcbnew.B_Cu if fp.IsFlipped() else pcbnew.F_Cu); z.SetNet(pads[0].GetNet()); z.SetAssignedPriority(5)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL); z.SetLocalClearance(pcbnew.FromMM(0.5)); z.SetMinThickness(pcbnew.FromMM(0.25))      # 11-20 round 5: 0.5 mm (USB lines ran 0.3 mm from the D_RP2 pours)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); z.SetZoneName("heat_%s_%s" % (ref, num))
    o = z.Outline(); o.NewOutline()
    for (x, y) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)): o.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    b.Add(z); n += 1
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)
area = {z.GetZoneName(): round(sum(abs(z.GetFilledPolysList(z.GetLayer()).Outline(i).Area()) for i in range(z.GetFilledPolysList(z.GetLayer()).OutlineCount())) / 1e12, 1) for z in b.Zones() if z.GetZoneName().startswith("heat_")}
print("heat pours:", n, area)
