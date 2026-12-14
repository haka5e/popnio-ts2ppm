# -*- coding: utf-8 -*-
"""work/fresh.kicad_pcb -> work/stage1b.kicad_pcb : a via of its own for every SMD pad of GND and +3V3 (KiCad python).

GND goes to the In2 plane, +3V3 to the In1 plane ; both planes stay whole because no signal is routed on the inner layers. The via
sits just outside the pad, pointing away from the middle of its part when it can, joined by a short stub. It keeps clear of every
pad, via, hole and stub of another net, of the screw keep-outs, of the board edge and of the courtyards of other parts.
Freerouting then sees only stubs and vias for these two nets (gen/fr_prep4m.py gives it no planes).
"""
import os, sys, math, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import model4m, place4m
mm = pcbnew.VECTOR2I_MM
def f(v): return v / 1e6
def bbx(r): return [f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom())]
def segd(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))
def rect_d(px, py, r): return math.hypot(max(r[0] - px, 0, px - r[2]), max(r[1] - py, 0, py - r[3]))
def seg_rect(a, c, r):
    if r[0] <= a[0] <= r[2] and r[1] <= a[1] <= r[3]: return 0.0
    n = max(2, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.05))
    return min(rect_d(a[0] + (c[0] - a[0]) * i / n, a[1] + (c[1] - a[1]) * i / n, r) for i in range(n + 1))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "work", "fresh.kicad_pcb")
dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "work", "stage1b.kicad_pcb")
b = pcbnew.LoadBoard(src)
NETS = {"/GND": 0.3, "/+3V3": 0.25}
VD, VR, CLR = 0.6, 0.3, 0.17
# 11-20 round 4: power nets (class main, 0.3 mm board rule) are kept 0.32 mm from ; rule areas (inductor / neck keep-outs) get no via
_PW = {"/" + n for n in model4m.NETS_MAIN}
def clr_of(n2, base): return max(base, 0.32) if n2 in _PW else base
def in_rule_area(x, y, r):
    return any(z.GetIsRuleArea() and z.GetDoNotAllowVias() and z.Outline().Collide(pcbnew.VECTOR2I_MM(x, y), pcbnew.FromMM(r)) for z in b.Zones())
SCLR = 0.16          # stub to other copper
pads = []            # (net, bbox, tht, onF, onB, ref)
crt = {"F": [], "B": []}
for fp in b.GetFootprints():
    ref = fp.GetReference(); side = "B" if fp.IsFlipped() else "F"
    c = fp.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd)
    if c.OutlineCount() and not ref.startswith(("H", "J_", "SW_")): crt[side].append((ref, bbx(c.BBox())))
    for p in fp.Pads():
        pads.append((p.GetNetname(), bbx(p.GetBoundingBox()), p.GetDrillSize().x > 0, p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu), ref,
                     p.GetNumber(), (f(p.GetPosition().x), f(p.GetPosition().y)), (f(fp.GetPosition().x), f(fp.GetPosition().y))))
vias = [(t.GetNetname(), f(t.GetPosition().x), f(t.GetPosition().y), f(t.GetWidth(pcbnew.F_Cu)) / 2) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
stubs = [(t.GetNetname(), (f(t.GetStart().x), f(t.GetStart().y)), (f(t.GetEnd().x), f(t.GetEnd().y)), f(t.GetWidth()) / 2, "B" if t.GetLayer() == pcbnew.B_Cu else "F")
         for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]          # hand-routed copper already on the board ; + the stubs made here
def zy(x): return place4m.ysplit(x) - 0.3        # In1: +3V3 above this line, GND below
LABELS = [(f(d.GetBoundingBox().GetLeft()) - 0.45, f(d.GetBoundingBox().GetTop()) - 0.45, f(d.GetBoundingBox().GetRight()) + 0.45, f(d.GetBoundingBox().GetBottom()) + 0.45)
          for d in b.GetDrawings() if isinstance(d, pcbnew.PCB_TEXT) and d.GetLayer() == pcbnew.F_SilkS]     # 11-20: no via in a front label
def via_ok(n, x, y, own_ref, side):
    if any(l[0] < x < l[2] and l[1] < y < l[3] for l in LABELS): return False
    if in_rule_area(x, y, VR + 0.05): return False
    if x < 0.8 or y < 0.8 or x > model4m.BOARD_W - 0.8 or y > model4m.BOARD_H - 0.8: return False
    if n == "/+3V3" and y > zy(x) - 0.5: return False
    for h, (hx, hy) in model4m.HOLE_XY.items():
        if math.hypot(x - hx, y - hy) < max(model4m.KEEP_B[h], model4m.KEEP_F) + VR + 0.1: return False
    for (pn, r, tht, onF, onB, ref, num, pc, fc) in pads:
        d = rect_d(x, y, r)
        if pn != n and d < VR + clr_of(pn, CLR): return False
        if tht and d < VR + 0.35: return False                      # hole to hole / annular ring of a pin
        if pn == n and d < VR - 0.02 and not tht: return False      # 11-21: the via ring stays off the pad of its own net too (a hole sat 0.06 mm from a PCA9685 pad opening)
    for (vn, vx, vy, vr) in vias:
        dd = math.hypot(x - vx, y - vy)
        if dd < (vr + VR + clr_of(vn, CLR) if vn != n else 0.75): return False
    for (sn, a, c, hw, L) in stubs:
        if sn != n and segd(x, y, a[0], a[1], c[0], c[1]) < VR + hw + clr_of(sn, CLR): return False
    for s_ in "FB":
        for (ref, r) in crt[s_]:
            if ref != own_ref and r[0] - 0.05 < x < r[2] + 0.05 and r[1] - 0.05 < y < r[3] + 0.05: return False
    return True
def stub_ok(n, a, c, hw, layer, own):
    for (pn, r, tht, onF, onB, ref, num, pc, fc) in pads:
        if pn == n: continue
        if not (tht or (onF and layer == "F") or (onB and layer == "B")): continue
        if seg_rect(a, c, r) < hw + clr_of(pn, SCLR): return False
    for (vn, vx, vy, vr) in vias:
        if vn != n and segd(vx, vy, a[0], a[1], c[0], c[1]) < vr + hw + clr_of(vn, CLR): return False
    for (sn, sa, sc, shw, L) in stubs:
        if sn != n and L == layer and min(segd(sa[0], sa[1], a[0], a[1], c[0], c[1]), segd(sc[0], sc[1], a[0], a[1], c[0], c[1]),
                                          segd(a[0], a[1], sa[0], sa[1], sc[0], sc[1]), segd(c[0], c[1], sa[0], sa[1], sc[0], sc[1])) < hw + shw + clr_of(sn, CLR): return False
    return True
# pads whose via is set by hand: U1 pin 10 (+3V3) sits between input pins 9 and 11 on the 0.4 mm side ; a via right at the pin closes
# pin 9 in (11-20, 140 x 95 build) -> it goes 2.6 mm out, where the input lines have fanned apart
FIXED_VIA = {"U1.10": (place4m.P["U1"][0] - 7.88, place4m.P["U1"][1] - 1.0)}      # beside the C_IO cap column, clear of the turning input lines
added = 0; failed = []
todo = [p for p in pads if p[0] in NETS and not p[2] and (p[3] or p[4]) and not p[5].startswith("H")]      # H1: its GND rings are the FG lug, not SMD pads
todo = [p for p in todo if p[5] + "." + p[6] not in place4m.NO_FANOUT]       # tied by hand copper (place4m.HAND)
if len(sys.argv) > 3: todo = [p for p in todo if p[5] + "." + p[6] in sys.argv[3].split(",")]     # only these pads (a repair after routing)
todo.sort(key=lambda p: (min(p[1][2] - p[1][0], p[1][3] - p[1][1]), p[5]))      # fine-pitch pads first: they have the fewest choices
for (n, r, tht, onF, onB, ref, num, pc, fc) in todo:
    if any(r[0] - 0.01 <= vx <= r[2] + 0.01 and r[1] - 0.01 <= vy <= r[3] + 0.01 and vn == n for (vn, vx, vy, vr) in vias): continue   # exposed pad with its vias
    layer = "B" if onB else "F"; side = layer
    wmin = min(r[2] - r[0], r[3] - r[1])
    hw = max(0.075, wmin / 2) if wmin < 2 * NETS[n] / 2 + 0.01 else NETS[n] / 2      # fine-pitch pad: the stub is as wide as the pad
    ox, oy = pc[0] - fc[0], pc[1] - fc[1]; L = math.hypot(ox, oy)
    out = (ox / L, oy / L) if L > 0.05 else (0.0, -1.0)
    dirs = sorted([(1, 0), (-1, 0), (0, 1), (0, -1), (0.7071, 0.7071), (0.7071, -0.7071), (-0.7071, 0.7071), (-0.7071, -0.7071)], key=lambda d: -(d[0] * out[0] + d[1] * out[1]))
    hx, hy = (r[2] - r[0]) / 2, (r[3] - r[1]) / 2
    done = False
    fx = FIXED_VIA.get(ref + "." + num)
    if fx:
        if not via_ok(n, fx[0], fx[1], ref, side) or not stub_ok(n, (r[0], pc[1]), fx, hw, layer, ref): failed.append(ref + "." + num + " (fixed spot taken)"); continue
        dirs = []
        v = pcbnew.PCB_VIA(b); v.SetPosition(mm(*fx)); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(VD)); v.SetDrill(pcbnew.FromMM(VR)); v.SetNet(b.FindNet(n)); b.Add(v)
        t = pcbnew.PCB_TRACK(b); t.SetStart(mm(*pc)); t.SetEnd(mm(*fx)); t.SetWidth(pcbnew.FromMM(2 * hw)); t.SetLayer(pcbnew.B_Cu if layer == "B" else pcbnew.F_Cu); t.SetNet(b.FindNet(n)); b.Add(t)
        vias.append((n, fx[0], fx[1], VR)); stubs.append((n, pc, fx, hw, layer)); added += 1; done = True
    for d in dirs:
        reach = abs(d[0]) * hx + abs(d[1]) * hy
        for s in [reach + VR + 0.12 + 0.1 * k for k in range(16)]:
            for lat in (0.0, 0.25, -0.25, 0.5, -0.5):
                x, y = round((pc[0] + d[0] * s - d[1] * lat) * 40) / 40, round((pc[1] + d[1] * s + d[0] * lat) * 40) / 40
                if not via_ok(n, x, y, ref, side): continue
                ex = (pc[0] + d[0] * reach, pc[1] + d[1] * reach)            # where the stub leaves its own pad: inside it, it adds nothing
                if not stub_ok(n, ex, (x, y), hw, layer, ref) or not stub_ok(n, pc, (x, y), hw, layer, ref): continue
                v = pcbnew.PCB_VIA(b); v.SetPosition(mm(x, y)); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                v.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(VD)); v.SetDrill(pcbnew.FromMM(VR)); v.SetNet(b.FindNet(n)); b.Add(v)
                t = pcbnew.PCB_TRACK(b); t.SetStart(mm(*pc)); t.SetEnd(mm(x, y)); t.SetWidth(pcbnew.FromMM(2 * hw)); t.SetLayer(pcbnew.B_Cu if layer == "B" else pcbnew.F_Cu); t.SetNet(b.FindNet(n)); b.Add(t)
                vias.append((n, x, y, VR)); stubs.append((n, pc, (x, y), hw, layer)); added += 1; done = True; break
            if done: break
        if done: break
    if not done: failed.append(ref + "." + num + " " + n)
pcbnew.SaveBoard(dst, b)
print("fan-out vias", added, "| pads without a spot", len(failed), failed[:30])
