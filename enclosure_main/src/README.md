# Enclosure for the rev.4 main pcb: source

OpenSCAD source and build scripts for the main pcb case: tray, lid, four legs and a cap for the mode switch. Printed parts are in `enclosure_main/stl/`, the print plate in `enclosure_main/print/`, pictures in `enclosure_main/img/`.

## Design

- **Tray + lid.** The board (140 x 95 mm, every connector on an edge) is screwed to a tray (floor + rim). A lid with the same outline closes it into one box, held by four pairs of magnets.
- **Lid first.** The lid plate sits low over the board and has a window for every connector. Put the lid on first, then push the plugs in through the windows.
- **Flat top.** The lid top is a plain flat face, so the lid prints upside down with its top on the bed and needs no support. The connector names are therefore not visible with the lid on; names can be printed separately and stuck on.
- **Legs.** Four legs lift the tray so that the cabinet harness can pass underneath.

| | |
|---|---|
| Outside size | 162 x 116 mm, tray height 16.5 mm, plus legs 25 mm |
| Board screws | M3x10 x 6, straight into the bosses |
| Leg screws | M3x10 x 4, from inside the tray into the legs |
| Magnets | 6 x 3 mm round x 8 (4 pairs), glued in; tray and lid magnets must attract |
| Feet | Rubber pads, 10 mm round x 4 |
| From the side | Left: 24 V barrel plug (cut in the lid wall and plate) and USB-C (slot in the tray rim, below the board) |
| Vents | Slits in both long sides of the tray, and slits in the lid over the 12 V converter |

### Details

- **Edge rails.** The boards are used with JLC's 5 mm edge rails still on the top and bottom long edges (board 140 x 105). `rail = 5` in the board file; the checks include the rails.
- **Margins.** 11 mm left and right of the board, 10.5 mm front and back (rail 5 + 5.5). The wide sides hold the magnet columns beside the board. Tray and lid (116 mm deep each) still fit one P1S plate side by side (y 14 to 252).
- **Tray.** Floor 3 mm, rim 2.4 mm. The rim top is at z -2.5, just under the board's bottom face, so there is no side gap below the board. Inside the rim top is a centring lip (2 mm high, 0.4 mm clear of the lid wall) on a 45 degree corbel, which prints without support. The floor top is at z -16: tallest back-side part 10.6 mm + leg screw head 2.2 mm + clearance.
- **Bosses.** One under each of the six board holes: 7 mm diameter (6 mm where a back-side part is closer than 0.8 mm), 2.5 mm hole, 12 mm deep.
- **Support posts** (no screw). Wherever a connector centre, or an end of a long connector, has no screw within 12 mm, a post stands next to it on a free spot of the board's back: 5 mm diameter, 4 mm where space is tight. The check requires every connector end to be within 15 mm of a screw or post. The script picks and checks the positions.
- **Lid.** The wall is plain and sits on the tray rim, around the lip. Plate from z 3.5 to 5.5, above the screw heads (2.4 mm). Windows = front-side courtyard of each part + 0.75 mm (terminal block 1.0, VL connector 0.5); strips of material narrower than 2 mm between windows are removed. XH headers end 1.5 mm above the lid top, the PHD header about 3.5 mm, the push-in terminal 6.2 mm.
- **Left wall.** Around the barrel jack axis (y 48.7, z 6.5, taken from the board's 3D model) the wall and plate are cut open 14 mm wide for the plug's grip. The USB-C receptacle is on the back of the board, so the tray rim and lip have a slot for the plug (bottom at z -9.5) and the lid wall above it is open up to z 1.6.
- **FG screw** (hole H1, bottom left). Its window is joined to the 24 V window so a ring terminal and its wire fit.
- **Magnets.** Columns of radius 4.3 mm at the four corners, pockets 6.2 x 3.1 mm in both tray and lid.
- **Legs.** 12 mm diameter, 25 mm high, with a 6 mm stud that fits a pocket under the tray floor. Screw hole 10.5 mm deep. The script moves the leg positions clear of bosses and posts.
- **Switch cap** (`knob`). A 5 x 4.2 mm cap pushed onto the 2 x 2 mm handle of the mode slide switch; it reaches above the lid plate (z 5.0 to 10.2).
- **Heights.** Part heights come from the board's 3D model (highest point inside each courtyard). Parts without a model use table values: VL 10.4, push-in terminal 11.7, switch body 4.4 / handle top 8.7, PHD 9.0 mm. The PHD value is not measured; its window is open, so it only affects the pictures.

Coordinates: X = board x, Y = board height - board y, Z up, board top face at z 0. The tables are in KiCad coordinates and `cy()` converts them.

## Files

| File | Contents |
|---|---|
| `r4_main.scad` | Values for this board; includes the two files below. Open this one |
| `r4box.scad` | Shared body: tray, lid, leg, switch cap, models for pictures, interference checks |
| `r4_data_main.scad` | **Generated.** Tables from the board: holes, front connectors, back-side parts and heights, posts, leg positions, pin marks |
| `main.json` | Board data dumped from the `.kicad_pcb` by `dump4.py` |
| `dump4.py` | KiCad Python script: board outline, footprints (courtyard, pads), holes, silkscreen text to JSON |
| `r4box_build.py` | JSON to data file, checks, STL and PNG export |
| `make_r4_3mf.py` | Builds the print plate (tray + lid + cap + 4 legs) and slices it |
| `r4box_check.txt` | Result of the last check run |

## Parameters

In `r4_main.scad` (board-specific):

| Name | Value | Meaning |
|---|---|---|
| `part` | `"scene"` | What to render: `tray`, `lid`, `leg`, `knob`, `scene`, `tray_view`, `lid_view`, `check_tray`, `check_lid`, `check_lid_tray`, `check_knob`, `check_ctrl` |
| `lid_on`, `show_plugs` | `true` | Show the lid / the plugs in `scene` |
| `mx`, `my` | 11, 10.5 | Margin from the board edge to the outside, x and y |
| `Z0` | -16 | Floor top |
| `vent_z`, `VENT_Y` | [-14, -7], none | Height range of the side slits; slit positions on the short sides (none here) |
| `LEG_NOM` | 4 points | Wanted leg centres; the script moves them clear of bosses and posts into `LEGS` |
| `USB_SLOT`, `usb_slot_z`, `usb_lid_z` | [59.2, 74.6], -9.5, 1.6 | USB plug slot: y range, bottom in the tray, top of the opening in the lid wall |
| `JACK_CUT`, `jack_y`, `jack_z0` | [41.7, 55.7], 48.7, 0 | Barrel plug cut: y range, jack axis, lower edge |
| `EXTRA_WIN` | 1 rectangle | Additional lid window (FG screw) |
| `GRILLE` | slots | Lid slits over the 12 V converter |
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
| `leg_d`, `leg_h`, `leg_stud_d`, `leg_stud_h`, `leg_pocket`, `leg_hole` | 12, 25, 6, 1.8, 2, 10.5 | Leg, its stud, the pocket in the floor, screw hole depth |
| `full_pz`, `lid_t`, `win_r` | 3.5, 2, 1 | Lid plate bottom, thickness, window corner radius |
| `sw_body`, `sw_top`, `sw_travel` | 4.4, 8.7, 2 | Slide switch: body height, handle top, travel each way |
| `knob`, `knob_z`, `knob_hole` | [5, 4.2], [5.0, 10.2], 2.3 | Switch cap: size, z range, hole |
| `labels_on` | `false` | `true` engraves `LABELS` and the pin marks into the lid top |

## Regenerating the data file

Needed only after the board changes.

1. Dump the board with KiCad's Python:
   `python dump4.py <path>/ts2ppm-r4-main.kicad_pcb main.json`
2. Export the board's 3D model (used for part heights and pictures): `python -X utf8 r4box_build.py board main`. It runs `kicad-cli pcb export stl` into `work/board_main.stl`. Without that file the back-side part heights fall back to table values.
3. Write the data file and run the checks: `python -X utf8 r4box_build.py check main --scad`

`r4box_build.py [board|data|check|stl|png|all] [main|ext]`:

| Step | Action |
|---|---|
| `board` | Export the board STL with kicad-cli |
| `data` | Write `r4_data_main.scad` |
| `check` | `data` + layout checks in Python (clearances of bosses, posts, magnet columns, screw depths, connector heights, pin marks against nets). With `--scad` also the CGAL interference checks |
| `stl` | Export the parts to `stl/` |
| `png` | Render pictures to `img/` |
| `all` | Everything except `board` |

The interference checks intersect tray with the board's back side and the USB plug, lid with connectors, plugs and wires, lid with tray, and the switch cap with the lid; each must be empty. `check_ctrl` is a control that must not be empty.

The paths at the top of `r4box_build.py` (`OPENSCAD`, `KICAD_CLI`, and the board file paths in `BOARDS`) are those of the original working tree and must be adjusted; the board file is `kicad_main/src/ts2ppm-r4-main.kicad_pcb`. The script handles both boards; run it with `main` here, since only this board's files are in this folder. `r4box_check.txt` is written only when both boards are checked in one run.

## Exporting parts

With OpenSCAD directly:

```
openscad -o r4_main_tray.stl -D 'part="tray"' r4_main.scad
openscad -o r4_main_lid.stl  -D 'part="lid"'  r4_main.scad
openscad -o r4_main_leg.stl  -D 'part="leg"'  r4_main.scad
openscad -o r4_main_knob.stl -D 'part="knob"' r4_main.scad
```

or `python -X utf8 r4box_build.py stl main`. The parts come out in print orientation: tray with its floor on the bed, lid upside down with its top face on the bed. Print one tray, one lid, one cap and four legs.

`make_r4_3mf.py main` arranges these parts on one plate (3 walls, 20 % infill, no support) and slices it with Bambu Studio. It calls a helper script (`tools/make_3mf.py`) that is not in this folder, and its program paths must be adjusted as well.

## Printing and assembly

- PLA, no support. The only bridge is in the lid, over the barrel plug cut (14 mm).
- Glue the magnets in.
- Screw the board to the tray, put the lid on, then plug in the connectors through the windows.
- The pin marks of the 12 V OUT push-in terminal (+ / -) are on the board's silkscreen and are hidden by the lid plate. Check them with the lid off before wiring.

## Not yet verified

- A printed case and the holding force of the magnets.
- The fit of the barrel plug grip (the cut is 14 mm wide) and of the USB-C plug in its slot.
