# enclosure_adapter

[한국어](README.ko.md)

3D-printed guides that join each cabinet harness plug to an XH-to-Dupont cable without touching the harness. The Dupont pins are pushed into the cabinet plug by hand; a two-piece guide wraps both so that neither side can be pulled out, and two C-shaped clips snap over the guide from the side to hold it shut (one over the plug half, one over the Dupont half). The clips come off by hand, so a connector can be opened and closed again.

One guide per cabinet connector used by the rev.4 main pcb: M3, M4, M6, M7, M9, M10, M11.

| Folder | Contents |
|---|---|
| `stl/` | per connector: `clip_bottom_*`, `clip_top_*` (guide halves), `cclip_*_0` / `_1` (C clips, plug side / Dupont side) |
| `print/11_clips_cclips_rev4` | one plate with everything: 7 guides (14 halves) + 14 C clips. `.3mf` = plate, `.gcode.3mf` = sliced for the Bambu Lab P1S Combo |
| `print/10_cclips_rev4` | the 14 C clips only |
| `img/` | pictures |
| `src/` | `popnio_clip.scad` (OpenSCAD), `floorbox_data.scad` (connector data it includes), `make_clip_3mf.py` (builds the plates; written against the original repository layout) |

PLA, no supports. Each guide half is marked with the connector name and with CABINET / DUPONT for the two ends; the clips are marked "C" (plug side) and "D" (Dupont side).

![guide with C clips](img/cclip_closed_M3.png)

> **The `.gcode.3mf` files in `print/` are sliced and optimised for the Bambu Lab P1S Combo (P1SC).** On any other printer, slice the `.3mf` plate or the STL files yourself.
