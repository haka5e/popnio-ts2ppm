# -*- coding: utf-8 -*-
"""Board data and 3D models for the pictures, from the PUBLIC copies of the two boards (no artwork on their silkscreen).

run:  python -I -X utf8 docs/manual4/export_board.py
out:  board_main.json, board_ext.json      footprints, pads + nets, silkscreen texts (dump_board.py, KiCad python)
      stl/<board>_body.stl                 bare board
      stl/<board>_parts.stl                every fitted part
      stl/<board>_silk.stl                 silkscreen as flat faces
      board_mask.scad                      boxes over silkscreen texts that are a calendar date (not shown in the manual)
STL coordinates: x = KiCad x, y = -KiCad y, board bottom face z 0, top face z 1.6.
"""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import HERE, PCB, KICAD_CLI, KICAD_PY

STL = os.path.join(HERE, "stl")


def cli(pcb, *args):
    r = subprocess.run([KICAD_CLI, "pcb", "export", "stl", "--force", "--user-origin", "0x0mm", *args, pcb], capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()[-300:]


def main():
    os.makedirs(STL, exist_ok=True)
    mask = ["// export_board.py made this: silkscreen texts hidden in the pictures [x0, y0, x1, y1] (KiCad coordinates, front side)"]
    for name, pcb in PCB.items():
        r = subprocess.run([KICAD_PY, os.path.join(HERE, "dump_board.py"), pcb, os.path.join(HERE, "board_%s.json" % name)], capture_output=True, text=True)
        print(name, (r.stdout + r.stderr).strip()[-200:])
        J = json.load(open(os.path.join(HERE, "board_%s.json" % name), encoding="utf-8"))
        m = []
        for t in J["silk"]:      # a text of several lines: only the line that is a date
            lines = t["t"].split("\n")
            for i, ln in enumerate(lines):
                if t["side"] == "F" and t.get("bb") and re.fullmatch(r"\d{4}-\d{2}-\d{2}", ln.strip()):
                    x0, y0, x1, y1 = t["bb"]; h = (y1 - y0) / len(lines)
                    m.append([x0, y0 + i * h, x1, y0 + (i + 1) * h])
                    lines[i] = "(date)"
            t["t"] = "\n".join(lines)
        json.dump(J, open(os.path.join(HERE, "board_%s.json" % name), "w", encoding="utf-8"), indent=0)      # kept without the date text
        mask.append("MASK_%s = [%s];" % (name, ", ".join("[%.2f, %.2f, %.2f, %.2f]" % tuple(b) for b in m)))
        if "--data" in sys.argv:
            continue
        print(cli(pcb, "--board-only", "-o", os.path.join(STL, name + "_body.stl")))
        print(cli(pcb, "--no-board-body", "--no-dnp", "-o", os.path.join(STL, name + "_parts.stl")))
        print(cli(pcb, "--no-board-body", "--no-components", "--include-silkscreen", "-o", os.path.join(STL, name + "_silk.stl")))
    open(os.path.join(HERE, "board_mask.scad"), "w", encoding="utf-8").write("\n".join(mask) + "\n")


if __name__ == "__main__":
    main()
