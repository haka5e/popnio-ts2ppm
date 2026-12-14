# -*- coding: utf-8 -*-
"""Where things are. The generator sits in docs/manual4 of the working repository; the public repository
(boards without artwork, the md manuals, the output folder) is expected beside it, or at $POPNIO_PUBLIC."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PUBLIC = os.environ.get("POPNIO_PUBLIC") or os.path.join(os.path.dirname(ROOT), "popnio-public")
PCB = {"main": os.path.join(PUBLIC, "kicad_main", "src", "ts2ppm-r4-main.kicad_pcb"),
       "ext": os.path.join(PUBLIC, "kicad_extend", "src", "ts2ppm-r4-extend.kicad_pcb")}
MD = {"kor": os.path.join(PUBLIC, "manual", "kor", "manual.md"), "eng": os.path.join(PUBLIC, "manual", "eng", "manual.md")}
PDF = {"kor": os.path.join(PUBLIC, "manual", "kor", "popnio-ts2ppm-r4_manual_kor.pdf"),
       "eng": os.path.join(PUBLIC, "manual", "eng", "popnio-ts2ppm-r4_manual_eng.pdf")}
GEN = [os.path.join(ROOT, d, "gen") for d in ("kicad2", "kicad4", "kicad4m", "kicad4e")]     # board models (model4m.py, model4e.py)
OPENSCAD = r"C:\Program Files\OpenSCAD\openscad.exe"
KICAD_CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
KICAD_PY = r"C:\Program Files\KiCad\10.0\bin\python.exe"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
