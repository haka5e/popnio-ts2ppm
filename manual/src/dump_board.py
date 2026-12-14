# -*- coding: utf-8 -*-
# dump_board.py <board.kicad_pcb> <out.json>      (KiCad python, read only; export_board.py calls it once per board)
# What the manual needs from a board: edge, footprints (side, courtyard box, pads with their nets), silkscreen texts.
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); f = lambda v: round(v / 1e6, 3)
bb = b.GetBoardEdgesBoundingBox()
out = {"edge": [f(bb.GetLeft()), f(bb.GetTop()), f(bb.GetRight()), f(bb.GetBottom())], "fps": [], "silk": []}
for fp in b.GetFootprints():
    side = "B" if fp.IsFlipped() else "F"
    cl = pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd
    xs = []; ys = []
    for g in fp.GraphicalItems():
        if g.GetLayer() != cl or g.GetClass() == "PCB_TEXT": continue
        r = g.GetBoundingBox(); xs += [r.GetLeft(), r.GetRight()]; ys += [r.GetTop(), r.GetBottom()]
    pads = [{"n": p.GetNumber(), "net": p.GetNetname(), "x": f(p.GetPosition().x), "y": f(p.GetPosition().y)} for p in fp.Pads()]
    out["fps"].append({"ref": fp.GetReference(), "val": fp.GetValue(), "fpid": str(fp.GetFPID().GetLibItemName()),
                       "x": f(fp.GetPosition().x), "y": f(fp.GetPosition().y), "rot": fp.GetOrientationDegrees(), "side": side,
                       "crt": [f(min(xs)), f(min(ys)), f(max(xs)), f(max(ys))] if xs else None, "pads": pads})
    for g in fp.GraphicalItems():
        if g.GetClass() == "PCB_TEXT" and g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) and g.IsVisible():
            out["silk"].append({"t": g.GetShownText(True), "x": f(g.GetPosition().x), "y": f(g.GetPosition().y), "ref": fp.GetReference(),
                                "side": "F" if g.GetLayer() == pcbnew.F_SilkS else "B"})
for g in b.GetDrawings():
    if g.GetClass() == "PCB_TEXT" and g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
        out["silk"].append({"t": g.GetText(), "x": f(g.GetPosition().x), "y": f(g.GetPosition().y), "ref": "",
                            "side": "F" if g.GetLayer() == pcbnew.F_SilkS else "B",
                            "bb": [f(g.GetBoundingBox().GetLeft()), f(g.GetBoundingBox().GetTop()), f(g.GetBoundingBox().GetRight()), f(g.GetBoundingBox().GetBottom())]})
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), indent=0)
print(len(out["fps"]), out["edge"])
