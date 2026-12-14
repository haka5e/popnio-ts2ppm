# -*- coding: utf-8 -*-
"""work/blank.kicad_pcb = the main pcb with everything taken off (KiCad python).   blank4e.py
The extend board is built on it (gen/gen_pcb4e.py in a process of its own) so that it carries the same board setup as the main pcb:
4 copper layers, stack-up, solder-mask / paste settings, via tenting, text defaults. Only the setup is kept."""
import os, sys, pcbnew
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
b = pcbnew.LoadBoard(os.path.join(os.path.dirname(ROOT), "kicad4m", "ts2ppm-r4-main.kicad_pcb"))
kill = list(b.GetFootprints()) + list(b.GetTracks()) + list(b.Zones()) + list(b.GetDrawings())
try: kill += list(b.Groups())
except Exception: pass
n = len(kill)
for k in kill: b.Remove(k)
os.makedirs(os.path.join(ROOT, "work"), exist_ok=True)
pcbnew.SaveBoard(os.path.join(ROOT, "work", "blank.kicad_pcb"), b)
print("blank board: removed", n, "items ; copper layers", b.GetCopperLayerCount())
