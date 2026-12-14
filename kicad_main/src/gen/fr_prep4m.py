# -*- coding: utf-8 -*-
"""work/fr/main.dsn -> work/fr/main_prep.dsn for the native Freerouting 2.5.0 CLI.   python gen/fr_prep4m.py
  1. the new power nets go into the wide classes (the exported board still carries the rev 4 net classes, so they came out
     in kicad_default = 0.15 mm)
  2. footprint outlines are dropped and keep-out areas are turned into fixed wires: the native CLI dies on both
     (GraalVM: "SerializationConstructorAccessor class not found ... ComponentOutline / ObstacleArea") and then hangs for ever
"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model4m
NL = chr(10)
src = os.path.join(ROOT, "work", "fr", "main.dsn"); dst = os.path.join(ROOT, "work", "fr", "main_prep.dsn")
s = open(src, encoding="utf-8").read()
def block(name):
    a = s.index("    (class %s " % name); b = s.index("(circuit", a); return a, b
def nets_of(name):
    a, b = block(name); return s[a:b].split()[2:]
want = {"main": ["/" + n for n in model4m.NETS_MAIN], "v12": ["/" + n for n in model4m.NETS_12V]}
have = {k: set(nets_of(k)) for k in ("kicad_default", "main", "v12")}
allnets = have["kicad_default"] | have["main"] | have["v12"]
new = {"main": [n for n in want["main"] if n in allnets], "v12": [n for n in want["v12"] if n in allnets and n not in want["main"]]}
new["kicad_default"] = sorted(allnets - set(new["main"]) - set(new["v12"]))
for name in ("kicad_default", "main", "v12"):
    a, b = block(name)
    s = s[:a] + "    (class %s %s" % (name, " ".join(new[name])) + NL + "      " + s[b:]
# 11-20 round 4: power nets keep 0.3 mm to everything (the board rule for class main, gen_sch4m.write_project)
i = s.index("    (class main "); j = s.index("(clearance ", i); k = s.index(")", j); s = s[:j] + "(clearance 300" + s[k:]
# ... and the 24 V / 12 V trunks (up to ~6 A) are routed 2.0 mm wide from the start (widen4m only reaches what has room afterwards)
PWR = ["/" + n for n in model4m.PWR_ROUTE if "/" + n in new["main"]]
a, b = block("main"); blk = s[a:s.index(NL + "    )", b) + len(NL + "    )")]
rest = [n for n in new["main"] if n not in PWR]
s = s.replace("    (class main " + " ".join(new["main"]), "    (class main " + " ".join(rest), 1)
pblk = blk.replace("    (class main " + " ".join(new["main"]), "    (class pwr " + " ".join(PWR), 1).replace("(width 1000)", "(width 2000)")
assert pblk != blk and "(width 2000)" in pblk, pblk[:200]
i = s.index("    (class main "); s = s[:i] + pblk + NL + s[i:]
# 11-20 round 5: the 8 LED lines (fixed stubs + vias at both ends, gen/place4m.py) are routed on the FRONT only, away from the bucks
LEDN = ["/LB%d" % k for k in range(8)]
a, b = block("kicad_default"); blk = s[a:s.index(NL + "    )", b) + len(NL + "    )")]
nd = [n for n in s[a:b].split()[2:] if n not in LEDN]
lblk = "    (class led " + " ".join(LEDN) + NL + "      (circuit" + NL + "        (use_via \"Via[0-3]_600:300_um\")" + NL + "        (use_layer F.Cu)" + NL + "      )" + NL + "      (rule" + NL + "        (width 150)" + NL + "        (clearance 165)" + NL + "      )" + NL + "    )"
s = s[:a] + "    (class kicad_default " + " ".join(nd) + NL + "      " + s[b:]
i = s.index("    (class main "); s = s[:i] + lblk + NL + s[i:]
# ... and the 12 V lamp / output nets keep 0.2 mm (they ran 0.17 mm from the input lines after their 1k)
i = s.index("    (class v12 "); j = s.index("(clearance ", i); k = s.index(")", j); s = s[:j] + "(clearance 200" + s[k:]
# 11-20 round 4: the board outline goes 0.15 mm in for the router (it put +5V_M10 0.28 mm from the edge; the board rule is 0.3 mm)
s = s.replace("(path pcb 0  140000 -95000  0 -95000  0 0  140000 0  140000 -95000)", "(path pcb 0  139500 -94500  500 -94500  500 -500  139500 -500  139500 -94500)")
assert "139500 -94500  500" in s, "board outline in the DSN changed"      # 11-20 round 5: 0.5 mm in (VBUS_TOP ran 0.4 mm from the edge)
def cut(tag):
    """remove every (tag ...) s-expression ; returns the removed texts"""
    global s
    out = []
    while True:
        i = s.find("(" + tag + " ")
        if i < 0: return out
        depth = 0; j = i
        while True:
            if s[j] == "(": depth += 1
            elif s[j] == ")":
                depth -= 1
                if depth == 0: break
            j += 1
        out.append(s[i:j + 1]); s = s[:i] + s[j + 1:]
PLAIN = "--plain" in sys.argv        # Java version of Freerouting: only the classes are fixed, nothing is taken out
if PLAIN:
    open(dst, "w", encoding="utf-8").write(s); print("plain: classes only"); sys.exit(0)
JAVA = "--java" in sys.argv          # jar version: outlines and keep-outs stay, only the planes go
if JAVA:      # 0.165 instead of 0.15 for the new copper: Freerouting results came out 0.13..0.149 from vias and pads in a few places
    s = s.replace("(clearance 150)", "(clearance 165)")
n0 = 0 if JAVA else len(cut("outline"))
# planes (conduction areas) kill it too. Without them GND and +3V3 would be routed as ordinary nets, so both become nets without
# pins: their pads and their fixed copper stay as obstacles, nothing is routed for them (their open ends are joined afterwards).
if "--noin1" in sys.argv:        # In1 becomes a power layer like In2: Freerouting puts nothing there, the +3V3 plane stays whole
    i = s.index("(layer In1.Cu"); j = s.index("(type signal)", i); assert j - i < 40; s = s[:j] + "(type power)" + s[j + len("(type signal)"):]
_pl = cut("plane"); npl = len(_pl)
_keep = [t for t in _pl if "In2.Cu" in t or ("--noin1" in sys.argv and "In1.Cu" in t)]     # --noin1: the +3V3 plane layer is closed too          # the In2 plane stays (as GNDX): without it Freerouting puts signal tracks on In2
i = s.index("    (via "); s = s[:i] + "".join("    " + t + NL for t in _keep) + s[i:]
if "--core" in sys.argv:         # no inner-layer tracks around the MCU, the flash and the 3.3 V regulator: the +3V3 plane stays whole there
    x0, y0, x1, y1 = 30000, 36500, 72000, 61500
    i = s.index("    (via "); s = s[:i] + "    (wire_keepout \"\" (polygon In1.Cu 0  %d %d  %d %d  %d %d  %d %d  %d %d))" % (x0, -y0, x1, -y0, x1, -y1, x0, -y1, x0, -y0) + NL + s[i:]
for old, newn in (("/GND", "GNDX"), ("/+3V3", "V33X")):
    s = re.sub(r"(?<=[\s(])" + re.escape(old) + r"(?=[\s)])", newn, s)
    i = s.index("(net " + newn); j = s.index("(pins", i); k = s.index(")", j); s = s[:j] + "(pins" + s[k:]
kos = []; ncirc = 0
for body in ([] if JAVA else cut("keepout")):
    if "(circle" in body: ncirc += 1; continue          # inside a footprint (unplated hole): replaced from geom.json below
    m = re.search(r"\(polygon (\S+) \S+\s+([-\d.\s]+)\)", body); assert m, body[:80]
    v = [float(x) for x in m.group(2).split()]; xs, ys = v[0::2], v[1::2]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys); w, h = x1 - x0, y1 - y0
    # a round keep-out = a 1 um long path as wide as the circle ; a rectangle = a path along its long axis
    if w >= h: kos.append((m.group(1), h, x0 + h / 2, (y0 + y1) / 2, max(x1 - h / 2, x0 + h / 2 + 1), (y0 + y1) / 2))
    else: kos.append((m.group(1), w, (x0 + x1) / 2, y0 + w / 2, (x0 + x1) / 2, max(y1 - w / 2, y0 + w / 2 + 1)))
import json
for p in json.load(open(os.path.join(ROOT, "work", "geom.json")))["pads"]:
    if p.get("npth"):
        for layer in ("F.Cu", "In1.Cu", "B.Cu"): kos.append((layer, (p["drill"] + 0.6) * 1000, p["cx"] * 1000, -p["cy"] * 1000, p["cx"] * 1000 + 1, -p["cy"] * 1000))
if kos and not JAVA and "--nokeep" not in sys.argv:
    i = s.index("  (network") + len("  (network"); s = s[:i] + NL + "    (net KEEPOUT" + NL + "      (pins)" + NL + "    )" + s[i:]
    i = s.index("    (class kicad_default ") + len("    (class kicad_default "); s = s[:i] + "KEEPOUT " + s[i:]
    i = s.index("  (wiring") + len("  (wiring")
    s = s[:i] + "".join(NL + "    (wire (path %s %d  %d %d  %d %d)(net KEEPOUT)(type fix))" % k for k in kos) + s[i:]
open(dst, "w", encoding="utf-8").write(s)
print("outlines dropped:", n0, "| keep-outs turned into fixed wires:", len(kos), "| footprint hole keep-outs replaced:", ncirc)
print("classes: main", len(new["main"]), "v12", len(new["v12"]), "default", len(new["kicad_default"]), "| moved to main:", sorted(set(new["main"]) - have["main"]), "to v12:", sorted(set(new["v12"]) - have["v12"]))
