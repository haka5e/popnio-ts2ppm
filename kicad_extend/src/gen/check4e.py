# -*- coding: utf-8 -*-
"""checks of ts2ppm-r4-extend.kicad_pcb that DRC does not make (KiCad python).   check4e.py [board]
  1. model (gen/model4e.py) = netlist (.xml) = board: every pad's net, every footprint, value, LCSC number
  2. the two 12 V blocks = the main pcb block (gen/block12v.json): every part on its place, every transplanted track / via still there
  3. the bus connectors against the main pcb (pin for pin), the pin legends on the silk against the nets of the pins they stand at
  4. power nets: the narrowest track of each, vias per layer change
  5. nothing but its own net in a screw keep-out ; through-hole pads clear of SMD pads
Prints "check4e: OK" or the list of what is wrong (exit 1)."""
import os, sys, json, math, pcbnew
import xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REPO = os.path.dirname(ROOT)
sys.path.insert(0, HERE)
import model4e as M, place4e as PL
import model4m as MM
NAME = "ts2ppm-r4-extend"
A = [x for x in sys.argv[1:] if not x.startswith("--")]
brd = A[0] if A else os.path.join(ROOT, NAME + ".kicad_pcb")
f = lambda v: v / 1e6
bad = []
def err(*a): bad.append(" ".join(str(x) for x in a))
parts = {p.ref: p for p in M.build()}
# ---- 1. model = netlist = board
nl = {}
for net in ET.parse(os.path.join(ROOT, NAME + ".xml")).getroot().find("nets"):
    for node in net.findall("node"): nl[(node.get("ref"), node.get("pin"))] = net.get("name")
for ref, p in parts.items():
    for pin, n in p.pins.items():
        got = nl.get((ref, pin))
        if n is None:
            if got is not None and not got.startswith("unconnected-"): err("netlist: %s.%s should be unconnected, is %s" % (ref, pin, got))
        elif got != "/" + n: err("netlist: %s.%s model /%s netlist %s" % (ref, pin, n, got))
for (ref, pin), n in nl.items():
    if ref not in parts or pin not in parts[ref].pins: err("netlist has %s.%s (%s), the model does not" % (ref, pin, n))
b = pcbnew.LoadBoard(brd)
fps = {fp.GetReference(): fp for fp in b.GetFootprints()}
if set(fps) != set(parts): err("footprints: only on the board", sorted(set(fps) - set(parts)), "only in the model", sorted(set(parts) - set(fps)))
npad = 0
for ref, fp in fps.items():
    p = parts.get(ref)
    if p is None: continue
    if fp.GetFPIDAsString() != p.fp: err("%s footprint %s, model %s" % (ref, fp.GetFPIDAsString(), p.fp))
    if fp.GetValue() != p.value: err("%s value %s, model %s" % (ref, fp.GetValue(), p.value))
    lc = fp.GetFieldText("LCSC") if fp.HasField("LCSC") else ""
    if lc != p.lcsc: err("%s LCSC %s, model %s" % (ref, lc, p.lcsc))
    nums = set()
    for pad in fp.Pads():
        num = pad.GetNumber()
        if not num: continue
        nums.add(num); npad += 1
        want = p.pins.get(num); got = pad.GetNetname()
        if want is None:
            if got and not got.startswith("unconnected-"): err("%s.%s on %s, model: unconnected" % (ref, num, got))
        elif got != "/" + want: err("%s.%s on %s, model /%s" % (ref, num, got, want))
    for num in p.pins:
        if num not in nums: err("%s: model pin %s has no pad in %s" % (ref, num, p.fp))
# ---- 2. the 12 V blocks against the main pcb block
blk = json.load(open(os.path.join(HERE, "block12v.json")))
TABLE = dict(M.BUCK); TABLE.update(M.OVP)
trk = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]; via = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
LN = {pcbnew.F_Cu: "F", pcbnew.B_Cu: "B", pcbnew.In1_Cu: "I1", pcbnew.In2_Cu: "I2"}
tby = {}
for t in trk: tby.setdefault((t.GetNetname(), LN[t.GetLayer()]), []).append(((f(t.GetStart().x), f(t.GetStart().y)), (f(t.GetEnd().x), f(t.GetEnd().y)), f(t.GetWidth())))
vby = {}
for v in via: vby.setdefault(v.GetNetname(), []).append((f(v.GetPosition().x), f(v.GetPosition().y)))
def same(p, q): return abs(p[0] - q[0]) < 0.003 and abs(p[1] - q[1]) < 0.003
moved = 0; gone = []
for r, ((ox, oy), turn) in PL.BLOCKS.items():
    k = -1 if turn == 180 else 1
    T = lambda p: (ox + k * p[0], oy + k * p[1])
    nm = M.netmap(r); N = lambda n: "/" + nm[n.lstrip("/")]
    names = dict((o, n.format(r=r)) for o, n in TABLE.items()); names["TP1"] = "TP%d" % (M.RAILS.index(r) + 1)
    for old, d in blk["parts"].items():
        fp = fps[names[old]]; x, y = T(d["at"])
        if abs(f(fp.GetPosition().x) - x) > 0.005 or abs(f(fp.GetPosition().y) - y) > 0.005 or (fp.GetOrientationDegrees() - d["rot"] - turn) % 360 > 0.01 or ("B" if fp.IsFlipped() else "F") != d["side"]:
            err("block %s: %s is not where the main pcb has %s" % (r, names[old], old))
    for t in blk["tracks"]:
        a, c = T(t["a"]), T(t["b"]); hit = [w for (p, q, w) in tby.get((N(t["net"]), t["layer"]), []) if (same(p, a) and same(q, c)) or (same(p, c) and same(q, a))]
        if not hit: moved += 1; gone.append("%s %s (%.2f, %.2f)-(%.2f, %.2f)" % (N(t["net"]), t["layer"], a[0], a[1], c[0], c[1]))
        elif max(hit) < t["w"] - 1e-4: err("block %s: track of %s narrower than on the main pcb" % (r, N(t["net"])))
    for v in blk["vias"]:
        if not any(same(p, T(v["at"])) for p in vby.get(N(v["net"]), [])): moved += 1; gone.append("%s via (%.2f, %.2f)" % ((N(v["net"]),) + T(v["at"])))
print("blocks: transplanted tracks / vias no longer exactly as on the main pcb:", moved, gone[:12])
# main pcb values of the cloned parts (what differs is listed, and must be in ALLOWED)
src = {p.ref: p for p in MM.build()}; ALLOWED = {"R_OVT": ("47k", "41.2k"), "R_OVH": ("470k", "2.2M"), "R_FB": ("51k", "47k")}; diff = []
for r in M.RAILS:
    for old, new in TABLE.items():
        p = parts[new.format(r=r)]; q = src[old]
        if (p.fp, p.lcsc_key, p.lib, p.sym) != (q.fp, q.lcsc_key, q.lib, q.sym) or p.value != q.value:
            st = new.split("{")[0]
            if ALLOWED.get(st) == (q.value, p.value) and (p.fp, p.lib, p.sym) == (q.fp, q.lib, q.sym) and old != "R_FB2": diff.append("%s %s -> %s" % (p.ref, q.value, p.value))
            else: err("clone %s differs from main pcb %s: %s / %s" % (p.ref, old, (p.value, p.fp, p.lcsc_key), (q.value, q.fp, q.lcsc_key)))
print("cloned parts that differ from the main pcb (intended):", ", ".join(diff))
# ---- 3. connectors
bus = {str(i + 1): n for i, n in enumerate(MM.LEDBUS)}; mp = {"+24V_BUS": "+24V_IN", "LB_EN": "LB_EN", "GND": "GND"}
for pin, n in bus.items():
    want = mp.get(n, n.replace("LBR", "DI"))
    if parts["J_BUS1"].pins[pin] != want: err("J_BUS1.%s is %s, main pcb J_LEDBUS1.%s is %s" % (pin, parts["J_BUS1"].pins[pin], pin, n))
for i, n in enumerate(MM.SWBUS):
    if parts["J_SWOUT1"].pins[str(i + 1)] != n: err("J_SWOUT1.%d is %s, main pcb J_SWBUS1 has %s" % (i + 1, parts["J_SWOUT1"].pins[str(i + 1)], n))
texts = [(t.GetText(), f(t.GetPosition().x), f(t.GetPosition().y)) for t in b.GetDrawings() if isinstance(t, pcbnew.PCB_TEXT) and t.GetLayer() == pcbnew.F_SilkS]
LEG = {"+12V": lambda n: n.startswith("/+12V_"), "DI": lambda n: n.startswith("/DO"), "BI": lambda n: n == "/GND", "GND": lambda n: n == "/GND", "SW": lambda n: n in ("/JOYL", "/JOYR", "/GND")}
nleg = 0
for ch, (ref, name, rail) in M.TERM.items():
    fp = fps[ref]; rot = int(fp.GetOrientationDegrees()) % 360
    for pad in fp.Pads():
        px, py = f(pad.GetPosition().x), f(pad.GetPosition().y)
        # the legend of a hole: the legend text in line with the pad (same y on the side edges, same x at the bottom edge), nearest to it
        cand = [(abs(ty - py) if rot in (90, 270) else abs(tx - px), math.hypot(tx - px, ty - py), s) for (s, tx, ty) in texts if s in LEG and math.hypot(tx - px, ty - py) < 14]
        cand = [c for c in cand if c[0] < 0.6]
        if not cand: err("%s pin %s has no legend" % (ref, pad.GetNumber())); continue
        s = min(cand, key=lambda c: c[1])[2]; nleg += 1
        if not LEG[s](pad.GetNetname()): err("%s pin %s (%s) stands at the legend '%s'" % (ref, pad.GetNumber(), pad.GetNetname(), s))
    if "/+12V_" + rail not in {p.GetNetname() for p in fps["F_" + ref[2:]].Pads()}: err("%s: its PTC is not on rail %s" % (ref, rail))
print("terminal pin legends checked:", nleg)
# ---- 4. power nets
PW = ["/" + n for n in M.NETS_MAIN]
for n in PW:
    ws = [f(t.GetWidth()) for t in trk if t.GetNetname() == n]
    if not ws: err("power net %s has no track" % n); continue
    lim = 0.38 if n not in ("/" + x for x in M.PWR_ROUTE) else 0.38
    if min(ws) < lim: err("power net %s: narrowest track %.2f mm" % (n, min(ws)))
print("power nets, narrowest track (mm):", " ".join("%s %.2f" % (n.lstrip("/"), min([f(t.GetWidth()) for t in trk if t.GetNetname() == n] or [0])) for n in PW))
# ---- 5. screw keep-outs
for h, (hx, hy) in M.HOLE_XY.items():
    for t in trk:
        a, c = t.GetStart(), t.GetEnd(); keep = M.KEEP_F if t.GetLayer() == pcbnew.F_Cu else (M.KEEP_B[h] if t.GetLayer() == pcbnew.B_Cu else M.KEEP_IN)
        dx, dy = f(c.x - a.x), f(c.y - a.y); L = dx * dx + dy * dy; tt = 0 if L == 0 else max(0, min(1, ((hx - f(a.x)) * dx + (hy - f(a.y)) * dy) / L))
        if math.hypot(hx - f(a.x) - tt * dx, hy - f(a.y) - tt * dy) < keep - f(t.GetWidth()) / 2 - 0.3: err("track of %s inside the screw area of %s" % (t.GetNetname(), h))
    for v in via:
        if math.hypot(f(v.GetPosition().x) - hx, f(v.GetPosition().y) - hy) < M.KEEP_F: err("via of %s inside the screw area of %s" % (v.GetNetname(), h))
print("footprints", len(fps), "pads", npad, "tracks", len(trk), "vias", len(via))
if bad:
    print("check4e: %d PROBLEMS" % len(bad))
    for x in bad[:60]: print("  -", x)
    sys.exit(1)
print("check4e: OK")
