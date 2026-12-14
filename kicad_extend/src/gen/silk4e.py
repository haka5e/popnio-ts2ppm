# -*- coding: utf-8 -*-
"""front silk labels off vias and pads, each along the direction it may move (KiCad python, after routing).   silk4e.py board.kicad_pcb
A pin legend of a terminal must stay in line with its hole: on the side edges it only moves left / right, at the bottom edge only
up / down. Every other label may move up to 3 mm in any direction. A label moves only if it sits on a via or a pad, to the nearest
spot free of vias, pads, other labels, front courtyards and the board edge. What cannot be freed is listed (a tented via under a
letter prints a little rough ; a pad would clip it)."""
import os, sys, math, pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model4e as M
b = pcbnew.LoadBoard(sys.argv[1]); f = lambda v: v / 1e6; FM = pcbnew.FromMM
def bb(r, m=0.0): return (f(r.GetLeft()) - m, f(r.GetTop()) - m, f(r.GetRight()) + m, f(r.GetBottom()) + m)
def ov(a, c): return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]
vias = [(f(t.GetPosition().x), f(t.GetPosition().y), f(t.GetWidth(pcbnew.F_Cu)) / 2) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
pads = [bb(p.GetBoundingBox(), 0.15) for fp in b.GetFootprints() for p in fp.Pads() if p.IsOnLayer(pcbnew.F_Cu) and (p.GetDrillSize().x > 0 or not fp.IsFlipped())]
crt = [bb(fp.GetCourtyard(pcbnew.F_CrtYd).BBox()) for fp in b.GetFootprints() if not fp.IsFlipped() and fp.GetCourtyard(pcbnew.F_CrtYd).OutlineCount()]
holes = [(x, y, 3.3) for (x, y) in M.HOLE_XY.values()]
texts = [t for t in b.GetDrawings() if isinstance(t, pcbnew.PCB_TEXT) and t.GetLayer() == pcbnew.F_SilkS]
LEG = ("+12V", "DI", "BI", "GND", "SW")
def hits(r, me):
    n = 0
    for (x, y, rr) in vias:
        if math.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3])) < rr + 0.05: n += 1
    n += sum(1 for q in pads if ov(r, q))
    return n
def blocked(r, me):
    if r[0] < 0.6 or r[1] < 0.6 or r[2] > M.BOARD_W - 0.6 or r[3] > M.BOARD_H - 0.6: return True
    if any(ov(r, c) for c in crt): return True
    if any(math.hypot(max(r[0] - x, 0, x - r[2]), max(r[1] - y, 0, y - r[3])) < rr for (x, y, rr) in holes): return True
    return any(t is not me and ov(r, bb(t.GetBoundingBox(), 0.1)) for t in texts)
moved, left = [], []
for t in texts:
    r0 = bb(t.GetBoundingBox())
    if not hits(r0, t): continue
    s = t.GetText(); vert = abs(t.GetTextAngleDegrees() % 180 - 90) < 1
    steps = [k * 0.25 for k in range(1, 13)]
    if s in LEG: cand = [((0, -d) if vert else (d, 0)) for d in steps] + [((0, d) if vert else (-d, 0)) for d in steps]
    else: cand = [(dx, dy) for d in steps for (dx, dy) in ((d, 0), (-d, 0), (0, d), (0, -d), (d, d), (-d, d), (d, -d), (-d, -d))]
    cand.sort(key=lambda c: math.hypot(*c)); done = False
    for (dx, dy) in cand:
        r = (r0[0] + dx, r0[1] + dy, r0[2] + dx, r0[3] + dy)
        if not hits(r, t) and not blocked(r, t):
            p = t.GetPosition(); t.SetPosition(pcbnew.VECTOR2I(p.x + FM(dx), p.y + FM(dy))); moved.append("%s (%+.2f, %+.2f)" % (s, dx, dy)); done = True; break
    if not done: left.append("%s at (%.1f, %.1f): on %d via(s) / pad(s)" % (s, (r0[0] + r0[2]) / 2, (r0[1] + r0[3]) / 2, hits(r0, t)))
if moved: pcbnew.SaveBoard(sys.argv[1], b)
print("silk labels moved off vias / pads:", len(moved), moved, "| still on a via / pad:", left)
