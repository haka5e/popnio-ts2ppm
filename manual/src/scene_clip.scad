// Scenes with the harness adapter (enclosure/popnio_clip.scad, included with its own output switched off).
//   Its coordinates: origin = middle of the pin row, z 0 = front face of the cabinet plug = top of the Dupont housings,
//   +Z toward the cabinet, +Y = latch side (top half), pin 1 at -X.
include <../../enclosure/popnio_clip.scad>
include <common.scad>
part = "none";
scene = "k_tie";
$fa = 6;  $fs = 0.5;
N = "M3";
ALL = ["M3", "M4", "M9", "M10", "M6", "M11", "M7"];

module dp1(c = CN) { color("#d8c060") translate([-0.32, -0.32, 0]) cube([0.64, 0.64, dp_pin]); color(c) translate([-1.2, -1.2, -dp_len]) cube([2.4, 2.4, dp_len]); color(DK) translate([0, 0, -dp_len - 20]) cylinder(d = 1.4, h = 20, $fn = 8); }
module dp_row(n, c = CW, drop = -1, dz = 16) for (j = [0 : npins(n) - 1]) translate([pin_x(n, j), 0, -(j == drop ? dz : 0)]) dp1(j == drop ? CN : c);
module xmp(n, c = CW) { p = plug(n);
    color(c) { box(-p[0] / 2, -p[1] / 2, 0, p[0] / 2, p[1] / 2, p[2]); box(-2.5, p[1] / 2 - 0.01, 0.5, 2.5, p[1] / 2 + p[3] - lever_press - 0.02, 6); }
    color(DK) for (j = [0 : npins(n) - 1]) translate([pin_x(n, j), 0, p[2]]) cylinder(d = 1.7, h = 18, $fn = 10); }   // cabinet wires, one per pin
module set(n, bot = true, topp = true, ties = false, tc = CW) { xmp(n); dp_row(n); if (bot) color(CW) bottom(n); if (topp) color(CW) top(n); if (ties) tie_model(n, tc); }
function rowx(r, k) = k == 0 ? 0 : rowx(r, k - 1) + 2 * clip_w(r[k - 1]) + 6 + 10;
ROWS = [["M3", "M4"], ["M9", "M10"], ["M6", "M11", "M7"]];

if (scene == "k_pin") dp1();
else if (scene == "k_plugin") { xmp(N); dp_row(N, CW, 4, 16); arrow([pin_x(N, 4), -9, -58], [pin_x(N, 4), -9, -36], 0.9); }
else if (scene == "k_bottom") rotate([90, 0, 0]) { xmp(N); dp_row(N); translate([0, -16, 0]) color(CN) bottom(N); arrow([0, 26, -6], [0, 8, -6], 1.0); }
else if (scene == "k_top") rotate([90, 0, 0]) { set(N, true, false); translate([0, 16, 0]) color(CN) top(N); arrow([0, 46, -6], [0, 28, -6], 1.0); }
else if (scene == "k_tie") rotate([90, 0, 0]) set(N, true, true, true, MK);
else if (scene == "k_cclip") rotate([90, 0, 0]) { set(N); translate([-30, 0, 0]) color(CN) for (i = [0, 1]) cclip(N, i);      // the back of a clip is at -X: it is pushed on toward +X
    for (i = [0, 1]) arrow([-ox(N) - 50, 0, tz(N)[i]], [-ox(N) - 36, 0, tz(N)[i]], 1.0); }
else if (scene == "k_cclip_on") rotate([90, 0, 0]) { set(N); color(CN) for (i = [0, 1]) cclip(N, i); }
else if (scene == "p_clips") { plate_bed(190, 150);
    for (r = [0 : len(ROWS) - 1]) for (k = [0 : len(ROWS[r]) - 1]) { n = ROWS[r][k];
        translate([4 + rowx(ROWS[r], k) + clip_w(n) / 2, 130 - r * 36, 0]) color(CW) print_pair(n); }
    for (k = [0 : len(ALL) - 1]) for (i = [0, 1]) translate([14 + k * 26, 12 + i * 20, cc_band / 2 - tz(ALL[k])[i]]) color(CW) cclip(ALL[k], i); }
