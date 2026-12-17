// rev 4 enclosure, common part (OpenSCAD 2021.01) : tray + magnet lid for one 140 x 95 board with every connector on an edge.
// Included by r4_main.scad / r4_ext.scad after the board tables (r4_data_*.scad) and the board-specific values
//   (mx my Z0 LEGS USB_SLOT JACK_CUT EXTRA_WIN LABELS GRILLE logo_xy logo_s VENT_Y name ...).
// Same family as popnio_floorbox.scad (full lid): the lid sits on the tray rim, same outline, one box when closed;
//   plate low over the board with a window per connector (lid first, then the plugs through the windows), four Ø6x3 magnet pairs.
// Different from that one: the centring lip is on the TRAY (inside the rim top, on a 45 degree corbel), the lid wall is plain.
// the lid top is a plain flat face (no engraved text, no raised logo; names can be printed separately and stuck on later).
//   So the lid prints upside down, top face on the bed, wall and magnet pockets open upward: no support anywhere.
//   (With logo_on = true it has to print upright again, wall bottom + magnet columns on the bed, support under the plate.)
// The boards carry JLC's edge rails (rail mm) on the top and bottom long edges; the board files set rail and widen my by it.
// Coordinates: X = board x, Y = BH - board y, Z up, board top face z 0.  Tables are in KiCad coordinates, cy() turns them.
include <lid_logo.scad>     // logo_base() logo_line()

$fa = 4; $fs = 0.4;
W = 3;                       // floor thickness
T = 1.6;                     // board thickness
function cy(y) = BH - y;
X0 = -mx;  X1 = BW + mx;  Y0 = -my;  Y1 = BH + my;
corner_r = 5;
rim_w = 2.4;  rim_top = -2.5;                      // rim top = where the lid sits: just under the board bottom (z -1.6), so no side gap under the board
vent_w = 2;  VENT_X = [15 : 5 : 125];
lip_gap = 0.4;  lip_d = 2;  band_w = 1.5;                // tray lip inside the lid wall: gap to the wall, height above the rim top, how far it reaches inward
mag_off = 5;  col_r = 4.3;  mag_d = 6.2;  mag_h = 3.1;   // magnet columns at the corner arc centres (wall 1.9 at the corner), Ø6x3 magnets
boss_hole = 2.5;  boss_depth = 12;                       // M3x10 straight into Ø2.5 (boss diameter comes with HOLES, post diameter with POSTS)
leg_d = 12;  leg_h = 25;  leg_stud_d = 6;  leg_stud_h = 1.8;  leg_pocket = 2;  leg_hole = 10.5;   // M3x10 from inside the tray: 7 mm into the leg
full_pz = 3.5;  lid_t = 2;  win_r = 1;                   // lid plate z 3.5 .. 5.5 (screw heads 2.4 below, headers stick out above)
sw_body = 4.4;  sw_top = 8.7;  sw_travel = 2;            // SS13D07VG4: body height, handle top, handle +-2
knob = [5, 4.2];  knob_z = [5.0, 10.2];  knob_hole = 2.3;     // walls 1.35 / 0.95 around the 2 x 2 handle
z_rt = rim_top;  ft = full_pz + lid_t;
OUT = [X0, Y0, X1, Y1];  IN = [X0 + rim_w, Y0 + rim_w, X1 - rim_w, Y1 - rim_w];
MAGS = [[X0 + mag_off, Y0 + mag_off], [X1 - mag_off, Y0 + mag_off], [X0 + mag_off, Y1 - mag_off], [X1 - mag_off, Y1 - mag_off]];   // case coordinates
FONT = "Liberation Sans:style=Bold";
logo_fat = 0;                          // thicken the logo lines by this (a scaled-down logo has strokes under one nozzle width)
logo_on = false;  labels_on = false;   // flat top. true = raised logo / engraved LABELS + PINLBL again (the checks always run with both off)

// ---- 2D helpers (c* = case coordinates, k* = KiCad coordinates) ----
module crr(r, rad) translate([r[0] + rad, r[1] + rad]) offset(r = rad) square([r[2] - r[0] - 2 * rad, r[3] - r[1] - 2 * rad]);
module cring(o, i, ro) difference() { crr(o, ro); crr(i, max(ro - rim_w, 0.5)); }
module krect(r) translate([r[0], cy(r[3])]) square([r[2] - r[0], r[3] - r[1]]);
module kbox(r, z0, z1) translate([r[0], cy(r[3]), z0]) cube([r[2] - r[0], r[3] - r[1], z1 - z0]);
module soft(rad = 1) offset(r = rad) offset(delta = -rad) children();
function grow(r, m) = [r[0] - m, r[1] - m, r[2] + m, r[3] + m];
function mid(r) = [(r[0] + r[2]) / 2, (r[1] + r[3]) / 2];
module mag_cols(z0, z1, g = 0) intersection() { for (m = MAGS) translate([m[0], m[1], z0]) cylinder(r = col_r + g, h = z1 - z0);
                                                 translate([0, 0, z0 - 1]) linear_extrude(z1 - z0 + 2) crr(OUT, corner_r); }

// ---- tray ----
module tray() difference() {
    union() {
        translate([0, 0, Z0 - W]) linear_extrude(W) crr(OUT, corner_r);
        translate([0, 0, Z0 - 0.01]) linear_extrude(z_rt - Z0 + 0.01) cring(OUT, IN, corner_r);
        for (h = HOLES) translate([h[0], cy(h[1]), Z0 - 0.01]) cylinder(d = h[2], h = -T - 0.02 - Z0 + 0.01);       // screw bosses (top z -1.62)
        for (p = POSTS) translate([p[0], cy(p[1]), Z0 - 0.01]) { cylinder(d = p[2], h = -T - 0.02 - Z0 + 0.01); cylinder(d1 = p[2] + 4, d2 = p[2], h = 2); }
        mag_cols(Z0 - 0.01, z_rt);
        difference() { tray_lip(); mag_cols(z_rt - band_w - 1, z_rt + lip_d + 1, lip_gap); }
    }
    for (h = HOLES) translate([h[0], cy(h[1]), -T - boss_depth]) cylinder(d = boss_hole, h = boss_depth + 1);
    for (p = LEGS) translate([p[0], p[1], Z0 - W - 1]) { cylinder(d = leg_stud_d + 0.3, h = 1 + leg_pocket); cylinder(d = 3.4, h = W + 2); }
    if (len(USB_SLOT) > 0) hull() { kbox([X0 - 1, USB_SLOT[0] + 0.4, X0 + rim_w + band_w + 1, USB_SLOT[1] - 0.4], usb_slot_z, z_rt + lip_d + 1);   // USB plug slot (open to the top), rim + lip
                                    kbox([X0 - 1, USB_SLOT[0], X0 + rim_w + band_w + 1, USB_SLOT[1]], z_rt - 0.5, z_rt + lip_d + 1); }
    for (m = MAGS) translate([m[0], m[1], z_rt - mag_h]) cylinder(d = mag_d, h = mag_h + 1);
    for (x = VENT_X) for (y = [Y0 - 1, Y1 - rim_w - 1]) translate([x - vent_w / 2, y, vent_z[0]]) cube([vent_w, rim_w + 2, vent_z[1] - vent_z[0]]);   // long sides
    for (y = VENT_Y) for (x = [X0 - 1, X1 - rim_w - 1]) translate([x, y - vent_w / 2, vent_z[0]]) cube([rim_w + 2, vent_w, vent_z[1] - vent_z[0]]);   // short sides
}
// lip that centres the lid: ring inside the lid wall, standing on a corbel that grows inward at 45 degrees (prints without support)
lip_r = max(corner_r - rim_w, 0.5);
module tray_lip() {
    translate([0, 0, z_rt - 0.01]) linear_extrude(lip_d + 0.01) cring(grow(IN, -lip_gap), grow(IN, -band_w), max(lip_r - lip_gap, 0.5));
    for (i = [0 : 5]) translate([0, 0, z_rt - band_w + i * band_w / 6]) linear_extrude(band_w / 6 + 0.01) cring(grow(IN, 0.01), grow(IN, -band_w * (i + 1) / 6), lip_r);
}
module leg() difference() {
    union() { cylinder(d = leg_d, h = leg_h); translate([0, 0, leg_h - 0.01]) cylinder(d = leg_stud_d, h = leg_stud_h + 0.01); }
    translate([0, 0, leg_h + leg_stud_h - leg_hole]) cylinder(d = 2.5, h = leg_hole + 1);
}

// ---- lid ----
// windows: courtyard + margin of every front part, gaps under 2 mm closed (no slivers between neighbours), corners rounded
module windows2d() offset(r = win_r) offset(delta = -win_r) offset(delta = -1) offset(delta = 1) union() {
    for (c = CONN) if (c[1] != "led1") krect(grow(c[2], c[4]));
    for (w = EXTRA_WIN) krect(w);
}
module lid2d() soft(0.4) difference() {
    crr(OUT, corner_r);
    windows2d();
    for (c = CONN) if (c[1] == "led1") translate([mid(c[2])[0], cy(mid(c[2])[1])]) circle(d = 3.6);                       // light hole over a small LED
    for (g = GRILLE) translate([g[0], cy(g[3])]) offset(r = 0.9) offset(delta = -0.9) square([g[2] - g[0], g[3] - g[1]]);
}
module logo2d(which) translate([logo_xy[0], cy(logo_xy[1])]) { if (which == 0) scale(logo_s) logo_base(); else if (logo_fat > 0) offset(r = logo_fat) scale(logo_s) logo_line(); else scale(logo_s) logo_line(); }
module lid() difference() {
    union() {
        translate([0, 0, full_pz]) linear_extrude(lid_t) lid2d();
        if (logo_on) translate([0, 0, ft - 0.01]) {                                                                     // logo raised (kept 1 mm inside the plate edges)
            linear_extrude(logo_up + 0.01) intersection() { logo2d(0); offset(delta = -1) lid2d(); }
            linear_extrude(2 * logo_up + 0.01) intersection() { logo2d(1); offset(delta = -1) lid2d(); }
        }
        translate([0, 0, z_rt]) linear_extrude(ft - z_rt) cring(OUT, IN, corner_r);                                    // wall (sits on the rim, around the tray lip)
        mag_cols(z_rt, ft);
    }
    for (m = MAGS) translate([m[0], m[1], z_rt - 1]) { cylinder(d = mag_d, h = mag_h + 1); translate([0, 0, mag_h + 1 - 0.01]) cylinder(d1 = mag_d, d2 = 0.4, h = mag_d / 2 - 0.2); }   // pocket + cone ceiling
    if (len(USB_SLOT) > 0) kbox([X0 - 1, USB_SLOT[0], X0 + rim_w + 1, USB_SLOT[1]], z_rt - 1, usb_lid_z);                 // USB plug: under the left wall
    if (len(JACK_CUT) > 0) kbox([X0 - 1, JACK_CUT[0], 0.3, JACK_CUT[1]], jack_z0, ft + 5);                                // barrel plug grip: left wall + plate open
    if (labels_on) for (l = concat(LABELS, PINLBL)) translate([l[1], cy(l[2]), ft - 0.5]) rotate(l[5]) linear_extrude(1) label2d(l);
}
// "+" and "-" alone are drawn as bars (the font's strokes are thinner than one nozzle line at these sizes)
module label2d(l) { b = 0.24 * l[3];
    if (l[0] == "+") { square([0.8 * l[3], b], center = true); square([b, 0.8 * l[3]], center = true); }
    else if (l[0] == "-") square([0.8 * l[3], b], center = true);
    else text(l[0], size = l[3], halign = l[4], valign = "center", font = FONT); }
module sw_knob(dx = 0) translate([SWC[0] + dx, cy(SWC[1]), 0]) difference() {   // cap for the 2 x 2 switch handle
    hull() for (sx = [-1, 1], sy = [-1, 1]) translate([sx * (knob[0] / 2 - 0.8), sy * (knob[1] / 2 - 0.8), knob_z[0]]) cylinder(r = 0.8, h = knob_z[1] - knob_z[0]);
    translate([-knob_hole / 2, -knob_hole / 2, knob_z[0] - 1]) cube([knob_hole, knob_hole, sw_top - knob_z[0] + 1]);
    for (x = [-1.5, 0, 1.5]) translate([x, 0, knob_z[1]]) rotate([90, 0, 0]) cylinder(d = 0.8, h = knob[1] + 1, center = true, $fn = 16);
}

// ---- models for pictures and checks ----
function conn(ref) = [for (c = CONN) if (c[0] == ref) c][0];
function outv(e) = e == 1 ? [-1, 0] : e == 2 ? [1, 0] : e == 3 ? [0, 1] : [0, -1];     // case-coordinate direction the wires of a terminal leave
module tb_wires(c, d = 1.6) { r = c[2]; v = outv(c[6]);       // c[7] = wire positions along the terminal (KiCad x or y of its pins)
    for (q = c[7]) { p = v[0] != 0 ? [v[0] < 0 ? r[0] + 1.5 : r[2] - 1.5, cy(q)] : [q, cy(v[1] > 0 ? r[1] + 1.5 : r[3] - 1.5)];
        hull() { translate([p[0], p[1], 7.5]) sphere(d = d); translate([p[0] + 22 * v[0], p[1] + 22 * v[1], 29.5]) sphere(d = d); } } }
module jack_plug() { y = cy(jack_y);
    translate([0.2, y, 6.5]) rotate([0, -90, 0]) { cylinder(d = 11.5, h = 30); translate([0, 0, 30]) cylinder(d = 5, h = 25); } }
module usb_plug() { uc = cy(mid(USB)[1]); translate([-36, uc - 6.2, -T - 1.6 - 3.3]) cube([34.5, 12.4, 6.6]); translate([-1.5 - 7, uc - 4.2, -T - 1.6 - 1.25]) cube([8.5, 8.4, 2.5]); }
module plugs() {
    for (c = CONN) { r = c[2];
        if (c[1] == "xh" || c[1] == "ph" || c[1] == "phd") { color("#f4f1e4") kbox(grow(r, -1.0), c[3] - 3, c[3] + 4.5);
            color("#444444") kbox([r[0] + 2.2, mid(r)[1] - 1.2, r[2] - 2.2, mid(r)[1] + 1.2], c[3] + 4.5, c[3] + 26); }
        if (c[1] == "vl") { color("#f4f1e4") kbox(grow(r, -1.2), 3, 27); color("#aa3333") for (dx = [-3.1, 3.1]) translate([mid(r)[0] + dx, cy(mid(r)[1]), 27]) cylinder(d = 2.6, h = 26); }
        if (c[1] == "tb") color("#d8b020") tb_wires(c);
    }
    if (len(JACK_CUT) > 0) color("#222222") jack_plug();
    if (len(USB_SLOT) > 0) color("#dddddd") usb_plug();
}
module board_model() {
    translate([0, BH, -1.51]) color("#3a7d55") import(board_stl, convexity = 6);
    color("#3a7d55") for (y = [-rail, BH]) translate([0, y, -T]) cube([BW, rail, T]);                              // JLC edge rails (top + bottom, kept on)
    for (c = CONN) {                      // parts whose 3D model is missing in the export
        if (c[1] == "tb") color("#3b3b3b") kbox(grow(c[2], -0.4), 0, c[3]);
        if (c[1] == "phd") color("#f0ede0") difference() { kbox(grow(c[2], -0.5), 0, c[3]); kbox(grow(c[2], -1.5), 2, c[3] + 1); }
        if (c[1] == "vl") color("#f0ede0") difference() { kbox(grow(c[2], -0.5), 0, c[3]); kbox(grow(c[2], -1.6), 3, c[3] + 1); }
        if (c[1] == "sw") color("#2a2a2a") { kbox(grow(c[2], -0.3), 0, sw_body); translate([SWC[0] - sw_travel - 1, cy(SWC[1]) - 1, 0]) cube([2, 2, sw_top]); }
    }
    if (len(USB) > 0) color("#b0b0b0") kbox(USB, -T - 3.2, -T);
}
module keepout_lid() {
    translate([0, -rail, -T]) cube([BW, BH + 2 * rail, T]);                                                         // board + edge rails
    for (c = CONN) { r = c[2];
        if (c[1] == "xh" || c[1] == "ph" || c[1] == "phd" || c[1] == "vl") kbox(r, 0, 60);                              // header + plug + wires straight up
        if (c[1] == "tb") { kbox(r, 0, c[3]); tb_wires(c, 2.6); }
        if (c[1] == "jack") kbox(r, 0, c[3]);
        if (c[1] == "sw") { kbox(r, 0, sw_body); translate([SWC[0] - sw_travel - 1.1, cy(SWC[1]) - 1.1, 0]) cube([2 * sw_travel + 2.2, 2.2, sw_top]); }
        if (c[1] == "led" || c[1] == "led1") kbox(r, 0, c[3]);
    }
    for (h = HOLES) translate([h[0], cy(h[1]), 0]) cylinder(d = 6, h = 2.4);                                            // M3 pan heads
    if (len(FG) > 0) kbox([FG[0] - 3.5, FG[1] - 14, FG[0] + 3.5, FG[1] + 3.5], 2.4, 12);                                    // FG ring terminal and its wire going up
    if (len(JACK_CUT) > 0) jack_plug();
    if (len(USB_SLOT) > 0) usb_plug();
}
// tray check: one small intersection per keep-out body (a single union of the ~270 back parts takes CGAL very long)
module check_tray() {
    intersection() { tray(); difference() { translate([0, -rail, -T]) cube([BW, BH + 2 * rail, T]);
                                            for (h = HOLES) translate([h[0], cy(h[1]), -T - 1]) cylinder(d = h[2] + 0.5, h = T + 2);
                                            for (p = POSTS) translate([p[0], cy(p[1]), -T - 1]) cylinder(d = p[2] + 0.5, h = T + 2); } }
    for (b = BOT) intersection() { tray(); kbox(b[1], -T - b[2], -T); }
    if (len(USB_SLOT) > 0) intersection() { tray(); usb_plug(); }
    for (p = LEGS) intersection() { tray(); translate([p[0], p[1], Z0 + 0.01]) cylinder(d = 5.8, h = 2.2); }           // leg screw heads on the floor
}
module scene() {
    color("#c9d6e3") tray();
    color("#8fb3c9") for (p = LEGS) translate([p[0], p[1], Z0 - W - leg_h]) leg();
    board_model();
    if (show_plugs) plugs();
    if (len(SWC) > 0 && lid_on) color("#e74c3c") sw_knob(-sw_travel);
    if (lid_on) color("#f2c14e") lid();
}

if (part == "tray") translate([0, 0, -(Z0 - W)]) tray();
else if (part == "lid") { if (logo_on) translate([0, 0, -z_rt]) lid();           // print pose with the raised logo: upright, support under the plate
                          else translate([0, 0, ft]) rotate([180, 0, 0]) lid(); }  // flat top: upside down, top face on the bed, no support
else if (part == "leg") leg();
else if (part == "knob") translate([-SWC[0], -cy(SWC[1]), knob_z[1]]) rotate([180, 0, 0]) sw_knob();
else if (part == "scene") scene();
else if (part == "tray_view") { color("#c9d6e3") tray(); color("#8fb3c9") for (p = LEGS) translate([p[0], p[1], Z0 - W - leg_h]) leg(); }
else if (part == "lid_view") color("#f2c14e") lid();
else if (part == "label_plan") {                                                    // flat picture of the lid top with every name where it would go (not on the lid: map for stick-on labels)
    color("#f2c14e") linear_extrude(0.2) lid2d();
    color("#3a3020") translate([0, 0, 0.2]) linear_extrude(0.2) for (l = concat(LABELS, PINLBL)) translate([l[1], cy(l[2])]) rotate(l[5]) label2d(l);
    color("#c79a2e") translate([0, 0, 0.2]) linear_extrude(0.1) intersection() { logo2d(0); offset(delta = -1) lid2d(); }
    color("#8a6a1a") translate([0, 0, 0.3]) linear_extrude(0.1) intersection() { logo2d(1); offset(delta = -1) lid2d(); }
}
else if (part == "sticker_text") for (l = concat(LABELS, PINLBL)) translate([l[1], cy(l[2])]) rotate(l[5]) label2d(l);   // 2D, for the paper label sheet (make_r4_labels.py)
else if (part == "sticker_cut") difference() { lid2d(); if (len(JACK_CUT) > 0) krect([X0 - 1, JACK_CUT[0], 0.3, JACK_CUT[1]]); }   // 2D lid top: outline + every opening (+ the barrel plug cut)
else if (part == "sticker_data") { echo(LABELS = LABELS); echo(PINLBL = PINLBL); echo(BOX = [X0, Y0, X1, Y1, BH]);                    // tables for make_r4_labels.py (-o x.echo)
    echo(LOGO = [logo_xy[0], logo_xy[1], logo_s, logo_w, logo_h]); echo(CONN = [for (c = CONN) [c[0], c[1], c[2], c[4], c[6]]]); }
else if (part == "sticker_logo_line") logo2d(1);      // 2D logo line art / outline of the whole logo, at its place on the lid (for the one-colour label themes)
else if (part == "sticker_logo_base") logo2d(0);
else if (part == "check_tray") check_tray();
else if (part == "check_lid") intersection() { lid(); keepout_lid(); }
else if (part == "check_lid_tray") intersection() { translate([0, 0, 0.02]) lid(); tray(); }
else if (part == "check_knob") for (dx = [-sw_travel, 0, sw_travel]) intersection() { sw_knob(dx); lid(); }
else if (part == "check_ctrl") union() {                                           // control: overlaps on purpose
    intersection() { tray(); translate([0, 0, Z0 - 1]) cube([BW, BH, 2]); }
    intersection() { lid(); translate([60, 40, full_pz + 0.5]) cube([5, 5, 1]); }
}
