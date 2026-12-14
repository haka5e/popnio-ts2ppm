# -*- coding: utf-8 -*-
"""gen/jlc_fp_ext.json = pad data of JLC's own footprints for the parts that are new on the extend pcb (KiCad python).
  mkfp4e.py work/fp_A.json work/fp_B.json [work/easy_C4190.json ...]
The EasyEDA / JLCEDA library entries were transcribed twice, independently (the library server refused direct access from this
machine on 11-22, so two readers fetched each entry and wrote down footprint origin, pads and symbol pins). This script takes a part
only if both transcriptions agree in every pad number and coordinate, renames pad numbers to the KiCad numbering where the two
libraries number the same terminal differently (diodes and the LED: by the symbol's pin name, K = KiCad pad 1), writes the json
and prints, per part, which rotation fix lays those pads onto the board pads (the value for ROT in gen/export4e.py)."""
import os, sys, json, math, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REPO = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(REPO, "kicad2", "gen")); sys.path.insert(0, HERE)
import pcbnew, model4e, model2
U = 0.254
A = {p["lcsc"]: p for p in json.load(open(sys.argv[1], encoding="utf-8"))["parts"]}
B = {p["lcsc"]: p for p in json.load(open(sys.argv[2], encoding="utf-8"))["parts"]}
parts = {p.ref: p for p in model4e.build()}
b = pcbnew.LoadBoard(os.path.join(ROOT, "ts2ppm-r4-extend.kicad_pcb"))
byl = collections.defaultdict(list)
for f in b.GetFootprints():
    p = parts[f.GetReference()]
    if p.lcsc_key and not p.nobom: byl[model2.lcsc(p.lcsc_key)[0]].append(f)
def rccw(v, deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a); return (v[0] * c + v[1] * s, -v[0] * s + v[1] * c)
def cent(pts): return (sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts))
out = {}; bad = 0
for lc in sorted(A, key=lambda k: int(k[1:])):
    a, c = A[lc], B.get(lc)
    if a.get("error") or c is None or c.get("error"): print(lc, "NOT READ by both:", a.get("error"), c and c.get("error")); bad += 1; continue
    pa = [(q["number"], round(q["x"], 3), round(q["y"], 3)) for q in a["pads"]]; pc = [(q["number"], round(q["x"], 3), round(q["y"], 3)) for q in c["pads"]]
    if sorted(pa) != sorted(pc) or abs(a["ox"] - c["ox"]) > 0.002 or abs(a["oy"] - c["oy"]) > 0.002:
        print(lc, "THE TWO TRANSCRIPTIONS DIFFER:", sorted(set(pa) ^ set(pc))[:8], (a["ox"], a["oy"]), (c["ox"], c["oy"])); bad += 1; continue
    sa = sorted(tuple(x) for x in a["sym_pins"]); sc = sorted(tuple(x) for x in c["sym_pins"])
    if sa != sc: print(lc, "symbol pins differ:", sa, sc); bad += 1; continue
    fps = byl.get(lc)
    if not fps: print(lc, "is not on the board"); continue
    fpn = parts[fps[0].GetReference()].fp.split(":")[1]; m = {}
    if fpn.startswith(("D_SOD", "D_SM", "LED_")):                 # KiCad: pad 1 = K, pad 2 = A
        for num, name in sa:
            if name.upper() in ("K", "C", "CATHODE", "-"): m[num] = "1"
            elif name.upper() in ("A", "ANODE", "+"): m[num] = "2"
        if not m and sorted(n for n, _ in sa) == ["1", "2"] and all(n == nm for n, nm in sa):
            m = {"1": "1", "2": "2"}; byname = False           # the symbol only numbers its pins: JLC pad 1 taken as the cathode (library convention ; checked on the footprint drawing)
        assert sorted(m.values()) == ["1", "2"], (lc, sa)
    pads = [[m.get(num, num), round((x - a["ox"]) * U, 4), round((y - a["oy"]) * U, 4)] for (num, x, y) in pa]
    out[lc] = {"part": a.get("title", ""), "pkg": a.get("pkg_title", ""), "pads": pads}
    # which fix fits
    res = collections.Counter(); worst = 0
    for f in fps:
        tht = bool(f.GetAttributes() & pcbnew.FP_THROUGH_HOLE); fp_pads = list(f.Pads()); pos = f.GetPosition()
        if tht:
            xs = [q.GetPosition().x for q in fp_pads]; ys = [q.GetPosition().y for q in fp_pads]; pos = pcbnew.VECTOR2I((min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2)
        front = f.GetLayer() == pcbnew.F_Cu; base = f.GetOrientationDegrees() if front else 180.0 - f.GetOrientationDegrees()
        bp = collections.defaultdict(list); 
        for q in fp_pads:
            if q.GetNumber() != "": bp[q.GetNumber()].append((q.GetPosition().x / 1e6, q.GetPosition().y / 1e6))
        e = {}
        for fix in (0, 90, 180, 270):
            ep = collections.defaultdict(list)
            for num, ex, ey in pads:
                v = rccw((ex, ey), (base + fix) % 360)
                if not front: v = (-v[0], v[1])
                ep[num].append((pos.x / 1e6 + v[0], pos.y / 1e6 + v[1]))
            common = sorted(set(bp) & set(ep)); assert len(common) >= 2, (lc, sorted(bp), sorted(ep))
            e[fix] = max(math.hypot(cent(bp[k])[0] - cent(ep[k])[0], cent(bp[k])[1] - cent(ep[k])[1]) for k in common)
        best = min(e, key=e.get); res[(best, tuple(sorted(k for k in e if e[k] < e[best] + 0.3)))] += 1; worst = max(worst, e[best])
    print("%-10s %-22s %-34s on %-34s x%-2d fix %s  worst %.2f mm%s  map %s" % (lc, a.get("title", "")[:22], a.get("pkg_title", "")[:34], fpn[:34], len(fps),
          sorted((k[0] if k[0] < 180 else k[0] - 360, n) for k, n in res.items()), worst, "  (also fits: %s)" % sorted({x for k in res for x in k[1]} - {k[0] for k in res}) if any(len(k[1]) > 1 for k in res) else "", m or "-"))
for fn in sys.argv[3:]:            # entries read directly from the library on an earlier day (the compact extract of ../kicad4m's order work)
    e = json.load(open(fn, encoding="utf-8")); lc = e["lcsc"]; assert lc not in out
    out[lc] = {"part": e["title"], "pkg": e["pkg_title"], "pads": [[q["num"], round((q["x"] - e["ox"]) * U, 4), round((q["y"] - e["oy"]) * U, 4)] for q in e["pads"]]}
    print(lc, e["title"], e["pkg_title"], "from", os.path.basename(fn), out[lc]["pads"])
doc = {"_source": "pad centres from the EasyEDA / JLCEDA official library (https://easyeda.com/api/products/<C>/components), read 2026-11-22 by LCSC part number, "
                  "transcribed twice independently and taken only where both agree ; mm about the JLC footprint origin, y down ; pad numbers renamed to the "
                  "KiCad numbering for diodes and the LED (by the symbol pin names)", "parts": out}
s = "{\n" + '"_source": ' + json.dumps(doc["_source"]) + ',\n"parts": {\n' + ",\n".join('%s: %s' % (json.dumps(k), json.dumps(v, ensure_ascii=True)) for k, v in out.items()) + "\n}}\n"
json.loads(s); open(os.path.join(HERE, "jlc_fp_ext.json"), "w", encoding="utf-8").write(s)
print(len(out), "parts written,", bad, "not usable")
