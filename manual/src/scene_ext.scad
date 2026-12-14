// Scenes with the extend pcb and its case (enclosure/r4/r4_ext.scad + r4box.scad, output switched off).
// Coordinates and board export as in scene_main.scad.
include <../../enclosure/r4/r4_ext.scad>
include <common.scad>
include <board_mask.scad>
part = "none";  logo_on = false;  labels_on = false;
scene = "e_top";
$fa = 6;  $fs = 0.6;

module stlb() translate([0, BH, -1.51]) children();
module nomodel(c = CW) for (k = CONN) {
    if (k[1] == "tb") color("#b8b8b8") kbox(grow(k[2], -0.4), 0, k[3]);
    if (k[1] == "phd") color(c) difference() { kbox(grow(k[2], -0.5), 0, k[3]); kbox(grow(k[2], -1.5), 2, k[3] + 1); }
}
module board(c = CW) {
    color(PC) stlb() import("stl/ext_body.stl", convexity = 6);
    color(c) stlb() import("stl/ext_parts.stl", convexity = 6);
    color("#3c3c3c") stlb() import("stl/ext_silk.stl", convexity = 4);
    nomodel(c);
    color(PC) for (m = MASK_ext) kbox(grow(m, 0.3), 0.02, 0.09);     // a date on the silkscreen: covered
}
function kc(x, y, z = 0) = [x, cy(y), z];
module lid_flip() translate([0, 0, ft]) rotate([180, 0, 0]) lid();
module plugs_c(c = CN) for (k = CONN) { r = k[2];
    if (k[1] == "ph" || k[1] == "phd") { color(c) kbox(grow(r, -1.0), k[3] - 3, k[3] + 4.5); p = kc(mid(r)[0], mid(r)[1], k[3] + 4.5); wire([p, p + [0, 0, 20]], k[1] == "phd" ? 3.2 : 2.4); }
    if (k[1] == "tb") color(DK) tb_wires(k); }

if (scene == "cal") color(PC) translate([0, 0, -T]) cube([BW, BH, T]);
else if (scene == "e_top") board();
else if (scene == "e_iso") board();
else if (scene == "p_ext") { plate_bed(162, 226); translate([-X0, -Y0, W - Z0]) color(CW) tray(); translate([-X0, 114 + Y1, 0]) color(CW) lid_flip(); }
else if (scene == "e_mag") { color(CW) tray();
    for (m = MAGS) { translate([m[0], m[1], z_rt + 12]) magnet(); arrow([m[0], m[1], z_rt + 38], [m[0], m[1], z_rt + 18], 1.2); } }
else if (scene == "e_board") { color(CW) tray(); translate([0, 0, 30]) board();
    for (h = HOLES) { p = kc(h[0], h[1]); translate([p[0], p[1], 30 + 24]) screw_dn(10); arrow([p[0], p[1], 30 + 50], [p[0], p[1], 30 + 30], 1.3); } }
else if (scene == "e_lid") { color(CW) tray(); board(); translate([0, 0, 36]) color(CN) lid();
    for (m = [MAGS[0], MAGS[3]]) arrow([m[0], m[1], ft + 66], [m[0], m[1], ft + 46], 1.4); }
else if (scene == "e_closed") { color(CW) tray(); board(); color(CW) lid(); plugs_c(); }
