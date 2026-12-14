# kicad_extend

[한국어](README.ko.md)

popnio ts2ppm rev.4 extend pcb (RGB buttons + LED strips). 140 x 95 mm, assembled on both sides (JLCPCB PCBA).

| File | Contents |
|---|---|
| `ts2ppm-r4-extend_gerber.zip` | gerber + drill |
| `ts2ppm-r4-extend_bom.csv` | BOM (LCSC part numbers) |
| `ts2ppm-r4-extend_cpl.csv` | pick-and-place |
| `ts2ppm-r4-extend_render_top.png` / `_bottom.png` | renders |

![top](ts2ppm-r4-extend_render_top.png)

## src

KiCad 10 project (`.kicad_pro` / `.kicad_sch` / `.kicad_pcb`), project footprints (`popnio-ts2ppm.pretty`), netlist, unzipped gerbers, ERC / DRC reports, full BOM, and `gen/`: the Python scripts that generated the schematic, placement and routing. The scripts were written against the original repository layout and are not expected to run as they are here. `src/README.md` describes the design.

The specification is in `../kicad_main/src/spec-rev4.md`.
