# -*- coding: utf-8 -*-
"""push tracks away where DRC reports a clearance a few hundredths of a mm short (KiCad python).   fix_clr4m.py board.kicad_pcb drc.rpt
Freerouting leaves its tracks up to 0.03 mm too close to vias and pads on the inner layer. For every "[clearance]" entry with a
track in it, the track segment is shifted sideways, away from the other item, by the missing distance + 0.008 mm ; segments of the
same net that end on its end points follow. Entries more than 0.05 mm short are left alone and listed (those are real mistakes).
"""
import sys, re, math, pcbnew
brd, rpt = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(brd)
def f(v): return v / 1e6
def segd(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy)), (ax + t * dx, ay + t * dy)
lines = open(rpt, encoding="utf-8", errors="replace").read().split(chr(10)); todo = []
for i, l in enumerate(lines):
    m = re.search(r"\[clearance\].*?([\d.]+) mm; \D*([\d.]+) mm", l)
    if not m: continue
    need, got = float(m.group(1)), float(m.group(2)); items = []
    for k in lines[i + 1:i + 5]:
        mm_ = re.search(r"@\(([-\d.]+) mm, ([-\d.]+) mm\): (.*)", k)
        if mm_: items.append((float(mm_.group(1)), float(mm_.group(2)), mm_.group(3)))
    if len(items) == 2: todo.append((need, got, items))
tracks = [t for t in b.GetTracks()]
def find_track(x, y, desc):
    net = re.search(r"\[([^\]]*)\]", desc).group(1); lay = re.search(r"on (\S+?),", desc + ",").group(1)
    m_ = re.search(r"length ([\d.]+)", desc); ln_ = float(m_.group(1)) if m_ else None
    best = None
    for t in tracks:
        if t.Type() == pcbnew.PCB_VIA_T or t.GetNetname() != net or b.GetLayerName(t.GetLayer()) != lay: continue
        if ln_ is not None and abs(t.GetLength() / 1e6 - ln_) > 0.002: continue          # several segments share the reported point: the length tells them apart
        d = min(math.hypot(f(t.GetStart().x) - x, f(t.GetStart().y) - y), math.hypot(f(t.GetEnd().x) - x, f(t.GetEnd().y) - y),
                math.hypot((f(t.GetStart().x) + f(t.GetEnd().x)) / 2 - x, (f(t.GetStart().y) + f(t.GetEnd().y)) / 2 - y))
        if best is None or d < best[0]: best = (d, t)
    return best[1] if best and best[0] < 0.02 else None
moved = 0; left = []; nvia = 0
for need, got, items in todo:
    if need - got > 0.05: left.append((got, items)); continue
    tr = [(x, y, d) for (x, y, d) in items if d.startswith("Track")]; ot = [(x, y, d) for (x, y, d) in items if not d.startswith("Track")]
    if not tr: left.append((got, items)); continue
    if len(tr) == 2:          # track against track: the shorter one moves
        ln = [float(re.search(r"length ([\d.]+)", d).group(1)) for (_, _, d) in tr]
        mv = tr[0] if ln[0] <= ln[1] else tr[1]; ob = tr[1] if mv is tr[0] else tr[0]
    else: mv, ob = tr[0], ot[0]
    if ob[2].startswith("Via [/GND]"):
        gv = [v for v in tracks if v.Type() == pcbnew.PCB_VIA_T and v.GetNetname() == "/GND" and math.hypot(f(v.GetPosition().x) - ob[0], f(v.GetPosition().y) - ob[1]) < 0.01]
        lone = gv and not any(u.Type() != pcbnew.PCB_VIA_T and u.GetNetname() == "/GND" and segd(ob[0], ob[1], f(u.GetStart().x), f(u.GetStart().y), f(u.GetEnd().x), f(u.GetEnd().y))[0] < 0.4 for u in tracks)
        if lone: b.Remove(gv[0]); tracks = [u for u in tracks if u.m_Uuid.AsString() != gv[0].m_Uuid.AsString()]; moved += 1; nvia += 1; continue
    t = find_track(*mv)
    if t is None: left.append((got, items)); continue
    a = (f(t.GetStart().x), f(t.GetStart().y)); c = (f(t.GetEnd().x), f(t.GetEnd().y))
    if ob[2].startswith("Track"):
        o = find_track(*ob)
        if o is None: left.append((got, items)); continue
        oa = (f(o.GetStart().x), f(o.GetStart().y)); oc = (f(o.GetEnd().x), f(o.GetEnd().y))
        cand = [(segd(a[0], a[1], oa[0], oa[1], oc[0], oc[1]), a), (segd(c[0], c[1], oa[0], oa[1], oc[0], oc[1]), c)]
        cand += [((segd(p[0], p[1], a[0], a[1], c[0], c[1])[0], p), segd(p[0], p[1], a[0], a[1], c[0], c[1])[1]) for p in (oa, oc)]
        (dist, opt), mpt = min(cand, key=lambda q: q[0][0])
    else:
        opt = (ob[0], ob[1]); dist, mpt = segd(opt[0], opt[1], a[0], a[1], c[0], c[1])
    if dist < 1e-6: left.append((got, items)); continue
    sh = need - got + 0.008; ux, uy = (mpt[0] - opt[0]) / dist, (mpt[1] - opt[1]) / dist
    dx, dy = pcbnew.FromMM(ux * sh), pcbnew.FromMM(uy * sh)
    olds = [(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)]
    for u in tracks:        # the segment itself and every segment of the net ending on one of its end points
        if u.Type() == pcbnew.PCB_VIA_T or u.GetNetname() != t.GetNetname() or u.GetLayer() != t.GetLayer(): continue
        s0, e0 = (u.GetStart().x, u.GetStart().y), (u.GetEnd().x, u.GetEnd().y)
        if any(abs(s0[0] - p[0]) < 1500 and abs(s0[1] - p[1]) < 1500 for p in olds): u.SetStart(pcbnew.VECTOR2I(s0[0] + dx, s0[1] + dy))
        if any(abs(e0[0] - p[0]) < 1500 and abs(e0[1] - p[1]) < 1500 for p in olds): u.SetEnd(pcbnew.VECTOR2I(e0[0] + dx, e0[1] + dy))
    moved += 1
if moved: pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(brd, b)
print("clearance entries", len(todo), "| segments pushed", moved - nvia, "| lone GND vias removed", nvia, "| left alone", len(left))
for got, items in left: print("   left:", got, [d[:60] for (_, _, d) in items])
