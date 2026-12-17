# enclosure_extend

[한국어](README.ko.md)

3D-printed case for the rev.4 extend pcb: tray, lid (no legs: flat bottom). The lid is held by magnets and has a window per connector, so the lid goes on first and the plugs go in through the windows. Outside size 162 x 116 mm.

| Folder | Contents |
|---|---|
| `stl/` | parts as STL |
| `print/` | print plate (`.3mf`), sliced plate for the Bambu Lab P1S Combo (`.gcode.3mf`), preview |
| `img/` | pictures |
| `src/` | OpenSCAD source and build scripts |

Printed in PLA without supports. Hardware: M3x10 x 6 for the board, 8 magnets 6 x 3 mm (4 pairs).

![case](img/r4_ext_on.png)

## src

`r4_ext.scad` (this board's values) includes `r4box.scad` (shared body) and `r4_data_ext.scad` (generated from the board by `dump4.py`). Set `part` to `tray` / `lid`. `src/README.md` describes the design.

> **The `.gcode.3mf` files in `print/` are sliced and optimised for the Bambu Lab P1S Combo (P1SC).** On any other printer, slice the `.3mf` plate or the STL files yourself.
