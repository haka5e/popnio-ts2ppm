# manual

Assembly and setup manual for popnio ts2ppm rev.4 (main pcb and extend pcb).

- 한국어: [kor/popnio-ts2ppm-r4_manual_kor.pdf](kor/popnio-ts2ppm-r4_manual_kor.pdf) (PDF), [kor/manual.md](kor/manual.md)
- English: [eng/popnio-ts2ppm-r4_manual_eng.pdf](eng/popnio-ts2ppm-r4_manual_eng.pdf) (PDF), [eng/manual.md](eng/manual.md)

The PDF is the illustrated assembly manual (40 pages); the `.md` of the same folder holds the same content as text and tables.

`src/` holds the generator of the PDF (OpenSCAD scenes, render and assemble scripts, images). It was written against the original repository layout and is not expected to run as it is here; the board meshes it renders from (`stl/`) are not included and are re-exported by `export_board.py`.
