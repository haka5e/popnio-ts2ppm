# -*- coding: utf-8 -*-
"""front silk labels off vias and pads (KiCad python).   silkfit4m.py board.kicad_pcb
After routing, a label that sits on a via (tented: the print comes out broken) or on a pad (clipped) moves to the nearest free spot,
at most 3 mm sideways / 2 mm up-down: no via, no pad, no other label, no front courtyard, inside the board. Copper is not touched.
(11-20 review: M4, M6, UPD / HID, 24V IN, the title and Extend-* had vias in their letters.)"""
import sys, math, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); f = lambda v: v / 1e6; FM = pcbnew.FromMM
def bb(r, m=0.0): return (f(r.GetLeft()) - m, f(r.GetTop()) - m, f(r.GetRight()) + m, f(r.GetBottom()) + m)
def hit(a, c): return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]
W, H = 140.0, 95.0
obst = []                                   # (box) copper that shows through or breaks the print
thick = []                                  # thick front power lines: only the title keeps off them (labels belong next to them)
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        x, y, r = f(t.GetPosition().x), f(t.GetPosition().y), f(t.GetWidth(pcbnew.F_Cu)) / 2 + 0.1
        obst.append((x - r, y - r, x + r, y + r))
    elif t.GetLayer() == pcbnew.F_Cu and t.GetWidth() >= pcbnew.FromMM(0.9):      # thick front power lines: printing across them looks messy
        hw = f(t.GetWidth()) / 2 + 0.1; xs, ys, xe, ye = f(t.GetStart().x), f(t.GetStart().y), f(t.GetEnd().x), f(t.GetEnd().y)
        thick.append((min(xs, xe) - hw, min(ys, ye) - hw, max(xs, xe) + hw, max(ys, ye) + hw))
crt = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.IsOnLayer(pcbnew.F_Cu) or p.GetDrillSize().x > 0: obst.append(bb(p.GetBoundingBox(), 0.15))
    if not fp.IsFlipped() and not fp.GetReference().startswith("H"):
        c = fp.GetCourtyard(pcbnew.F_CrtYd)
        if c.OutlineCount(): crt.append((fp.GetReference(), bb(c.BBox())))
for d in b.GetDrawings():                    # the logo (board-level silk shapes) is an obstacle too
    if isinstance(d, pcbnew.PCB_SHAPE) and d.GetLayer() == pcbnew.F_SilkS: obst.append(bb(d.GetBoundingBox(), 0.3))
texts = [d for d in b.GetDrawings() if isinstance(d, pcbnew.PCB_TEXT) and d.GetLayer() == pcbnew.F_SilkS]
boxes = {id(t): bb(t.GetBoundingBox(), 0.1) for t in texts}
moved, stuck = [], []
# labels that move together (stay aligned with what they name) and how far each may go: (texts, dx range mm, dy range mm)
GROUPS = [(("UPD", "HID", "KBD"), (0.0, 0.0), (-9.0, 2.0)),          # the three switch positions: up / down only, above the switch allowed
          (("24V IN", "CENTER +"), (-4.0, 4.0), (-3.0, 3.0)),
          (("Extend-LED",), (-5.0, 5.0), (-2.0, 1.0)), (("Extend-Key",), (-5.0, 5.0), (-2.0, 1.0)),
          (("ts2ppm rev.4 main pcb" + chr(10) + "2026-11-20",), (-60.0, 60.0), (-56.0, 32.0))]      # the title may go anywhere free on the board
DEFAULT = ((-3.0, 3.0), (-2.0, 2.0))
done = set()
units = []
for names, rx, ry in GROUPS:
    g = [t for t in texts if t.GetText() in names]
    if g: units.append((g, rx, ry)); done.update(id(t) for t in g)
units += [([t], *DEFAULT) for t in texts if id(t) not in done]
for g, rx, ry in units:
    a0 = {id(t): boxes[id(t)] for t in g}
    def free(dx, dy):
        own = {id(t) for t in g}
        for t in g:
            a = a0[id(t)]; box = (a[0] + dx, a[1] + dy, a[2] + dx, a[3] + dy)
            if box[0] < 0.6 or box[1] < 0.6 or box[2] > W - 0.6 or box[3] > H - 0.6: return False
            if any(hit(box, o) for o in obst): return False
            if t.GetText().startswith("ts2ppm") and any(hit(box, o) for o in thick): return False
            if any(hit(box, boxes[id(u)]) for u in texts if id(u) not in own): return False
            if any(hit(box, c) for (r, c) in crt if not hit(a, c)): return False
        return True
    if free(0, 0): continue
    best = None
    for i in range(int(rx[0] / 0.25), int(rx[1] / 0.25) + 1):
        for j in range(int(ry[0] / 0.25), int(ry[1] / 0.25) + 1):
            dx, dy = i * 0.25, j * 0.25
            if free(dx, dy):
                d = math.hypot(dx, dy * 1.5)
                if best is None or d < best[0]: best = (d, dx, dy)
    if best:
        for t in g:
            p = t.GetPosition(); t.SetPosition(pcbnew.VECTOR2I(p.x + FM(best[1]), p.y + FM(best[2])))
            a = a0[id(t)]; boxes[id(t)] = (a[0] + best[1], a[1] + best[2], a[2] + best[1], a[3] + best[2])
        moved.append("%s (%+.2f, %+.2f)" % ("/".join(t.GetText() for t in g), best[1], best[2]))
    else: stuck.append("/".join(t.GetText() for t in g))
if moved: pcbnew.SaveBoard(sys.argv[1], b)
print("silk labels moved off vias / pads:", len(moved), moved, "| no free spot:", stuck)
