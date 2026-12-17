# -*- coding: utf-8 -*-
"""rev 4 main / extend enclosure (tray + magnet lid): board data -> scad tables, checks, STL, PNG.

  python enclosure/r4/r4box_build.py [data|check|stl|png|all] [main|ext]
in :  enclosure/r4/main.json, ext.json     (dump4.py, KiCad python: run again after the board changes)
      enclosure/r4/work/board_*.stl        (kicad-cli pcb export stl, only for heights + pictures; git-ignored)
out:  r4_data_main.scad, r4_data_ext.scad  tables included by r4_main.scad / r4_ext.scad
      r4box_check.txt                      check result
      stl/r4_*.stl, img/r4_*.png
Coordinates in the tables are KiCad (x right, y down, board corner = 0,0); the scad turns them with cy().
"""
import json, math, os, re, struct, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OPENSCAD = r"C:\Program Files\OpenSCAD\openscad.com"
KICAD_CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
BOARDS = {"main": ("main.json", "work/board_main.stl", "r4_main.scad", "../../kicad4m/ts2ppm-r4-main.kicad_pcb"),
          "ext": ("ext.json", "work/board_extend.stl", "r4_ext.scad", "../../kicad4e/ts2ppm-r4-extend.kicad_pcb")}
T = 1.6

# front parts: footprint name part -> (kind, height above the board, window margin).  PHD height is from memory of the JST drawing (not measured)
KIND = [("JST_XH", ("xh", 7.0, 0.75)), ("JST_PHD", ("phd", 9.0, 0.75)), ("JST_PH_", ("ph", 6.0, 0.75)), ("JST_VL", ("vl", 10.4, 0.5)),
        ("DG250", ("tb", 11.7, 1.0)), ("BarrelJack", ("jack", 10.7, 0.75)), ("SW_SP3T", ("sw", 4.4, 0.75)), ("LED_RGB", ("led", 0.8, 0.75)),
        ("LED_0805", ("led1", 1.1, 0.0))]
# back parts without a 3D model: height by footprint name
H_BOT = [("USB_C", 3.2), ("Fuse_2920", 1.2), ("Fuse_1812", 1.2), ("R-PDSO", 1.7), ("TestPoint", 0.1)]
SUPPORT_R = 3.0          # a support post needs this radius free on the back of the board
COVER = 15.0             # every connector end within this of a screw or post (spec 2.4)


def load(n):
    J = json.load(open(os.path.join(HERE, BOARDS[n][0]), encoding="utf-8"))
    return J, {f["ref"]: f for f in J["fps"]}


def stl_verts(path):
    import numpy as np
    d = open(path, "rb").read()
    if d[:5] == b"solid" and b"facet" in d[:400]:
        return np.array([[float(a) for a in m.groups()] for m in re.finditer(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", d)], dtype="f4")
    k = struct.unpack("<I", d[80:84])[0]
    a = np.frombuffer(d, dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]), count=k, offset=84)
    return a["v"].reshape(-1, 3)


def heights(n):
    """max height of the 3D model inside each courtyard (front: above the top face, back: below the bottom face)"""
    J, F = load(n); p = os.path.join(HERE, BOARDS[n][1]); out = {}
    if not os.path.exists(p): return out
    v = stl_verts(p); top = 1.51
    for f in J["fps"]:
        c = f["crt"] or f["fab"]
        if not c: continue
        m = (v[:, 0] >= c[0]) & (v[:, 0] <= c[2]) & (-v[:, 1] >= c[1]) & (-v[:, 1] <= c[3])
        z = v[m, 2]
        if len(z): out[f["ref"]] = float(z.max() - top) if f["side"] == "F" else float(-z.min())
    return out


def kind(f):
    return next((v for k, v in KIND if k in f["fpid"]), None)


def rect_gap(a, b):
    dx = max(a[0] - b[2], b[0] - a[2]); dy = max(a[1] - b[3], b[1] - a[3])
    return max(dx, dy) if (dx > 0 or dy > 0) else -min(-dx, -dy)


def pt_rect(p, r):
    return math.hypot(max(r[0] - p[0], 0, p[0] - r[2]), max(r[1] - p[1], 0, p[1] - r[3]))


def holes(J):
    return [f for f in sorted(J["fps"], key=lambda f: f["ref"]) if f["ref"].startswith("H") and f["fpid"].startswith("MountingHole")]


def conns(J):
    return [f for f in sorted(J["fps"], key=lambda f: f["ref"]) if f["side"] == "F" and kind(f) and not f["ref"].startswith("H")]


def back_obstacles(J):
    obs = [f["crt"] or f["fab"] for f in J["fps"] if f["side"] == "B" and (f["crt"] or f["fab"])]
    obs += [p["bb"] for f in J["fps"] for p in f["pads"] if p["drill"] > 0 and not f["ref"].startswith("H")]
    return obs


def targets(J):
    """connector centres, and both ends of the long ones"""
    out = []
    for f in conns(J):
        k = kind(f)[0]
        if k in ("led", "led1", "sw"): continue
        c = f["crt"]; cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2; w, h = c[2] - c[0], c[3] - c[1]
        out.append((f["ref"], cx, cy))
        if max(w, h) > 12:
            if w > h: out += [(f["ref"] + "-", c[0] + 3, cy), (f["ref"] + "+", c[2] - 3, cy)]
            else: out += [(f["ref"] + "-", cx, c[1] + 3), (f["ref"] + "+", cx, c[3] - 3)]
    return out


_POSTS = {}


def posts(J):
    """greedy: a post next to every connector end that has no screw within 12 mm, only where the back of the board is free.
    [x, y, top diameter]: Ø5 where 3 mm is free around the centre, Ø4 (2.5 mm free) where the back is crowded."""
    key = id(J)
    if key in _POSTS: return _POSTS[key]
    obs = back_obstacles(J); hs = [(h["x"], h["y"]) for h in holes(J)]; sup = list(hs); out = []
    grid = [(x * 0.5, y * 0.5) for x in range(7, 274) for y in range(7, 184)]
    free = [(c, min(pt_rect(c, o) for o in obs)) for c in grid]
    for ref, tx, ty in targets(J):
        if min(math.hypot(tx - s[0], ty - s[1]) for s in sup) <= 12: continue
        for need, d in ((SUPPORT_R, 5.0), (2.5, 4.0)):
            cand = [c for c, fr in free if fr >= need]
            c = min(cand, key=lambda c: math.hypot(c[0] - tx, c[1] - ty))
            if math.hypot(c[0] - tx, c[1] - ty) <= 12: break
        out.append((c[0], c[1], d)); sup.append(c)
    _POSTS[key] = out
    return out


def boss_d(J, h, big=7.0):
    """Ø7 boss, Ø6 where a back part is closer than 0.8 mm to it"""
    bot = [f["crt"] or f["fab"] for f in J["fps"] if f["side"] == "B" and (f["crt"] or f["fab"])]
    return big if min(pt_rect((h["x"], h["y"]), c) for c in bot) - big / 2 >= 0.8 else 6.0


HEAD_R = 3.0             # M3 pan head (up to dia 6)


def leg_obstacles(J):
    """what a leg screw head on the floor must clear (case coordinates, radius at the floor): bosses, post feet (top diameter + 4)"""
    return [(h["x"], 95 - h["y"], boss_d(J, h) / 2) for h in holes(J)] + [(p[0], 95 - p[1], p[2] / 2 + 2) for p in posts(J)]


def pin_labels(J):
    """the pin marks the silkscreen prints beside the push-in terminals (hidden under the lid plate) -> one glyph each beside the lid window.
    (glyph, x, y, ref, pad, net) in KiCad coordinates; the pad is the one the mark stands for (cross-checked against its net)."""
    MAP = {"+": "+", "-": "-", "+12V": "+", "DI": "D", "BI": "B", "GND": "G", "SW": "S"}
    tbs = [f for f in conns(J) if kind(f)[0] == "tb"]; out = []
    for s in J.get("silk", []):
        if s["side"] != "F" or s["t"] not in MAP or not tbs: continue
        f = min(tbs, key=lambda f: pt_rect((s["x"], s["y"]), f["crt"])); c = f["crt"]
        if pt_rect((s["x"], s["y"]), c) > 6: continue
        m = kind(f)[2]; off = m + 2.1
        if s["x"] > c[2] or s["x"] < c[0]:                         # mark left / right of the terminal: pins run along y
            pad = min(f["pads"], key=lambda p: abs(p["y"] - s["y"]))
            x = c[2] + off if s["x"] > c[2] else c[0] - off; y = pad["y"]
        else:                                                      # mark above / below: pins run along x
            pad = min(f["pads"], key=lambda p: abs(p["x"] - s["x"]))
            y = c[1] - off if s["y"] < c[1] else c[3] + off; x = pad["x"]
        out.append((MAP[s["t"]], x, y, f["ref"], pad["n"], pad["net"]))
    return out


def legs(J, nominal):
    """leg centres (case coordinates) next to the nominal ones, their screw heads 7.5 mm or more from every boss and post"""
    sup = leg_obstacles(J); out = []
    for nx, ny in nominal:
        cand = [(nx + dx * 0.5, ny + dy * 0.5) for dx in range(-24, 25) for dy in range(-24, 25)]
        cand = [c for c in cand if min(math.hypot(c[0] - s[0], c[1] - s[1]) - s[2] for s in sup) >= HEAD_R + 0.8 and 8 <= c[0] <= 132 and 8 <= c[1] <= 87]
        out.append(min(cand, key=lambda c: math.hypot(c[0] - nx, c[1] - ny)))
    return out


def write_data(n):
    J, F = load(n); Hm = heights(n)
    L = ["// r4box_build.py made this from %s : do not edit.  KiCad coordinates (x right, y down)" % BOARDS[n][0],
         "BW = 140;  BH = 95;"]
    hs = holes(J)
    L.append("HOLES = [" + ", ".join("[%.2f, %.2f, %.0f]" % (h["x"], h["y"], boss_d(J, h)) for h in hs) + "];   // [x, y, boss diameter]")
    fg = [h for h in hs if "FG" in h["val"]]
    L.append("FG = %s;" % ("[%.2f, %.2f]" % (fg[0]["x"], fg[0]["y"]) if fg else "[]"))
    L.append("// CONN: [ref, kind, courtyard x0 y0 x1 y1, height, window margin, name, side the wires leave (tb): 0 none 1 left 2 right 3 top 4 bottom, wire positions along the terminal]")
    rows = []
    for f in conns(J):
        k, h, m = kind(f); c = f["crt"]
        d = [c[0], 140 - c[2], c[1], 95 - c[3]]; edge = 1 + d.index(min(d)) if k == "tb" else 0
        along = sorted(p["y"] if edge in (1, 2) else p["x"] for p in f["pads"]) if k == "tb" else []
        rows.append('["%s", "%s", [%.2f, %.2f, %.2f, %.2f], %.1f, %.2f, "%s", %d, [%s]]' % (f["ref"], k, *c, h, m, f["val"], edge, ", ".join("%.2f" % a for a in along)))
    L.append("CONN = [\n  " + ",\n  ".join(rows) + "];")
    usb = [f for f in J["fps"] if "USB_C" in f["fpid"]]
    L.append("USB = %s;" % ("[%.2f, %.2f, %.2f, %.2f]" % tuple(usb[0]["crt"]) if usb else "[]"))
    sw = [f for f in J["fps"] if "SW_SP3T" in f["fpid"]]
    L.append("SWC = %s;   // slide switch centre" % ("[%.2f, %.2f]" % ((sw[0]["crt"][0] + sw[0]["crt"][2]) / 2, (sw[0]["crt"][1] + sw[0]["crt"][3]) / 2) if sw else "[]"))
    L.append("// BOT: back parts [ref, courtyard, height]")
    rows = []
    for f in J["fps"]:
        if f["side"] != "B" or not (f["crt"] or f["fab"]): continue
        h = Hm.get(f["ref"], 0)
        if h < 0.3: h = next((v for k, v in H_BOT if k in f["fpid"]), 2.0)
        rows.append('["%s", [%.2f, %.2f, %.2f, %.2f], %.1f]' % (f["ref"], *(f["crt"] or f["fab"]), h))
    L.append("BOT = [\n  " + ",\n  ".join(rows) + "];")
    L.append("POSTS = [" + ", ".join("[%.1f, %.1f, %.0f]" % p for p in posts(J)) + "];   // support posts under the board (no screw): [x, y, top diameter]")
    L.append("// PINLBL: pin marks of the push-in terminals, from the silkscreen [glyph, x, y, size, halign, rotation]")
    L.append("PINLBL = [" + ", ".join('["%s", %.2f, %.2f, 2.8, "center", 0]' % p[:3] for p in pin_labels(J)) + "];")
    nom = scad_vars(n, False).get("LEG_NOM", [])
    L.append("LEGS = [" + ", ".join("[%.1f, %.1f]" % p for p in legs(J, nom)) + "];   // leg centres, case coordinates (clear of every boss and post)")
    open(os.path.join(HERE, "r4_data_%s.scad" % n), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("data", n, len(hs), "holes", len(conns(J)), "front parts", len(rows), "back parts", len(posts(J)), "posts")


def scad_vars(n, data=True):
    """numbers and arrays of the board file first (they win), then the common file, then the generated table"""
    v = {}
    for fn in (BOARDS[n][2], "r4box.scad") + (("r4_data_%s.scad" % n,) if data else ()):
        s = open(os.path.join(HERE, fn), encoding="utf-8").read()
        for m in re.finditer(r"(?<![\w$])([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(-?[\d.]+)\s*;", s):
            v.setdefault(m.group(1), float(m.group(2)))
        for m in re.finditer(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\[", s, re.M):
            k, depth = m.end() - 1, 0
            for e in range(k, len(s)):
                depth += {"[": 1, "]": -1}.get(s[e], 0)
                if depth == 0: break
            try: v.setdefault(m.group(1), json.loads(re.sub(r"//[^\n]*", "", s[k:e + 1])))
            except Exception: pass
    return v


def check_layout(n):
    J, F = load(n); V = scad_vars(n); Hm = heights(n)
    lines = []; bad = [0]

    def ok(c, msg):
        lines.append(("ok   " if c else "FAIL ") + msg)
        if not c: bad[0] += 1

    mx, my = V["mx"], V["my"]; X0, X1, Y0, Y1 = -mx, 140 + mx, -my, 95 + my
    rw = V["rim_w"]; Z0 = V["Z0"]; z_rt = V["rim_top"]; ft = V["full_pz"] + V["lid_t"]
    lines.append("[%s] tray / lid outside %.0f x %.0f, floor top z %.1f, rim top z %.1f, lid plate z %.1f..%.1f, legs %s"
                 % (n, X1 - X0, Y1 - Y0, Z0, z_rt, V["full_pz"], ft, "%d x %.0f" % (len(V["LEGS"]), V["leg_h"]) if V["LEGS"] else "none"))
    ok(-T - 1.5 <= z_rt < -T, "rim top z %.1f is just under the board bottom z -1.6" % z_rt)
    band = rw + V["band_w"]
    rl = V.get("rail", 0)
    ok(mx - band >= 1.5 and my - rl - band >= 1.2 and z_rt + V["lip_d"] < 0, "board edge (y: edge rail %.0f mm) to the tray lip (top z %.1f): x %.1f, y %.1f mm" % (rl, z_rt + V["lip_d"], mx - band, my - rl - band))
    # back parts
    bot = [(f["ref"], f["crt"] or f["fab"], max(Hm.get(f["ref"], 0), 0)) for f in J["fps"] if f["side"] == "B" and (f["crt"] or f["fab"])]
    tall = max(bot, key=lambda t: t[2])
    head = 2.2 if V["LEGS"] else 0
    ok(-T - tall[2] >= Z0 + head + 1.0, "tallest back part %s %.1f mm: bottom z %.1f, floor%s z %.1f, gap %.1f" % (tall[0], tall[2], -T - tall[2], " + leg screw head" if head else "", Z0 + head, -T - tall[2] - Z0 - head))
    hs = holes(J); br = 3.5
    for h in hs:
        d = boss_d(J, h)
        w = min(((r, pt_rect((h["x"], h["y"]), c) - d / 2) for r, c, _ in bot), key=lambda t: t[1])
        ok(w[1] >= 0.5, "boss %s Ø%.0f (%.1f, %.1f) to back part %s %.2f mm" % (h["ref"], d, h["x"], h["y"], w[0], w[1]))
    obs = back_obstacles(J); P = posts(J)
    for p in P:
        w = min(pt_rect(p, o) for o in obs)
        ok(w >= p[2] / 2 + 0.45, "post Ø%.0f (%.1f, %.1f): %.2f mm from the nearest back part / pin" % (p[2], p[0], p[1], w - p[2] / 2))
    sup = [(h["x"], h["y"]) for h in hs] + [(p[0], p[1]) for p in P]
    worst = max(((r, min(math.hypot(x - s[0], y - s[1]) for s in sup)) for r, x, y in targets(J)), key=lambda t: t[1])
    ok(worst[1] <= COVER, "every connector end within %.0f mm of a screw or post (worst %s %.1f)" % (COVER, worst[0], worst[1]))
    screw = 10.0
    ok(screw - T <= V["boss_depth"] - 0.5 and -T - V["boss_depth"] >= Z0 - V["W"] + 1.0, "board screw M3x10: %.1f into the boss, hole %.0f deep ends z %.1f (floor bottom z %.1f)" % (screw - T, V["boss_depth"], -T - V["boss_depth"], Z0 - V["W"]))
    if V["LEGS"]:
        # M3x10 from the tray floor into the leg: through the floor left over the pocket, then the gap down to the stud top
        need = screw - (V["W"] - V["leg_pocket"]) - (V["leg_pocket"] - V["leg_stud_h"])
        ok(need + 0.5 <= V["leg_hole"] and need >= 5, "leg screw M3x10: %.1f mm into the leg, hole %.1f deep" % (need, V["leg_hole"]))
    for lg in V["LEGS"]:
        d = min(math.hypot(lg[0] - s[0], lg[1] - s[1]) - s[2] for s in leg_obstacles(J))
        ok(d >= HEAD_R + 0.5, "leg (%.1f, %.1f): screw centre to the nearest boss / post foot %.1f (head radius %.1f)" % (lg[0], lg[1], d, HEAD_R))
        w = min(((r, pt_rect((lg[0], 95 - lg[1]), c) - 2.9, hh) for r, c, hh in bot), key=lambda t: t[1])
        ok(w[1] > 0 or -T - w[2] >= Z0 + 2.2 + 1, "leg (%.0f, %.0f): screw head under back part %s (%.1f high) clear" % (lg[0], lg[1], w[0], w[2]))
    # lid
    ok(V["full_pz"] >= 2.4 + 1, "lid plate bottom z %.1f over the screw heads 2.4 + 1" % V["full_pz"])
    for f in conns(J):
        k, h, m = kind(f)
        if k in ("led", "led1"): continue
        ok(h > ft or k == "sw", "%s (%s) %.1f high: %.1f above the lid top" % (f["ref"], k, h, h - ft) if k != "sw" else "%s handle %.1f above the lid top" % (f["ref"], V["sw_top"] - ft))
    cr = V["col_r"]; mo = V["mag_off"]
    for cx, cy in ((X0 + mo, Y0 + mo), (X1 - mo, Y0 + mo), (X0 + mo, Y1 - mo), (X1 - mo, Y1 - mo)):
        d = pt_rect((cx, cy), [0, -rl, 140, 95 + rl]) - cr
        ok(d >= 1.2, "magnet column (%.1f, %.1f) R%.1f: %.1f mm from the board" % (cx, cy, cr, d))
    ok(V["corner_r"] - (V["mag_off"] - V["corner_r"]) * 1.4143 - V["mag_d"] / 2 >= 1.2 and cr - V["mag_d"] / 2 >= 1.1, "magnet pocket Ø%.1f: wall %.2f at the corner, %.2f around" % (V["mag_d"], V["corner_r"] - (V["mag_off"] - V["corner_r"]) * 1.4143 - V["mag_d"] / 2, cr - V["mag_d"] / 2))
    if V.get("USB_SLOT"):
        u = [f for f in J["fps"] if "USB_C" in f["fpid"]][0]["crt"]; uc = (u[1] + u[3]) / 2; us = V["USB_SLOT"]
        ok(us[0] + 0.4 <= uc - 6.7 - 0.3 and us[1] - 0.4 >= uc + 6.7 + 0.3 and V["usb_slot_z"] <= -T - 1.6 - 3.75 - 1 and V["usb_lid_z"] >= -T - 1.6 + 3.75 + 1,
           "USB plug (13.4 x 7.5 around y %.1f, z -3.2): tray slot y %.1f..%.1f from z %.1f, lid wall open up to z %.1f" % (uc, us[0] + 0.4, us[1] - 0.4, V["usb_slot_z"], V["usb_lid_z"]))
    jk = [f for f in J["fps"] if "BarrelJack" in f["fpid"]]
    ok(bool(jk) == bool(V.get("JACK_CUT")) and bool([f for f in J["fps"] if "USB_C" in f["fpid"]]) == bool(V.get("USB_SLOT")), "jack / USB on the board <-> JACK_CUT / USB_SLOT set in the scad file")
    PL = pin_labels(J); badp = []
    for g, x, y, ref, pn, net in PL:
        want = {"+": ("/+12V", "/+24V"), "-": ("/GND",), "G": ("/GND",), "B": ("/GND",), "D": ("/DO",), "S": ("/JOY", "/GND")}[g]
        if not net.startswith(want): badp.append("%s.%s %s=%s" % (ref, pn, g, net))
    ntb = sum(len(f["pads"]) for f in conns(J) if kind(f)[0] == "tb")
    ok(not badp and len(PL) == ntb, "pin marks beside the push-in terminals: %d marks for %d terminal pins, every one on a pin of the right net%s" % (len(PL), ntb, " ; wrong: " + ", ".join(badp) if badp else ""))
    if V.get("JACK_CUT"):
        jc = V["jack_y"]; c = V["JACK_CUT"]; pj = [p for p in F["J_DCIN1"]["pads"] if p["n"] in ("1", "2")]
        ok(c[0] <= jc - 6.5 and c[1] >= jc + 6.5 and all(abs(p["y"] - jc) < 0.1 for p in pj), "barrel plug notch y %.1f..%.1f around a Ø13 grip at y %.1f (= the jack's centre pins y %.2f)" % (c[0], c[1], jc, pj[0]["y"]))
    ok(X1 - X0 + 40 <= 234 and 14 + 2 * (Y1 - Y0) + 6 <= 254, "tray + lid %.0f x %.0f each: both on one P1S plate (y 14 .. %.0f of 254)" % (X1 - X0, Y1 - Y0, 14 + 2 * (Y1 - Y0) + 6))
    lines.append("[%s] python: %d checks, %d failed" % (n, len([l for l in lines if l[:5] in ("ok   ", "FAIL ")]), bad[0]))
    return lines, bad[0]


def run_scad(n, args, timeout=3600):
    r = subprocess.run([OPENSCAD] + args + [os.path.join(HERE, BOARDS[n][2])], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def check_scad(n):
    os.makedirs(os.path.join(HERE, "stl"), exist_ok=True); lines = []; bad = 0
    for name, want_empty in (("check_tray", True), ("check_lid", True), ("check_lid_tray", True), ("check_ctrl", False)) + ((("check_knob", True),) if n == "main" else ()):
        out = os.path.join(HERE, "stl", "_%s_%s.stl" % (n, name))
        if os.path.exists(out): os.remove(out)
        rc, log = run_scad(n, ["-o", out, "-D", 'part="%s"' % name, "-D", "logo_on=false", "-D", "labels_on=false"])
        empty = "top level object is empty" in log or (os.path.exists(out) and os.path.getsize(out) < 200)
        err = [l for l in log.splitlines() if "ERROR" in l or ("WARNING" in l and "Ignoring" not in l)]
        good = (empty == want_empty) and not any("ERROR" in l for l in err)
        lines.append(("ok   " if good else "FAIL ") + "[%s] %s intersection %s%s" % (n, name, "empty" if empty else "not empty (%d bytes)" % (os.path.getsize(out) if os.path.exists(out) else 0),
                     "" if want_empty else "  (control: must not be empty)") + ("  " + " | ".join(err[:3]) if err else ""))
        if not good: bad += 1
        if os.path.exists(out): os.remove(out)
    return lines, bad


def stl(n):
    os.makedirs(os.path.join(HERE, "stl"), exist_ok=True)
    V = scad_vars(n)
    for name in ["tray", "lid"] + (["leg", "knob"] if n == "main" else []):
        out = os.path.join(HERE, "stl", "r4_%s_%s.stl" % (n, name))
        rc, log = run_scad(n, ["-o", out, "-D", 'part="%s"' % name])
        print("stl", n, name, os.path.getsize(out) if os.path.exists(out) else "missing", *[l for l in log.splitlines() if "ERROR" in l][:3])


VIEWS = {"on": ("scene", "70,47,0,55,0,25,520", ""), "top": ("scene", "70,47,0,0,0,0,430", ""), "labels": ("label_plan", "70,47,0,0,0,0,330", ""), "off": ("scene", "70,47,0,55,0,25,520", "lid_on=false"),
         "back": ("scene", "70,47,0,55,0,205,520", ""), "tray": ("tray_view", "70,47,-8,45,0,25,480", ""), "under": ("lid_view", "70,47,0,140,0,25,480", "")}


def png(n, only=None):
    os.makedirs(os.path.join(HERE, "img"), exist_ok=True)
    for name, (p, cam, dd) in VIEWS.items():
        if only and name not in only: continue
        out = os.path.join(HERE, "img", "r4_%s_%s.png" % (n, name))
        rc, log = run_scad(n, ["-o", out, "-D", 'part="%s"' % p] + (["-D", dd] if dd else []) + ["--camera=" + cam, "--projection=o", "--imgsize=1600,1200", "--colorscheme=Tomorrow"])
        print("png", n, name, "ok" if os.path.exists(out) else "missing", *[l for l in log.splitlines() if "ERROR" in l or "WARNING" in l][:3])


def board_stl(n):
    os.makedirs(os.path.join(HERE, "work"), exist_ok=True)
    subprocess.run([KICAD_CLI, "pcb", "export", "stl", "--force", "--no-dnp", "--subst-models", "--drill-origin", "-o", os.path.join(HERE, BOARDS[n][1]), os.path.join(HERE, BOARDS[n][3])], capture_output=True)


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    what = a[0] if a else "all"; names = [a[1]] if len(a) > 1 else ["main", "ext"]
    txt = []; total = 0
    for n in names:
        if what == "board": board_stl(n)
        if what in ("data", "check", "all"): write_data(n)
        if what in ("check", "all"):
            l1, b1 = check_layout(n); l2, b2 = check_scad(n) if (what == "all" or "--scad" in sys.argv) else ([], 0)
            txt += l1 + l2 + [""]; total += b1 + b2
        if what in ("stl", "all"): stl(n)
        if what in ("png", "all"): png(n, a[2:] or None)
    if txt:
        txt = ["# rev 4 enclosure check (r4box_build.py)", ""] + txt + ["failed in total: %d" % total]
        if len(names) == 2: open(os.path.join(HERE, "r4box_check.txt"), "w", encoding="utf-8").write("\n".join(txt) + "\n")
        print("\n".join(txt))


if __name__ == "__main__":
    try: sys.stdout.reconfigure(errors="replace")
    except Exception: pass
    main()
