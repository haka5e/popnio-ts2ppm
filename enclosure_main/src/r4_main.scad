// rev 4 main pcb (kicad4m, 140 x 95) : tray + lid.   python enclosure/r4/r4box_build.py all main
// part = tray | lid | leg | knob | scene | tray_view | lid_view | check_tray | check_lid | check_lid_tray | check_knob | check_ctrl
include <r4_data_main.scad>
part = "scene";  lid_on = true;  show_plugs = true;
board_stl = "work/board_main.stl";

rail = 5;                    // the boards keep JLC's 5 mm edge rails on the top and bottom long edges (board 140 x 105)
mx = 11;  my = 10.5;          // = 5.5 + rail.  board edge to the outside: x for the magnet columns beside the board, y = rail + 5.5 (tray + lid still fit one plate, see make_r4_3mf.py)
Z0 = -16;                    // floor top (tallest back part 10.6 + leg screw head 2.2 + room)
vent_z = [-14, -7];  VENT_Y = [];
LEG_NOM = [[14, 16], [126, 16], [14, 79], [126, 79]];        // wanted leg centres, case coordinates (the script moves them clear of bosses and posts -> LEGS)
USB_SLOT = [59.2, 74.6];
usb_slot_z = -9.5;  usb_lid_z = 1.6;                          // left rim: USB-C plug (receptacle on the back, centre y 66.9, z -3.2); the lid wall is open up to z 1.6 above it
JACK_CUT = [41.7, 55.7];
jack_y = 48.7;  jack_z0 = 0;                                 // left wall + plate: grip of the 5.5 x 2.1 barrel plug (jack axis y 48.7, z 6.5 : from the 3D model)
EXTRA_WIN = [[-1.0, 76.0, 7.8, 95.8]];                       // FG screw (H1, bottom left): ring terminal + wire, joined to the 24 V window
GRILLE = [for (x = [58 : 5 : 98]) [x - 1, 62, x + 1, 78]];   // over the 12 V converter
logo_xy = [66, 39];  logo_s = 1;  logo_up = 0.6;
// [text, x, y, size, halign, rotation]  (KiCad coordinates) : names as on the silkscreen (the VL input is just 24V there).
// NOT on the lid any more (flat top, labels_on = false in r4box.scad). Kept as the map of names: part = label_plan.
// The + / - of the 12 V OUT terminal come from the silkscreen by script (PINLBL in the data file).
LABELS = [
    ["M3", 26.0, 15.0, 3.2, "center", 0], ["M4", 63.3, 15.0, 3.2, "center", 0], ["M9", 96.8, 15.0, 3.2, "center", 0], ["M6", 122.8, 15.0, 3.2, "center", 0],
    ["M10", 130.4, 22.6, 3.2, "right", 0], ["12V OUT", 131.3, 38.6, 3.0, "right", 0], ["M11", 130.4, 78.0, 3.2, "right", 0],
    ["M7", 128.5, 83.2, 3.0, "center", 0], ["Extend-Key", 111.8, 83.4, 2.6, "center", 0], ["Extend-LED", 87.8, 83.4, 2.6, "center", 0],
    ["PKR", 67.0, 83.2, 3.0, "center", 0], ["PKL", 53.5, 83.2, 3.0, "center", 0],
    ["24V", 13.9, 70.6, 3.0, "center", 0], ["+", 10.8, 74.9, 3.2, "center", 0], ["-", 17.0, 74.9, 3.2, "center", 0], ["FG", 3.2, 73.4, 2.8, "center", 0],
    ["24V IN", 18.8, 47.4, 3.0, "left", 0], ["CENTER +", 18.8, 51.8, 2.6, "left", 0],
    ["UPD", 6.3, 24.4, 2.6, "right", 0], ["HID", 8.9, 27.9, 2.6, "center", 0], ["KBD", 11.5, 24.4, 2.6, "left", 0],
    ["popnio", 40, 68.5, 6, "center", 0], ["rev.4 main", 40, 61.6, 2.6, "center", 0]];
include <r4box.scad>
