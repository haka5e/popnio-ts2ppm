/*
 * popnio-ts2ppm — pop'n music HD 기체 자작 IO 보드 popnio-ts2ppm(RP2040 단일 기판, r0.3 · rev.4 main pcb 공용) 펌웨어. popn_bridge v0.11(Due) 로직을 그대로 이식 (HID 모드 + 키보드 모드, 3단 스위치로 고름)
 *
 * 역할
 *   - RP2040 USB(Adafruit TinyUSB) 가 HID 게임패드(버튼 16) + HID 램프 출력(램프 16 on/off, 상판 LED 32 on/off, 값 51) + CDC(디버그 로그) 로 잡힌다.
 *     장치 이름 "popnio-ts2ppm". spice2x 는 spicecfg 의 Buttons/Lights 탭에서 이 장치에 직접 바인딩한다. 별도 프로그램 없음. 이름·리포트 구조는 v0.11 과 동일.
 *   - 캐비닛 하네스: 버튼 9 / TEST / SERVICE / 코인 / 팝군 SW_L·SW_R(JOYL/JOYR, 버튼 13·14) → 게임패드 버튼,
 *     램프 9 / 코인 카운터 / 팝군 램프(블로커 채널·코인 램프 채널) / 우퍼 RGB / 팝군 띠 RGB PWM ← HID 출력 (전부 PCA9685 → MOSFET. r0.3 은 칩 2개, rev.4 main pcb 는 1개 — 팝군 띠는 LED 버스로 감)
 *   - 상판 LED 유닛(원판 ACIO 노드)은 UART1(GP20/21) → MAX3232(RS-232 레벨, r0.3) 로 직접 구동 (acio2.cpp). 완전 비블로킹 상태 머신:
 *     부팅 2 s 뒤 초기화를 시도하고, 실패하거나 응답이 끊기면 60 s 뒤 재시도. 유닛이 없어도 입력·HID·램프는 한 번도 멈추지 않는다.
 *   - 10키는 카드 리더 유닛 DB9 → PC 직결 (이 보드와 무관)
 *
 * 동작 모드 두 가지 — 기판의 3단 슬라이드 스위치 SW_MODE1 로 고른다 (1 업데이트 / 2 HID / 3 키보드). 플래시 저장 없음:
 *   켜질 때 한 번 읽고, 동작 중에도 50 ms 마다 읽어(2회 연속 같으면 확정) 바로 바꾼다. 선택된 칸의 핀이 HIGH (10k 풀다운):
 *   - HID 모드(스위치 2, GP14 HIGH): 게임패드로 버튼을 보내고 램프는 게임(HID 출력)만 따른다. 출력이 2 s 이상 없으면(게임 꺼짐) 램프를 끈다.
 *   - 키보드 모드(스위치 3, GP15 HIGH): 같은 USB 의 키보드 인터페이스로 키를 보낸다(게임패드는 아무것도 안 누른 상태). 램프는 게임 출력이 있으면 그것을,
 *     없으면 버튼을 따라간다(리액티브). GP15 가 HIGH 가 아니면 전부 HID 모드.
 *     상판 LED 유닛은 키보드 모드에선 늘 버튼을 따라간다(rev 5, 게임의 Top LED 출력은 무시): 누른 버튼 자리(32칸 중 4칸)가 켜지고, 누를 때마다
 *     색이 무작위로 바뀐다. 유닛 명령(0x0112 set_pattern)에 색이 한 벌뿐이라 동시에 켜진 자리는 전부 같은(가장 최근에 뽑힌) 색이다.
 *   - 업데이트(스위치 1): 하드웨어는 BOOTSEL(QSPI_SS) 을 잡고 있기만 한다 (리셋은 이 칸을 떠날 때). rev 6: 펌웨어가 이 칸(GP14 · GP15 둘 다 LOW)을 0.5 s 보면
 *     램프 · 상판 · LED 버스를 전부 끄고 부트로더로 넘어간다 (enter_bootloader) → RPI-RP2 드라이브. USB 를 뺐다 꽂아도 같은 드라이브가 뜬다.
 * LED 버스 (rev 6, rev.4 main pcb 전용 — r0.3 에서는 빈 핀): GP22~29 로 WS281x 8가닥 → extend pcb 의 RGB 버튼 9개(D0) · 팝군 띠 2(D1 · D2) · 띠 5(D3~D7).
 *     그리기 · 전류 제한 · 프레임 묶기는 ledbus.cpp, 전부 코어 1 에서 돈다. 이 파일은 그릴 때 볼 것(모드 · 게임 출력 · 버튼)만 넘긴다 (apply_outputs 끝).
 *   전환되면 버튼 램프 9개가 알려 줌: 키보드 모드 = 짧게 3번, HID 모드 = 길게 1번.
 *   TEST/SERVICE 는 다른 버튼과 똑같이 눌리면 즉시, 떼면 즉시 보낸다 (r0.2 까지의 250 ms 보류·펄스는 모드 전환 조합과 함께 폐지).
 *   spice2x 는 조명이 안 바뀌면 약 495 ms 마다 킵얼라이브만 보내므로 문턱은 그보다 넉넉히 둔다.
 * 상태 LED = RGB 공통 애노드 1개 (D_RGB1, +3V3): 초록 GP12, 파랑 GP13, 둘 다 액티브 LOW (LOW = 켜짐). 빨강은 NE555 가 업데이트 칸에서만 깜빡임 (펌웨어 무관).
 *   정상 = 모드 색으로 계속 켜짐 (초록 = HID, 파랑 = 키보드). 문제 = 그 색으로 깜빡임:
 *     4 Hz (125/125 ms) = USB 가 PC 에 구성되지 않음 또는 PCA9685 무응답,  1 Hz (500/500 ms) = 상판 LED 유닛(ACIO) 미응답·초기화 실패. 4 Hz 가 우선.
 * 팝군 빛 띠: 12V RGB(공통 +) 2개 = PCA9685 #2 ch0~2(왼쪽 R·G·B), ch3~5(오른쪽 R·G·B).
 *   띠가 인쇄 띠 링(D, PETG 권장·PLA 가능) 안에 밀봉돼 있어 100 % 로 오래 켜면 과열(PLA 는 60 ℃ 근처부터 연화) → 밝기 상한 POPKUN_MAX = 150(약 60 %),
 *   0 이 아닌 최소 듀티 약 5 % (v0.11 과 동일하게 유지. 옵토 모듈은 없어졌지만 짧은 펄스 유실 방지 겸 값 호환).
 *
 * 핀맵: kicad2/gen/model2.py 머리말 (r0.3), kicad4m/gen/model4m.py (rev.4 main pcb: 같은 배정 + GP22~29 LED 버스). check_pins_r4.py 가 기판 파일과 대조. 업로드: 스위치를 업데이트 칸(1)에 두면 RPI-RP2 드라이브가 뜸 → .uf2 복사 → 스위치를 2/3 으로 (자동 리셋, README).
 * RP2040 핀 기능 주의: GP20/21 은 하드웨어 UART1 (arduino-pico Serial2), GP18/19 는 하드웨어 I2C1 (Wire1). 기판 배선은 기획 그대로, 주변장치 번호만 다르다.
 */

#include <Arduino.h>
#include <Wire.h>
#include <math.h>
#include "hid2.h"      // HID 게임패드 + 램프 출력 (Adafruit TinyUSB)
#include "pca9685.h"    // 출력 PWM ×2 (I2C1)
#include "acio2.h"      // 상판 LED 유닛 (ACIO, UART1)
#include "ledbus.h"     // rev.4 main pcb 의 LED 버스 (GP22~29 → extend pcb: RGB 버튼 9 + 띠 7). r0.3 에서는 빈 핀이라 무해

// ---------------------------------------------------------------- 빌드 옵션
#define FW_VERSION            0x0B  // 로직 = popn_bridge v0.11
#define TS2PPM_FW_REV        6
                                    //   5: 원판 IO 모드 삭제 → 다시 rev 3 의 키보드 모드 + 상판 LED 가 버튼 자리·무작위 색으로 반응,
                                    //   6: rev.4 main pcb — LED 버스 (ledbus.h), HID 출력 값 39 → 51, 둘째 PCA9685 가 없으면 rev4-main 으로 판별, UPD 칸에서 부트로더로)
#define TS2PPM_FW_BUILD      "1214a"   // shown in the serial banner
// 대상 기판: r0.3 (kicad2/gen/model2.py) 과 rev.4 main pcb (kicad4m/gen/model4m.py). 부팅 때 둘째 PCA9685 (0x41) 가 대답하면 r0.3, 없으면 rev4-main (g_board_r4)
#define UPD_HOLD_POLLS        10    // 3단 스위치가 UPD 칸(GP14 · GP15 둘 다 LOW)으로 이만큼 연속(× MODE_POLL_MS = 0.5 s) 읽히면 출력을 다 끄고 부트로더로
#define LB_BOOT_BLANK_MS      300   // 부팅 직후 LED 버스에 끄는 프레임만 보내는 시간
#define LB_MODE_BLANK_MS      50    // 모드 전환 때 LED 버스에 끄는 프레임을 보내는 시간 (3 프레임)
#ifndef USE_INTERNAL_PULLUP
#define USE_INTERNAL_PULLUP   1     // 1: 내부 풀업도 켬 (기판 4.7k→3.3V 풀업과 병렬, 영향 없음). 0 으로 꺼도 됨
#endif
#ifndef ENABLE_ACIO_TOP
#define ENABLE_ACIO_TOP       1     // 1: 원판 상판 LED 유닛을 UART1 로 ACIO 구동. 유닛이 없어도 무해 (60 s 쉬고 약 51 s 동안 TX 로 바이트가 나갈 뿐)
#endif
#define DEBUG_SERIAL          1     // 1: Serial(CDC) 로 상태 로그 (ACIO 초기화 결과, PCA9685 상태, 모드 스위치)
#ifndef POPKUN_RGB
#define POPKUN_RGB            1     // 1: 팝군 빛 띠 RGB PWM 6채널 출력 (Red/Blue Pop-Kun R/G/B 그대로)
#endif
#ifndef POPKUN_MAX
#define POPKUN_MAX            150   // 띠 밝기 상한 (0~255, 감마 적용 후 PWM 최대값). 약 60 % (최대 5.4 W/개 → 약 3.2 W)
#endif
#define POPKUN_MIN_PWM        13    // 0 이 아닌 최소 PWM (약 5 % 듀티). v0.11 과 동일 (리액티브 유휴 밝기의 바닥값이기도 함)

#define HID_OUT_TIMEOUT_MS    2000  // HID 램프 출력이 이만큼 없으면 리액티브 (spice2x 킵얼라이브 약 495 ms 의 4배)
#define SCAN_PERIOD_US        250   // 입력 샘플링 주기 (4 kHz)
#define RELEASE_STABLE_MS     5     // 떼는 쪽 디바운스 (누르는 쪽은 즉시)
#define COIN_STABLE_MS        20    // 코인 스위치 디바운스
#define COUNTER_PULSE_MS      50    // 코인 카운터 펄스 ON/OFF 폭
#define MODE_POLL_MS          50    // 3단 모드 스위치 읽는 주기. 2회 연속 같은 값이면 확정 (슬라이드 접점 채터링 무시)
#define LED_BLINK_FAST_MS     125   // 상태 LED 4 Hz 반주기 (USB 미구성 / PCA9685 무응답)
#define LED_BLINK_SLOW_MS     500   // 상태 LED 1 Hz 반주기 (상판 LED 유닛 미응답)
#define TOP_RAIL_STEP_MS      30    // HID 모드 상판 LED 레일: 한 칸 밀리는 간격의 기본값 (1번 → 32번 약 1 s). 실행 중엔 COM 의 r 명령으로 바꾼다
#define TOP_HOLD_MS           150   // 키보드 모드 상판 LED: 버튼을 뗀 뒤에도 그 자리를 이만큼 더 켜 둔다 (짧게 친 것도 보이게)
#define TOP_HUES              12    // 키보드 모드 상판 LED: 무작위로 고르는 색상 수 (색상환 12등분, 직전 색은 다시 안 뽑음)
#ifndef TOP_LED_MIRROR
#define TOP_LED_MIRROR        0     // 1: 버튼 1 이 Top LED 32 쪽 (유닛의 LED 번호가 버튼과 반대 방향으로 붙어 있을 때)
#endif

// 키보드 모드 키 (HID 사용 코드). 1~9 = 기체 배치 그대로 아래 줄 Z X C V B / 윗줄 S D F G
static const uint8_t KEY_PB[9]   = {0x1D /*Z*/, 0x16 /*S*/, 0x1B /*X*/, 0x07 /*D*/, 0x06 /*C*/, 0x09 /*F*/, 0x19 /*V*/, 0x0A /*G*/, 0x05 /*B*/};
static const uint8_t KEY_TEST    = 0x3A;   // F1
static const uint8_t KEY_SERVICE = 0x3B;   // F2
static const uint8_t KEY_COIN    = 0x3C;   // F3
static const uint8_t KEY_JOYL    = 0x14;   // Q (빨강 팝군)
static const uint8_t KEY_JOYR    = 0x17;   // T (파랑 팝군)

// ---------------------------------------------------------------- 핀맵 (기판 r0.3 · rev.4 main pcb 공통, kicad2/gen/model2.py 머리말)
// 캐비닛 입력 GP0~11, GP16/17 (액티브 LOW, 기판 1k 직렬 + 4.7k 풀업 + 100n + BZT52C3V6 제너). 한 번의 gpio_get_all() 로 전부 읽는다
static const uint8_t PIN_PB_SW[9]    = {0, 1, 2, 3, 4, 5, 6, 7, 8};
static const uint8_t PIN_TEST        = 9;
static const uint8_t PIN_SERVICE     = 10;
static const uint8_t PIN_COIN_SW     = 11;
// 상태 LED (RGB 공통 애노드, +3V3, 100Ω): 캐소드를 LOW 로 끌면 켜짐. 빨강은 NE555(업데이트 칸) 가 맡아 GPIO 없음
static const uint8_t PIN_LED_G       = 12;                // 초록 = HID 모드. 액티브 LOW
static const uint8_t PIN_LED_B       = 13;                // 파랑 = 키보드 모드. 액티브 LOW
// 3단 모드 스위치 (공통 +3V3, 기판 10k 풀다운 → 내부 풀 없이 INPUT). 선택된 칸만 HIGH. 업데이트 칸은 둘 다 LOW 지만 그땐 펌웨어가 돌지 않음
static const uint8_t PIN_SW_HID      = 14;                // HIGH = HID 칸 (로그용. 모드 판정엔 안 씀)
static const uint8_t PIN_SW_KBD      = 15;                // HIGH = 키보드 칸 → 키보드 모드. 아니면 HID 모드
static const uint8_t PIN_JOYL        = 16;
static const uint8_t PIN_JOYR        = 17;
static const uint8_t PIN_I2C_SDA     = 18;                // I2C1 (Wire1), 400 kHz
static const uint8_t PIN_I2C_SCL     = 19;
static const uint8_t PIN_ACIO_TX     = 20;                // UART1 (Serial2) 57600. r0.3: MAX3232(RS-232 레벨) 를 거쳐 유닛으로 (r0.2 까지의 74LVC1T45 TTL 직결 대신). 핀은 그대로
static const uint8_t PIN_ACIO_RX     = 21;
// GP22~29: rev.4 main pcb 의 LED 버스 데이터 LD0~LD7 (PIO, ledbus.h 의 LB_PIN_BASE). r0.3 에서는 미연결 — 같은 신호가 허공에 나갈 뿐이다.
//   LED 버스의 EN 선은 GPIO 가 아니다 (USB 5 V 가 저항을 거쳐 그대로 나감). check_pins_r4.py 가 이 표를 기판 파일과 대조한다
static const uint8_t PIN_LED_BUS0    = LB_PIN_BASE;       // 22

// PCA9685 채널 (로우사이드 MOSFET 게이트, 액티브 HIGH)
static const uint8_t PCA_ADDR[2]     = {0x40, 0x41};
#define PCA_LAMP      0           // #1 램프 1~9  (채널은 아래 CH_PB_LAMP — 기판 물리 순서)
#define PCA_WOOFER    0           // #1 우퍼 R/G/B (CH_WOOFER)
#define PCA_COUNTER   0           // #1 ch12   : 코인 카운터
#define PCA_BLOCKER   0           // #1 ch13   : 블로커 채널 (이 기체엔 솔레노이드 없음 → SW_L(Red Pop-Kun) 램프, M11-1)
#define PCA_COIN_LAMP 0           // #1 ch14   : 코인 램프 채널 (원판 코인 램프는 12V 상시라 미사용 → SW_R(Blue Pop-Kun) 램프)
#define PCA_POPKUN    1           // #2 ch0~2 왼쪽 R/G/B, ch3~5 오른쪽 R/G/B (팝군 띠)
// 기판(r0.1~r0.3 동일)은 배선 교차를 없애려고 #1 채널을 물리 순서로 배정했다 (kicad2/gen/model2.py _PCA1_CH):
//   LAMP1~4 = ch8~11, LAMP5~9 = ch7~3, WOOFER R/G/B = ch2/1/0. 기판을 바꾸면 model2.py 와 같이 고칠 것.
static const uint8_t CH_PB_LAMP[9]   = {8, 9, 10, 11, 7, 6, 5, 4, 3};
static const uint8_t CH_WOOFER[3]    = {2, 1, 0};
static const uint8_t CH_COIN_COUNTER = 12;
static const uint8_t CH_COIN_BLOCKER = 13;
static const uint8_t CH_COIN_LAMP    = 14;
static const uint8_t CH_POPKUN[6]    = {0, 1, 2, 3, 4, 5};

// HID 게임패드 버튼 번호: 1~9 팝픈, 10 TEST, 11 SERVICE, 12 COIN, 13 JOYL, 14 JOYR, 15~16 미사용 (r0.2 까지의 예비 입력. 리포트 구조는 그대로 16 버튼)
// HID 출력: lamps bit0~8 "Button n", bit9 Coin Blocker, bit10 Coin Counter, bit11 Coin Lamp; btn_rgb "Button n R/G/B"; top_bits "Top LED n"; woofer/top RGB

// ---------------------------------------------------------------- 디바운스
struct Debounced {
    bool     state = false;
    uint32_t last_change_ms = 0;
    void update(bool raw, uint32_t now) {
        if (raw && !state) { state = true; last_change_ms = now; }
        else if (!raw && state) { if (now - last_change_ms >= RELEASE_STABLE_MS) { state = false; last_change_ms = now; } }
        else if (raw && state) last_change_ms = now;
    }
};

// ---------------------------------------------------------------- 상태
static Pca9685Bus Pca;
static Debounced g_btn[9], g_test, g_service, g_joyl, g_joyr;
static bool      g_coin_raw_last = false, g_coin_stable = false;
static uint32_t  g_coin_raw_since = 0;
static bool      g_counter_last = false, g_counter_on = false, g_coin_last = false;
static uint8_t   g_counter_pending = 0;
static uint32_t  g_counter_phase_ms = 0;
static uint8_t   g_gamma[256];   // 감마 2.2 × POPKUN_MAX, 0 이 아니면 최소 POPKUN_MIN_PWM (LED 밝기가 눈에 고르게, 짧은 펄스 유실 방지)
static bool      g_kb_mode = false;              // true = 키보드 모드 (3단 스위치 GP15 HIGH)
static uint32_t  g_fb_start = 0;                 // 모드 전환 알림(버튼 램프 깜빡임) 시작 시각
static bool      g_fb_active = false;
// 3단 모드 스위치 폴링 (50 ms 주기, 2회 연속 같으면 확정)
static uint32_t  g_sw_poll_ms = 0;
static bool      g_sw_kbd_raw = false;           // 마지막으로 읽은 GP15
static uint8_t   g_sw_kbd_cnt = 0;               // 같은 값이 연속으로 읽힌 횟수 (2 에서 멈춤)
static uint8_t   g_upd_cnt = 0;                  // UPD 칸으로 연속 읽힌 횟수
static bool      g_board_r4 = false;             // true = rev.4 main pcb (둘째 PCA9685 없음 → 아날로그 팝군 띠 출력 없음), false = r0.3
// LED 버스 (rev 6)
static uint32_t  g_lb_mode_ms = 0;               // 마지막 모드 전환 시각 (그 뒤 LB_MODE_BLANK_MS 동안 끄는 프레임)
static bool      g_lb_mode_blank = false;
static uint8_t   g_lb_fb = 0;                    // 모드 전환 알림: 0 없음, 1 꺼진 구간, 2 켜진 구간
static uint8_t   g_lb_test = LB_TEST_NONE;       // COM 명령 lt 로 거는 시험 무늬 (저장 안 됨)
bool core1_separate_stack = true;                // 코어 1 (LED 버스 그리기) 에 스택 8 kB 를 따로 — 코어 0 의 스택을 반으로 나누지 않는다

static void dbg_acio();
static void dbg(const char *s) {
#if DEBUG_SERIAL
    if (Serial.dtr()) Serial.println(s);
#endif
}

// 진단 한 줄: 유닛에서 받은 바이트 수 + 마지막으로 실패한 단계 (AcioHost::State: 4 SOF = 0xAA 에코 없음, 6 ASSIGN, 7 VERSION, 8 STARTUP, 9 READY 중 끊김)
static void dbg_acio() {
#if DEBUG_SERIAL && ENABLE_ACIO_TOP
    if (!Serial.dtr()) return;
    Serial.print("ACIO diag: rx bytes "); Serial.print(Acio.rxCount()); Serial.print(", last fail at state "); Serial.println(Acio.lastFailState());
    AcioHost::SelfTest t = Acio.selfTest();   // 재시도 대기(IDLE) 중일 때만 돈다. 약 20 ms 블로킹 (터미널이 붙어 있을 때만)
    if (t.ran) {
        Serial.print("ACIO selftest: GP21 idle="); Serial.print(t.rx_idle);
        Serial.print(", internal loopback "); Serial.print(t.internal); Serial.print("/4, external "); Serial.print(t.external);
        Serial.print("/4, GP21 during break="); Serial.println(t.rx_break);
    }
#endif
}

// ---------------------------------------------------------------- 입력
static void scan_inputs() {
    uint32_t now = millis();
    uint32_t g = gpio_get_all();                       // GP0~17 한 번에 (액티브 LOW)
    #define IN_ACTIVE(pin) (((g >> (pin)) & 1u) == 0)
    for (uint8_t i = 0; i < 9; i++) g_btn[i].update(IN_ACTIVE(PIN_PB_SW[i]), now);
    g_test.update(IN_ACTIVE(PIN_TEST), now);
    g_service.update(IN_ACTIVE(PIN_SERVICE), now);
    g_joyl.update(IN_ACTIVE(PIN_JOYL), now);
    g_joyr.update(IN_ACTIVE(PIN_JOYR), now);

    // 코인: 20 ms 안정
    bool coin_raw = IN_ACTIVE(PIN_COIN_SW);
    #undef IN_ACTIVE
    if (coin_raw != g_coin_raw_last) { g_coin_raw_last = coin_raw; g_coin_raw_since = now; }
    if (coin_raw != g_coin_stable && (now - g_coin_raw_since) >= COIN_STABLE_MS) g_coin_stable = coin_raw;
}

// ---------------------------------------------------------------- 모드 (3단 슬라이드 스위치 GP14/GP15)
// 동작 중 전환: HID 디스크립터는 둘 다 항상 열거돼 있으므로 플래그만 바꾸면 update_hid()/apply_outputs() 가 다음 스캔부터 새 모드로 동작한다
// (쓰지 않는 쪽 인터페이스는 아무것도 안 누른 상태를 보냄). 저장은 없음 — 켜질 때마다 스위치를 읽는다
static void set_mode(bool kb) {
    g_kb_mode = kb;
    g_fb_start = millis(); g_fb_active = true;
    g_lb_mode_ms = g_fb_start; g_lb_mode_blank = true;     // LED 버스: 먼저 전 채널을 끄고 새 모드의 그림으로
    dbg(kb ? "mode: keyboard" : "mode: HID");
}

// 스위치가 UPD 칸에 있다: 켜져 있는 것을 전부 끄고 부트로더(RPI-RP2 드라이브)로 넘어간다. 돌아오지 않는다.
//   하드웨어는 UPD 칸에서 BOOTSEL(QSPI_SS)만 잡고 있고 리셋은 UPD 칸을 "떠날 때" 건다 → 들어가는 것은 펌웨어 몫.
//   끄고 가는 까닭: 부트로더에 있는 동안에도 USB 5 V 는 살아 있어서 LED 버스의 EN 이 높고 extend 의 12 V 가 서 있다. WS281x 는 데이터가 끊기면
//   마지막 색으로 굳으므로 끄는 프레임을 보내고 간다. PCA9685 (램프 · 우퍼) 와 상판 유닛도 마지막 상태로 남으므로 같이 끈다.
static void enter_bootloader() {
    dbg("mode switch: UPD -> outputs off, bootloader");
    for (uint8_t chip = 0; chip < 2; chip++) for (uint8_t ch = 0; ch < 16; ch++) Pca.set(chip, ch, 0);
    LedBus.shutdown(0);                              // 끄는 프레임으로 바꾸라고만 해 두고
#if ENABLE_ACIO_TOP
    Acio.setRawMode(false);
    Acio.setTopLed(0, 0, 0, 0);
#endif
    uint32_t t0 = millis();
    while (millis() - t0 < 150) {                    // PCA9685 두 칩 (약 4 ms) · 상판 유닛 프레임 (20 ms 간격) 이 나갈 시간
        Pca.update();
#if ENABLE_ACIO_TOP
        Acio.poll();
#endif
        delay(1);
    }
    LedBus.shutdown(200);                            // 끄는 프레임이 끝까지 나간 것을 확인하고
    rp2040.rebootToBootloader();
}

static inline bool read_sw_kbd() { return digitalRead(PIN_SW_KBD) == HIGH; }   // GP15 HIGH = 키보드 칸. 아니면(HID 칸) HID 모드

// 50 ms 마다 GP15 를 읽어 2회 연속 같은 값이고 현재 모드와 다르면 전환
static void poll_mode_switch() {
    uint32_t now = millis();
    if (now - g_sw_poll_ms < MODE_POLL_MS) return;
    g_sw_poll_ms = now;
    // UPD 칸: 두 핀이 다 LOW (HID 칸 ↔ KBD 칸 사이를 지나는 순간에도 잠깐 그렇게 읽히므로 0.5 s 이어져야 인정). 그동안 모드는 바꾸지 않는다
    if (digitalRead(PIN_SW_HID) == LOW && digitalRead(PIN_SW_KBD) == LOW) {
        if (++g_upd_cnt >= UPD_HOLD_POLLS) enter_bootloader();
        return;
    }
    g_upd_cnt = 0;
    bool kbd = read_sw_kbd();
    if (kbd != g_sw_kbd_raw) { g_sw_kbd_raw = kbd; g_sw_kbd_cnt = 1; return; }
    if (g_sw_kbd_cnt < 2) g_sw_kbd_cnt++;
    if (g_sw_kbd_cnt >= 2 && kbd != g_kb_mode) set_mode(kbd);
}

// ---------------------------------------------------------------- HID 입력 (출력 리포트 수신은 loop 맨 앞 PopnHID.poll() 이 함)
// HID 모드: 게임패드 버튼 / 키보드 모드: 키보드 키. 쓰지 않는 쪽은 아무것도 안 누른 상태를 보낸다(전환 순간 눌린 키가 남지 않게)
static void update_hid() {
    uint16_t b = 0;
    uint8_t keys[16]; uint8_t nk = 0;
    if (!g_kb_mode) {
        for (uint8_t i = 0; i < 9; i++) if (g_btn[i].state) b |= (1u << i);
        if (g_test.state)    b |= 1u << 9;
        if (g_service.state) b |= 1u << 10;
        if (g_coin_stable)   b |= 1u << 11;
        if (g_joyl.state)    b |= 1u << 12;
        if (g_joyr.state)    b |= 1u << 13;
    } else {
        for (uint8_t i = 0; i < 9; i++) if (g_btn[i].state) keys[nk++] = KEY_PB[i];
        if (g_test.state)    keys[nk++] = KEY_TEST;
        if (g_service.state) keys[nk++] = KEY_SERVICE;
        if (g_coin_stable) keys[nk++] = KEY_COIN;
        if (g_joyl.state)  keys[nk++] = KEY_JOYL;
        if (g_joyr.state)  keys[nk++] = KEY_JOYR;
    }
    PopnHID.sendButtons(b);
    PopnHID.sendKeys(keys, nk);
}

// ---------------------------------------------------------------- 출력 (PCA9685 에 기록만. 실제 I2C 전송은 Pca.update())
static inline uint8_t max3(uint8_t a, uint8_t b, uint8_t c) { uint8_t m = a > b ? a : b; return m > c ? m : c; }
static inline void out_bit(uint8_t chip, uint8_t ch, bool on) { Pca.set(chip, ch, on ? 255 : 0); }
// old button lamps (M4). Kept dark when the button light goes to the extend board only (lg btn=2): a loose old-lamp harness then carries nothing
static inline void lamp_bit(uint8_t i, bool on) { out_bit(PCA_LAMP, CH_PB_LAMP[i], on && LedBus.btnOut() != LB_BTN_EXT); }

// ---- 키보드 모드 상판 LED: 누른 버튼 자리 + 누를 때마다 무작위 색
// 유닛 프로토콜(acio2.h, 참고자료/re/hdxs_protocol.md): set_pattern 한 프레임 = LED 32개 on/off 비트 + RGB 한 벌(7비트). 자리마다 다른 색은 못 낸다.
//   → 켜진 자리는 전부 '가장 최근에 눌린 버튼이 뽑은 색'. 색은 색상환 TOP_HUES 등분 중 직전과 다른 것을 무작위로 (R+G+B 합 = 255 로 일정 → 전류도 일정,
//   rev 3 의 흰색 127×3 보다 적다. 유닛 5 V 가 USB 에서만 올 때를 생각해 한 채널 100 % 분량으로 묶어 둠).
// 버튼 i(0~8)의 자리: 32칸에 9개를 고르게 — 시작 칸 = i×3.5 내림 (0,3,7,10,14,17,21,24,28), 폭 4칸 (이웃과 0~1칸 겹침)
static inline uint32_t top_seg(uint8_t i) {
    uint8_t s = (uint8_t)((i * 7) / 2);
#if TOP_LED_MIRROR
    s = (uint8_t)(28 - s);
#endif
    return 0xFul << s;
}

static void top_reactive(uint32_t now, uint32_t &bits, uint8_t &r, uint8_t &g, uint8_t &b) {
    static bool     prev[9], lit[9];
    static uint32_t held_ms[9];               // 마지막으로 눌려 있던 시각 (뗀 뒤 TOP_HOLD_MS 동안 더 켬)
    static uint32_t rnd = 0x9E3779B9u;        // LCG 상태. 누르는 순간의 micros() 를 섞는다 (사람 손 타이밍이 난수원)
    static uint8_t  hue = 0, rgb[3] = {255, 0, 0};
    bits = 0;
    for (uint8_t i = 0; i < 9; i++) {
        bool s = g_btn[i].state;
        if (s && !prev[i]) {                  // 새로 눌림 → 새 색 (디바운스된 상태의 상승 에지라 한 번 누르면 한 번)
            rnd = rnd * 1664525u + 1013904223u + micros();
            hue = (uint8_t)((hue + 1 + (rnd >> 24) % (TOP_HUES - 1)) % TOP_HUES);   // 직전 색 빼고 고름
            uint16_t pos = (uint16_t)hue * 765u / TOP_HUES;                        // 색상환 0~764: 0 빨강 → 255 초록 → 510 파랑 → 765 빨강
            uint8_t seg = (uint8_t)(pos / 255), x = (uint8_t)(pos % 255);
            rgb[0] = rgb[1] = rgb[2] = 0;
            rgb[seg] = (uint8_t)(255 - x); rgb[(seg + 1) % 3] = x;
        }
        prev[i] = s;
        if (s) { lit[i] = true; held_ms[i] = now; }
        else if (lit[i] && (now - held_ms[i]) >= TOP_HOLD_MS) lit[i] = false;
        if (lit[i]) bits |= top_seg(i);
    }
    r = bits ? rgb[0] : 0; g = bits ? rgb[1] : 0; b = bits ? rgb[2] : 0;
}

// HID 모드에서 게임이 색만 줄 때의 상판 LED — "레일" (build 1115l 에서 실기로 확정된 명령 뜻대로 고침).
//   2026 판 게임은 spice2x 를 통해 "Top LED R/G/B" 색 하나만 주고 "Top LED 1~32" 칸 비트는 늘 0 이다.
//   펌웨어가 32칸의 색 기록(g_rail, 칸마다 7색)을 들고, g_rail_cfg.step ms 마다 전체를 한 칸씩 32번 쪽으로 밀고 1번 칸에 지금 받은 색을
//   가장 가까운 7색으로 바꿔 넣는다 (채널이 최대값의 절반을 넘으면 켬, 최대값이 16 미만이면 꺼진 칸). 색이 0 이면 꺼진 칸이 들어간다.
// 칸마다 다른 색을 내는 법 — set_rgb_mask, 11-15 팝픈 PC 에서 x 명령으로 한 단계씩 눈으로 확인 (참고자료/re/hdxs_protocol.md "set_rgb_mask 실기 확정"):
//   raw[0] = 0x40 | flag<<3 | ch, raw[3..6] = 칸 비트. ch 는 비트마스크가 아니라 성분 번호: 0 = 빨강, 1 = 초록, 2 = 파랑 (4 · 7 은 무시된다).
//   flag 1 = 그 성분을 칸 비트에 적힌 칸에서만 켜고 나머지 칸에서는 끈다 (덮어쓰기). flag 0 은 눈에 띄는 변화가 없다.
//   마스크는 유닛에 남는다 — set_pattern 을 다시 보내도 안 풀리고 유닛 전원을 꺼야 풀린다. 보이는 색 = set_pattern 의 RGB 중 그 칸에 허용된 성분.
//   1번 칸(raw[3] bit7)은 앞에서 볼 때 왼쪽 끝.
//   → mode 1: 레일을 시작할 때(그리고 유닛이 다시 초기화된 뒤) set_pattern 흰색(밝기 bri) 32칸을 한 번 보내고, 밀 때마다 마스크 3개(빨·초·파)만 보낸다.
//     프레임은 유닛 회신이 오는 대로 이어 보낸다(AcioHost 원시 큐). 큐가 빈 뒤에만 새로 그리므로 유닛이 step 보다 느리면 그리는 주기만 길어진다.
//   → 마스크가 남으므로, 레일을 안 쓰게 되면(키보드 모드 · 게임 꺼짐 · 게임이 칸 비트를 직접 줌) 세 성분을 32칸 전부 허용으로 되돌린다 (rail_unmask).
//     안 그러면 그 뒤의 set_pattern(키보드 모드의 버튼 반응 등)이 옛 마스크에 가려진다. 부팅 뒤 · 유닛 재초기화 뒤에도 한 번 되돌린다.
//   mode 0: set_pattern 하나 — 켜진 칸 전부가 한 색(가장 최근 칸의 색, 7색으로 줄이기 전의 원래 색). 비교·비상용.
#define TAPE_CH_TITLE   3            // game pin of the title strip (44 LEDs)
#define TAPE_FRESH_MS   500u         // per-LED data older than this is ignored
struct RailCfg { uint8_t mode, bri; uint16_t step; };
static RailCfg  g_rail_cfg = {1, 127, TOP_RAIL_STEP_MS};
static uint8_t  g_rail[32];                          // 칸마다 7색: bit2 R · bit1 G · bit0 B, 0 = 꺼진 칸. [0] = 1번 칸 (가장 최근)
static uint8_t  g_rail_rgb[3] = {0, 0, 0};           // mode 0 용: 가장 최근에 들어온(꺼지지 않은) 원래 색
static uint32_t g_rail_last = 0;                     // 마지막으로 민 시각
static bool     g_rail_run = false, g_rail_dirty = false, g_rail_pat_sent = false;
static bool     g_unmask_queued = false;             // rail_unmask: 되돌리는 마스크 3개를 큐에 넣었는가
static bool     g_mask_clean = false;                // 유닛의 마스크가 "세 성분 32칸 전부 허용"인 것을 우리가 아는가 (부팅 · 재초기화 뒤엔 모름)

static uint32_t rail_dir(uint32_t cells) {           // 칸 비트(bit0 = 1번 칸) → Top LED 비트(bit n-1 = Top LED n)
#if TOP_LED_MIRROR
    uint32_t v = 0;
    for (uint8_t i = 0; i < 32; i++) if (cells & (1u << i)) v |= 1u << (31 - i);
    return v;
#else
    return cells;
#endif
}
static uint8_t rail_q(uint8_t r, uint8_t g, uint8_t b) {   // 색 → 7색 (bit2 R · bit1 G · bit0 B), 0 = 꺼진 칸
    uint8_t m = max3(r, g, b);
    if (m < 16) return 0;
    return (uint8_t)(((2u * r > m) ? 4 : 0) | ((2u * g > m) ? 2 : 0) | ((2u * b > m) ? 1 : 0));
}
#if ENABLE_ACIO_TOP
static void rail_raw(uint8_t b0, uint8_t b1, uint8_t b2, uint32_t cells) {
    uint32_t leds = rail_dir(cells), hi = 0;         // hi 의 bit31 = Top LED 1 (AcioHost::sendLedFrame 과 같은 배치)
    for (uint8_t i = 0; i < 32; i++) if (leds & (1u << i)) hi |= 1u << (31 - i);
    uint8_t raw[10] = {b0, b1, b2, (uint8_t)(hi >> 24), (uint8_t)(hi >> 16), (uint8_t)(hi >> 8), (uint8_t)hi, 0, 0, 0};
    Acio.rawQueue(raw);
}
static void rail_masks(uint32_t pr, uint32_t pg, uint32_t pb) {   // set_rgb_mask ×3: flag 1(덮어쓰기), 성분 번호 0 빨 · 1 초 · 2 파
    rail_raw(0x48 | 0, 0, 0, pr);
    rail_raw(0x48 | 1, 0, 0, pg);
    rail_raw(0x48 | 2, 0, 0, pb);
}
// 레일을 안 쓰는 동안 매 스캔 부른다: 마스크가 깨끗하지 않으면 전부 허용으로 되돌리고(원시 큐 3 프레임), 다 나가면 평소 경로로 돌아온다
static void rail_unmask() {
    if (g_mask_clean || !Acio.ready()) { if (!Acio.ready()) return; Acio.setRawMode(false); return; }
    if (!Acio.rawMode()) Acio.setRawMode(true);                       // (레일에서 넘어온 경우엔 이미 원시 모드 — 큐에 남은 것부터 나간다)
    if (!g_unmask_queued) { if (Acio.rawFree() == ACIO_RAWQ_SIZE) { rail_masks(0xFFFFFFFFu, 0xFFFFFFFFu, 0xFFFFFFFFu); g_unmask_queued = true; } return; }
    if (Acio.rawFree() == ACIO_RAWQ_SIZE && Acio.rawIdle()) {         // 셋 다 나가고 마지막 회신까지 받음(또는 포기)
        g_unmask_queued = false; g_mask_clean = true;
        Acio.setRawMode(false);                                       // 평소 패턴을 바로 다시 보낸다
    }
}
#endif
static void rail_stop() {                            // 레일을 안 쓰는 상태: 기록을 비운다 (마스크 되돌리기는 rail_unmask 가)
    if (!g_rail_run) return;
    g_rail_run = false; g_rail_dirty = false; g_rail_pat_sent = false;
    memset(g_rail, 0, sizeof(g_rail));
    g_rail_rgb[0] = g_rail_rgb[1] = g_rail_rgb[2] = 0;
}
static void top_rail(uint32_t now, uint32_t &bits, uint8_t &r, uint8_t &g, uint8_t &b) {
    uint16_t step = g_rail_cfg.step;
    if (!g_rail_run) { g_rail_run = true; g_rail_last = now - step; }
    uint8_t q = rail_q(r, g, b), n = 0;
    if (q) { g_rail_rgb[0] = r; g_rail_rgb[1] = g; g_rail_rgb[2] = b; }
    uint8_t tn = (PopnHID.tapeAge(TAPE_CH_TITLE) < TAPE_FRESH_MS) ? PopnHID.tapeCount(TAPE_CH_TITLE) : 0;
    if (tn) {                                                                   // the game's own title-strip picture: tn LEDs -> 32 cells, 7 colours each
        const uint8_t (*tp)[3] = PopnHID.tapePx(TAPE_CH_TITLE);
        for (uint8_t i = 0; i < 32; i++) {
            const uint8_t *e = tp[(uint16_t)(LedBus.topFlip() ? 31 - i : i) * tn / 32u];   // topflip: the picture left-right flipped (lg topflip=1)
            uint8_t v = rail_q(e[0], e[1], e[2]);
            if (v != g_rail[i]) { g_rail[i] = v; g_rail_dirty = true; }
        }
        g_rail_last = now;
    } else
    while ((uint32_t)(now - g_rail_last) >= step && n < 32) {                  // 밀기: 밀린 만큼 (같은 색이 여러 칸 들어간다)
        g_rail_last += step; n++;
        memmove(&g_rail[1], &g_rail[0], 31);
        g_rail[0] = q;
        g_rail_dirty = true;
    }
    if (n == 32) g_rail_last = now;
    uint32_t pr = 0, pg = 0, pb = 0;                                            // 성분별 칸 비트 (bit0 = 1번 칸)
    for (uint8_t i = 0; i < 32; i++) {
        if (g_rail[i] & 4) pr |= 1u << i;
        if (g_rail[i] & 2) pg |= 1u << i;
        if (g_rail[i] & 1) pb |= 1u << i;
    }
#if ENABLE_ACIO_TOP
    if (g_rail_cfg.mode == 1 && Acio.ready()) {
        Acio.setRawMode(true);
        g_mask_clean = false; g_unmask_queued = false;
        bits = 0; r = g = b = 0;                                                // 평소 경로(setTopLed)는 원시 모드에서 쓰이지 않는다
        if (!g_rail_dirty || Acio.rawFree() < ACIO_RAWQ_SIZE) return;           // 앞에 넣은 프레임이 다 나간 뒤에만 새로 그린다
        g_rail_dirty = false;
        if (!g_rail_pat_sent) {                                                 // set_pattern 흰색 (v, v, v) 32칸 — 시작 때 · 유닛 재초기화 뒤 한 번
            uint8_t v = g_rail_cfg.bri & 0x7F;
            rail_raw((uint8_t)(0x20 | ((v & 0x7C) >> 2)), (uint8_t)(((v & 3) << 6) | ((v & 0x7E) >> 1)), (uint8_t)(((v & 1) << 7) | v), 0xFFFFFFFFu);
            g_rail_pat_sent = true;
        }
        rail_masks(pr, pg, pb);
        return;
    }
#endif
    g_rail_pat_sent = false;                                                    // mode 0 (또는 유닛이 아직 준비 안 됨): 켜진 칸 전부를 한 색으로
#if ENABLE_ACIO_TOP
    rail_unmask();
#endif
    bits = rail_dir(pr | pg | pb);
    r = g_rail_rgb[0]; g = g_rail_rgb[1]; b = g_rail_rgb[2];
}

static void apply_outputs() {
    uint32_t now = millis();
    bool hid_fresh = PopnHID.outputAge() < HID_OUT_TIMEOUT_MS;
    const PopnHidOut &o = PopnHID.out();
    uint32_t top_bits = 0; uint8_t top_r = 0, top_g = 0, top_b = 0;
    bool rail_used = false;
    bool block = false, counter_req = false;

    if (hid_fresh) {
        for (uint8_t i = 0; i < 9; i++) {
            const uint8_t *c = &o.btn_rgb[i * 3];
            uint8_t m = max3(c[0], c[1], c[2]);
            lamp_bit(i, ((o.lamps >> i) & 1) || m >= 128);   // 구세대 "Button n" 또는 Pika "Button n R/G/B"
        }
        for (uint8_t i = 0; i < 3; i++) Pca.set(PCA_WOOFER, CH_WOOFER[i], o.woofer[i]);
        // 팝군(SW_L/SW_R) 램프: Pika "Red/Blue Pop-Kun R/G/B" → 예비 채널 2개 (블로커 채널 = 빨강/왼쪽, 코인 램프 채널 = 파랑/오른쪽)
        bool pk_l = max3(o.popkun[0], o.popkun[1], o.popkun[2]) >= 128;
        bool pk_r = max3(o.popkun[3], o.popkun[4], o.popkun[5]) >= 128;
        out_bit(PCA_COIN_LAMP, CH_COIN_LAMP, ((o.lamps >> 11) & 1) || pk_r);
        block = ((o.lamps >> 9) & 1) || pk_l;
#if POPKUN_RGB
        for (uint8_t i = 0; i < 6; i++) Pca.set(PCA_POPKUN, CH_POPKUN[i], g_gamma[o.popkun[i]]);   // 게임 색 그대로 (상한·최소 듀티는 감마 표에)
#endif
        counter_req = (o.lamps >> 10) & 1;
        top_bits = o.top_bits; top_r = o.top[0]; top_g = o.top[1]; top_b = o.top[2];
        // 색만 오고 칸 비트가 전부 0 일 때: 2026 판 게임(popn.dll)은 libacio 를 쓰지 않아 spice2x 가 "Top LED R/G/B"(HD/Pika 공용)만 채우고
        // "Top LED 1~32"(HD 전용)는 늘 0 으로 둔다 (spice2x games/popn/io.cpp, 11-15 팝픈 PC 에서 확인) — 그대로 보내면 색은 있는데 켜진 칸이 없다.
        // 게임이 보내는 것은 타이틀 띠 LED 44개의 값인데 spice2x 는 그 평균색 하나만 내보낸다 (bi3a_hook.cpp "tape LED output over API not implemented")
        // → 칸별 모양은 받을 길이 없어서 펌웨어가 32칸 색 기록을 밀어 레일을 만든다 (top_rail). 키보드 모드는 아래 top_reactive 가 덮어쓴다.
        if (!g_kb_mode && top_bits == 0) { top_rail(now, top_bits, top_r, top_g, top_b); rail_used = true; }
    } else if (!g_kb_mode) {
        // HID 모드 + 게임 출력 없음: 전부 끔 (상판 LED 도 top_bits 0)
        for (uint8_t i = 0; i < 9; i++) lamp_bit(i, false);
        for (uint8_t i = 0; i < 3; i++) Pca.set(PCA_WOOFER, CH_WOOFER[i], 0);
        out_bit(PCA_COIN_LAMP, CH_COIN_LAMP, false);
#if POPKUN_RGB
        for (uint8_t i = 0; i < 6; i++) Pca.set(PCA_POPKUN, CH_POPKUN[i], 0);
#endif
    } else {
        // 키보드 모드 리액티브: 램프 = 버튼, 팝군 램프(블로커·코인 램프 채널) = 팝군 버튼 (상판 LED 는 아래 top_reactive)
        for (uint8_t i = 0; i < 9; i++) lamp_bit(i, g_btn[i].state);
        for (uint8_t i = 0; i < 3; i++) Pca.set(PCA_WOOFER, CH_WOOFER[i], 0);
        out_bit(PCA_COIN_LAMP, CH_COIN_LAMP, g_joyr.state);   // 리액티브: 팝군 램프 = 팝군 버튼
        block = g_joyl.state;
#if POPKUN_RGB
        // 리액티브: 평소 제 색(왼쪽 빨강, 오른쪽 파랑) 순색으로 은은하게, 누르면 밝게.
        //   순색만 쓴다: 혼합색은 유휴 스케일 50/255 뒤 감마를 거치면 모든 채널이 POPKUN_MIN_PWM 바닥(13)으로 올라가 색 비율이 사라진다
        //   (예: {255,0,40} → R 4→13, B 0.0→13 = 자홍). 순색은 유휴 50 → 감마 4 → 바닥 13(약 5 %), 누르면 255 → POPKUN_MAX.
        static const uint8_t own[6] = {255, 0, 0, 0, 0, 255};
        for (uint8_t i = 0; i < 6; i++) {
            bool on = (i < 3) ? g_joyl.state : g_joyr.state;
            Pca.set(PCA_POPKUN, CH_POPKUN[i], g_gamma[(uint16_t)own[i] * (on ? 255 : 50) / 255]);
        }
#endif
    }
    // 키보드 모드의 상판 LED 는 게임 출력이 있든 없든 버튼을 따라간다 (누른 자리 + 무작위 색). HID 모드는 위에서 정한 게임 값 그대로
    if (g_kb_mode) top_reactive(now, top_bits, top_r, top_g, top_b);

    // 모드 전환 알림: 버튼 램프 9개를 덮어씀. 키보드 = 150 ms 켜짐/꺼짐 3번, HID = 600 ms 한 번 (끝나면 위 값이 다음 스캔부터 다시 적용)
    g_lb_fb = 0;
    if (g_fb_active) {
        uint32_t e = now - g_fb_start;
        if (e >= 900) g_fb_active = false;
        else {
            bool on = g_kb_mode ? ((e / 150) % 2 == 0) : (e < 600);
            for (uint8_t i = 0; i < 9; i++) lamp_bit(i, on);
            g_lb_fb = on ? 2 : 1;                    // RGB 버튼도 같이 흰색으로 깜빡 (LED 버스 D0)
        }
    }

    // 블로커 채널(M11-1): 이 기체엔 솔레노이드가 없어 SW_L(Red Pop-Kun) 램프로 쓴다. 로우사이드 MOSFET, HIGH = 점등
    out_bit(PCA_BLOCKER, CH_COIN_BLOCKER, block);

    // 코인 카운터: 코인 스위치가 눌릴 때마다 펌웨어가 50 ms 펄스 1개 (spice2x 팝픈 라이트에 카운터가 없어 직접 센다). HID "Coin Counter" 비트의 상승 에지도 펄스
    bool count_edge = (g_coin_stable && !g_coin_last) || (counter_req && !g_counter_last);
    if (count_edge) g_counter_pending++;
    g_coin_last = g_coin_stable; g_counter_last = counter_req;
    if (g_counter_pending && !g_counter_on && (now - g_counter_phase_ms) >= COUNTER_PULSE_MS) {
        g_counter_on = true; g_counter_phase_ms = now; out_bit(PCA_COUNTER, CH_COIN_COUNTER, true);
    } else if (g_counter_on && (now - g_counter_phase_ms) >= COUNTER_PULSE_MS) {
        g_counter_on = false; g_counter_phase_ms = now; out_bit(PCA_COUNTER, CH_COIN_COUNTER, false);
        g_counter_pending--;
    }

    if (!rail_used) {                                // 레일을 쓰지 않는 상태(키보드 모드 · 게임 꺼짐 · 게임이 칸 비트를 직접 줌)
        rail_stop();                                 // 기록을 비우고
#if ENABLE_ACIO_TOP
        rail_unmask();                               // 유닛에 남은 마스크를 전부 허용으로 되돌린 뒤 평소 경로로
#endif
    }
#if ENABLE_ACIO_TOP
    Acio.setTopLed(top_bits, top_r, top_g, top_b);   // 기록만, 실제 송신은 Acio.poll()
#endif

    // LED 버스 (rev.4 main pcb → extend pcb): 그리는 것은 코어 1 이고, 여기서는 그릴 때 볼 것만 넘긴다 (바뀌었을 때만 복사).
    //   모드별 동작은 docs/spec-rev4.md 4.1 — HID + 게임 출력 = 게임 값, HID + 출력 없음 = 끔, 키보드 = 펌웨어가 만든 무늬 + 누르면 밝게.
    //   끄는 프레임: 부팅 직후 · 모드 전환 직후 · USB 서스펜드 (PC 절전 · 종료) 동안. 부트로더로 가기 전에는 enter_bootloader() 가 따로 끈다.
    LbInput in;
    memset(&in, 0, sizeof(in));
    if (g_lb_mode_blank && (now - g_lb_mode_ms) >= LB_MODE_BLANK_MS) g_lb_mode_blank = false;
    in.kbd = g_kb_mode ? 1 : 0;
    in.fresh = hid_fresh ? 1 : 0;
    in.blank = (now < LB_BOOT_BLANK_MS || g_lb_mode_blank || PopnHID.suspended()) ? 1 : 0;
    in.fb = g_lb_fb;
    in.test = g_lb_test;
    for (uint8_t i = 0; i < 9; i++) if (g_btn[i].state) in.pressed |= (uint16_t)(1u << i);
    if (g_joyl.state) in.pressed |= 1u << 9;
    if (g_joyr.state) in.pressed |= 1u << 10;
    in.lamps = o.lamps;
    memcpy(in.btn_rgb, o.btn_rgb, sizeof(in.btn_rgb));
    for (uint8_t j = 0; j < 3; j++)  in.src[LB_SRC_TOP - 1][j] = o.top[j];
    for (uint8_t j = 0; j < 12; j++) in.src[LB_SRC_SPEAKERS - 1 + j / 3][j % 3] = o.strip[j];   // Speakers · Monitor · Control Panel · Cabinet (리포트에 이 순서)
    for (uint8_t j = 0; j < 6; j++)  in.src[LB_SRC_PK_RED - 1 + j / 3][j % 3] = o.popkun[j];    // Red · Blue Pop-Kun
    LedBus.setInput(in);
    // per-LED tape data: hand over when a report came in, and once more when a channel goes stale (500 ms without data -> back to the firmware effect)
    static uint32_t tape_seq = 0; static uint8_t tape_live = 0;
    uint8_t live = 0;
    for (uint8_t ch = 1; ch < LB_NCH; ch++) if (PopnHID.tapeAge(ch) < TAPE_FRESH_MS) live |= (uint8_t)(1u << ch);
    uint32_t seq = PopnHID.tapeSeq();
    if (seq != tape_seq || live != tape_live) {
        tape_seq = seq; tape_live = live;
        static LbTape t;
        for (uint8_t ch = 0; ch < LB_NCH; ch++) {
            t.n[ch] = ((live >> ch) & 1) ? PopnHID.tapeCount(ch) : 0;
            if (t.n[ch]) memcpy(t.px[ch], PopnHID.tapePx(ch), sizeof(t.px[ch]));
        }
        LedBus.setTape(t);
    }
}

// ---------------------------------------------------------------- 상태 LED (RGB 공통 애노드, 초록 GP12 / 파랑 GP13, LOW = 켜짐)
// 정상 = 모드 색으로 계속 켜짐. 문제 = 그 색으로 깜빡임: 4 Hz = USB 미구성 또는 PCA9685 무응답 (우선), 1 Hz = 상판 LED 유닛 미응답·초기화 실패.
// millis() 를 반주기로 나눈 홀짝으로 켜고 끄므로 블로킹 없음. 빨강은 하드웨어(NE555) 몫이라 여기서 건드리지 않는다
static void update_status_led() {
    uint32_t now = millis();
    // 둘째 PCA9685 (0x41, 아날로그 팝군 띠) 는 rev.4 main pcb 에 없는 칩이다 → 없다고 고장으로 치지 않는다 (없으면 rev4-main 으로 본다)
    bool fault_fast = !PopnHID.connected() || !Pca.present(0);
    bool fault_slow = false;
#if ENABLE_ACIO_TOP
    fault_slow = !Acio.ready();      // 초기화 전(부팅 2 s)·실패·응답 끊김·재시도 대기 모두 포함
#endif
    uint32_t half = fault_fast ? LED_BLINK_FAST_MS : (fault_slow ? LED_BLINK_SLOW_MS : 0);
    bool on = half ? ((now / half) & 1) == 0 : true;
    digitalWrite(PIN_LED_G, (on && !g_kb_mode) ? LOW : HIGH);
    digitalWrite(PIN_LED_B, (on &&  g_kb_mode) ? LOW : HIGH);
}


// ---------------------------------------------------------------- setup / loop
// ---------------------------------------------------------------- COM 진단 명령 (DEBUG_SERIAL, 터미널이 DTR 을 켜야 답이 보인다)
//   p              상판 유닛 탐색 (글자 하나, 바로 실행)
//   m              칸별 색 2차 시험 + 번갈아 보내기 (글자 하나, 바로 실행)
//   x<16진 20자리>  유닛에 raw 10바이트를 그대로 (cmd 0x0112, base-254 인코딩은 펌웨어가). 회신을 찍고 60 s 동안 평소 LED 프레임을 멈춘다. 빈칸 허용.
//                  예: x3FFFFFFFFFFFFF000000 = set_pattern 흰색 32칸, x490000FF000000000000 = set_rgb_mask flag 1 mask 1 칸 1~8. x 만 보내면 멈춤 해제
//   r<mode> [ms]   레일: mode 0 = 한 색(set_pattern), 1 = 칸별 7색(set_rgb_mask). 뒤에 숫자를 쓰면 한 칸 밀리는 간격 10~500 ms (예: r1 30, r0, r1 50)
//   b<0~127>       레일 mode 1 의 흰색 밝기 (set_pattern 의 R = G = B)
//   ?              지금 설정과 도움말
// x · r · b · ? 는 줄바꿈으로 끝내거나, 보내고 0.3 s 가만히 있으면 실행된다.
// LED 버스 (rev 6) — l 로 시작하는 줄. 길어서 손으로 치는 동안 실행되면 안 되므로 반드시 줄바꿈(Enter)으로 끝낸다 (30 s 가만히 있으면 버림):
//   l                              지금 설정 · 전류 어림
//   l<채널 1~7> src= n= fx= max= ord= gam= col=     채널 설정 (여러 개를 한 줄에). 예: l3 src=1 n=60 fx=1 max=128
//                                  src 0 끔 · 1 Top · 2 Speakers · 3 Monitor · 4 Control Panel · 5 Cabinet · 6 Red Pop-Kun · 7 Blue Pop-Kun · 8 고정색(col=rrggbb)
//                                  n LED 수 1~180, fx 0 단색 · 1 루프 · 2 숨쉬기, max 밝기 상한 0~255, ord 0 GRB(WS2815) · 1 RGB, gam 1 = 감마 2.2
//   l0 max= ord= gam=              버튼 9개 (D0)
//   lg budget= raila= railb= led= ledq= vin= idle= loop= btn=     전체: btn = 버튼 불빛 0 M4 + extend · 1 M4 만 · 2 extend 만 (1202c). 24 V 쪽 예산 mA(100~2600) · 레일 A/B 한계 mA(~3000) · 띠 LED 흰색 전류 µA · 꺼진 전류 µA
//                                  · 입력 전압 19~24 · 키보드 모드 유휴 밝기 0~255 · 루프 시간 ms
//   ls 플래시에 저장   ld 기본값으로 (저장은 ls)   lt<0~3> 시험: 0 끝, 1 전부 끔, 2 채널을 차례로 빨 · 초 · 파, 3 전 채널 흰색 최대 (전류 제한만 걸림)
#if DEBUG_SERIAL
static char     g_cmd[96];
static uint8_t  g_cmd_n = 0;
static uint32_t g_cmd_ms = 0;

static void rail_cfg_print() {
    Serial.print("rail: mode "); Serial.print(g_rail_cfg.mode); Serial.print(g_rail_cfg.mode ? " (rgb mask, 7 colours per cell)" : " (single colour)");
    Serial.print(", step "); Serial.print(g_rail_cfg.step); Serial.print(" ms, bri "); Serial.println(g_rail_cfg.bri);
}
static void cmd_exec() {
    g_cmd[g_cmd_n] = 0;
    char k = g_cmd[0];
    const char *a = &g_cmd[1];
    if (k == 'x') {
#if ENABLE_ACIO_TOP
        uint8_t raw[10], nb = 0; int8_t hi = -1; bool bad = false;
        for (; *a; a++) {
            char ch = *a; int8_t d;
            if (ch == ' ' || ch == ',') continue;
            if (ch >= '0' && ch <= '9') d = (int8_t)(ch - '0');
            else if (ch >= 'a' && ch <= 'f') d = (int8_t)(ch - 'a' + 10);
            else if (ch >= 'A' && ch <= 'F') d = (int8_t)(ch - 'A' + 10);
            else { bad = true; break; }
            if (hi < 0) hi = d;
            else { if (nb < 10) raw[nb] = (uint8_t)((hi << 4) | d); nb++; hi = -1; }
        }
        if (!bad && nb == 0 && hi < 0) { Acio.hold(0); Serial.println("ACIO raw: hold released (normal LED frames resume)"); }
        else if (bad || nb != 10 || hi >= 0) Serial.println("ACIO raw: need exactly 20 hex digits (10 bytes), e.g. x3FFFFFFFFFFFFF000000");
        else Acio.rawSendNow(raw, Serial);
#endif
    } else if (k == 'r') {                           // r<mode> [간격 ms] — 예: r1, r1 30, r0, r1 50
        while (*a == ' ') a++;
        if (*a >= '0' && *a <= '9') { g_rail_cfg.mode = (uint8_t)(*a == '0' ? 0 : 1); a++; }
        uint16_t v = 0; bool any = false;
        for (; *a; a++) { if (*a == ' ') { if (any) break; continue; } if (*a < '0' || *a > '9') break; any = true; if (v < 1000) v = (uint16_t)(v * 10 + (*a - '0')); }
        if (any) g_rail_cfg.step = (uint16_t)(v < 10 ? 10 : v > 500 ? 500 : v);
        g_rail_dirty = true; g_rail_pat_sent = false;
        rail_cfg_print();
    } else if (k == 'b') {
        uint16_t v = 0;
        for (; *a; a++) { if (*a == ' ') continue; if (*a < '0' || *a > '9') break; if (v < 1000) v = (uint16_t)(v * 10 + (*a - '0')); }
        g_rail_cfg.bri = (uint8_t)(v > 127 ? 127 : v);
        g_rail_dirty = true; g_rail_pat_sent = false;
        rail_cfg_print();
    } else if (k == '?') {
        rail_cfg_print();
        Serial.println("cmd: p probe | m rgb test | x<20 hex> raw 10 bytes (x alone = release) | r<mode 0|1> [step ms 10-500] | b<0-127> | ? | l (LED bus, l? for help)");
    } else if (k == 'l') {                           // LED 버스
        while (*a == ' ') a++;
        if (*a == 0) LedBus.print(Serial);
        else if (*a == '?') {
            Serial.println("LED bus: l = show | l<1-7> src=<0-8> n=<1-180> fx=<0-2> max=<0-255> ord=<0 GRB|1 RGB> gam=<0|1> rev=<0|1 strip reversed> col=<rrggbb> kfx=<0-4 keyboard mode> kcol=<rrggbb> | l0 max= ord= gam=");
            Serial.println("  lg budget=<mA at 24 V, 100-2600> raila= railb=<mA, -3000> led=<uA white> ledq=<uA off> vin=<19-24> idle=<0-255> loop=<ms> btn=<0 M4+extend|1 M4 only|2 extend only> topflip=<0|1 top unit: game picture flipped>");
            Serial.println("  ls = save to flash | ld = defaults (not saved) | lt<0-3> test: 0 end, 1 all off, 2 walk channels R/G/B, 3 all white (limited)");
            Serial.println("  src: 0 off 1 Top 2 Speakers 3 Monitor 4 Control Panel 5 Cabinet 6 Red Pop-Kun 7 Blue Pop-Kun 8 fixed | fx: 0 solid 1 loop 2 breathe | kfx: 0 off 1 solid 2 breathe 3 rainbow flow 4 react to buttons");
        } else if (*a == 's' && a[1] == 0) {
            Serial.println(LedBus.save() ? "LED bus: saved to flash" : "LED bus: SAVE FAILED");
        } else if (*a == 'd' && a[1] == 0) {
            LbConfig c; lb_cfg_default(&c); LedBus.setConfig(c);
            Serial.println("LED bus: defaults (not saved - ls to save)"); LedBus.print(Serial);
        } else if (*a == 't' && a[1] >= '0' && a[1] < '0' + LB_TEST_COUNT && a[2] == 0) {
            g_lb_test = (uint8_t)(a[1] - '0');
            Serial.print("LED bus: test mode "); Serial.println(g_lb_test);
        } else {
            LbConfig c; LedBus.getConfig(c);
            int e = lb_cfg_cmd(&c, a);
            if (e == 0) { LedBus.setConfig(c); LedBus.print(Serial); }
            else {
                Serial.print("LED bus: not changed - ");
                Serial.println(e == LB_E_KEY ? "unknown item" : e == LB_E_RANGE ? "value out of range" : e == LB_E_CHAN ? "channel 0 (buttons) has only max / ord / gam" : "syntax (l? for help)");
            }
        }
    }
    g_cmd_n = 0;
}
static void cmd_poll() {
    while (Serial.available()) {
        int c = Serial.read();
        if (g_cmd_n == 0 && (c == 'p' || c == 'm')) {
#if ENABLE_ACIO_TOP
            if (c == 'p') Acio.probe(Serial); else Acio.rgbTest(Serial);
#endif
        } else if (c == '\r' || c == '\n') {
            if (g_cmd_n) cmd_exec();
        } else if (g_cmd_n == 0 && !(c == 'x' || c == 'r' || c == 'b' || c == '?' || c == 'l')) {
            // 명령 글자가 아닌 것은 버린다
        } else if (g_cmd_n < sizeof(g_cmd) - 1) {
            g_cmd[g_cmd_n++] = (char)c; g_cmd_ms = millis();
        }
    }
    if (g_cmd_n && g_cmd[0] == 'l') { if (millis() - g_cmd_ms > 30000) g_cmd_n = 0; }   // LED 버스 줄은 줄바꿈으로만 실행, 오래 멈추면 버림
    else if (g_cmd_n && millis() - g_cmd_ms > 300) cmd_exec();
}
#endif

void setup() {
    uint8_t mode = USE_INTERNAL_PULLUP ? INPUT_PULLUP : INPUT;
    for (uint8_t i = 0; i < 9; i++) pinMode(PIN_PB_SW[i], mode);
    pinMode(PIN_TEST, mode); pinMode(PIN_SERVICE, mode); pinMode(PIN_COIN_SW, mode);
    pinMode(PIN_JOYL, mode); pinMode(PIN_JOYR, mode);
    pinMode(PIN_SW_HID, INPUT); pinMode(PIN_SW_KBD, INPUT);   // 3단 스위치: 기판 10k 풀다운, 내부 풀 없음
    pinMode(PIN_LED_G, OUTPUT); digitalWrite(PIN_LED_G, HIGH); // 상태 LED 는 액티브 LOW → 일단 꺼 둠 (loop 의 update_status_led 가 켬)
    pinMode(PIN_LED_B, OUTPUT); digitalWrite(PIN_LED_B, HIGH);

    // 감마 표: 0 → 0, 그 밖은 max(POPKUN_MIN_PWM, round(v^2.2 × POPKUN_MAX))
    for (uint16_t v = 0; v < 256; v++) {
        uint8_t g = (uint8_t)(pow(v / 255.0, 2.2) * POPKUN_MAX + 0.5);
        g_gamma[v] = (v == 0) ? 0 : (g < POPKUN_MIN_PWM ? POPKUN_MIN_PWM : g);
    }

    // 모드: 켜질 때 스위치를 한 번 읽어 그대로 시작 (알림 깜빡임 없음). 이후는 loop 의 poll_mode_switch() 가 50 ms 마다 읽는다
    g_kb_mode = read_sw_kbd();
    g_sw_kbd_raw = g_kb_mode; g_sw_kbd_cnt = 2;

    PopnHID.begin();          // USB: 제품 문자열 "popnio-ts2ppm", HID 인터페이스 추가 (CDC Serial 은 코어가 이미 켬)
    Serial.begin(115200);     // CDC: 디버그 로그 전용 (baud 무의미)

    // 출력: PCA9685 ×2, I2C1 400 kHz. 초기화는 동기(ACK 확인), 이후는 DMA 비동기. 칩이 없어도(NAK) 그 칩만 건너뛴다
    Wire1.setSDA(PIN_I2C_SDA); Wire1.setSCL(PIN_I2C_SCL);
    Wire1.setClock(400000);
    Wire1.begin();
    Pca.begin(Wire1, i2c1, PCA_ADDR, 2);
    // 기판 구분: 둘째 칩(0x41, 아날로그 팝군 띠)이 대답하면 r0.3, 없으면 rev.4 main pcb. 없는 칩에 쓰는 값은 Pca 가 알아서 건너뛴다.
    //   (r0.3 에서 둘째 칩만 고장 난 경우는 rev4-main 과 구별하지 못한다 — 배너의 "board" 로 확인)
    g_board_r4 = !Pca.present(1);

    // LED 버스: 설정을 플래시에서 읽고 코어 1 (setup1 / loop1) 을 풀어 준다. extend 가 달렸는지는 알 길이 없어 어느 기판에서든 늘 내보낸다
    LedBus.begin();

#if ENABLE_ACIO_TOP
    Acio.begin(Serial2, uart1, PIN_ACIO_TX, PIN_ACIO_RX);   // 비블로킹. 초기화는 loop 의 Acio.poll() 이 부팅 2 s 뒤 시작, 실패 시 60 s 마다 재시도
#endif
}

void loop() {
    static uint32_t next_scan_us = 0;
    static bool     logged_pca = false;
    uint32_t now_us = micros();
    if ((int32_t)(now_us - next_scan_us) >= 0) {
        next_scan_us = now_us + SCAN_PERIOD_US;
        PopnHID.poll();        // 콜백이 받아 둔 출력 리포트를 먼저 옮겨야 이번 스캔의 outputAge 가 맞다
        PopnHID.service();     // USB 자가 복구: 잘못 걸린 절전 표시를 푼다 (build 1129a)
        poll_mode_switch();    // 3단 스위치 (50 ms 마다 실제로 읽음)
        scan_inputs();
        apply_outputs();
        update_hid();
        update_status_led();   // RGB 상태 LED (모드 색 켜짐 / 문제 깜빡임)
        Pca.update();          // 바뀐 칩 하나를 DMA 로 전송 시작 (칩당 최소 1 ms 간격)
#if ENABLE_ACIO_TOP
        Acio.poll();
        uint8_t ev = Acio.takeEvents();
        if (ev & AcioHost::EV_READY) { dbg("ACIO top LED: ready"); g_mask_clean = false; g_unmask_queued = false; g_rail_pat_sent = false; g_rail_dirty = true; }   // 재초기화 뒤: 마스크 되돌리기 · 레일의 흰색을 다시
        if (ev & AcioHost::EV_LOST)      dbg("ACIO top LED: lost (no reply x5), retry in 60 s");
        if (ev & AcioHost::EV_INIT_FAIL) { dbg("ACIO top LED: init failed (no unit / no 0xAA x10 echo in 3 x 16 s), retry in 60 s"); dbg_acio(); }
#endif
    }
#if DEBUG_SERIAL
    if (Serial.dtr()) {
        if (!logged_pca) {     // 터미널이 처음 붙었을 때 한 번: PCA9685 ACK 상태
            logged_pca = true;
            Serial.print("popnio-ts2ppm fw rev "); Serial.print(TS2PPM_FW_REV); Serial.print(" build " TS2PPM_FW_BUILD " (logic v0."); Serial.print(FW_VERSION);
            Serial.print(", board "); Serial.print(g_board_r4 ? "rev4-main" : "r0.3"); Serial.println(")");
            Serial.print("PCA9685 0x40: "); Serial.print(Pca.present(0) ? "ok" : "NO ACK");
            Serial.print(", 0x41: "); Serial.println(Pca.present(1) ? "ok (r0.3: analog pop-kun strips)" : "none (rev4-main: pop-kun strips are on the LED bus)");
            LedBus.print(Serial);
            { uint32_t us, ss, kk, kf, ra; PopnHID.usbStats(us, ss, kk, kf, ra);
              Serial.print("USB: suspend flag set "); Serial.print(us); Serial.print(" x, reports sent while flagged "); Serial.print(ss);
              Serial.print(", IN endpoint revived "); Serial.print(kk); Serial.print(" x (could not "); Serial.print(kf);
              Serial.print("), re-attached "); Serial.print(ra); Serial.println(" x"); }
            Serial.print("mode switch: HID="); Serial.print(digitalRead(PIN_SW_HID) == HIGH ? 1 : 0);
            Serial.print(" KBD="); Serial.print(digitalRead(PIN_SW_KBD) == HIGH ? 1 : 0);
            Serial.println(g_kb_mode ? " -> keyboard" : " -> HID");
#if ENABLE_ACIO_TOP
            Serial.print("ACIO top LED: "); Serial.print(Acio.ready() ? "ready" : "NOT ready");
            Serial.print(" (state "); Serial.print((int)Acio.state()); Serial.print(", nodes "); Serial.print(Acio.nodeCount());
            Serial.print(", init fails "); Serial.print(Acio.initFailCount()); Serial.println(")");
            dbg_acio();
#endif
        }
    } else logged_pca = false;
    cmd_poll();                                 // COM 진단 명령 (p · m · x · r · b · ? · l)
#endif
}

// ---------------------------------------------------------------- 코어 1: LED 버스만 (그리기 · 전류 제한 · 프레임 묶기 · DMA 시작)
// 한 프레임에 1~3 ms 가 걸리는 계산이라 250 µs 스캔 루프 · USB · 상판 시리얼이 도는 코어 0 과 떼어 놓았다. 코어 1 은 Serial · USB · I2C · UART 를 건드리지 않는다.
void setup1() { LedBus.begin1(); }
void loop1()  { LedBus.loop1(); }
