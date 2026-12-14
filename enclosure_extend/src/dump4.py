# -*- coding: utf-8 -*-
# dump4.py <board.kicad_pcb> <out.json>   (KiCad python, read only)
# rev 4 main / extend board -> what the enclosure needs: edge, footprints (courtyard box, pad box, pads), holes.
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); f = lambda v: round(v / 1e6, 3)
bb = b.GetBoardEdgesBoundingBox()
out = {"edge": [f(bb.GetLeft()), f(bb.GetTop()), f(bb.GetRight()), f(bb.GetBottom())], "fps": []}
for fp in b.GetFootprints():
    side = "B" if fp.IsFlipped() else "F"
    cl = pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd
    fl = pcbnew.B_Fab if side == "B" else pcbnew.F_Fab
    def box(layer):
        xs = []; ys = []
        for g in fp.GraphicalItems():
            if g.GetLayer() != layer or g.GetClass() == "PCB_TEXT": continue
            r = g.GetBoundingBox()
            xs += [r.GetLeft(), r.GetRight()]; ys += [r.GetTop(), r.GetBottom()]
        return [f(min(xs)), f(min(ys)), f(max(xs)), f(max(ys))] if xs else None
    pads = []
    for p in fp.Pads():
        r = p.GetBoundingBox(); d = p.GetDrillSize()
        pads.append({"n": p.GetNumber(), "net": p.GetNetname(), "x": f(p.GetPosition().x), "y": f(p.GetPosition().y),
                     "bb": [f(r.GetLeft()), f(r.GetTop()), f(r.GetRight()), f(r.GetBottom())], "drill": f(max(d.x, d.y)),
                     "npth": p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH})
    out["fps"].append({"ref": fp.GetReference(), "val": fp.GetValue(), "fpid": str(fp.GetFPID().GetLibItemName()),
                       "x": f(fp.GetPosition().x), "y": f(fp.GetPosition().y), "rot": fp.GetOrientationDegrees(), "side": side,
                       "dnp": bool(fp.IsDNP()) if hasattr(fp, "IsDNP") else False,
                       "crt": box(cl), "fab": box(fl), "pads": pads})
out["silk"] = []
for g in b.GetDrawings():
    if g.GetClass() == "PCB_TEXT" and g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
        out["silk"].append({"t": g.GetText(), "x": f(g.GetPosition().x), "y": f(g.GetPosition().y), "side": "F" if g.GetLayer() == pcbnew.F_SilkS else "B",
                            "h": f(g.GetTextHeight()), "rot": g.GetTextAngleDegrees()})
json.dump(out, open(sys.argv[2], "w"), indent=0)
print(len(out["fps"]), out["edge"])
