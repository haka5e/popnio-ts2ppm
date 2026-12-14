# firmware

[English](README.md)

| 폴더 | 내용 |
|---|---|
| `uf2/popnio-ts2ppm-r4-main-1214a.uf2` | rev.4 main 기판용 펌웨어, build 1214a |
| `html/ledbus-config.html` | LED 띠 설정 페이지 (Web Serial, Chrome 이나 Edge 에서 엽니다) |
| `src/popnio-ts2ppm/` | Arduino 스케치 (arduino-pico + Adafruit TinyUSB), 에뮬레이터 시험 |
| `src/spice2x-preset/` | spice2x 바인딩 프리셋과 설치 스크립트 |
| `src/spice2x-popnio/` | 게임의 LED 칸별 띠 데이터를 기판으로 보내는 spice2x 패치 |

## 펌웨어 올리기

1. 기판의 스위치를 UPD 로 두고 USB 를 꽂습니다. 드라이브가 나타납니다.
2. `.uf2` 를 그 드라이브에 복사합니다. 기판이 스스로 다시 시작합니다.
3. 스위치를 HID 로 (키보드 모드는 KBD 로) 둡니다.

## 설정 페이지

Connect 한 뒤 띠마다 설정합니다: LED 개수, 방향, 최대 밝기, 색 순서, 감마, HID 모드의 "From Top LED", 키보드 모드의 효과와 색. 그 밖에 전류 제한과 테스트 패턴이 있습니다. "Send" 는 바로 적용되고, "Save" 를 눌러야 전원을 꺼도 남습니다.

## 빌드

arduino-cli, 보드 `rp2040:rp2040:rpipico`, USB 스택 TinyUSB, 추가 링커 플래그 `-Wl,--wrap=tud_descriptor_string_cb`. 자세한 내용은 `src/popnio-ts2ppm/README.md` (영어) 에 있습니다.

extend 기판에는 자체 펌웨어가 없습니다. main 기판이 구동합니다.
