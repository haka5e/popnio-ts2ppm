# -*- coding: utf-8 -*-
"""끼움 가이드(popnio_clip.scad) 출력 파일 (P1S Combo, PLA Basic, Textured PEI — make_3mf.py 의 템플릿 설정).
  3_clips_all : 가이드 9개 = 아래 조각 9 + 위 조각 9, 한 판 ()
조각은 scad 의 part="bottom"/"top" 이 이미 출력 자세(맞붙는 면이 위, 글자 면이 베드)라 그대로 놓음. 납작해서 브림 없음.
실행: python enclosure/tools/make_clip_3mf.py   → enclosure/print/3_clips_all.3mf + .gcode.3mf (슬라이스본)
      python enclosure/tools/make_clip_3mf.py cclip → enclosure/print/10_cclips_rev4 (C자 집게 14개, 12-04)
      python enclosure/tools/make_clip_3mf.py both  → enclosure/print/11_clips_cclips_rev4 (가이드 7 + 집게 14, 12-04)
      python enclosure/tools/make_clip_3mf.py M7  → enclosure/print/6_clip_M7.3mf (고친 것만 다시 뽑을 때, 11-14)
  케이블 타이판 (magnets = false, 자석판은 뺌). 두 조각을 둘레 홈 2줄에 2.5 mm 타이로 묶음.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ENC = os.path.dirname(HERE)
OSCAD = r"C:\Program Files\OpenSCAD\openscad.com"; BS = r"C:\Program Files\Bambu Studio\bambu-studio.exe"
SCAD = os.path.join(ENC, "popnio_clip.scad")
NAMES = ["M3", "M4", "M9", "M10", "M6", "M11", "M7", "PKL", "PKR"]   # 넓은 것부터
G = ["--set=wall_loops=3", "--set=sparse_infill_density=20%", "--set=enable_support=0"]
X0, X1 = 30, 230   # 베드 256 중 앞-왼쪽 18×28 · 앞 퍼지 선 피함

import re, numpy as np

def stl(kind, n):
    f = os.path.join(ENC, "stl", "each", "clip_%s_%s.stl" % (kind, n))
    if not os.path.exists(f) or os.path.getmtime(f) < os.path.getmtime(SCAD):
        os.makedirs(os.path.dirname(f), exist_ok=True)
        subprocess.run([OSCAD, "-o", f, "-D", 'part="%s"' % kind, "-D", 'name="%s"' % n, "-D", "magnets=false", SCAD], check=True, capture_output=True)
    return f

def size(f):
    v = np.array(re.findall(r"vertex\s+(\S+)\s+(\S+)\s+(\S+)", open(f, encoding="utf-8", errors="ignore").read()), dtype=float).reshape(-1, 3)
    return v.max(0) - v.min(0)

def rows(parts, y0, gap, dy):   # parts = [(stl, 이름)] → 왼쪽부터 줄 채우기
    out, x, y, h = [], X0, y0, 0
    for f, name in parts:
        s = size(f)
        if x + s[0] > X1: x, y, h = X0, y + h + dy, 0
        out.append("%s|%s|%.1f|%.1f|" % (f, name, x + s[0] / 2, y + s[1] / 2))
        x += s[0] + gap; h = max(h, s[1])
    return out, y + h

def cc_stl(n, i):   # C자 집게 (12-04): 타이판 가이드의 홈에 옆에서 끼움
    f = os.path.join(ENC, "stl", "each", "cclip_%s_%d.stl" % (n, i))
    if not os.path.exists(f) or os.path.getmtime(f) < os.path.getmtime(SCAD):
        os.makedirs(os.path.dirname(f), exist_ok=True)
        subprocess.run([OSCAD, "-o", f, "-D", 'part="cclip_one"', "-D", 'name="%s"' % n, "-D", "cc_i=%d" % i, SCAD], check=True, capture_output=True)
    return f

ONLY = sys.argv[1:]
CC = ONLY[:1] == ["cclip"]; BOTH = ONLY[:1] == ["both"]   # both = rev 4 가이드 7개(타이판) + C자 집게 14개 한 판 (12-04)
if CC or BOTH: ONLY = ONLY[1:]
parts = []
if BOTH:
    for n in (ONLY or NAMES[:7]): parts += [(stl("bottom", n), "clip_%s_bottom" % n), (stl("top", n), "clip_%s_top" % n)]
    for n in (ONLY or NAMES[:7]): parts += [(cc_stl(n, 0), "cclip_%s_plug" % n), (cc_stl(n, 1), "cclip_%s_dupont" % n)]
elif CC:   # rev 4 가이드 7개 x 2 (팝군 PKL/PKR 은 rev 4 에서 가이드 없음)
    for n in (ONLY or NAMES[:7]): parts += [(cc_stl(n, 0), "cclip_%s_plug" % n), (cc_stl(n, 1), "cclip_%s_dupont" % n)]
else:
    for n in (ONLY or NAMES): parts += [(stl("bottom", n), "clip_%s_bottom" % n), (stl("top", n), "clip_%s_top" % n)]
specs, yend = rows(parts, 30, 8, 8)
print("rows end y %.1f" % yend)
p = os.path.join(ENC, "print", "11_clips_cclips_rev4" if BOTH else "10_cclips_rev4" if CC else (("6_clip_" + "_".join(ONLY)) if ONLY else "3_clips_all"))
subprocess.run([sys.executable, "-I", "-X", "utf8", os.path.join(HERE, "make_3mf.py"), p + ".3mf"] + G + specs, check=True)
r = subprocess.run([BS, "--slice", "0", "--export-3mf", p + ".gcode.3mf", p + ".3mf"], capture_output=True, text=True, errors="ignore")
print("slice exit", r.returncode)
