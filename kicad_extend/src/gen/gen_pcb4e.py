# -*- coding: utf-8 -*-
"""work/blank.kicad_pcb (gen/blank4e.py) + netlist + gen/place4e.py + gen/block12v.json -> work/placed.kicad_pcb (KiCad python).

  "C:/Program Files/KiCad/10.0/bin/python.exe" gen/gen_pcb4e.py [--force]

Every footprint at its place, the two 12 V blocks of the main pcb put down with their copper (nets renamed, rail A turned by 180
degrees), hand-routed copper, GND pours on all four layers, screw keep-outs, silk. Then a courtyard check per side.
Each transplanted pad is compared with the pad the main pcb has there (place and net): the script stops if one differs.
"""
import os, sys, json, math, shutil, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REPO = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(REPO, "kicad2", "gen")); sys.path.insert(0, HERE)
import model4e as M, place4e as PL
import xml.etree.ElementTree as ET
NAME = "ts2ppm-r4-extend"
KFP = "C:/Program Files/KiCad/10.0/share/kicad/footprints/"
W, H = M.BOARD_W, M.BOARD_H
mm = pcbnew.VECTOR2I_MM; FM = pcbnew.FromMM
def f(v): return v / 1e6
def bb(r): return [f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom())]
LYR = {"F": pcbnew.F_Cu, "B": pcbnew.B_Cu, "I1": pcbnew.In1_Cu, "I2": pcbnew.In2_Cu}

def load_netlist(path):
    m = {}
    for net in ET.parse(path).getroot().find("nets"):
        name = net.get("name")
        for node in net.findall("node"):
            if name.startswith("unconnected-("): name = "unconnected-(" + name[len("unconnected-("):].replace("/", "{slash}")
            m[(node.get("ref"), node.get("pin"))] = name
    return m
padnets = load_netlist(os.path.join(ROOT, NAME + ".xml"))
parts = {p.ref: p for p in M.build()}
blk = json.load(open(os.path.join(HERE, "block12v.json")))
b = pcbnew.LoadBoard(os.path.join(ROOT, "work", "blank.kicad_pcb"))
assert b.GetCopperLayerCount() == 4 and not list(b.GetFootprints()) and not list(b.GetTracks())
nets = {}
def net(name):
    if name not in nets:
        n = b.FindNet(name)
        if n is None: n = pcbnew.NETINFO_ITEM(b, name); b.Add(n)
        nets[name] = n
    return nets[name]
fps = {}
def add(ref, x, y, side, rot, by_pad1=False):
    p = parts[ref]; lib, name = p.fp.split(":")
    d = os.path.join(REPO, "kicad2", "popnio-ts2ppm.pretty") if lib == "popnio-ts2ppm" else KFP + lib + ".pretty"
    fp = pcbnew.FootprintLoad(d, name); assert fp, p.fp
    fp.SetReference(ref); fp.SetValue(p.value); fp.SetFPIDAsString(p.fp)
    if p.nobom: fp.SetExcludedFromBOM(True)
    fp.SetField("LCSC", p.lcsc)
    for fl in fp.GetFields():
        if fl.GetName() == "LCSC": fl.SetVisible(False); fl.SetLayer(pcbnew.F_Fab)
    b.Add(fp); fp.SetPosition(mm(x, y))
    if side == "B": fp.SetLayerAndFlip(pcbnew.B_Cu)
    fp.SetOrientationDegrees(rot)
    if by_pad1:
        q = [q for q in fp.Pads() if q.GetNumber() == "1"][0].GetPosition()
        fp.SetPosition(pcbnew.VECTOR2I(fp.GetPosition().x + (FM(x) - q.x), fp.GetPosition().y + (FM(y) - q.y)))
    for pad in fp.Pads():
        n = padnets.get((ref, pad.GetNumber()))
        if n: pad.SetNet(net(n))
    if not (PL.SHOW_REF and ref.startswith(PL.SHOW_REF)) or ref in PL.HIDE_REF: fp.Reference().SetVisible(False)
    for g_ in list(fp.GraphicalItems()):                           # footprint silk: lines at least 0.15 mm (JLC), nothing past the board edge
        if g_.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS) or not isinstance(g_, pcbnew.PCB_SHAPE): continue
        if 0 < g_.GetWidth() < FM(0.15): g_.SetWidth(FM(0.15))
        r_ = bb(g_.GetBoundingBox())
        if r_[0] < 0.25 or r_[1] < 0.25 or r_[2] > W - 0.25 or r_[3] > H - 0.25: fp.Remove(g_)
    fps[ref] = fp; return fp
def track(n, w, layer, a, c):
    t = pcbnew.PCB_TRACK(b); t.SetStart(mm(*a)); t.SetEnd(mm(*c)); t.SetWidth(FM(w)); t.SetLayer(LYR[layer]); t.SetNet(net(n)); b.Add(t)
def via(n, x, y, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(b); v.SetPosition(mm(x, y)); v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetWidth(pcbnew.F_Cu, FM(d)); v.SetDrill(FM(drill)); v.SetNet(net(n)); b.Add(v)
def poly(z, pts):
    o = z.Outline(); o.NewOutline()
    for (x, y) in pts: o.Append(FM(x), FM(y))
def padxy(q):
    r_, n_ = q.split("."); pp = [p for p in fps[r_].Pads() if p.GetNumber() == n_][0].GetPosition(); return (f(pp.x), f(pp.y))

# ---------------------------------------------------------------- outline, holes
for (x1, y1, x2, y2) in [(0, 0, W, 0), (W, 0, W, H), (W, H, 0, H), (0, H, 0, 0)]:
    s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(mm(x1, y1)); s.SetEnd(mm(x2, y2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FM(0.1)); b.Add(s)
for h, (x, y) in M.HOLE_XY.items(): add(h, x, y, "F", 0)

# ---------------------------------------------------------------- the two 12 V blocks
TABLE = dict(M.BUCK); TABLE.update(M.OVP)
done_block = set()
for r, ((ox, oy), turn) in PL.BLOCKS.items():
    k = -1 if turn == 180 else 1
    def T(p): return (round(ox + k * p[0], 4), round(oy + k * p[1], 4))
    nm = M.netmap(r)
    def N(n): return "/" + nm[n.lstrip("/")]
    names = dict((old, new.format(r=r)) for old, new in TABLE.items()); names["TP1"] = "TP%d" % (M.RAILS.index(r) + 1)
    for old, d in blk["parts"].items():
        ref = names[old]; x, y = T(d["at"]); fp = add(ref, x, y, d["side"], d["rot"] + turn)
        assert parts[ref].fp == d["fp"], (ref, parts[ref].fp, d["fp"])
        for num, (px, py, n_) in d["pads"].items():                    # the pad the main pcb has here: same place, same (renamed) net
            q = [q for q in fp.Pads() if q.GetNumber() == num]; tx, ty = T((px, py))
            assert any(abs(f(p.GetPosition().x) - tx) < 0.005 and abs(f(p.GetPosition().y) - ty) < 0.005 for p in q), (ref, num, (tx, ty))
            assert all(p.GetNetname() == (N(n_) if n_ else "") for p in q), (ref, num, [p.GetNetname() for p in q], n_)
        for num, c in blk["padclr"].get(old, {}).items():
            for p in fp.Pads():
                if p.GetNumber() == num: p.SetLocalClearance(FM(c))
        done_block.add(ref)
    for s in blk["slots"]:                                              # terminal PTCs where the main pcb has its three fuses: pad 1 on the same spot
        ref = PL.SLOTS[r][s["main"]]; x, y = T(s["pad1"]); fp = add(ref, x, y, "B", 90 + turn, by_pad1=True)
        p1 = [p for p in fp.Pads() if p.GetNumber() == "1"][0]; assert p1.GetNetname() == "/+12V_" + r, (ref, p1.GetNetname())
        done_block.add(ref)
    for pat, (dx, dy, rot) in PL.BLOCK_EXTRA.items():
        x, y = T((dx, dy)); add(pat.format(r=r), x, y, "B", rot + turn); done_block.add(pat.format(r=r))
    for t in blk["tracks"]: track(N(t["net"]), t["w"], t["layer"], T(t["a"]), T(t["b"]))
    for v in blk["vias"]: via(N(v["net"]), *T(v["at"]), d=v["d"], drill=v["drill"])
    for z_ in blk["zones"]:                                             # copper pours at the cut-off switch (gen/heat4m.py of the main pcb)
        z = pcbnew.ZONE(b); z.SetLayer(LYR[z_["layer"]]); z.SetNet(net(N(z_["net"])))
        z.SetAssignedPriority(6 if z_["name"] == "heat_Q_OVP3_5" else 5)      # the two outlines overlap: the drain-side pour takes the overlap on both rails, as on the main pcb
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL); z.SetLocalClearance(FM(0.5)); z.SetMinThickness(FM(0.25))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); z.SetZoneName("%s_%s" % (z_["name"], r)); poly(z, [T(p) for p in z_["pts"]]); b.Add(z)
    for z_ in blk["keepouts"]:                                          # nothing but the inductor's own pads under it
        z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False); z.SetDoNotAllowZoneFills(False); z.SetLayer(LYR[z_["layer"]]); z.SetZoneName("keep_L_%s1_B" % r)
        poly(z, [T(p) for p in z_["pts"]]); b.Add(z)
print("12 V blocks:", len(PL.BLOCKS), "x", len(blk["parts"]), "parts,", len(blk["tracks"]), "tracks,", len(blk["vias"]), "vias - every pad on its main pcb place and net")

# ---------------------------------------------------------------- every other part
for ref, (x, y, side, rot) in PL.P.items():
    assert ref not in done_block, ref
    add(ref, x, y, side, rot, by_pad1=ref.startswith("J_"))
missing = sorted(r for r in parts if r not in fps); extra = sorted(r for r in fps if r not in parts)
assert not missing and not extra, ("not placed", missing, "not in the model", extra)

# ---------------------------------------------------------------- hand copper
hand = list(PL.HAND)
for r in PL.BLOCKS:
    for (n, w, lay, pts) in PL.BLOCK_HAND: hand.append((n.format(r=r), w, lay, [q.format(r=r, **PL.SLOTS[r]) if isinstance(q, str) else q for q in pts]))
for (n, w, lay, pts) in hand:
    pts = [padxy(q) if isinstance(q, str) else q for q in pts]
    for a_, c_ in zip(pts, pts[1:]):
        if math.hypot(a_[0] - c_[0], a_[1] - c_[1]) > 1e-4: track("/" + n, w, lay, a_, c_)
for hv in PL.HVIAS: via("/" + hv[0], hv[1], hv[2], *(hv[3:5] if len(hv) > 3 else (0.8, 0.4)))
for ref, dx, dy in PL.THERMAL:
    p = fps[ref].GetPosition(); via("/GND", f(p.x) + dx, f(p.y) + dy)

# ---------------------------------------------------------------- pours: GND on all four layers ; screw keep-outs
for lay in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(b); z.SetLayer(lay); z.SetNet(net("/GND")); z.SetIsFilled(False); z.SetMinThickness(FM(0.2)); z.SetLocalClearance(FM(0.15))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL); z.SetThermalReliefGap(FM(0.2)); z.SetThermalReliefSpokeWidth(FM(0.5))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); poly(z, [(0.5, 0.5), (W - 0.5, 0.5), (W - 0.5, H - 0.5), (0.5, H - 0.5)]); b.Add(z)
for h, (hx, hy) in M.HOLE_XY.items():
    for lay, rr, tag in ((pcbnew.F_Cu, M.KEEP_F, "F"), (pcbnew.B_Cu, M.KEEP_B[h], "B"), (pcbnew.In1_Cu, M.KEEP_IN, "I1"), (pcbnew.In2_Cu, M.KEEP_IN, "I2")):
        z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False); z.SetDoNotAllowZoneFills(True); z.SetLayer(lay); z.SetZoneName("screw_%s_%s" % (h, tag))
        poly(z, [(hx + rr * math.cos(a * math.pi / 16), hy + rr * math.sin(a * math.pi / 16)) for a in range(32)]); b.Add(z)

# ---------------------------------------------------------------- silk
def text(s, x, y, size=1.0, side="F", rot=0):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetPosition(mm(x, y)); t.SetLayer(pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS)
    size = max(size, 1.0); t.SetTextSize(pcbnew.VECTOR2I_MM(size, size)); t.SetTextThickness(FM(max(size * 0.15, 0.15))); t.SetTextAngleDegrees(rot)
    if side == "B": t.SetMirrored(True)
    b.Add(t)
for (s, x, y, size, side, rot) in PL.TEXTS: text(s, x, y, size, side, rot)
for i, r in enumerate(M.RAILS):
    p = fps["TP%d" % (i + 1)].GetPosition(); text("TP 12V%s" % r, f(p.x), f(p.y) - 2.4, 1.0, "F")
    c = bb(fps["R_OVX%s1" % r].GetCourtyard(pcbnew.B_CrtYd).BBox())       # the cut link gets a box and a name on the back
    sh = pcbnew.PCB_SHAPE(b); sh.SetShape(pcbnew.SHAPE_T_RECT); sh.SetStart(mm(c[0] + 0.12, c[1] + 0.12)); sh.SetEnd(mm(c[2] - 0.12, c[3] - 0.12)); sh.SetLayer(pcbnew.B_SilkS); sh.SetWidth(FM(0.15)); b.Add(sh)

# ---------------------------------------------------------------- courtyard check per side: courtyards of the parts on that side, through-hole pads (+0.2) on both, screws, edge
boxes = {"F": [], "B": []}
for ref, fp in fps.items():
    side = "B" if fp.IsFlipped() else "F"
    c = fp.GetCourtyard(pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd)
    if c.OutlineCount() and not ref.startswith("H"): boxes[side].append((ref, bb(c.BBox())))
    other = "F" if side == "B" else "B"
    for p in fp.Pads():
        if p.GetDrillSize().x > 0 and not ref.startswith("H"):
            q = bb(p.GetBoundingBox()); boxes[other].append((ref + ".pin", [q[0] - 0.2, q[1] - 0.2, q[2] + 0.2, q[3] + 0.2]))
def ov(a, c): return a[0] < c[2] - 0.02 and c[0] < a[2] - 0.02 and a[1] < c[3] - 0.02 and c[1] < a[3] - 0.02
def rd(px, py, r): return math.hypot(max(r[0] - px, 0, px - r[2]), max(r[1] - py, 0, py - r[3]))
EDGE_OK = ("J_PKL1", "J_PKR1", "J_T3", "J_T4", "J_T5", "J_T6", "J_T7")      # push-in terminals: the wire side sits at the board edge
bad = 0
for side in "FB":
    L = boxes[side]
    for i, (r1, a) in enumerate(L):
        for (r2, c) in L[i + 1:]:
            if r1.split(".")[0] == r2.split(".")[0]: continue
            if ov(a, c): print("  OVERLAP[%s] %-10s %s x %-10s %s" % (side, r1, [round(v, 2) for v in a], r2, [round(v, 2) for v in c])); bad += 1
        for h, (hx, hy) in M.HOLE_XY.items():
            keep = M.KEEP_B[h] if side == "B" else M.KEEP_F
            if rd(hx, hy, a) < keep - 0.02: print("  SCREW[%s] %s x %s (%.2f mm inside)" % (side, r1, h, keep - rd(hx, hy, a))); bad += 1
        if not r1.startswith(EDGE_OK) and (a[0] < 0.3 or a[1] < 0.3 or a[2] > W - 0.3 or a[3] > H - 0.3): print("  EDGE[%s] %s %s" % (side, r1, [round(v, 2) for v in a])); bad += 1
# SMD pads keep 1.5 mm to a through-hole pad of another part on their side of the board (hand soldering side of the THT pins = the back)
tht = [(ref, bb(p.GetBoundingBox())) for ref, fp in fps.items() for p in fp.Pads() if p.GetDrillSize().x > 0 and not ref.startswith(("H", "TP"))]
near = 0
for ref, fp in fps.items():
    if not fp.IsFlipped(): continue
    for p in fp.Pads():
        if p.GetDrillSize().x > 0 or not p.GetNumber(): continue
        q = bb(p.GetBoundingBox())
        for (r2, t) in tht:
            if r2 == ref: continue
            d = math.hypot(max(t[0] - q[2], 0, q[0] - t[2]), max(t[1] - q[3], 0, q[1] - t[3]))
            if d < 1.5: print("  NEAR-THT %s.%s  %.2f mm from a pin of %s" % (ref, p.GetNumber(), d, r2)); near += 1
print("courtyard check:", "OK" if not bad else "%d problems" % bad, "| SMD pads within 1.5 mm of a through-hole pin:", near)
out = os.path.join(ROOT, "work", "placed.kicad_pcb")
pcbnew.SaveBoard(out, b)
shutil.copy(os.path.join(ROOT, NAME + ".kicad_pro"), out[:-4] + ".kicad_pro")
print("saved work/placed.kicad_pcb, footprints", len(fps), "nets", len(nets))
if bad and "--force" not in sys.argv: sys.exit(1)
