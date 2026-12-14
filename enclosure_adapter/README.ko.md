# enclosure_adapter

[English](README.md)

캐비닛 하네스 플러그와 XH–듀폰 케이블을, 하네스를 건드리지 않고 잇는 3D 출력 가이드입니다. 듀폰 핀은 캐비닛 플러그에 손으로 꽂고, 두 쪽으로 된 가이드가 둘을 함께 감싸 어느 쪽도 빠지지 않게 잡습니다. C자 집게 두 개를 옆에서 끼워 가이드를 닫아 둡니다 (플러그 쪽에 하나, 듀폰 쪽에 하나). 집게는 손으로 빠지므로 커넥터를 다시 열고 닫을 수 있습니다.

rev.4 main 기판이 쓰는 캐비닛 커넥터마다 가이드가 하나씩 있습니다: M3, M4, M6, M7, M9, M10, M11.

| 폴더 | 내용 |
|---|---|
| `stl/` | 커넥터별: `clip_bottom_*`, `clip_top_*` (가이드 두 쪽), `cclip_*_0` / `_1` (C자 집게, 플러그 쪽 / 듀폰 쪽) |
| `print/11_clips_cclips_rev4` | 전부 한 판: 가이드 7개 (14쪽) + C자 집게 14개. `.3mf` = 출력 판, `.gcode.3mf` = Bambu Lab P1S Combo 용으로 슬라이스한 것 |
| `print/10_cclips_rev4` | C자 집게 14개만 |
| `img/` | 그림 |
| `src/` | `popnio_clip.scad` (OpenSCAD), `floorbox_data.scad` (불러 쓰는 커넥터 데이터), `make_clip_3mf.py` (출력 판을 만드는 스크립트, 원래 저장소 구조에 맞춰 쓴 것) |

PLA, 서포트 없음. 가이드 쪽마다 커넥터 이름과 양 끝의 CABINET / DUPONT 표시가 있고, 집게에는 "C" (플러그 쪽) 와 "D" (듀폰 쪽) 표시가 있습니다.

![guide with C clips](img/cclip_closed_M3.png)

> **`print/` 의 `.gcode.3mf` 는 Bambu Lab P1S Combo (P1SC) 에 맞춰 슬라이스 · 최적화한 파일입니다.** 다른 프린터에서는 `.3mf` 판이나 STL 을 직접 슬라이스하세요.
