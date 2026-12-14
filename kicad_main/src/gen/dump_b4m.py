# KiCad python: tracks / vias of work/stage1b.kicad_pcb -> work/geom_b.json (what is already on the board, for gen/fr_tracks4m.py)
import os, json, pcbnew
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys
b = pcbnew.LoadBoard(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "work", "stage1b.kicad_pcb")); out = {"tracks": [], "vias": []}
LN = {pcbnew.F_Cu: "F", pcbnew.B_Cu: "B", pcbnew.In1_Cu: "I", pcbnew.In2_Cu: "I2"}
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T: out["vias"].append({"net": t.GetNetname(), "x": t.GetPosition().x / 1e6, "y": t.GetPosition().y / 1e6})
    else: out["tracks"].append({"net": t.GetNetname(), "layer": LN[t.GetLayer()], "x1": t.GetStart().x / 1e6, "y1": t.GetStart().y / 1e6, "x2": t.GetEnd().x / 1e6, "y2": t.GetEnd().y / 1e6})
json.dump(out, open(sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "work", "geom_b.json"), "w")); print("geom_b:", len(out["tracks"]), "tracks", len(out["vias"]), "vias")
