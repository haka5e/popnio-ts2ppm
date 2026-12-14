# -*- coding: utf-8 -*-
"""Pictures of the manual: render a scene with OpenSCAD, then turn it into line art (black outlines, white faces).

run:  python -I -X utf8 docs/manual4/render.py [scene ...]
out:  img/<scene>.png  and  img/_crop.json (per scene: the box cut out of the full frame; _assemble.py places the overlay marks with it)
Camera: "rx,ry,rz" = fit everything in view; 7 numbers (see z()) = fixed view.
A scene with a calibration entry (CAL) is rendered a second time as a bare board outline with the same camera, so that
the place of the board edges in the frame is measured, not assumed.
"""
import json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import HERE, OPENSCAD

OUT = os.path.join(HERE, "img")
BG = np.array([0, 0, 0])
ISO = "55,0,25"          # from the front right, above
ISO_L = "55,0,335"       # from the front left
PRN = "50,0,25"


def z(cx, cy, cz, rx, ry, rz, h):
    """fixed camera: looks at (cx, cy, cz); h = visible height in mm (orthographic)"""
    return "%g,%g,%g,%g,%g,%g,%g" % (cx, cy, cz, rx, ry, rz, h / 0.398)


M, E, K = "scene_main.scad", "scene_ext.scad", "scene_clip.scad"
TOPCAM = z(70, 47.5, 0, 0, 0, 0, 112)
SCENES = {
    "cover": (M, ISO, 1800, 1400), "b_top": (M, TOPCAM, 1600, 1160), "b_iso": (M, ISO, 1500, 1050),
    "sw": (M, z(15, 77, 0, 0, 0, 0, 21), 1000, 620),
    "p_main": (M, PRN, 1000, 900), "pwr_vl": (M, ISO_L, 1300, 1000), "pwr_jack": (M, ISO_L, 1300, 1000),
    "c_legs": (M, ISO, 1400, 1100), "c_mag": (M, ISO, 1400, 1100), "c_mag2": (M, ISO, 1400, 900), "c_board": (M, ISO, 1400, 1200),
    "c_knob": (M, z(14, 70, 6, 50, 0, 335, 62), 1000, 800), "c_lid": (M, ISO, 1400, 1300), "c_side": (M, ISO_L, 1400, 1000),
    "c_cables": (M, ISO, 1500, 1200),
    "e_top": (E, TOPCAM, 1600, 1160), "e_iso": (E, ISO, 1500, 1050), "p_ext": (E, PRN, 1000, 900), "e_mag": (E, ISO, 1400, 1000),
    "e_board": (E, ISO, 1400, 1200), "e_lid": (E, ISO, 1400, 1200), "e_closed": (E, ISO, 1500, 1200),
    "k_pin": (K, "80,0,20", 400, 700), "k_plugin": (K, "75,0,20", 1000, 1000), "k_bottom": (K, z(0, -4, 2, 55, 0, 25, 62), 1000, 900),
    "k_top": (K, z(0, -4, 8, 55, 0, 25, 70), 1000, 900), "k_tie": (K, z(0, -4, 0, 55, 0, 25, 52), 1000, 800),
    "k_cclip": (K, z(-14, -4, 0, 55, 0, 25, 66), 1100, 800), "k_cclip_on": (K, z(0, -4, 0, 55, 0, 25, 52), 1000, 800),
    "p_clips": (K, z(95, 70, 0, 50, 0, 25, 200), 1000, 760),
}
CAL = {"b_top": "_cal_main", "e_top": "_cal_ext"}


def render(scad, scene, cam, w, h, tag):
    raw = os.path.join(OUT, "_raw_%s.png" % tag)
    fixed = cam.count(",") == 6
    cmd = [OPENSCAD, "-o", raw, "-D", 'scene="%s"' % scene,
           "--camera=" + (cam if fixed else "0,0,0," + cam + ",0"),
           *([] if fixed else ["--viewall", "--autocenter"]),
           "--projection=o", "--imgsize=%d,%d" % (w * 2, h * 2), "--colorscheme=Starnight", os.path.join(HERE, scad)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if not os.path.exists(raw):
        raise SystemExit(scene + "\n" + r.stderr[-3000:])
    warn = [l for l in r.stderr.splitlines() if ("WARNING" in l or "ERROR" in l) and "was assigned on line" not in l and "overwritten" not in l]
    if warn:
        print("  ", scene, *warn[:6], sep="\n   ")
    return raw


def lineart(raw, dst, w, h):
    im = np.asarray(Image.open(raw).convert("RGB")).astype(np.int16)
    bg = np.abs(im - BG).sum(axis=2) < 12
    lum = im.mean(axis=2)
    lum[bg] = -200
    L = Image.fromarray(np.clip(lum + 200, 0, 455).astype(np.float32) * (255 / 455)).convert("L")
    gx = np.asarray(L.filter(ImageFilter.Kernel((3, 3), [-1, 0, 1, -2, 0, 2, -1, 0, 1], 1, 128))).astype(np.int16) - 128
    gy = np.asarray(L.filter(ImageFilter.Kernel((3, 3), [-1, -2, -1, 0, 0, 0, 1, 2, 1], 1, 128))).astype(np.int16) - 128
    edge = np.hypot(gx, gy) > 9
    edge |= np.asarray(Image.fromarray((bg * 255).astype(np.uint8)).filter(ImageFilter.FIND_EDGES)) > 0
    edge[:3, :] = edge[-3:, :] = False
    edge[:, :3] = edge[:, -3:] = False
    out = np.where(bg, 255, 255 - (255 - lum) * 0.35)
    out = np.where(edge, 20, out)
    img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)
    a = np.asarray(img)
    ys, xs = np.where(a < 250)
    box = [0, 0, w, h]
    if len(xs):
        pad = 12
        box = [max(xs.min() - pad, 0), max(ys.min() - pad, 0), min(xs.max() + pad, w), min(ys.max() + pad, h)]
        img = img.crop(tuple(box))
    if dst:
        img.save(dst, optimize=True)
    return [int(v) for v in box] + [w, h]


def main(names):
    os.makedirs(OUT, exist_ok=True)
    cj = os.path.join(OUT, "_crop.json")
    crops = json.load(open(cj)) if os.path.exists(cj) else {}
    for n in names:
        scad, cam, w, h = SCENES[n]
        raw = render(scad, n, cam, w, h, n)
        crops[n] = lineart(raw, os.path.join(OUT, n + ".png"), w, h)
        os.remove(raw)
        if n in CAL:      # same camera, bare outline: full-frame pixel box of the board (12 px pad on each side)
            raw = render(scad, "cal", cam, w, h, n + "_cal")
            crops[CAL[n]] = lineart(raw, None, w, h)
            os.remove(raw)
        json.dump(crops, open(cj, "w"), indent=1)
        print(n, crops[n], flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or list(SCENES))
