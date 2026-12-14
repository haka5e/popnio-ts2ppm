# -*- coding: utf-8 -*-
"""value and LCSC field of every footprint from gen/model4m.py (KiCad python).   fields4m.py board.kicad_pcb
For a part change that keeps its footprint (no re-routing needed): the board then matches the schematic again (DRC parity)."""
import os, sys, pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import model4m
parts = {p.ref: p for p in model4m.build()}
b = pcbnew.LoadBoard(sys.argv[1]); changed = []
for fp in b.GetFootprints():
    p = parts.get(fp.GetReference())
    if not p: continue
    if fp.GetFPIDAsString() != p.fp: print("  FOOTPRINT DIFFERS (needs a rebuild):", p.ref, fp.GetFPIDAsString(), p.fp); continue
    old = (fp.GetValue(), fp.GetFieldText("LCSC") if fp.HasField("LCSC") else "")
    if old != (p.value, p.lcsc):
        fp.SetValue(p.value); fp.SetField("LCSC", p.lcsc); changed.append("%s %s/%s -> %s/%s" % (p.ref, old[0], old[1], p.value, p.lcsc))
if changed: pcbnew.SaveBoard(sys.argv[1], b)
print("fields changed:", len(changed)); [print("  " + c) for c in changed]
