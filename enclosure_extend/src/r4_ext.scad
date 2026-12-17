// rev 4 extend pcb (kicad4e, 140 x 95) : tray + lid, no legs (flat bottom, taped / velcroed under the control panel).
//   python enclosure/r4/r4box_build.py all ext
// part = tray | lid | scene | tray_view | lid_view | check_tray | check_lid | check_lid_tray | check_ctrl
include <r4_data_ext.scad>
part = "scene";  lid_on = true;  show_plugs = true;
board_stl = "work/board_extend.stl";

rail = 5;  mx = 11;  my = 10.5;   // my = 5.5 + rail (JLC edge rails kept on the board)
Z0 = -14.5;                  // floor top (tallest back part 10.6 + room; no screw heads on the floor)
vent_z = [-12.5, -6.5];  VENT_Y = [15 : 5 : 80];   // two 12 V converters on the back: slits on all four sides
LEG_NOM = [];
USB_SLOT = [];
JACK_CUT = [];
jack_y = 0;  jack_z0 = 0;  usb_slot_z = 0;  usb_lid_z = 0;
EXTRA_WIN = [];
GRILLE = concat([for (x = [44 : 5 : 64]) [x - 1, 54, x + 1, 69]],     // over rail A converter
                [for (x = [76 : 5 : 96]) [x - 1, 28, x + 1, 43]]);    // over rail B converter
logo_xy = [50, 30];  logo_s = 0.75;  logo_up = 0.6;  logo_fat = 0.15;   // 3/4 size: lines thickened so none is under one nozzle width
// [text, x, y, size, halign, rotation]  (KiCad coordinates) : same names as the silkscreen.
// NOT on the lid any more (flat top, labels_on = false in r4box.scad). Kept as the map of names: part = label_plan.
// The pin letters beside the push-in terminals (+ D B G S) come from the silkscreen by script (PINLBL in the data file).
LABELS = concat(
    [for (i = [0 : 8]) [str("B", i + 1), 10.05 + 15 * i, 10.6, 3.0, "center", 0]],
    [["D1 PK L", 20.0, 27.8, 2.6, "center", 90], ["D3 TOP", 20.0, 48.3, 2.6, "center", 90], ["D5 MON", 20.0, 65.3, 2.6, "center", 90],
     ["D2 PK R", 120.0, 27.8, 2.6, "center", -90], ["D4 SPK", 120.0, 48.3, 2.6, "center", -90], ["D6 PANEL", 120.0, 65.3, 2.6, "center", -90],
     ["12V STRIP ONLY", 23.9, 47.0, 2.6, "center", 90], ["12V STRIP ONLY", 116.1, 30.0, 2.6, "center", -90],
     ["D7 CAB", 27.0, 86.6, 2.6, "left", 0], ["12V", 27.0, 90.6, 2.6, "left", 0],
     ["D = DATA   B = BI   G = GND   S = SW", 68, 76.6, 2.6, "center", 0],
     ["LED BUS", 69.0, 83.8, 2.6, "center", 0], ["SW BUS", 93.0, 83.8, 2.6, "center", 0],
     ["12V A", 36.05, 47.6, 2.6, "center", 0], ["12V B", 104.05, 47.6, 2.6, "center", 0],
     ["popnio", 99, 66.0, 6, "center", 0], ["rev.4 extend", 99, 72.4, 2.6, "center", 0]]);
include <r4box.scad>
