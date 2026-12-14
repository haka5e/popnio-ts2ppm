# -*- coding: utf-8 -*-
"""work/fr/ext.dsn -> work/fr/ext_prep.dsn for the Freerouting jar (same steps as ../kicad4m/gen/fr_prep4m.py --java --noin1).
  - class pwr (2.0 mm) for the 24 V / 12 V trunks, clearances 0.3 mm (power) / 0.2 mm (12 V branches) / 0.165 mm (rest)
  - the board outline 0.5 mm in for the router
  - In1 / In2 stay closed planes ; GND becomes a net without pins (its pads and copper stay as obstacles, the pours and the
    stitching vias connect it afterwards)"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model4e as M
NL = chr(10)
src = os.path.join(ROOT, "work", "fr", "ext.dsn"); dst = os.path.join(ROOT, "work", "fr", "ext_prep.dsn")
s = open(src, encoding="utf-8").read()
def block(name):
    a = s.index("    (class %s " % name); b = s.index("(circuit", a); return a, b
def nets_of(name):
    a, b = block(name); return s[a:b].split()[2:]
have = {k: nets_of(k) for k in ("kicad_default", "main", "v12")}
want_main = ["/" + n for n in M.NETS_MAIN]; want_v12 = ["/" + n for n in M.NETS_12V]
assert sorted(have["main"]) == sorted(want_main) and sorted(have["v12"]) == sorted(want_v12), (have["main"], have["v12"])
i = s.index("    (class main "); j = s.index("(clearance ", i); k = s.index(")", j); s = s[:j] + "(clearance 320" + s[k:]      # 0.3 mm rule + 0.02: Freerouting comes out a few hundredths short in places
PWR = ["/" + n for n in M.PWR_ROUTE]
a, b = block("main"); e = s.index(NL + "    )", b) + len(NL + "    )"); body = s[b:e]          # "(circuit ... (rule ...)" + the closing bracket
rest = [n for n in have["main"] if n not in PWR]; assert "(width 1000)" in body
s = s[:a] + "    (class pwr " + " ".join(PWR) + NL + "      " + body.replace("(width 1000)", "(width 2000)") + NL + "    (class main " + " ".join(rest) + NL + "      " + body + s[e:]
i = s.index("    (class v12 "); j = s.index("(clearance ", i); k = s.index(")", j); s = s[:j] + "(clearance 200" + s[k:]
# the button lamp feed: its own class, 0.5 mm wide, 0.3 mm from other nets
BTN = ["/" + n for n in M.NETS_BTN]
a, b = block("v12"); e = s.index(NL + "    )", b) + len(NL + "    )"); body = s[b:e]; restv = [n for n in have["v12"] if n not in BTN]
s = s[:a] + "    (class btn " + " ".join(BTN) + NL + "      " + body.replace("(clearance 200)", "(clearance 320)") + NL + "    (class v12 " + " ".join(restv) + NL + "      " + body + s[e:]
assert "(class btn " in s and s.count("(clearance 320)") >= 3
W, H = int(M.BOARD_W * 1000), int(M.BOARD_H * 1000)
old = "(path pcb 0  %d -%d  0 -%d  0 0  %d 0  %d -%d)" % (W, H, H, W, W, H)
assert old in s, "board outline in the DSN is not the expected rectangle"
s = s.replace(old, "(path pcb 0  %d -%d  500 -%d  500 -500  %d -500  %d -%d)" % (W - 500, H - 500, H - 500, W - 500, W - 500, H - 500))
s = s.replace("(clearance 150)", "(clearance 165)")
def cut(tag):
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
for lay in ("In1.Cu", "In2.Cu"):
    i = s.index("(layer " + lay); j = s.find("(type signal)", i)
    if 0 <= j - i < 40: s = s[:j] + "(type power)" + s[j + len("(type signal)"):]
_pl = cut("plane"); _keep = [t for t in _pl if "In1.Cu" in t or "In2.Cu" in t]
i = s.index("    (via "); s = s[:i] + "".join("    " + t + NL for t in _keep) + s[i:]
import place4e as PL
ko = []
for r, ((ox, oy), turn) in PL.BLOCKS.items():
    k = -1 if turn == 180 else 1
    pts = [(ox + k * x, oy + k * y) for (x, y) in PL.BLOCK_KEEP]
    ko.append("    (keepout \"\" (polygon B.Cu 0  %s))" % "  ".join("%d %d" % (round(x * 1000), -round(y * 1000)) for (x, y) in pts + pts[:1]))
i = s.index("    (via "); s = s[:i] + NL.join(ko) + NL + s[i:]
s = re.sub(r"(?<=[\s(])" + re.escape("/GND") + r"(?=[\s)])", "GNDX", s)
i = s.index("(net GNDX"); j = s.index("(pins", i); k = s.index(")", j); s = s[:j] + "(pins" + s[k:]
open(dst, "w", encoding="utf-8").write(s)
print("classes: pwr", len(PWR), "main", len(rest), "v12", len(have["v12"]), "default", len(have["kicad_default"]), "| planes kept", len(_keep), "of", len(_pl), "| block keep-outs", len(ko))
