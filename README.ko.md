# popnio ts2ppm rev.4

[English](README.md)

[목적]
tunestreet ~ jam&fizz 에서 사용한 HD 기체를 High Cheers 에서 사용할 수 있도록 io board 를 새로 만드는 기판입니다.
1. 공식 PCB 는 건드리지 말 것
2. 하네스는 그대로 사용할 것

추후에 구버전도 그대로 스왑하여 사용할 수 있도록 이 두 가지 법칙을 세웠습니다.
그렇기 때문에 공식 PCB 의 usbio2 를 사용하지 않고, 별도의 HID 장비로 인식시켜 spice2x 에서 사용하도록 개발되었습니다.

[구성]
| 폴더 | 내용 |
|---|---|
| [firmware/](firmware/) | `uf2/` 바로 올리는 펌웨어, `html/` LED 띠 설정 페이지, `src/` 소스 |
| [kicad_main/](kicad_main/) | main 기판: 거버, BOM, CPL, 렌더. KiCad 프로젝트는 `src/` |
| [kicad_extend/](kicad_extend/) | extend 기판 (RGB 버튼 + LED 띠): 같은 구성 |
| [enclosure_main/](enclosure_main/) | main 기판용 3D 출력 받침 · 뚜껑 |
| [enclosure_extend/](enclosure_extend/) | extend 기판용 3D 출력 받침 · 뚜껑 |
| [enclosure_adapter/](enclosure_adapter/) | 하네스 어댑터 (M 커넥터와 듀폰 핀을 고정하는 3D 출력물) |
| [manual/](manual/) | 조립 설명서 `kor/` · `eng/` |

폴더마다 위쪽에 결과물과 짧은 README 가 있고, 개발 자료는 `src/` 안에 있습니다.
`enclosure_*/print/` 의 `.gcode.3mf` 는 Bambu Lab P1S Combo (P1SC) 에 맞춰 슬라이스 · 최적화한 파일입니다. 다른 프린터에서는 `.3mf` 판이나 STL 을 직접 슬라이스하세요.
자세한 조립 순서와 핀 표는 [manual/kor/manual.md](manual/kor/manual.md) 에 있습니다.

[제약]
본인의 PCB 가 어느 타입이냐에 따라 사용법이 다릅니다.
1. 메인 PCB 에 24V DC 가 들어가는 타입 (Sunnypark, Lapistoria 이후): PC 전원은 별도 전원으로 인가하고, 24V DC 를 그대로 io board 용으로 사용합니다. (24V 단자 = JST VL 2핀, 캐비닛 플러그가 그대로 꽂힙니다.)
2. 메인 PCB 에 100V AC 가 들어가는 타입 (Tunestreet): 100V AC 는 PC 전원용으로 사용하고, io board 에는 별도의 24V 외부 전원을 인가하여야 합니다. (24V IN 잭 = 5.5 × 2.1 mm, 센터 +. main 만 쓰면 24V 3A, extend 에 LED 띠를 다 달면 24V 5A.)

개발자는 1번 타입이므로, 2번 타입에서의 작동은 확인하지 않았습니다.

- 기판의 로직은 USB 5V 로만 동작합니다. USB 만 꽂으면 버튼 입력과 펌웨어 업데이트는 되지만 램프는 켜지지 않습니다.
- 12V 는 기판이 24V 에서 직접 만듭니다. 12V OUT 이나 캐비닛 12V 선에 바깥 12V 전원을 따로 넣지 마세요.
- M10, 12V OUT, extend 케이블은 24V 를 끈 채로 꽂고 뺍니다.

[변환]
모든 선을 그대로 꽂을 수 있다면 좋겠지만 그렇지 않았습니다.
1. COM1 (IC Card Unit) 은 RS232-USB 변환기를 통해 USB 로 PC 에 연결합니다. (기판을 거치지 않습니다.)
2. M~ 커넥터들은 JST XM 커넥터들입니다. 한국에서는 구하기 어려운 커넥터들이라 듀폰 핀을 꽂아 JST XH 커넥터로 받습니다. 때문에 "JST XH 암 하우징 – 듀폰 수 핀" 완제품 선이 필요하고, M 커넥터와 듀폰을 고정시키는 별도의 3D 프린터 출력물이 필요합니다.
   - 필요한 선: 12P (M3) · 11P (M4) · 9P (M9) · 7P (M10) · 5P (M6) · 3P (M11) · 2P (M7) 각 1개
   - 팝군 스위치는 2핀 XH 단자 (PK L · PK R) 에 꽂습니다.
3. 12V OUT 은 JST YL 커넥터로, 이 또한 구하기 어렵고 보드에 실장하는 타입이 아니기 때문에 YL 연장선을 구입하여 잘라 푸시인 단자대에 연결합니다. (자르는 것은 새로 산 연장선이고, 캐비닛 하네스가 아닙니다.) 단자 순서는 공식 PCB 와 같이 1~3 = +12V, 4~6 = GND 입니다.
4. extend 는 SW_L, SW_R, LED 띠, RGB 버튼을 구현할 목적으로 있습니다. 필요 없다면 연결하지 않아도 main 만으로 작동합니다.

[하네스 어댑터]
한쪽은 M 단자, 한쪽은 듀폰 핀을 연결하고, 빠지지 않도록 고정합니다.
고정 방식은 케이블 타이, 자석, 별도의 고정대(C자 집게) 여러 가지 테스트해 보았지만 케이블 타이가 제일 나았습니다. `enclosure_adapter/` 에는 끼움 가이드와 C자 집게가 같이 들어 있습니다.
선이 존재하지 않는 곳도 더미 듀폰 핀을 꽂아 두는 게 좋습니다.
좌우 방향에 주의하세요.

[Main]
연결되는 것: M3 (버튼), M4 (버튼 램프), M6 (TEST · SERVICE · COIN), M7 (카운터), M9 (우퍼 LED), M10 (Top LED), M11 (코인 도어), 팝군 L · R, 24V 입력, 12V OUT, USB-C.

토글 스위치로 3가지 모드를 변경할 수 있습니다.
- UPD: Update 용입니다. 이동식 디스크(RPI-RP2)가 생기며, uf2 펌웨어 파일을 넣으면 펌웨어가 변경됩니다. 흰색이 들어온 채로 빨간색이 깜빡입니다.
- HID: HID 로 인식되며, spice2x 등에서 사용할 수 있습니다. 초록색으로 들어오면 정상(Top LED 인식)이고, 느리게 깜빡이면(1초에 1번) Top LED 미인식, 빠르게 깜빡이면(1초에 4번) PC 가 USB 를 잡지 못한 상태입니다.
- KBD: 키보드 입력으로 인식됩니다. 파란색으로 불이 들어옵니다. 깜빡임의 뜻은 HID 와 같습니다.
  - 버튼 1~9 = `Z S X D C F V G B`, TEST = F1, SERVICE = F2, COIN = F3, 빨강 팝군 = Q, 파랑 팝군 = T
  - 게임이 꺼져 있을 때는 누른 버튼의 램프가 켜집니다.

입력은 USB 폴링 1 ms, 즉 1000 Hz 로 PC 에 전달됩니다 (HID · 키보드 모두). 누르는 쪽은 지연 없이 바로 보내고, 떼는 쪽만 5 ms 동안 안정된 뒤 보냅니다 (접점 떨림 방지). 코인 스위치는 20 ms 입니다.

[Extend]
extend 기판은 하이치어스용으로 별도의 LED 띠, 피카피카 팝군 버튼용 산와 RGB LED 버튼을 장착할 수 있도록 하는 별도 기판입니다.
JST PHD (2.0 mm) 2×10, 2×6 선으로 Main 과 연결합니다. 둘 다 1:1 선입니다.
- 2×10 (Extend-LED): 24V 와 LED 데이터. extend 가 24V 에서 12V 를 직접 만들기 때문에 extend 용 전원은 따로 필요 없습니다.
- 2×6 (Extend-Key): RGB 버튼 9개와 팝군 2개의 스위치.
- LED 띠는 12V WS2815 를 쓰며, 띠 끝의 맨선을 푸시인 단자에 눌러 넣습니다. 단자는 D1 PK L · D2 PK R · D3 TOP · D4 SPK · D5 MON · D6 PANEL · D7 CAB 입니다.

LED 띠는 게임에서는 LED 한 칸마다 색을 지정해서 보내지만, spice2x 에서는 띠 하나를 단색으로 바꿔서 보내도록 되어 있습니다. 이를 원본과 동일하게 하려면 spice2x 를 수정할 필요가 있습니다. (`firmware/src/spice2x-popnio/` 에 수정본이 있습니다.)
D4 ~ D7 띠는 게임 지역이 U 일 때만 게임이 무늬를 보냅니다. U 가 아니면 설정 페이지의 From Top LED 를 켜서 Top LED 색을 따라가게 합니다.

`firmware/html/ledbus-config.html` 에서 각종 설정을 조정할 수 있습니다. Chrome 이나 Edge 에서 열고 Connect 로 기판의 COM 포트를 고릅니다.
- 띠마다: LED 개수, 방향, 최대 밝기, 색 순서, 감마
- HID 모드: From Top LED
- 키보드 모드: 띠마다 효과 (끔 / 단색 / 숨쉬기 / 무지개 흐름 / 버튼 반응) 와 색
- 전류 제한, 테스트 패턴
- Send 는 바로 적용되지만 전원을 끄면 사라집니다. Save 를 눌러야 저장됩니다.

[사용법]
1. 하네스 어댑터를 제작합니다.
2. main 을 UPD 상태로 USB 에 연결합니다.
3. 펌웨어(`firmware/uf2/`)를 넣고 HID 상태로 돌립니다.
4. 24V 를 끈 채로 하네스를 꽂고, 24V 를 넣습니다.
5. spice2x config 에서 버튼을 지정합니다. 기기명은 `popnio-ts2ppm` 입니다. (preset 을 적용해도 됩니다. `firmware/src/spice2x-preset/`)
6. lights 칸에 들어가 auto match 를 사용합니다.
7. 게임을 시작하고, 잘 작동하는지 확인합니다.

[확인하지 못한 것]
- 2번 타입(100V AC) 기체에서의 작동
- extend 기판과 LED 띠 펌웨어, 설정 페이지, 수정한 spice2x 의 실기 동작
- 케이스 출력물의 맞춤
- 과전압 차단 등 보호 회로의 실제 동작

pnm 은 Konami 의 상표입니다. 비공식 취미 프로젝트이며 Konami 와 관계가 없습니다.
