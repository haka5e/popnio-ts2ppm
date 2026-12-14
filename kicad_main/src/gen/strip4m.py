# -*- coding: utf-8 -*-
"""remove every track / via of the nets listed in tracks.json["replace"] (KiCad python): strip4m.py in.kicad_pcb tracks.json out.kicad_pcb
A step of its own because pcbnew's track list is unusable in the same process after a removal."""
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); gone = set(json.load(open(sys.argv[2])).get("replace", []))
kill = [t for t in b.GetTracks() if t.GetNetname() in gone]
for t in kill: b.Remove(t)
pcbnew.SaveBoard(sys.argv[3], b); print("removed", len(kill), "tracks / vias of", len(gone), "re-routed nets")
