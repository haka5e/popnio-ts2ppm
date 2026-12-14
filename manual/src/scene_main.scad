// Scenes with the main pcb and its case.   render: python -I -X utf8 docs/manual4/render.py [scene ...]
// The case is the real design file (enclosure/r4/r4_main.scad + r4box.scad), included with its own output switched off.
//   Case coordinates: X = board x, Y = BH - board y (KiCad y points down), Z up, board top face z 0.
// The board is the 3D export of the public board file (export_board.py -> stl/main_*.stl): x, -y, bottom face z 0.
// The harness adapter (guide halves, cable ties) comes from enclosure/popnio_clip.scad by "use" (modules and functions only).
include <../../enclosure/r4/r4_main.scad>
use <../../enclosure/popnio_clip.scad>
include <common.scad>
include <board_mask.scad>
part = "none";  logo_on = false;  labels_on = false;
scene = "cover";
$fa = 6;  $fs = 0.6;

module stlb() translate([0, BH, -1.51]) children();
// parts without a 3D model in the export: boxes from the courtyards, as r4box.scad draws them
module nomodel(c = CW) {
    for (k = CONN) {
        if (k[1] == "tb") color("#b8b8b8") kbox(grow(k[2], -0.4), 0, k[3]);
        if (k[1] == "phd") color(c) difference() { kbox(grow(k[2], -0.5), 0, k[3]); kbox(grow(k[2], -1.5), 2, k[3] + 1); }
        if (k[1] == "vl") color(c) difference() { kbox(grow(k[2], -0.5), 0, k[3]); kbox(grow(k[2], -1.6), 3, k[3] + 1); }
        if (k[1] == "led") color("#f4f4f4") kbox(grow(k[2], -0.5), 0, k[3]);
    }
    color("#b0b0b0") kbox(USB, -T - 3.2, -T);
}
module board(c = CW) {
    color(PC) stlb() import("stl/main_body.stl", convexity = 6);
    color(c) stlb() import("stl/main_parts.stl", convexity = 6);
    color("#3c3c3c") stlb() import("stl/main_silk.stl", convexity = 4);
    nomodel(c);
    color(PC) for (m = MASK_main) kbox(grow(m, 0.3), 0.02, 0.09);     // a date on the silkscreen: covered
}
module tray_c(c = CW) color(c) tray();
module lid_c(c = CW) color(c) lid();
module legs_c(c = CW, drop = 0) for (p = LEGS) translate([p[0], p[1], Z0 - W - leg_h - drop]) color(c) leg();
module knob_c(c = CW, up = 0) translate([0, 0, up]) color(c) sw_knob(0);
function kc(x, y, z = 0) = [x, cy(y), z];
function ctr(ref) = mid(conn(ref)[2]);

// plugs as r4box.scad draws them (boxes at their places), one connector at a time
module plug1(ref, c = CN, up = 0) { k = conn(ref); r = k[2];
    translate([0, 0, up]) {
        if (k[1] == "xh" || k[1] == "phd") color(c) kbox(grow(r, -1.0), k[3] - 3, k[3] + 4.5);
        if (k[1] == "vl") { color(c) kbox(grow(r, -1.2), 3, 27); for (dx = [-3.1, 3.1]) wire([[mid(r)[0] + dx, cy(mid(r)[1]), 27], [mid(r)[0] + dx, cy(mid(r)[1]), 50]], 2.6); }
    } }
function ptop(ref) = kc(ctr(ref)[0], ctr(ref)[1], conn(ref)[3] + 4.5);
module stub(ref, h = 22, d = 3.2) { p = ptop(ref); wire([p, p + [0, 0, h]], d); }
XH7 = ["J_M3", "J_M4", "J_M9", "J_M6", "J_M10", "J_M11", "J_M7"];
NM7 = ["M3", "M4", "M9", "M6", "M10", "M11", "M7"];
module tb_c() color(DK) tb_wires(conn("J_12V1"));
module pk_plugs(c = CN) for (r = ["J_PKL1", "J_PKR1"]) { plug1(r, c); p = ptop(r); wire([p, p + [0, 0, 14], p + [0, -30, 24]], 2.2); }
module jack_c(c = CN, out = 0) translate([-out, 0, 0]) color(c) jack_plug();
module usb_c(c = CN, out = 0) translate([-out, 0, 0]) color(c) usb_plug();

// harness adapters in a row behind the case (cabinet side), each with its cable down to the header of the same name
AGAP = 7;  AY = 150;  AZ = 62;
function AX(i) = i == 0 ? -22 + clip_w(NM7[0]) / 2 : AX(i - 1) + clip_w(NM7[i - 1]) / 2 + AGAP + clip_w(NM7[i]) / 2;
function mpos(i) = [AX(i), AY, AZ];
module adapter(n, ties = true) { plug_model(n); dupont_model(n); color(CW) bottom(n); color(CW) top(n); if (ties) tie_model(n, CW); }
module cable(i) { a = mpos(i) + [0, 0, -14 - 25]; b = ptop(XH7[i]);
    plug1(XH7[i], CN);
    wire([b, b + [0, 0, 16], [a[0], a[1] - 16, a[2] - 12], a], 3.2); }
module cables() for (i = [0 : 6]) cable(i);
module adapters() for (i = [0 : 6]) translate(mpos(i)) adapter(NM7[i]);
module floorplane() color("#efefef") translate([-60, -40, Z0 - W - leg_h - 4]) cube([330, 240, 4]);
module closed() { tray_c(); legs_c(); board(); knob_c(); lid_c(); }
module lid_flip() translate([0, 0, ft]) rotate([180, 0, 0]) lid();     // print pose: top face down

if (scene == "cover") { floorplane(); closed(); cables(); adapters(); plug1("J_PWR24"); tb_c(); pk_plugs(); usb_c(CW); }
else if (scene == "cal") color(PC) translate([0, 0, -T]) cube([BW, BH, T]);          // bare outline: where the board edges fall in the top view (overlay marks)
else if (scene == "b_top") board();
else if (scene == "b_iso") board();
else if (scene == "sw") board();
// --- print plate (print poses) ---
else if (scene == "p_main") { plate_bed(200, 226);
    translate([-X0, -Y0, W - Z0]) color(CW) tray();
    translate([-X0, 114 + Y1, 0]) color(CW) lid_flip();
    for (i = [0 : 3]) translate([176 + (i % 2) * 18, 10 + floor(i / 2) * 18, 0]) color(CW) leg();
    translate([185, 62, knob_z[1]]) rotate([180, 0, 0]) translate([-SWC[0], -cy(SWC[1]), 0]) color(CW) sw_knob(); }
// --- power ---
else if (scene == "pwr_vl") { board(); plug1("J_PWR24", CN, 24); p = ctr("J_PWR24"); arrow(kc(p[0], p[1], 92), kc(p[0], p[1], 78), 1.4); }
else if (scene == "pwr_jack") { board(); jack_c(CN, 26); arrow([-34, cy(jack_y), 22], [-16, cy(jack_y), 22], 1.4); }
// --- case ---
else if (scene == "c_legs") { tray_c(); legs_c(CN, 16);
    for (p = LEGS) { translate([p[0], p[1], Z0 + 18]) screw_dn(10); arrow([p[0], p[1], Z0 + 46], [p[0], p[1], Z0 + 24], 1.2); } }
else if (scene == "c_mag") { tray_c(); legs_c();
    for (m = MAGS) { translate([m[0], m[1], z_rt + 12]) magnet(); arrow([m[0], m[1], z_rt + 38], [m[0], m[1], z_rt + 18], 1.2); } }
else if (scene == "c_mag2") { color(CW) lid_flip();
    for (m = MAGS) { translate([m[0], -m[1], ft - z_rt + 10]) magnet(); arrow([m[0], -m[1], ft - z_rt + 36], [m[0], -m[1], ft - z_rt + 16], 1.2); } }
else if (scene == "c_board") { tray_c(); legs_c(); translate([0, 0, 30]) board();
    for (h = HOLES) { p = kc(h[0], h[1]); translate([p[0], p[1], 30 + 24]) screw_dn(10); arrow([p[0], p[1], 30 + 50], [p[0], p[1], 30 + 30], 1.3); } }
else if (scene == "c_knob") { tray_c(); legs_c(); board(); knob_c(CN, 14); arrow([SWC[0], cy(SWC[1]), 42], [SWC[0], cy(SWC[1]), 27], 1.0); }
else if (scene == "c_lid") { tray_c(); legs_c(); board(); knob_c(); translate([0, 0, 36]) lid_c(CN);
    for (m = [MAGS[0], MAGS[3]]) arrow([m[0], m[1], ft + 66], [m[0], m[1], ft + 46], 1.4); }
else if (scene == "c_side") { closed(); jack_c(CN, 30); usb_c(CN, 30);
    arrow([-46, cy(jack_y), 26], [-26, cy(jack_y), 26], 1.4); arrow([-70, cy(mid(USB)[1]), -22], [-70, cy(mid(USB)[1]) , -22] + [20, 0, 0], 1.4); }
else if (scene == "c_cables") { closed(); for (r = concat(XH7, ["J_LEDBUS1", "J_SWBUS1"])) { plug1(r); stub(r); } plug1("J_PWR24"); tb_c(); pk_plugs(); usb_c(CW); }
