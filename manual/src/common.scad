// Shared drawing parts for the manual scenes (arrows, wires, screws, magnets, the print bed).
// Colours: the render script turns every picture into line art, so only the brightness matters.
CW = "#ffffff";      // already there
CN = "#d0d0d0";      // added in this step
PC = "#c4c4c4";      // board
DK = "#555555";      // wires
MK = "#e04040";      // marks

module arrow(from, to, d = 2.4) {
    v = to - from;  L = norm(v);
    b = acos(v[2] / L);  c = atan2(v[1], v[0]);
    color("#111111") translate(from) rotate([0, b, c]) {
        cylinder(d = d, h = L - 4 * d);
        translate([0, 0, L - 4 * d]) cylinder(d1 = 3.2 * d, d2 = 0, h = 4 * d);
    }
}
module wire(pts, d = 1.2, c = DK) color(c) for (i = [0 : len(pts) - 2]) hull() { translate(pts[i]) sphere(d = d, $fn = 12); translate(pts[i + 1]) sphere(d = d, $fn = 12); }
module screw_dn(len = 10, hd = 5.5) color("#cfcfcf") { cylinder(d = hd, h = 2.2); translate([0, 0, -len]) cylinder(d = 3, h = len); }   // head up, z 0 = under the head
module magnet(c = CN) color(c) cylinder(d = 6, h = 3);
module plate_bed(w, d) color("#f4f4f4") translate([-8, -8, -0.8]) cube([w + 16, d + 16, 0.8]);
