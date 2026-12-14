# kicad_extend

[English](README.md)

popnio ts2ppm rev.4 extend 기판 (RGB 버튼 + LED 띠). 140 x 95 mm, 양면 실장 (JLCPCB PCBA).

| 파일 | 내용 |
|---|---|
| `ts2ppm-r4-extend_gerber.zip` | 거버 + 드릴 |
| `ts2ppm-r4-extend_bom.csv` | BOM (LCSC 부품 번호) |
| `ts2ppm-r4-extend_cpl.csv` | 부품 좌표 (pick-and-place) |
| `ts2ppm-r4-extend_render_top.png` / `_bottom.png` | 렌더 |

![top](ts2ppm-r4-extend_render_top.png)

## src

KiCad 10 프로젝트 (`.kicad_pro` / `.kicad_sch` / `.kicad_pcb`), 프로젝트 풋프린트 (`popnio-ts2ppm.pretty`), 넷리스트, 압축을 푼 거버, ERC / DRC 보고서, 전체 BOM, 그리고 `gen/`: 회로도 · 배치 · 배선을 만든 Python 스크립트. 스크립트는 원래 저장소 구조에 맞춰 쓴 것이라 여기서 그대로는 돌지 않습니다. 설계 설명은 `src/README.md` (영어) 에 있습니다.

사양서는 `../kicad_main/src/spec-rev4.md` (영어) 입니다.
