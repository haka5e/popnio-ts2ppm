# Enclosure for the rev.4 extend pcb: source

OpenSCAD source and build scripts for the extend pcb case: tray and lid. Printed parts are in `enclosure_extend/stl/`, the print plate in `enclosure_extend/print/`, pictures in `enclosure_extend/img/`.

## Design

- **Tray + lid.** The board (140 x 95 mm, every connector on an edge) is screwed to a tray (floor + rim). A lid with the same outline closes it into one box, held by four pairs of magnets.
- **Lid first.** The lid plate sits low over the board and has a window for every connector. Put the lid on first, then push the plugs and wires in through the windows.
- **Flat top.** The lid top is a plain flat face, so the lid prints upside down with its top on the bed and needs no support. The connector names and pin marks are therefore not visible with the lid on; names can be printed separately and stuck on.
- **No legs.** The bottom is flat, so the case can be fixed under the control panel with double-sided tape or hook-and-loop tape.

| | |
|---|---|
| Outside size | 162 x 116 mm, tray height 15 mm |
| Board screws | M3x10 x 6, straight into the bosses |
| Magnets | 6 x 3 mm round x 8 (4 pairs), glued in; tray and lid magnets must attract |
| From the side | Nothing. The strip wires leave the push-in terminals at about 45 degrees, over the lid |
| Vents | Slits in all four sides of the tray, and two groups of slits in the lid over the two 12 V converters |

### Details

- **Edge rails.** The boards are used with JLC's 5 mm edge rails still on the top and bottom long edges (board 140 x 105). `rail = 5` in the board file; the checks include the rails.
- **Margins.** 11 mm left and right of the board, 10.5 mm front and back (rail 5 + 5.5). The wide sides hold the magnet columns beside the board. Tray and lid (116 mm deep each) still fit one P1S plate side by side (y 14 to 252).
- **Tray.** Floor 3 mm, rim 2.4 mm. The rim top is at z -2.5, just under the board's bottom face, so there is no side gap below the board. Inside the rim top is a centring lip (2 mm high, 0.4 mm clear of the lid wall) on a 45 degree corbel, which prints without support. The floor top is at z -14.5: tallest back-side part 10.6 mm + clearance; there are no screw heads on the floor.
- **Bosses.** One under each of the six board holes: 7 mm diameter (6 mm where a back-side part is closer than 0.8 mm), 2.5 mm hole, 12 mm deep.
- **Support posts** (no screw). Wherever a connector centre, or an end of a connector longer than 12 mm, has no screw within 12 mm, a post stands next to it on a free spot of the board's back: 5 mm diameter, 4 mm where space is tight. The check requires every connector end to be within 15 mm of a screw or post. The script picks and checks the positions.
- **Lid.** The wall is plain and sits on the tray rim, around the lip. Plate from z 3.5 to 5.5, above the screw heads (2.4 mm). Windows = front-side courtyard of each part + 0.75 mm (push-in terminals 1.0); strips of material narrower than 2 mm between windows are removed. PH headers end 0.5 mm above the lid top, PHD headers about 3.5 mm, push-in terminals 6.2 mm. Each of the two small LEDs on the board has a 3.6 mm light hole.
- **Magnets.** Columns of radius 4.3 mm at the four corners, pockets 6.2 x 3.1 mm in both tray and lid.
- **Heat.** The two 12 V converters are on the back of the board. The lid slits above them are not their exhaust; the heat leaves through the side slits of the tray.
- **Heights.** Part heights come from the board's 3D model (highest point inside each courtyard). Parts without a model use table values: push-in terminal 11.7, PHD 9.0 mm. The PHD value is not measured; its window is open, so it only affects the pictures.

Coordinates: X = board x, Y = board height - board y, Z up, board top face at z 0. The tables are in KiCad coordinates and `cy()` converts them.

## Files

| File | Contents |
|---|---|
| `r4_ext.scad` | Values for this board; includes the two files below. Open this one |
| `r4box.scad` | Shared body: tray, lid, models for pictures, interference checks (the same file as for the main pcb case; its leg and switch cap modules are unused here) |
| `r4_data_ext.scad` | **Generated.** Tables from the board: holes, front connectors, back-side parts and heights, posts, pin marks |
| `ext.json` | Board data dumped from the `.kicad_pcb` by `dump4.py` |
| `dump4.py` | KiCad Python script: board outline, footprints (courtyard, pads), holes, silkscreen text to JSON |
| `r4box_build.py` | JSON to data file, checks, STL and PNG export |
| `make_r4_3mf.py` | Builds the print plate (tray + lid) and slices it |
| `r4box_check.txt` | Result of the last check run |

## Parameters

In `r4_ext.scad` (board-specific):

| Name | Value | Meaning |
|---|---|---|
| `part` | `"scene"` | What to render: `tray`, `lid`, `scene`, `tray_view`, `lid_view`, `check_tray`, `check_lid`, `check_lid_tray`, `check_ctrl` |
| `lid_on`, `show_plugs` | `true` | Show the lid / the plugs and wires in `scene` |
| `mx`, `my` | 11, 10.5 | Margin from the board edge to the outside, x and y |
| `Z0` | -14.5 | Floor top |
| `vent_z`, `VENT_Y` | [-12.5, -6.5], 15 to 80 step 5 | Height range of the side slits; slit positions on the short sides |
| `LEG_NOM`, `USB_SLOT`, `JACK_CUT`, `EXTRA_WIN` | empty | No legs, no side openings, no extra window on this board |
| `GRILLE` | slots | Lid slits over the rail A and rail B converters |
| `LABELS` | table | Connector names and positions as on the silkscreen. Not engraved (`labels_on = false`); kept as a map of names |

In `r4box.scad` (shared):

| Name | Value | Meaning |
|---|---|---|
| `W`, `T` | 3, 1.6 | Floor thickness, board thickness |
| `corner_r` | 5 | Outside corner radius |
| `rim_w`, `rim_top` | 2.4, -2.5 | Rim width and top (where the lid sits) |
| `vent_w`, `VENT_X` | 2, 15 to 125 step 5 | Slit width, slit positions on the long sides |
| `lip_gap`, `lip_d`, `band_w` | 0.4, 2, 1.5 | Centring lip: gap to the lid wall, height, reach inward |
| `mag_off`, `col_r`, `mag_d`, `mag_h` | 5, 4.3, 6.2, 3.1 | Magnet column offset from the corner and radius; pocket diameter and depth |
| `boss_hole`, `boss_depth` | 2.5, 12 | Screw hole in the bosses |
| `full_pz`, `lid_t`, `win_r` | 3.5, 2, 1 | Lid plate bottom, thickness, window corner radius |
| `labels_on` | `false` | `true` engraves `LABELS` and the pin marks into the lid top |

## Regenerating the data file

Needed only after the board changes.

1. Dump the board with KiCad's Python:
   `python dump4.py <path>/ts2ppm-r4-extend.kicad_pcb ext.json`
2. Export the board's 3D model (used for part heights and pictures): `python -X utf8 r4box_build.py board ext`. It runs `kicad-cli pcb export stl` into `work/board_extend.stl`. Without that file the back-side part heights fall back to table values.
3. Write the data file and run the checks: `python -X utf8 r4box_build.py check ext --scad`

`r4box_build.py [board|data|check|stl|png|all] [main|ext]`:

| Step | Action |
|---|---|
| `board` | Export the board STL with kicad-cli |
| `data` | Write `r4_data_ext.scad` |
| `check` | `data` + layout checks in Python (clearances of bosses, posts, magnet columns, screw depths, connector heights, pin marks against nets). With `--scad` also the CGAL interference checks |
| `stl` | Export the parts to `stl/` |
| `png` | Render pictures to `img/` |
| `all` | Everything except `board` |

The interference checks intersect tray with the board's back side, lid with connectors, plugs and wires, and lid with tray; each must be empty. `check_ctrl` is a control that must not be empty.

The pin marks beside the push-in terminals (`+ D B G S`) are read from the silkscreen into `PINLBL` and checked against the net of each terminal pin.

The paths at the top of `r4box_build.py` (`OPENSCAD`, `KICAD_CLI`, and the board file paths in `BOARDS`) are those of the original working tree and must be adjusted; the board file is `kicad_extend/src/ts2ppm-r4-extend.kicad_pcb`. The script handles both boards; run it with `ext` here, since only this board's files are in this folder. `r4box_check.txt` is written only when both boards are checked in one run.

## Exporting parts

With OpenSCAD directly:

```
openscad -o r4_ext_tray.stl -D 'part="tray"' r4_ext.scad
openscad -o r4_ext_lid.stl  -D 'part="lid"'  r4_ext.scad
```

or `python -X utf8 r4box_build.py stl ext`. The parts come out in print orientation: tray with its floor on the bed, lid upside down with its top face on the bed.

`make_r4_3mf.py ext` arranges both parts on one plate (3 walls, 20 % infill, no support) and slices it with Bambu Studio. It calls a helper script (`tools/make_3mf.py`) that is not in this folder, and its program paths must be adjusted as well.

## Printing and assembly

- PLA, no support.
- Glue the magnets in.
- Screw the board to the tray, put the lid on, then plug in the connectors and push the strip wires into the terminals through the windows.
- The pin marks of the push-in terminals are on the board's silkscreen and are hidden by the lid plate. Check them with the lid off before wiring.

## Not yet verified

- A printed case and the holding force of the magnets.
- Heat. With the bottom stuck to the panel no heat leaves downward; only the side slits and the lid slits remain.
