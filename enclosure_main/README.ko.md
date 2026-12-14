# enclosure_main

[English](README.md)

rev.4 main 기판용 3D 출력 케이스: 받침, 뚜껑, 다리 4개, 스위치 손잡이. 뚜껑은 자석으로 붙고 커넥터마다 창이 나 있어서, 뚜껑을 먼저 덮고 창으로 플러그를 꽂습니다. 바깥 크기 162 x 106 mm.

| 폴더 | 내용 |
|---|---|
| `stl/` | 부품 STL |
| `print/` | 출력 판 (`.3mf`), Bambu Lab P1S Combo 용으로 슬라이스한 판 (`.gcode.3mf`), 미리보기 |
| `img/` | 그림 |
| `src/` | OpenSCAD 소스와 빌드 스크립트 |

PLA, 서포트 없이 출력합니다. 부속: 기판용 M3x10 6개, 다리용 M3x10 4개, 자석 6 x 3 mm 8개 (4쌍).

![case](img/r4_main_on.png)

## src

`r4_main.scad` (이 기판의 값) 가 `r4box.scad` (공통 몸체) 와 `r4_data_main.scad` (`dump4.py` 가 기판에서 뽑은 데이터) 를 불러옵니다. `part` 를 `tray` / `lid` / `leg` / `knob` 로 바꿔 부품을 고릅니다. 설계 설명은 `src/README.md` (영어) 에 있습니다.

> **`print/` 의 `.gcode.3mf` 는 Bambu Lab P1S Combo (P1SC) 에 맞춰 슬라이스 · 최적화한 파일입니다.** 다른 프린터에서는 `.3mf` 판이나 STL 을 직접 슬라이스하세요.
