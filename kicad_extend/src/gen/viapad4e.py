# -*- coding: utf-8 -*-
"""no via in or at an SMD pad (KiCad python, after all via-adding steps).   viapad4e.py board.kicad_pcb [--check]
A tented via is only covered where solder mask is: inside a pad's mask opening its hole is open under the paste and can draw the
solder off a small part (11-22 order-file review: four GND vias sat in 0603 pads). Every via whose copper comes within GAP of an SMD
pad of its own net is moved straight away from the pad to the nearest spot that keeps GAP to every SMD pad, the usual clearances to
other nets, 0.5 mm between holes, lies in the same net's pour on the pad's side and outside the rule areas ; a short tie track joins
the new spot to the pad. A via that cannot be moved is listed. Not touched: the thermal vias in the exposed pads of the buck ICs
(the footprint is made for them) and vias at through-hole pads.
--check only counts (exit 1 if any is left) - used by gen/check4e.py's twin step in the build."""
import os, sys, math, pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model4e as M
GAP = 0.10
EP_OK = ("U_BKA1", "U_BKB1")
f = lambda v: v / 1e6; mm = pcbnew.VECTOR2I_MM; FM = pcbnew.FromMM
b = pcbnew.LoadBoard(sys.argv[1]); CHECK = "--check" in sys.argv
PW = {"/" + n for n in M.NETS_MAIN}
def rd(px, py, r): return math.hypot(max(r[0] - px, 0, px - r[2]), max(r[1] - py, 0, py - r[3]))
def segd(px, py, a, c):
    dx, dy = c[0] - a[0], c[1] - a[1]; L = dx * dx + dy * dy; t = 0 if L == 0 else max(0, min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / L))
    return math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)
smd = []; allpads = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        r = p.GetBoundingBox(); bb = (f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom()))
        lay = "B" if p.IsOnLayer(pcbnew.B_Cu) else "F"
        if p.GetDrillSize().x == 0 and (p.IsOnLayer(pcbnew.F_Cu) or p.IsOnLayer(pcbnew.B_Cu)): smd.append((fp.GetReference(), p.GetNumber(), p.GetNetname(), bb, lay, (f(p.GetPosition().x), f(p.GetPosition().y))))
        allpads.append((p.GetNetname(), bb, p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu), p.GetDrillSize().x > 0))
tr = list(b.GetTracks())
vias = [t for t in tr if t.Type() == pcbnew.PCB_VIA_T]
segs = [(t.GetNetname(), t.GetLayer(), (f(t.GetStart().x), f(t.GetStart().y)), (f(t.GetEnd().x), f(t.GetEnd().y)), f(t.GetWidth()) / 2) for t in tr if t.Type() != pcbnew.PCB_VIA_T]
keep = [z.Outline() for z in b.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
zones = {(z.GetNetname(), l): z for z in b.Zones() if not z.GetIsRuleArea() for l in (pcbnew.F_Cu, pcbnew.B_Cu) if z.IsOnLayer(l) and z.GetAssignedPriority() == 0}
def offenders():
    out = []
    for v in vias:
        x, y, rv = f(v.GetPosition().x), f(v.GetPosition().y), f(v.GetWidth(pcbnew.F_Cu)) / 2
        for (ref, num, n, bb, lay, pc) in smd:
            if ref in EP_OK or n != v.GetNetname(): continue          # another net's pad: that distance is DRC's business (0.15 mm or more)
            if rd(x, y, bb) < rv + GAP - 1e-6: out.append((v, ref, num, n, bb, lay, pc)); break
    return out
def free(x, y, rv, net, me):
    if x < 1.0 or y < 1.0 or x > M.BOARD_W - 1.0 or y > M.BOARD_H - 1.0: return False
    if any(o.Collide(mm(x, y), FM(rv + 0.2)) for o in keep): return False
    if any(math.hypot(x - hx, y - hy) < M.KEEP_B[h] + rv for h, (hx, hy) in M.HOLE_XY.items()): return False
    for (ref, num, n, bb, lay, pc) in smd:
        if rd(x, y, bb) < rv + (GAP if n == net else (0.32 if n in PW else 0.2)): return False
    for (n, bb, onF, onB, hole) in allpads:
        if hole and rd(x, y, bb) < rv + (0.25 if n == net else 0.32): return False
    for (n, lay, a, c, hw) in segs:
        if n != net and segd(x, y, a, c) < rv + hw + (0.32 if n in PW else 0.2): return False
    for o in vias:
        if o is me: continue
        d = math.hypot(x - f(o.GetPosition().x), y - f(o.GetPosition().y))
        if d < 0.3 + f(o.GetDrill()) / 2 + 0.5 - 0.15 or (o.GetNetname() != net and d < rv + f(o.GetWidth(pcbnew.F_Cu)) / 2 + 0.2): return False
    return True
bad = offenders()
if CHECK:
    for (v, ref, num, n, bb, lay, pc) in bad: print("  via of %s at (%.2f, %.2f) in / at pad %s.%s" % (v.GetNetname(), f(v.GetPosition().x), f(v.GetPosition().y), ref, num))
    print("vias in or within %.2f mm of an SMD pad (buck exposed pads apart):" % GAP, len(bad)); sys.exit(1 if bad else 0)
moved, left, stuck, gone = [], [], [], []
for (v, ref, num, n, bb, lay, pc) in bad:
    x0, y0, rv, net = f(v.GetPosition().x), f(v.GetPosition().y), f(v.GetWidth(pcbnew.F_Cu)) / 2, v.GetNetname()
    if net != n: left.append("%s.%s: via of another net (%s)" % (ref, num, net)); continue
    L = pcbnew.B_Cu if lay == "B" else pcbnew.F_Cu; z = zones.get((net, L)); best = None
    for d in [k * 0.1 for k in range(3, 26)]:
        for k in range(24):
            an = k * math.pi / 12; x, y = x0 + d * math.cos(an), y0 + d * math.sin(an)
            if not free(x, y, rv, net, v): continue
            # the tie from the new spot to the pad centre must not pass another net (sampled) ; the pour of the net is there too if any
            ok = True
            for i in range(0, 21):
                tx, ty = x + (pc[0] - x) * i / 20, y + (pc[1] - y) * i / 20
                if any(nn != net and la == lay and rd(tx, ty, bb2) < 0.15 + 0.2 for (_r, _n, nn, bb2, la, _pc) in smd): ok = False; break
                if any(nn != net and la_ == L and segd(tx, ty, a, c) < hw + 0.15 + 0.2 for (nn, la_, a, c, hw) in segs): ok = False; break
            if ok: best = (x, y); break
        if best: break
    if not best: stuck.append((v, ref, num, x0, y0)); continue
    v.SetPosition(mm(*best))
    for t in tr:                                   # track ends that sat on the via move with it (on every layer)
        if t.Type() == pcbnew.PCB_VIA_T or t.GetNetname() != net: continue
        if math.hypot(f(t.GetStart().x) - x0, f(t.GetStart().y) - y0) < 0.005: t.SetStart(mm(*best))
        if math.hypot(f(t.GetEnd().x) - x0, f(t.GetEnd().y) - y0) < 0.005: t.SetEnd(mm(*best))
    t = pcbnew.PCB_TRACK(b); t.SetStart(mm(*best)); t.SetEnd(mm(*pc)); t.SetWidth(FM(0.3 if net == "/GND" else 0.2)); t.SetLayer(L); t.SetNet(v.GetNet()); b.Add(t)
    segs.append((net, L, best, pc, 0.15)); moved.append("%s.%s (%.2f, %.2f) -> (%.2f, %.2f)" % (ref, num, x0, y0, best[0], best[1]))
def unconnected():
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.BuildConnectivity(); return b.GetConnectivity().GetUnconnectedCount(False)
if moved or stuck:
    u0 = unconnected()
    for (v, ref, num, x0, y0) in stuck:            # no room to move it: is it needed at all? Taken out, kept out only if nothing opens
        net = v.GetNet(); b.Remove(v)
        if unconnected() > u0:
            w = pcbnew.PCB_VIA(b); w.SetPosition(mm(x0, y0)); w.SetViaType(pcbnew.VIATYPE_THROUGH); w.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            w.SetWidth(pcbnew.F_Cu, FM(0.6)); w.SetDrill(FM(0.3)); w.SetNet(net); b.Add(w)
            left.append("%s.%s: its via at (%.2f, %.2f) can neither move nor go" % (ref, num, x0, y0))
        else: gone.append("%s.%s (%.2f, %.2f)" % (ref, num, x0, y0))
    unconnected(); pcbnew.SaveBoard(sys.argv[1], b)
print("vias moved out of SMD pads:", len(moved), moved, "| removed (not needed):", gone, "| left:", left)
