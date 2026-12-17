# -*- coding: utf-8 -*-
"""rev 4 enclosure print plates (P1S, PLA Basic, 3 walls, 20 % infill : same settings as the other plates).

  python enclosure/r4/make_r4_3mf.py [main|ext]
main -> enclosure/print/8_r4_main.3mf + .gcode.3mf     tray + lid + switch knob + 4 legs
ext  -> enclosure/print/9_r4_extend.3mf + .gcode.3mf   tray + lid (no legs)
Tray: floor on the bed.  Lid (flat top): upside down, top face on the bed, no support anywhere.
STL files come from r4box_build.py stl (made again here when the scad files are newer).
"""
import os, re, struct, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ENC = os.path.dirname(HERE)
OSCAD = r"C:\Program Files\OpenSCAD\openscad.com"; BS = r"C:\Program Files\Bambu Studio\bambu-studio.exe"
G = ["--set=wall_loops=3", "--set=sparse_infill_density=20%", "--set=enable_support=0"]
SRC = {"main": "r4_main.scad", "ext": "r4_ext.scad"}
OUT = {"main": "8_r4_main", "ext": "9_r4_extend"}


def stl(n, part):
    f = os.path.join(HERE, "stl", "r4_%s_%s.stl" % (n, part)); os.makedirs(os.path.dirname(f), exist_ok=True)
    new = max(os.path.getmtime(os.path.join(HERE, x)) for x in (SRC[n], "r4box.scad", "r4_data_%s.scad" % n))
    if not os.path.exists(f) or os.path.getmtime(f) < new:
        subprocess.run([OSCAD, "-o", f, "-D", 'part="%s"' % part, os.path.join(HERE, SRC[n])], check=True, capture_output=True)
    return f


def size(f):
    d = open(f, "rb").read()
    if d[:5] == b"solid":
        v = np.array(re.findall(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", d), dtype=float).reshape(-1, 3)
    else:
        k = struct.unpack("<I", d[80:84])[0]
        v = np.frombuffer(d, dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]), count=k, offset=84)["v"].reshape(-1, 3)
    return v.max(0) - v.min(0)


def plate(n):
    """The boards keep JLC's edge rails -> tray and lid 116 deep each.  Still one plate: P1S bed 256, purge line in front
    (parts from y 14), 2 mm off the back edge (up to y 254) -> lid y 14..130, 6 mm gap, tray up to y 252."""
    tray, lid = stl(n, "tray"), stl(n, "lid"); ts, ls = size(tray), size(lid)
    cx = 112                                    # parts a little left of the bed centre: room for the legs / knob on the right
    y_lid = 14 + ls[1] / 2
    y_tray = 14 + ls[1] + 6 + ts[1] / 2
    top = y_tray + ts[1] / 2
    print("%s: lid %.1f x %.1f x %.1f, tray %.1f x %.1f x %.1f, plate ends y %.1f (limit 254)" % (n, *ls, *ts, top))
    assert top <= 254 and cx - max(ls[0], ts[0]) / 2 >= 20 and cx + max(ls[0], ts[0]) / 2 <= 236
    logo = re.search(r"^logo_on\s*=\s*true", open(os.path.join(HERE, "r4box.scad"), encoding="utf8").read(), re.M)
    # flat top: upside down, nothing overhangs.  With the raised logo switched on the lid stands upright -> tree support under the plate
    lidopt = "enable_support=1,support_type=tree(auto),support_on_build_plate_only=1" if logo else ""
    specs = ["%s|lid|%d|%.1f|%s" % (lid, cx, y_lid, lidopt), "%s|tray|%d|%.1f|" % (tray, cx, y_tray)]
    if n == "main":
        specs.append("%s|knob|%.1f|%.1f|" % (stl(n, "knob"), 216, 30))
        leg = stl(n, "leg")
        for i in range(4): specs.append("%s|leg%d|%.1f|%.1f|" % (leg, i + 1, 216, 60 + i * 22))
    p = os.path.join(ENC, "print", OUT[n])
    subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(ENC, "tools", "make_3mf.py"), p + ".3mf"] + G + specs, check=True)
    r = subprocess.run([BS, "--slice", "0", "--export-3mf", p + ".gcode.3mf", p + ".3mf"], capture_output=True, text=True, errors="ignore", cwd=os.path.join(ENC, "print"))
    print(n, "slice exit", r.returncode)


if __name__ == "__main__":
    for n in (sys.argv[1:] or ["main", "ext"]): plate(n)
