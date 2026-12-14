// popnio-ts2ppm r0.3 커넥터 끼움 가이드 (clip) — OpenSCAD 2021.01
//   어댑터(받이 + 통 + 뚜껑) 대신, XH–듀폰 케이블의 듀폰 수 핀을 캐비닛 플러그(XMP · 팝군 XHP)에
//   손으로 바로 꽂고, 그 둘을 같이 감싸서 빠지지 않게 잡는 가이드. 위·아래 두 쪽 (나사·자석 없음).
//   잡는 곳: 캐비닛 플러그 뒷면(선 나오는 면) ↔ 끝벽, 듀폰 하우징 뒷면 ↔ 끝벽 (선마다 구멍). 그래서 어느 쪽 선을 당겨도 안 빠짐.
//   리브 없음 — 칸은 다 헐겁게 (10-30 시험 출력: 리브 0.2 너무 빡빡).
//   10-31 시험 출력: 딸깍 치마 하나가 끼우다 뿌리에서 바로 부러짐. 출력 자세상 치마는 층이 가로로 쌓여 뿌리가 층 사이 결합이고,
//     2D 유한요소(tools/skirt_fem.py)로 보면 두께 1.0·깊이 3.8 치마는 끝이 0.07 mm 만 벌어져도 층 결합(≈25 MPa)에 닿음 → 원리적으로 아슬아슬.
//   **딸깍 대신 케이블 타이**. 두 조각을 2.5 mm 케이블 타이 2개(플러그 부분 1 · 듀폰 부분 1)로 둘레 홈에 묶음.
//     ±X 에 짧은 **맞춤 턱**(위 조각, 깊이 1.5, 틈 0.2, 턱 없음 = 휘지 않음)만 남겨 두 조각이 X 로 어긋나지 않게 함. 타이 홈 자리는 턱을 비움.
//   **타이 대신 자석** (타이를 자르지 않고 열었다 닫게 — 듀폰 핀 접촉을 다시 볼 일이 생겨서). magnets = true:
//     ±X 옆에 귀를 달고 맞붙는 면에 Ø6×3 네오디뮴 자석 주머니 (가이드 하나에 2쌍 = 4개). 귀는 가이드 길이 가운데(플러그 부분과 듀폰 부분의 경계)에 둬서
//     어느 끝이 벌어지려 해도 지렛대 팔이 비슷하게. 타이 홈은 그대로 남긴다 — 귀가 두 홈 사이에 있어서, 자석이 약하면 타이를 더 묶을 수 있다.
//     맞춤 턱(X·Z 위치 맞춤)도 그대로. 자석은 곧게 떼는 힘에만 버티므로 미끄럼은 턱이 막는다.
//   **다시 케이블 타이** (가이드끼리 자석으로 붙고, 귀 모양도 별로). magnets = false 가 기본, 자석판 코드는 남겨 둠.
// 좌표: 원점 = 핀 줄 가운데, z 0 = XMP 앞면 = 듀폰 하우징 윗면, +Z = 캐비닛 쪽, +Y = 레버 쪽(위쪽 조각), 1번 핀 = −X.
// 조각: bottom (y < 0) · top (y > 0, ±X 맞춤 턱 포함). 출력 자세 = 맞붙는 면이 위, 서포트 없음.

include <floorbox_data.scad>

part = "explode";      // explode | closed | bottom | top | print | check_parts | check_halves | check_magnets | check_mag_room | check_ctrl
name = "M3";
labels = true;
$fa = 4; $fs = 0.3;

pitch = 2.5;
dp_len = 14;  dp_sq = 2.4;  dp_pin = 6;        // 듀폰 수 1P 하우징 길이·단면, 핀 (10-27 실측)
dp_d = 2.8;                                    // 하우징 칸 Y (2.4 + 0.4) — 헐겁게
dp_hole = 1.8;                                 // 듀폰 쪽 끝벽 선 구멍 (AWG26 Ø1.3) ★
wire_h = 2.6;                                  // 캐비닛 쪽 끝벽 선 슬롯 높이 (하네스 선 굵기) ★
clr = 0.25;                                    // 캐비닛 플러그 둘레 틈 (한쪽) ★
lever_press = 0.4;                             // XMP 레버를 이만큼 눌러 플러그가 덜걱거리지 않게
w = 2.0;  wx = 2.6;  ew = 2.0;                 // 벽: Y (타이 홈 0.8 빼고 1.2 남게 1.6 → 2.0, 10-31) · X(맞춤 턱 자리 포함) · 끝벽
tie_w = 3.2;  tie_d = 0.8;                     // 케이블 타이 홈 폭(타이 2.5 + 여유) · 깊이 — 플러그 부분·듀폰 부분 가운데 둘레 한 바퀴씩
lp = 1.0;  lp_d = 1.5;  lp_clr = 0.2;  lp_fil = 0.8;   // 맞춤 턱 두께 · 깊이 · 틈 · 뿌리 둥근 받침 — 휘지 않는 위치 맞춤용 (딸깍 턱 없음)
tr = 2.5;                                      // 듀폰 부분 → 플러그 부분 비스듬히 (X 만)
magnets = false;                               // 다시 케이블 타이판. true = 12-04 귀 없는 자석판 (아래)
// 자주 뺐다 꽂아서 자석이 필요. 11-15 판의 두 불만(귀 모양 · 가이드끼리 붙음)을 피해 다시 그림:
//   귀 없음 — 자석은 몸통 안, 듀폰 칸 양옆 · 플러그 칸 바로 아래(z < 0)에. 듀폰 부분을 플러그 부분 폭으로 넓혀 상자 하나 모양,
//   폭은 타이판보다 양쪽 약 1 mm 만 넓어짐. 자석은 Ø3×2 (11-15 판 Ø6×3 의 1/6 부피 → 옆 가이드를 끄는 힘이 훨씬 작음).
//   자석 넣는 방향을 전부 같게(아래 조각 = N 위) 하면 나란히 놓인 가이드끼리는 서로 민다 (같은 방향 자석이 옆에 나란하면 척력).
mag_d = 3.0;  mag_h = 2.0;                     // 자석 Ø · 두께 (네오디뮴 원판) ★ 다른 크기면 여기만
mag_fit = 0.2;  mag_sink = 0.1;                // 주머니 지름 여유 · 맞붙는 면에서 들어간 깊이 (자석끼리 틈 = 2 × mag_sink)
mag_in = 0.8;  mag_wall = 0.8;                 // 주머니 ↔ 듀폰 칸 살 · 주머니 ↔ 옆면 살
mag_zc = -0.6 - (mag_d + mag_fit) / 2;         // 주머니 위 끝이 플러그 칸(z 0) 아래 0.6 에 오게
label_h = 4.5;  sub_h = 3.2;  label_d = 0.6;   // 큰 줄(이름·핀 수) 최대 높이 · 작은 줄(커넥터·듀폰) 높이 · 음각 깊이 — 타이 홈 위·아래로 나뉨

function npins(n) = hdr(n)[4];
function is_xh(n) = n == "PKL" || n == "PKR";
// 캐비닛 플러그 [폭 B, 몸통 두께, 길이, 레버·걸쇠 높이] — XMP eXM.pdf p.3 (6.3, 레버 포함 7.7, 뒤 테 포함 12), XHP-6 ★ 추정
// XMP 폭 B = A + 4.8 인데 2극만 8.8 (eXM.pdf p.3 표: 양 끝 튀어나온 테가 더 넓음 — 11-14 M7 가 7.3 칸에 안 들어감)
function xmp_b(k) = k == 2 ? 8.8 : (k - 1) * pitch + 4.8;
function plug(n) = is_xh(n) ? [(npins(n) - 1) * pitch + 4.9, 5.75, 9.8, 0.8] : [xmp_b(npins(n)), 6.3, 12, 1.4];
function pin_x(n, j) = (j - (npins(n) - 1) / 2) * pitch;
// 칸
function px(n) = plug(n)[0] / 2 + clr;
function py0(n) = -(plug(n)[1] / 2 + clr);
function py1(n) = plug(n)[1] / 2 + clr + plug(n)[3] - lever_press;
function pz(n) = plug(n)[2] + 0.3;
function dx(n) = ((npins(n) - 1) * pitch + dp_sq) / 2 + 0.3;
dz0 = -dp_len - 0.3;
// 바깥
function mag_x(n) = dx(n) + mag_in + (mag_d + mag_fit) / 2;    // 자석 가운데 x (±)
function ox(n) = magnets ? max(px(n) + wx, mag_x(n) + (mag_d + mag_fit) / 2 + mag_wall) : px(n) + wx;
function oy0(n) = py0(n) - w;
function oy1(n) = py1(n) + w;
function oz1(n) = pz(n) + ew;
function dox(n) = magnets ? ox(n) : dx(n) + w;  // 자석판은 듀폰 부분도 같은 폭 (상자 하나)
oz0 = dz0 - ew;
function clip_oz0() = oz0;   // floorbox scene · 설명서가 use 로 가져다 씀 (변수는 use 로 안 넘어감)
function clip_w(n) = 2 * ox(n);                // 가이드 바깥 폭 X (그림 줄 세우기)
// 타이 홈 가운데 z: 플러그 부분 · 듀폰 부분
function tz(n) = [oz1(n) / 2, (oz0 - tr) / 2];
// 맞춤 턱 z 구간 (플러그 부분, 타이 홈 양옆 0.4 비움)
function lipz(n) = [[0.6, tz(n)[0] - tie_w / 2 - 0.4], [tz(n)[0] + tie_w / 2 + 0.4, pz(n) - 0.6]];

module box(x0, y0, z0, x1, y1, z1) translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]);

// 타이 홈: z 띠 안에서 바깥 테두리 tie_d 만큼 — 네 면 한 바퀴
module tie_groove(zc, xo, y0, y1) difference() {
    box(-xo - 1, y0 - 1, zc - tie_w / 2, xo + 1, y1 + 1, zc + tie_w / 2);
    box(-xo + tie_d, y0 + tie_d, zc - tie_w / 2 - 1, xo - tie_d, y1 - tie_d, zc + tie_w / 2 + 1);
}

module body(n) difference() {
    union() {
        box(-dox(n), oy0(n), oz0, dox(n), oy1(n), -tr);                                    // 듀폰 부분 — 위·아래 바깥면은 플러그 부분과 같은 높이 (베드에 다 닿게, 10-30)
        hull() { box(-dox(n), oy0(n), -tr - 0.01, dox(n), oy1(n), -tr); box(-ox(n), oy0(n), -0.01, ox(n), oy1(n), 0); }
        box(-ox(n), oy0(n), 0, ox(n), oy1(n), oz1(n));
    }
    if (magnets) for (s = [-1, 1]) translate([s * mag_x(n), 0, mag_zc]) rotate([90, 0, 0])   // 자석 주머니 — 맞붙는 면(y 0)에서 양쪽으로, 출력 때 위로 열림
        cylinder(d = mag_d + mag_fit, h = 2 * (mag_h + mag_sink), center = true);
    box(-px(n), py0(n), -0.01, px(n), py1(n), pz(n));                                    // 캐비닛 플러그 칸
    box(-dx(n), -dp_d / 2, dz0, dx(n), dp_d / 2, 0.01);                                  // 듀폰 하우징 칸
    hull() for (s = [-1, 1]) translate([s * (npins(n) - 1) * pitch / 2, 0, pz(n) - 0.01]) cylinder(d = wire_h, h = ew + 1);   // 캐비닛 선 슬롯
    for (j = [0:npins(n) - 1]) translate([pin_x(n, j), 0, oz0 - 1]) cylinder(d = dp_hole, h = ew + 1.02);                     // 듀폰 선 구멍
    tie_groove(tz(n)[0], ox(n), oy0(n), oy1(n));                                         // 케이블 타이 홈 — 플러그 부분
    tie_groove(tz(n)[1], dox(n), oy0(n), oy1(n));                                        //                 듀폰 부분
    if (labels) {   // 음각 0.6 — 위·아래 바깥면 둘 다, 타이 홈 위 = 큰 줄(이름 / 핀 수), 홈 아래 = 작은 줄(CABINET / DUPONT, 11-18 영어로). −X 옆면 = 1번 핀
        // f = [면 y, 회전, 큰 줄, 작은 줄, 면 폭 X, 타이 홈 가운데 z, 글자 위쪽 z 방향(윗면 −1, 밑면 +1)]
        // 작은 줄도 영어로 ("커넥터" → CABINET, "듀폰" → DUPONT), 면 폭에 맞춰 글자 크기를 줄임
        for (f = [[oy1(n), -90, n, "CABINET", 2 * ox(n), tz(n)[0], -1], [oy0(n), 90, n, "CABINET", 2 * ox(n), tz(n)[0], 1],
                  [oy1(n), -90, str(npins(n), "P"), "DUPONT", 2 * dox(n), tz(n)[1], -1], [oy0(n), 90, str(npins(n), "P"), "DUPONT", 2 * dox(n), tz(n)[1], 1]]) {
            s1 = min(label_h, 1.4 * (f[4] - 2) / len(f[2]));
            translate([0, f[0] - sign(f[0]) * label_d, f[5] + f[6] * (tie_w / 2 + 0.4 + s1 / 2)]) rotate([f[1], 0, 0]) linear_extrude(1)
                text(f[2], size = s1, halign = "center", valign = "center", font = "Liberation Sans:style=Bold");
            translate([0, f[0] - sign(f[0]) * label_d, f[5] - f[6] * (tie_w / 2 + 0.4 + sub_h / 2)]) rotate([f[1], 0, 0]) linear_extrude(1)
                text(f[3], size = min(sub_h, (f[4] - 2.5) / (0.75 * len(f[3]))), halign = "center", valign = "center", font = "Liberation Sans:style=Bold");
        }
        translate([-ox(n) + label_d, oy1(n) / 2, oz1(n) - 2.9]) rotate([90, 0, -90]) linear_extrude(1)   // 타이 홈 위쪽(캐비닛 쪽)으로 비킴
            text("1", size = min(4, oy1(n) - 1.5), halign = "center", valign = "center", font = "Liberation Sans:style=Bold");
    }
}
// 맞춤 턱 단면 (XY): g 0 · out 0 = 턱 자체 (뿌리 안쪽 둥근 받침), g lp_clr · out 1 = 아래 조각 주머니 (같은 중심, 반지름 g 만큼 작게 = 틈 g)
module lip_room(n, g, out = 1) for (s = [-1, 1]) mirror([s < 0 ? 1 : 0, 0, 0]) for (z = lipz(n)) translate([0, 0, z[0] - g]) linear_extrude(z[1] - z[0] + 2 * g) {
    xi = ox(n) - lp - g;  yb = -lp_d - g;  cx = ox(n) - lp - lp_fil;  r = lp_fil - g;
    arc = [for (a = [90 : -7.5 : 0]) [cx + r * cos(a), -lp_fil + r * sin(a)]];
    polygon(concat([[cx, 0.01]], arc, [[xi, yb], [ox(n) + out, yb], [ox(n) + out, 0.01]]));
}
module bottom(n) difference() { intersection() { body(n); box(-99, -99, -99, 99, 0, 99); } lip_room(n, lp_clr, 1); }
module top(n) {
    intersection() { body(n); box(-99, 0, -99, 99, 99, 99); }
    difference() { lip_room(n, 0, 0); tie_groove(tz(n)[0], ox(n), oy0(n), oy1(n)); }    // ±X 맞춤 턱 (타이 홈 자리는 lipz 가 이미 비움)
}

// 그림·검사용: 캐비닛 플러그 + 듀폰 케이블 (레버는 눌린 자세) + 케이블 타이
module plug_model(n, wires = true) { p = plug(n);
    color("#9090c0") { box(-p[0] / 2, -p[1] / 2, 0, p[0] / 2, p[1] / 2, p[2]);
        box(-2.5, p[1] / 2 - 0.01, 0.5, 2.5, p[1] / 2 + p[3] - lever_press - 0.02, 0.5 + 5.5); }
    if (wires) color("#c03030") for (j = [0:npins(n) - 1]) translate([pin_x(n, j), 0, p[2]]) cylinder(d = wire_h - 0.2, h = 25, $fn = 10);
}
module dupont_model(n, wires = true) for (j = [0:npins(n) - 1]) translate([pin_x(n, j), 0, 0]) {
    color("#d8c060") translate([-0.32, -0.32, 0]) cube([0.64, 0.64, dp_pin]);
    color("#222222") translate([-dp_sq / 2, -dp_sq / 2, -dp_len]) cube([dp_sq, dp_sq, dp_len - 0.02]);
    if (wires) color("#555555") translate([0, 0, -dp_len - 25]) cylinder(d = 1.3, h = 25, $fn = 8);
}
module tie_model(n, c = "#f0f0f0") color(c) for (i = [0, 1]) { xo = i == 0 ? ox(n) : dox(n); zc = tz(n)[i];
    difference() { box(-xo + tie_d - 1.0, oy0(n) + tie_d - 1.0, zc - 1.25, xo - tie_d + 1.0, oy1(n) - tie_d + 1.0, zc + 1.25);
                   box(-xo + tie_d, oy0(n) + tie_d, zc - 2, xo - tie_d, oy1(n) - tie_d, zc + 2); }
    translate([xo - tie_d + 1.0, oy1(n) - tie_d - 1.5, zc - 1.25]) cube([3.5, 3.5, 2.5]); }   // 머리

// ── C자 집게 (타이 · 자석 대신 자주 뺐다 꽂게) ─────────────────────────────────────────
//   지금 타이판 가이드를 그대로 쓰고, 타이 홈 자리에 옆(+X)에서 눌러 끼우는 C자 띠. 가이드 하나에 2개 (플러그 부분 · 듀폰 부분).
//   단면(XY)을 베드에 눕혀 뽑는다 → 팔이 휘는 방향이 층 안 (10-31 딸깍 치마처럼 층 사이로 갈라지지 않음).
//   띠 폭 cc_band: 가운데 tie_w 는 홈 안으로 들어가는 갈비(위치 고정), 양옆은 바깥면에 얹힘.
//   +X 끝 갈비에만 걸쇠(cc_lip) — 가이드 +X 면의 홈 바닥에 걸림. 끼울 때 팔이 cc_lip 만큼 벌어짐. 등 바깥면에 "M3 C"(플러그 쪽) · "M3 D"(듀폰 쪽) 돋을새김 0.4.
//   팔 두께 = 끼울 때 뿌리 변형률 cc_eps 이하가 되게 (넓은 가이드는 cc_tmax, 좁은 것은 얇게, 최소 cc_tmin).
cc_band = 8.0;  cc_lip = 1.0;  cc_cl = 0.1;  cc_eps = 0.015;  cc_tmax = 3.2;  cc_tmin = 1.2;
cc_i = 0;
cc_reach = 1.0;                                 // 걸쇠가 가이드 바깥면(+X)보다 더 나가는 길이 (손톱으로 젖히는 자리)
function cc_xo(n, i) = i == 0 ? ox(n) : dox(n);
function cc_t(n, i) = let(L = 2 * cc_xo(n, i) + cc_reach) max(cc_tmin, min(cc_tmax, 2 * cc_eps * L * L / (3 * cc_lip)));
// 집게 하나, 가이드 좌표 그대로 (z 가운데 = tz(n)[i])
module cclip(n, i) {
    xo = cc_xo(n, i);  y0 = oy0(n);  y1 = oy1(n);  t = cc_t(n, i);  d = tie_d;  c = cc_cl;  zc = tz(n)[i];
    rib = tie_w - 2 * c;  xe = xo + cc_reach;
    module outer() translate([-xo - c - t, y0 - c - t]) square([xe + xo + c + t, y1 - y0 + 2 * (c + t)]);
    if (labels) translate([-xo - c - t + 0.01, (y0 + y1) / 2, zc]) rotate([90, 0, -90]) linear_extrude(0.4)   // 등 바깥면 돋을새김 (얇은 등을 파지 않게): "M3 C" = 플러그(CABINET) 쪽, "M3 D" = 듀폰 쪽
        text(str(n, i == 0 ? " C" : " D"), size = min(3.5, (y1 - y0 + 2 * t - 1) / (0.8 * (len(n) + 2))), halign = "center", valign = "center", font = "Liberation Sans:style=Bold");
    translate([0, 0, zc - cc_band / 2]) {
        for (z = [0, (cc_band + rib) / 2]) translate([0, 0, z]) linear_extrude((cc_band - rib) / 2)    // 양옆: 바깥면에 얹힘
            difference() { outer(); translate([-xo - c, y0 - c]) square([xe + xo + 9, y1 - y0 + 2 * c]); }
        translate([0, 0, (cc_band - rib) / 2]) linear_extrude(rib) difference() {                   // 가운데 갈비: 홈 바닥에 닿음 + 걸쇠
            outer();
            difference() {
                translate([-xo + d - c, y0 + d - c]) square([xe + xo + 9, y1 - y0 - 2 * d + 2 * c]);
                for (s = [0, 1]) mirror([0, s, 0]) translate([0, s ? -(y0 + y1) : 0])               // 걸쇠 (위 · 아래), +X 쪽 안 모서리 45° 모따기
                    polygon([[xo - d + c, y1 - d + c + 0.01], [xo - d + c, y1 - d - cc_lip], [xe - cc_lip, y1 - d - cc_lip], [xe, y1 - d + c + 0.01]]);
            }
        }
    }
}
module cclips_model(n) color("#60b0a0") for (i = [0, 1]) cclip(n, i);

module magnet_model(n) if (magnets) color("#c8c8d0") for (s = [-1, 1]) for (h = [-1, 1])
    translate([s * mag_x(n), h * (mag_sink + mag_h / 2), mag_zc]) rotate([90, 0, 0]) cylinder(d = mag_d, h = mag_h, center = true);

// 설명서 그림: 출력 자세로 놓은 두 조각(print_pair) 위에 자석 4개를 lift 만큼 띄워 그림 (lift 0 = 주머니에 들어간 자리)
module print_pair_magnets(n, lift = 0, c = "#c8c8d0") if (magnets) color(c) for (s = [-1, 1]) {
    translate([s * mag_x(n), -mag_zc, -oy0(n) - mag_sink - mag_h / 2 + lift]) cylinder(d = mag_d, h = mag_h, center = true);
    translate([clip_w(n) + 6 + s * mag_x(n), mag_zc, oy1(n) - mag_sink - mag_h / 2 + lift]) cylinder(d = mag_d, h = mag_h, center = true);
}
module print_pair(n) {
    translate([0, 0, -oy0(n)]) rotate([90, 0, 0]) bottom(n);
    translate([clip_w(n) + 6, 0, oy1(n)]) rotate([-90, 0, 0]) top(n);
}

if (part == "explode") rotate([90, 0, 0]) {   // 그림은 위쪽 조각이 +Z 로 오게 눕힘
    color("#e8d9a0") bottom(name); plug_model(name); dupont_model(name); color("#b8c8d8", 0.9) translate([0, 16, 0]) top(name);
    if (magnets) color("#c8c8d0") for (s = [-1, 1]) { translate([s * mag_x(name), -(mag_sink + mag_h / 2), mag_zc]) rotate([90, 0, 0]) cylinder(d = mag_d, h = mag_h, center = true);
        translate([s * mag_x(name), 16 + mag_sink + mag_h / 2, mag_zc]) rotate([90, 0, 0]) cylinder(d = mag_d, h = mag_h, center = true); } }
else if (part == "closed") rotate([90, 0, 0]) {
    color("#e8d9a0") bottom(name); color("#b8c8d8") top(name); plug_model(name); dupont_model(name); if (magnets) magnet_model(name); else tie_model(name); }
else if (part == "bottom") translate([0, 0, -oy0(name)]) rotate([90, 0, 0]) bottom(name);
else if (part == "top") translate([0, 0, oy1(name)]) rotate([-90, 0, 0]) top(name);
else if (part == "print") print_pair(name);
else if (part == "check_parts") intersection() { union() { bottom(name); top(name); } union() { plug_model(name); dupont_model(name); } }
else if (part == "check_halves") intersection() { bottom(name); translate([0, 0.01, 0]) top(name); }   // y 0 맞닿는 면은 빼고
else if (part == "check_magnets") intersection() { union() { bottom(name); top(name); } magnet_model(name); }   // 자석 ↔ 조각 — 비어야 정상
else if (part == "check_mag_room") intersection() { magnet_model(name); union() { plug_model(name, false); dupont_model(name, false);      // 자석 ↔ 플러그·듀폰·칸 — 비어야 정상
    box(-px(name), py0(name), 0, px(name), py1(name), pz(name)); box(-dx(name), -dp_d / 2, dz0, dx(name), dp_d / 2, 0); } }
else if (part == "cclip_closed") rotate([90, 0, 0]) { color("#e8d9a0") bottom(name); color("#b8c8d8") top(name); plug_model(name); dupont_model(name); cclips_model(name); }
else if (part == "cclip_print") for (i = [0, 1]) translate([i * (2 * ox(name) + 12), 0, cc_band / 2 - tz(name)[i]]) cclip(name, i);   // 단면이 베드에
else if (part == "cclip_one") translate([0, 0, cc_band / 2 - tz(name)[cc_i]]) cclip(name, cc_i);   // 출력판용 (cc_i 0 = 플러그 부분, 1 = 듀폰 부분)
else if (part == "check_cclip") intersection() { union() { bottom(name); top(name); } for (i = [0, 1]) cclip(name, i); }   // 집게 ↔ 가이드 — 비어야 정상
else if (part == "check_ctrl") intersection() { top(name); translate([ox(name) - 0.5, -1.2, 2]) cube(1); }   // 맞춤 턱 — 있어야 정상
