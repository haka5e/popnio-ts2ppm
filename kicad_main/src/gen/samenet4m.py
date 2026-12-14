# -*- coding: utf-8 -*-
"""close two same-net slivers on B.Cu that the order-file review found in the gerbers (KiCad python):   samenet4m.py board.kicad_pcb
A gerber carries no nets, so a 0.04 mm slot between two pieces of the same net reads as a spacing error in a fab's DFM check
(JLC multilayer limit 0.09 mm) although KiCad's DRC is silent about it. Each slot is bridged with a short track of its own net:
 1. +3V3: the 0.25 mm track C_IO1.1 -> via (50.45, 51.125) passed 0.036 mm beside the via at (50.453, 50.375)
 2. +24V_RAW: round end of the 2 mm track at (25.618, 80.114), 0.043 mm beside pad F1.1
Run after a full build (build4m.sh re-routes ; the script stops if the copper it expects is not there), then refill + DRC."""
import sys, math, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); MM = pcbnew.FromMM
def has_via(net, x, y):
    return any(t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == net and math.hypot(t.GetPosition().x / 1e6 - x, t.GetPosition().y / 1e6 - y) < 0.01 for t in b.GetTracks())
def has_trk(net, a, e, w):
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T or t.GetLayer() != pcbnew.B_Cu or t.GetNetname() != net or abs(t.GetWidth() / 1e6 - w) > 0.001: continue
        p = [(t.GetStart().x / 1e6, t.GetStart().y / 1e6), (t.GetEnd().x / 1e6, t.GetEnd().y / 1e6)]
        if all(min(math.hypot(q[0] - r[0], q[1] - r[1]) for q in p) < 0.01 for r in (a, e)): return True
    return False
def add(net, a, e, w):
    if has_trk(net, a, e, w): print("  already there:", net, a, e); return
    t = pcbnew.PCB_TRACK(b); t.SetLayer(pcbnew.B_Cu); t.SetNet(b.FindNet(net)); t.SetWidth(MM(w))
    t.SetStart(pcbnew.VECTOR2I(MM(a[0]), MM(a[1]))); t.SetEnd(pcbnew.VECTOR2I(MM(e[0]), MM(e[1]))); b.Add(t); print("  bridge:", net, a, e, w)
assert has_via("/+3V3", 50.453, 50.375) and has_trk("/+3V3", (49.233, 49.55), (50.45, 51.125), 0.25), "+3V3 copper is not where the sliver was"
add("/+3V3", (50.453, 50.375), (50.087, 50.656), 0.25)                      # via centre -> foot of the perpendicular on the track
f1 = [p for p in b.FindFootprintByReference("F1").Pads() if p.GetNumber() == "1"][0]
assert f1.GetNetname() == "/+24V_RAW" and abs(f1.GetPosition().x / 1e6 - 23.6125) < 0.01 and has_trk("/+24V_RAW", (25.6177, 79.6552), (25.6177, 80.1137), 2.0), "+24V_RAW copper is not where the sliver was"
add("/+24V_RAW", (25.6177, 80.1137), (24.4, 80.1137), 1.0)                  # into the pad, across the slot
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b); print("zones refilled, saved")
