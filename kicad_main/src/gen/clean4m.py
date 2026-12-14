# -*- coding: utf-8 -*-
"""remove copper that leads nowhere: fan-out vias and stubs Freerouting leaves on pins, track ends without a partner (KiCad python).
  clean4m.py board.kicad_pcb
Own connectivity test (not the DRC flags: taking away what DRC calls dangling opened real connections). Per net without a zone:
  - a track segment goes when one of its ends touches no pad, no via and no other segment of the net
  - a via goes when the copper it touches (segments, pads) is on fewer than two layers
repeated until nothing changes. The board is saved without re-filling when nothing was removed.
"""
import sys, math, pcbnew
brd = sys.argv[1]; b = pcbnew.LoadBoard(brd)
def f(v): return v / 1e6
def segd(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))
zoned = {z.GetNetname() for z in b.Zones() if not z.GetIsRuleArea()}
pads = {}
for fp in b.GetFootprints():
    for p in fp.Pads():
        r = p.GetBoundingBox()
        pads.setdefault(p.GetNetname(), []).append(((f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom())), p.GetDrillSize().x > 0, p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu)))
nets = {}
for t in b.GetTracks():
    n = t.GetNetname()
    if not n or n in zoned: continue
    d = nets.setdefault(n, {"segs": [], "vias": []})
    if t.Type() == pcbnew.PCB_VIA_T: d["vias"].append([t, f(t.GetPosition().x), f(t.GetPosition().y), f(t.GetWidth(pcbnew.F_Cu)) / 2])
    else: d["segs"].append([t, (f(t.GetStart().x), f(t.GetStart().y)), (f(t.GetEnd().x), f(t.GetEnd().y)), f(t.GetWidth()) / 2, t.GetLayer()])
kill = []; nsnap = [0]; kept = set()
def on_pad(n, p, layer):
    for (bb, tht, onF, onB) in pads.get(n, []):
        if bb[0] - 0.02 <= p[0] <= bb[2] + 0.02 and bb[1] - 0.02 <= p[1] <= bb[3] + 0.02 and (tht or layer is None or (onF and layer == pcbnew.F_Cu) or (onB and layer == pcbnew.B_Cu)): return (tht, onF, onB)
    return None
for n, d in nets.items():
    while True:
        drop_s = []; drop_v = []; changed = False
        for s in d["segs"]:
            # everything that hangs on this segment, as (position along it 0..1, point): pads and vias on it, ends of other segments
            # on it, other segments its own ends lie on. Nothing or one point = it leads nowhere -> out. Copper beyond the outermost
            # two points is a stub: the segment is cut back to them (a T junction in the middle keeps its part of the track).
            ax, ay = s[1]; bx, by = s[2]; L2 = (bx - ax) ** 2 + (by - ay) ** 2
            def tpar(q): return 0.0 if L2 == 0 else max(0.0, min(1.0, ((q[0] - ax) * (bx - ax) + (q[1] - ay) * (by - ay)) / L2))
            att = []
            for k_, p in ((0.0, s[1]), (1.0, s[2])):
                if on_pad(n, p, s[4]) is not None: att.append((k_, p))
                elif any(u is not s and u[4] == s[4] and segd(p[0], p[1], u[1][0], u[1][1], u[2][0], u[2][1]) < u[3] + 0.02 for u in d["segs"]): att.append((k_, p))
            for v in d["vias"]:
                if segd(v[1], v[2], ax, ay, bx, by) < v[3] + 0.02: att.append((tpar((v[1], v[2])), (v[1], v[2])))
            for u in d["segs"]:
                if u is s or u[4] != s[4]: continue
                for q in (u[1], u[2]):
                    if segd(q[0], q[1], ax, ay, bx, by) < s[3] + 0.02: att.append((tpar(q), q))
            for (bb, tht, onF, onB) in pads.get(n, []):
                if tht or (onF and s[4] == pcbnew.F_Cu) or (onB and s[4] == pcbnew.B_Cu):
                    c_ = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
                    if segd(c_[0], c_[1], ax, ay, bx, by) < min(bb[2] - bb[0], bb[3] - bb[1]) / 2 + 0.02: att.append((tpar(c_), c_))
            if not att: drop_s.append(s); continue
            t0, q0 = min(att, key=lambda a_: a_[0]); t1, q1 = max(att, key=lambda a_: a_[0])
            Ls = math.sqrt(L2)
            if (t1 - t0) * Ls < 0.03: drop_s.append(s); continue
            if t0 * Ls > 0.05: s[1] = q0; s[0].SetStart(pcbnew.VECTOR2I_MM(q0[0], q0[1])); nsnap[0] += 1; changed = True
            if (1 - t1) * Ls > 0.05: s[2] = q1; s[0].SetEnd(pcbnew.VECTOR2I_MM(q1[0], q1[1])); nsnap[0] += 1; changed = True
        for v in d["vias"]:
            layers = {s[4] for s in d["segs"] if segd(v[1], v[2], s[1][0], s[1][1], s[2][0], s[2][1]) < v[3] + s[3] + 0.01}
            pd = on_pad(n, (v[1], v[2]), None)
            if pd: layers |= ({"tht0", "tht1"} if pd[0] else set()) | ({pcbnew.F_Cu} if pd[1] else set()) | ({pcbnew.B_Cu} if pd[2] else set())
            if len(layers) < 2 and id(v) not in kept: drop_v.append(v)
        if not drop_s and not drop_v and not changed: break
        if "--dbg" in sys.argv and n == sys.argv[sys.argv.index("--dbg") + 1]:
            for s in drop_s: print("  drop seg", b.GetLayerName(s[4]), [round(x, 3) for x in s[1] + s[2]])
            for v in drop_v: print("  drop via", round(v[1], 3), round(v[2], 3))
        for s in drop_s: d["segs"].remove(s); kill.append(s[0])
        for v in drop_v:
            # segments that met only inside the pad of this via: when their ends are within 0.08 mm of its centre they are pulled
            # onto it and the via goes ; when they are further apart the via stays (it is what joins them)
            ends_ = [(s, k_) for s in d["segs"] for k_ in (1, 2) if math.hypot(s[k_][0] - v[1], s[k_][1] - v[2]) < v[3] + 0.02]
            if len(ends_) >= 2:
                if any(math.hypot(s[k_][0] - v[1], s[k_][1] - v[2]) > 0.08 for s, k_ in ends_): kept.add(id(v)); continue
                for s, k_ in ends_:
                    s[k_] = (v[1], v[2]); (s[0].SetStart if k_ == 1 else s[0].SetEnd)(pcbnew.VECTOR2I_MM(v[1], v[2])); nsnap[0] += 1
            d["vias"].remove(v); kill.append(v[0])
# dots: a segment shorter than its own half width adds nothing when the copper it touches still hangs together without it
# (Freerouting leaves such ends, DRC calls them dangling). All nets.
allseg = {}
def uid(t): return t.m_Uuid.AsString()
dead = {uid(t) for t in kill}
for t in b.GetTracks():
    if t.Type() != pcbnew.PCB_VIA_T and uid(t) not in dead:
        allseg.setdefault((t.GetNetname(), t.GetLayer()), []).append([t, (f(t.GetStart().x), f(t.GetStart().y)), (f(t.GetEnd().x), f(t.GetEnd().y)), f(t.GetWidth()) / 2])
def ssd(u, v):
    return min(segd(u[1][0], u[1][1], v[1][0], v[1][1], v[2][0], v[2][1]), segd(u[2][0], u[2][1], v[1][0], v[1][1], v[2][0], v[2][1]),
               segd(v[1][0], v[1][1], u[1][0], u[1][1], u[2][0], u[2][1]), segd(v[2][0], v[2][1], u[1][0], u[1][1], u[2][0], u[2][1]))
ndot = 0
if "--dots" in sys.argv:      # clean4m.py board --dots drc.rpt : the segments DRC calls dangling (build4m.sh puts the board back if that opens a connection)
    import re
    L_ = open(sys.argv[sys.argv.index("--dots") + 1], encoding="utf-8", errors="replace").read().split(chr(10)); want = []
    for k, l in enumerate(L_):
        if "[track_dangling]" in l:
            m = re.search(r"@\(([-\d.]+) mm, ([-\d.]+) mm\): Track \[([^\]]*)\].*length ([\d.]+)", " ".join(L_[k + 1:k + 4]))
            if m: want.append((float(m.group(1)), float(m.group(2)), m.group(3)))
        if "[via_dangling]" in l:              # a via that meets copper on one layer only: the via goes (the stub left behind is the next entry)
            m = re.search(r"@\(([-\d.]+) mm, ([-\d.]+) mm\): Via \[([^\]]*)\]", " ".join(L_[k + 1:k + 4]))
            if m: want.append((float(m.group(1)), float(m.group(2)), "VIA " + m.group(3)))
    if "--index" in sys.argv:        # one entry at a time (build4m.sh tests each removal with a DRC run)
        k_ = int(sys.argv[sys.argv.index("--index") + 1]); want = want[k_:k_ + 1]
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T and uid(t) not in dead and any(wn == "VIA " + t.GetNetname() and math.hypot(f(t.GetPosition().x) - wx, f(t.GetPosition().y) - wy) < 0.01 for wx, wy, wn in want):
            kill.append(t); dead.add(uid(t)); ndot += 1
    for (n, layer), lst in allseg.items():
        for s_ in list(lst):
            if any(n == wn and min(math.hypot(s_[1][0] - wx, s_[1][1] - wy), math.hypot(s_[2][0] - wx, s_[2][1] - wy)) < 0.01 for wx, wy, wn in want)                     and True:
                lst.remove(s_); kill.append(s_[0]); ndot += 1
# vias of nets with zones: useless when neither a second track layer nor a fill of the net meets them
zl = {}
for z in b.Zones():
    if not z.GetIsRuleArea(): zl.setdefault(z.GetNetname(), []).append(z)
nzv = 0
for t in b.GetTracks():
    if t.Type() != pcbnew.PCB_VIA_T or t.GetNetname() not in zl or uid(t) in dead: continue
    n = t.GetNetname(); x, y = f(t.GetPosition().x), f(t.GetPosition().y); r = f(t.GetWidth(pcbnew.F_Cu)) / 2
    layers = {L for (nn, L), lst in allseg.items() if nn == n and any(segd(x, y, u[1][0], u[1][1], u[2][0], u[2][1]) < r + u[3] + 0.01 for u in lst)}
    for z in zl[n]:
        for L in z.GetLayerSet().Seq():
            if z.HitTestFilledArea(L, t.GetPosition()): layers.add(L)
    pd = on_pad(n, (x, y), None)
    if pd: layers |= ({"tht0", "tht1"} if pd[0] else set()) | ({pcbnew.F_Cu} if pd[1] else set()) | ({pcbnew.B_Cu} if pd[2] else set())
    if len(layers) < 2: kill.append(t); nzv += 1
print("dots removed:", ndot, "| vias of plane nets that met only one layer:", nzv)
nv = sum(1 for t in kill if t.Type() == pcbnew.PCB_VIA_T)
for t in kill: b.Remove(t)
if kill or nsnap[0]: pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(brd, b)
print("copper that led nowhere removed:", len(kill) - nv, "track segments,", nv, "vias")
