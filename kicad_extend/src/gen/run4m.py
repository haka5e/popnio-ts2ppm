# -*- coding: utf-8 -*-
"""run a finishing script of the main pcb (../kicad4m/gen/*.py) on the extend board.   run4m.py <script> [its arguments]
Those scripts read board size, holes and net classes from `model4m`: here that name is bound to the extend model (gen/model4e.py),
so the same code works on this board without a copy of it. The few tables in them that name main pcb nets / parts are replaced by
the extend ones below (the script text is patched in memory ; every table must be found, or this stops)."""
import os, sys, re
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import model4e
sys.modules["model4m"] = model4e
_T = ["+12V_PKL", "+12V_PKR"] + ["+12V_T%d" % k for k in range(3, 8)]
TABLES = {
    # vias per layer change (one 1.0 / 0.5 mm via ~2 A): trunks 4, the 1.5 A terminal feeds 2
    "powervia4m.py": {"NEED": dict([("+24V_IN", 4), ("+24V_E", 4), ("+12V_AR", 4), ("+12V_BR", 4), ("+12V_A", 4), ("+12V_B", 4), ("BKA_SW", 3), ("BKB_SW", 3)] + [(n, 2) for n in _T])},
    # track width wanted where there is room (the rest: class width)
    "widen4m.py": {"WIDE": {"+24V_IN": 2.0, "+24V_E": 2.0, "+12V_AR": 2.0, "+12V_BR": 2.0, "+12V_A": 2.0, "+12V_B": 2.0, "BKA_SW": 1.5, "BKB_SW": 1.5}},
    # GND vias at the ground pads that carry amps or surges (the two 12 V blocks brought theirs from the main pcb)
    "gndvia4m.py": {"WANT": {"D_TVSI1": (4, 0.8, 0.4), "C_BULK1": (4, 0.8, 0.4), "C_INP1": (2, 0.6, 0.3), "C_5VI1": (1, 0.6, 0.3), "C_5VO1": (1, 0.6, 0.3),
                             "DZ_5V1": (2, 0.6, 0.3), "R_ING2": (1, 0.6, 0.3),
                             # the buffers and their decoupling: each ground pad its own way to the planes (the +5V_L tracks cut the back pour into pockets)
                             "C_H1": (2, 0.6, 0.3), "C_H2": (2, 0.6, 0.3), "C_H3": (2, 0.6, 0.3), "C_H4": (2, 0.6, 0.3),
                             "U_H1": (1, 0.6, 0.3), "U_H2": (1, 0.6, 0.3), "U_H3": (1, 0.6, 0.3), "U_H4": (1, 0.6, 0.3),
                             **{"C_W%d" % n: (1, 0.6, 0.3) for n in range(1, 10)}, **{"D_CL%d" % n: (1, 0.6, 0.3) for n in range(1, 8)}}},
    # copper pours at warm pads: the soft-start MOSFET's drain tab and source lead
    # (F_IN1 pad 2 lies in the pour of the MOSFET's source lead)
    "heat4m.py": {"PADS": [("Q_IN1", "2"), ("Q_IN1", "3"), ("F_IN1", "1")]},
}
# ... and every other SMD part outside the two blocks that has a GND pad gets one via tied to that pad by a track: a small pad can
# end up on a sliver of the back pour that no stitching via reaches (11-22: C_5VO2)
_blk = {n.format(r=r) for r in model4e.RAILS for n in list(model4e.BUCK.values()) + list(model4e.OVP.values())}
for _p in model4e.build():
    if _p.ref in _blk or _p.ref.startswith(("J_", "H", "TP")) or "GND" not in _p.pins.values(): continue
    TABLES["gndvia4m.py"]["WANT"].setdefault(_p.ref, (1, 0.6, 0.3))
script = os.path.join(REPO, "kicad4m", "gen", sys.argv[1])
src = open(script, encoding="utf-8").read()
for name, val in TABLES.get(sys.argv[1], {}).items():
    m = re.search(r"^%s = [\[{]" % name, src, re.M); assert m, (sys.argv[1], name)
    depth = 0; j = m.end() - 1
    while True:                                   # the end of the literal (brackets balanced)
        if src[j] in "[{(": depth += 1
        elif src[j] in "]})":
            depth -= 1
            if depth == 0: break
        j += 1
    src = src[:m.start()] + "%s = %r" % (name, val) + src[j + 1:]
sys.argv = [script] + sys.argv[2:]
g = {"__name__": "__main__", "__file__": script}
exec(compile(src, script, "exec"), g)
