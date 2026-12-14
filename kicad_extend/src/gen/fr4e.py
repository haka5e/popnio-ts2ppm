# -*- coding: utf-8 -*-
"""board -> work/fr/ext.dsn for Freerouting (KiCad python).   fr4e.py [board.kicad_pcb]
Everything already on the board (the two transplanted 12 V blocks, the hand copper) is locked. In1 and In2 are solid GND planes:
both are declared power layers, nothing is routed there."""
import os, sys, pcbnew
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = [x for x in sys.argv[1:] if not x.startswith("--")]
src = A[0] if A else os.path.join(ROOT, "work", "placed.kicad_pcb"); out = os.path.join(ROOT, "work", "fr", "ext.dsn")
os.makedirs(os.path.dirname(out), exist_ok=True)
b = pcbnew.LoadBoard(src); n = 0
for t in b.GetTracks(): t.SetLocked(True); n += 1
b.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER); b.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
ok = pcbnew.ExportSpecctraDSN(b, out)
print("locked", n, "tracks / vias ; DSN", ok, out)
