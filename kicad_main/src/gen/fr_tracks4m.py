# -*- coding: utf-8 -*-
"""Freerouting session file -> tracks.json for gen/apply4m.py.   python gen/fr_tracks4m.py work/fr/main.ses work/geom.json work/tracks_fr.json
Only what is new goes out: wires / vias that are already on the board (geom.json) and the stand-in nets of gen/fr_prep4m.py are skipped.
Tracks narrower than 0.15 mm (neck-down at pads) are widened to 0.15 (JLC minimum).
"""
import sys, re, json, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "kicad2", "gen"))
from sexp import parse
src, geom, dst = sys.argv[1:4]
FREE = set(json.load(open(sys.argv[4]))) if len(sys.argv) > 4 else set()     # nets Freerouting was free to re-route: their old copper is replaced as a whole
txt = open(src, encoding="utf-8", errors="replace").read()
txt = re.sub(r'\(string_quote\s+"\)', '(string_quote)', txt)
tree = parse(txt)[0]
def find(node, tag): return [c for c in node[1:] if isinstance(c, list) and c and c[0] == tag]
def findall(node, tag, out=None):
    out = [] if out is None else out
    for c in node[1:]:
        if isinstance(c, list) and c:
            if c[0] == tag: out.append(c)
            findall(c, tag, out)
    return out
res = findall(tree, "resolution")[0]; S = {"um": 1e-3, "mm": 1.0, "mil": 0.0254, "inch": 25.4}[str(res[1])] / float(res[2])
LAY = {"F.Cu": "F", "B.Cu": "B", "In1.Cu": "I"}
SKIP = {"KEEPOUT", "GNDX", "V33X"}
g = json.load(open(geom))
old = set()
for t in g["tracks"]:
    a = (round(t["x1"], 2), round(t["y1"], 2)); c = (round(t["x2"], 2), round(t["y2"], 2)); old.add((t["layer"], a, c)); old.add((t["layer"], c, a))
oldv = {(round(v["x"], 2), round(v["y"], 2)) for v in g["vias"]}
tracks, vias, dup, odd = [], [], 0, 0
for net in findall(tree, "net"):
    name = str(net[1])
    if name in SKIP: continue
    for w in find(net, "wire"):
        for p in find(w, "path"):
            if str(p[1]) not in LAY: odd += 1; continue
            L = LAY[str(p[1])]; wd = max(float(p[2]) * S, 0.15); nums = [float(v) for v in p[3:]]
            pts = [(nums[i] * S, -nums[i + 1] * S) for i in range(0, len(nums), 2)]
            for a, c in zip(pts, pts[1:]):
                if math.hypot(a[0] - c[0], a[1] - c[1]) < 1e-4: continue
                if name not in FREE and (L, (round(a[0], 2), round(a[1], 2)), (round(c[0], 2), round(c[1], 2))) in old: dup += 1; continue
                tracks.append({"net": name, "layer": L, "w": round(wd, 4), "x1": round(a[0], 4), "y1": round(a[1], 4), "x2": round(c[0], 4), "y2": round(c[1], 4)})
    for v in find(net, "via"):
        m = re.search(r"_(\d+):(\d+)_um", str(v[1])); d, dr = (int(m.group(1)) / 1000, int(m.group(2)) / 1000) if m else (0.6, 0.3)
        x, y = float(v[2]) * S, -float(v[3]) * S
        if name not in FREE and (round(x, 2), round(y, 2)) in oldv: dup += 1; continue
        vias.append({"net": name, "x": round(x, 4), "y": round(y, 4), "d": d, "drill": dr})
seen = {str(n[1]) for n in findall(tree, "net")}
missing = sorted(n for n in FREE if n not in seen)
if missing: print("  free nets that are not in the session (their old copper is kept):", missing)
json.dump({"tracks": tracks, "vias": vias, "unrouted": [], "replace": sorted(FREE - set(missing))}, open(dst, "w"))
nets = sorted({t["net"] for t in tracks} | {v["net"] for v in vias})
print("new tracks", len(tracks), "new vias", len(vias), "| already on the board (skipped)", dup, "| other layers skipped", odd, "| nets", len(nets))
