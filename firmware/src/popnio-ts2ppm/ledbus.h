/*
 * ledbus — ts2ppm rev.4 main pcb 의 LED 버스 (J_LEDBUS1 → rev.4 extend pcb). 사양: docs/spec-rev4.md 2.2 · 3.2 · 4장.
 *
 *  기판 (kicad4m/ts2ppm-r4-main.kicad_pcb, check_pins_r4.py 가 대조):
 *    GP22~29 = LD0~LD7 → 74AHCT541 (U_LB1, 전원 = USB 5 V, 두 ~OE 는 GND 에 묶임) → 100 Ω → J_LEDBUS1 의 D0~D7 (5·6·9·10·11·12·15·16번 핀).
 *    EN (8번 핀) 은 GPIO 가 아니다: 버퍼 전원(+5V_BUF)이 R_EN1 을 거쳐 그대로 나간다. USB 5 V 가 있으면 높고 없으면 낮다 — 펌웨어가 켜고 끌 수 없다.
 *      → extend 의 12 V 는 본 기판에 USB 가 꽂혀 있는 동안 늘 서 있다 (부트로더에 있을 때도). 그래서 펌웨어가 할 일은 "데이터를 끊기 전에 끄는 프레임을 보내는 것"
 *        과 "12 V 가 EN 보다 늦게 서므로 프레임을 계속 다시 보내는 것" 둘이다.
 *    r0.3 기판에서는 GP22~29 가 어디에도 안 이어진 핀이라 같은 펌웨어를 올려도 무해하다 (허공에 출력).
 *
 *  채널 (게임 · spice2x 와 같은 번호, extend 기판 kicad4e 와 대조):
 *    D0 = WS2811 ×9 → 버튼 9개 R/G/B (색 순서 R-G-B)        레일 A
 *    D1 = PK L (팝군 왼쪽) · D3 TOP · D5 MON · D7 CAB           레일 A      띠는 WS2815 (색 순서 G-R-B)
 *    D2 = PK R (팝군 오른쪽) · D4 SPK · D6 PANEL                레일 B
 *
 *  신호: PIO 상태기계 1개가 8가닥을 같이 낸다. PIO 한 틱 = 10 ns (clk_sys 200 MHz ÷ 2). 비트 하나 = 128 틱 = 1.28 µs:
 *      28 틱 전부 HIGH (T0H 0.28 µs) → 32 틱 데이터 (1 이면 HIGH 가 60 틱 = T1H 0.60 µs) → 68 틱 전부 LOW.  프레임 사이 LOW 400 µs 이상 (리셋 280 µs 이상).
 *    WS2811 과 WS2815B 의 공통 구간에서 고른 값이다 (사양서 4장 "extend 회로가 펌웨어에 요구하는 것"). HIGH 두 값은 사양서 그대로.
 *    비트 주기만 사양서의 1.25 µs 가 아니라 1.28 µs 다: extend 의 버퍼 · 띠 쪽 저항이 HIGH 를 0.02~0.08 µs 늘리면 LOW 는 그만큼 줄어든다.
 *      1.25 µs 면 띠가 보는 T1L 이 0.57~0.63 (WS2815B 최소 0.6), T0L 이 0.89~0.95 (최소 0.9) 로 아래로 벗어날 수 있다.
 *      1.28 µs 면 T1L 0.60~0.66 · T0L 0.92~0.98 (버튼 WS2811 은 T0L 0.98, 최대 1.0) 으로 네 값이 모든 경우에 두 칩의 범위 안이다 (test_ledbus_emu.py 가 계산).
 *    세 숫자 (LB_T0H_TICKS · LB_T1H_TICKS · LB_BIT_TICKS) 만 고치면 PIO 프로그램은 lb_pio_build 가 다시 조립한다.
 *    프레임 버퍼는 "비트 시간 하나 = 바이트 하나 (bit c = 채널 c)".
 *
 *  이 파일의 lb_* 함수는 하드웨어를 건드리지 않는 순수 계산이다 (정수만, 나눗셈은 프레임당 몇 번). test_ledbus_emu.py 가 빌드한 ELF 에서 그대로 불러 검사한다.
 *  LedBus 는 그것을 PIO · DMA · 플래시 저장 · 두 코어 사이 전달에 묶는다: 그리기는 전부 코어 1 (setup1/loop1), 코어 0 의 250 µs 스캔 루프는 입력 스냅숏만 넘긴다.
 */
#pragma once
#include <stdint.h>
#include <stddef.h>

#define LB_NCH          8
#define LB_NBTN         9            // D0 의 WS2811 수 (고정)
#define LB_MAX_LEDS     180          // 띠 한 채널의 최대 LED 수 (60 개/m 로 3 m)
#define LB_PIN_BASE     22           // GP22 = LD0 … GP29 = LD7
#define LB_FRAME_US     16667u       // 프레임 주기 (60 Hz). 꺼져 있을 때도 같은 주기로 다시 보낸다
#define LB_RESET_US     400u         // 프레임 사이에 선을 LOW 로 두는 최소 시간 (칩 리셋 280 µs 이상 + 여유)

// 비트 타이밍 (PIO 틱 수). 틱 = 1 / LB_TICK_HZ
#define LB_TICK_HZ      100000000u
#define LB_T0H_TICKS    28
#define LB_T1H_TICKS    60
#define LB_BIT_TICKS    128
#define LB_PIO_LEN      5

// 전류 어림 상수 (µA · mV). 실측 전의 값 — README "하드웨어 없이 확인하지 못한 것"
#define LB_BTN_CH_UA    18000u       // WS2811 출력 한 개 (버튼의 R · G · B 하나), 값 255 일 때. 데이터시트 정전류 14~18 mA 의 위쪽
#define LB_FIXED_A_UA   60000u       // extend 의 5 V 로직 (78L05: WS2811 ×9 · 74HCT14 ×4). 두 레일 중 높은 쪽에서 나가지만 레일 A 에 다 얹어 센다
#define LB_VRAIL_MV     11200u       // extend 레일 전압
#define LB_EFF_PCT      85u          // 24 V → 11.2 V 벅 효율 (낮게 잡음)
#define LB_K_ONE        1024u        // 밝기 배율 1.0
#define LB_K_RISE       16u          // 배율은 내려갈 땐 바로, 올라갈 땐 프레임당 이만큼씩 (깜빡임 방지)

enum { LB_SRC_OFF = 0, LB_SRC_TOP, LB_SRC_SPEAKERS, LB_SRC_MONITOR, LB_SRC_PANEL, LB_SRC_CABINET, LB_SRC_PK_RED, LB_SRC_PK_BLUE, LB_SRC_FIXED, LB_SRC_COUNT };
enum { LB_FX_SOLID = 0, LB_FX_LOOP, LB_FX_BREATHE, LB_FX_COUNT };
enum { LB_ORDER_GRB = 0, LB_ORDER_RGB = 1 };
#define LB_ORDER_REV    2            // order byte bit1: the strip is mounted the other way round, LED n-1 is sent first (build 1213a, "rev=")
#define LB_TOPU_FLIP    0x80         // btn_out byte bit7: HD top unit shows the game's title-strip picture left-right flipped (build 1213a, "topflip=")
enum { LB_BTN_BOTH = 0, LB_BTN_M4 = 1, LB_BTN_EXT = 2 };
enum { LB_TEST_NONE = 0, LB_TEST_OFF, LB_TEST_WALK, LB_TEST_WHITE, LB_TEST_COUNT };

#define LB_CFG_MAGIC    0x424Cu      // "LB"
#define LB_CFG_VER      2            // 2 (build 1214a): keyboard-mode effect and colour per channel (kfx / kcol) appended after ch[]
#define LB_CFG_V1_LEN   92           // size of a version 1 record in flash (same layout up to ch[], then the CRC)
// keyboard mode, per strip: what the strip shows while no game output is alive
enum { LB_KFX_OFF = 0, LB_KFX_SOLID, LB_KFX_BREATHE, LB_KFX_FLOW, LB_KFX_REACT, LB_KFX_COUNT };   // off / kcol / kcol breathing / rainbow flow / kcol dim, bright while pressed

struct LbChan {                      // 채널 하나 (9 B, 전부 바이트라 패딩 없음)
    uint8_t src;                     // 색 출처 LB_SRC_* (D0 은 쓰지 않음: 늘 Button n R/G/B)
    uint8_t fx;                      // 효과 LB_FX_*
    uint8_t max;                     // 밝기 상한 0~255
    uint8_t order;                   // 색 순서 LB_ORDER_*
    uint8_t gamma;                   // 1 = 감마 2.2
    uint8_t count;                   // LED 수 1~LB_MAX_LEDS (D0 은 9 고정)
    uint8_t col[3];                  // 고정색 R G B (src = LB_SRC_FIXED)
};
struct LbConfig {                    // 플래시에 저장하는 설정 (124 B)
    uint16_t magic;
    uint8_t  ver;
    uint8_t  idle;                   // 키보드 모드에서 누르지 않은 버튼 · 팝군의 밝기 0~255
    uint16_t budget_ma;              // 24 V 쪽 전류 예산 (mA)
    uint16_t rail_ma[2];             // 12 V 레일 A · B 한계 (mA)
    uint16_t led_ua;                 // 띠 LED 하나가 흰색 최대일 때의 전류 (µA)
    uint16_t ledq_ua;                // 띠 LED 하나가 꺼져 있을 때의 전류 (µA)
    uint16_t loop_ms;                // 루프 효과: 색이 띠 처음에서 끝까지 가는 시간
    uint8_t  vin_v;                  // 입력 전압 (V): 24, 어댑터가 19 V 면 19
    uint8_t  btn_out;                // 버튼 불빛을 어디로: 0 = 둘 다 (M4 옛 램프 + extend RGB), 1 = M4 만, 2 = extend 만 (build 1202c, 예전엔 늘 0 이던 예비 바이트)
    LbChan   ch[LB_NCH];
    uint8_t  kfx[LB_NCH];            // keyboard mode effect LB_KFX_* per channel (D0 unused: buttons always show their own colour)
    uint8_t  kcol[LB_NCH][3];        // keyboard mode colour R G B (solid / breathe / react)
    uint16_t crc;                    // CRC-16/CCITT of everything before it
};

struct LbInput {                     // 코어 0 → 코어 1: 이번 프레임을 그릴 때 볼 것
    uint8_t  kbd;                    // 1 = 키보드 모드
    uint8_t  fresh;                  // 1 = 게임(HID) 출력이 살아 있음
    uint8_t  blank;                  // 1 = 전 채널 끔 (부팅 직후 · 모드 전환 · USB 서스펜드 · 부트로더로 가기 전)
    uint8_t  fb;                     // 모드 전환 알림: 0 없음, 1 꺼진 구간, 2 켜진 구간 (버튼 9개 흰색)
    uint8_t  test;                   // LB_TEST_*
    uint8_t  rsv;
    uint16_t pressed;                // bit0~8 버튼 1~9, bit9 빨강 팝군(JOYL), bit10 파랑 팝군(JOYR)
    uint16_t lamps;                  // HID "Button n" 비트 (색 없이 켜짐만 오는 게임)
    uint8_t  btn_rgb[LB_NBTN * 3];   // HID "Button n R/G/B"
    uint8_t  src[LB_SRC_FIXED - 1][3]; // 출처별 색 [LB_SRC_x - 1]: Top · Speakers · Monitor · Control Panel · Cabinet · Red Pop-Kun · Blue Pop-Kun
};

struct LbState {                     // 프레임 사이에 이어지는 것 (코어 1 전용)
    uint8_t  hist[LB_SRC_FIXED - 1][256][3];   // 출처별 색 기록, [head] 가 가장 최근 (루프 효과가 과거 색을 띠를 따라 편다)
    uint8_t  head;
    uint8_t  rsv;
    uint16_t k;                      // 지금 걸려 있는 전류 제한 배율 0~1024
    uint32_t frame;                  // 프레임 번호
};

struct LbStats {                     // 마지막 프레임의 전류 어림
    uint32_t ua_a, ua_b;             // 레일 A · B (제한을 건 뒤, µA)
    uint32_t ua_24;                  // 24 V 쪽 (µA)
    uint32_t lim12_ua;               // 예산을 12 V 쪽 합으로 바꾼 값 (µA)
    uint16_t need;                   // 이번 프레임에 필요한 배율 (1024 = 제한 없음)
    uint16_t k;                      // 실제로 건 배율
};

#define LB_TAPE_MAX     64           // = POPN_TAPE_MAX (hid2.h)
struct LbTape {                      // per-LED colours from the game (HID output ID3), channel = game pin
    uint8_t n[LB_NCH];               // LEDs the game drives, 0 = no fresh data for this channel (the sender clears it when the data is old)
    uint8_t px[LB_NCH][LB_TAPE_MAX][3];
};

struct LbSched { uint32_t last_start, idle_since; uint8_t was_idle, started; };

typedef uint8_t LbPixels[LB_NCH][LB_MAX_LEDS][3];        // 채널 · LED · R G B (색 순서를 바꾸기 전)
#define LB_SLICE_BYTES  (LB_MAX_LEDS * 24)                 // 프레임 버퍼: 비트 시간마다 1 바이트
#define LB_SLICE_WORDS  (LB_SLICE_BYTES / 4)

extern "C" {
void     lb_build_info(uint32_t o[4]);                     // {LB_T0H_TICKS, LB_T1H_TICKS, LB_BIT_TICKS, F_CPU}
uint8_t  lb_pio_build(uint8_t t0h, uint8_t t1h, uint8_t bit, uint16_t *prog);   // PIO 프로그램 5 명령을 조립. 0 = 만들 수 없는 값
extern const uint8_t  lb_rail_of[LB_NCH];                  // 채널 → 레일 (0 = A, 1 = B)
extern const uint8_t  lb_gamma22[256];

uint32_t lb_clkdiv_q8(uint32_t sys_hz);                    // PIO 분주비 × 256 (틱 = 10 ns)
uint16_t lb_crc16(const uint8_t *p, uint16_t n);
void     lb_cfg_default(LbConfig *c);
uint8_t  lb_cfg_ok(const LbConfig *c);                     // 매직 · 판 · CRC · 범위
uint8_t  lb_cfg_from_v1(const uint8_t *raw, LbConfig *out);   // a valid version 1 record (92 B) -> version 2 with the keyboard-mode items set to what version 1 did. 0 = not a valid v1 record
void     lb_cfg_seal(LbConfig *c);                         // 매직 · 판 · CRC 를 채운다
int      lb_cfg_cmd(LbConfig *c, const char *s);           // COM 명령의 'l' 뒤쪽. 0 = 됨, 음수 = 오류 (LB_E_*)
uint8_t  lb_count(const LbConfig *c, uint8_t ch);          // 채널의 LED 수 (D0 = 9)
void     lb_render(const LbInput *in, const LbConfig *c, LbState *st, LbPixels px);
void     lb_tape_apply(const LbTape *t, const LbInput *in, const LbConfig *c, LbPixels px);   // after lb_render: channels with game data show it, stretched to the configured LED count
void     lb_limit(LbPixels px, const LbConfig *c, LbState *st, LbStats *out);
uint16_t lb_pack(const LbPixels px, const LbConfig *c, uint8_t *out);   // → 보낼 32비트 워드 수
uint8_t  lb_sched(LbSched *s, uint32_t now_us, uint8_t hw_idle);        // 1 = 지금 새 프레임을 시작
}

#define LB_E_KEY    (-1)             // 모르는 항목
#define LB_E_RANGE  (-2)             // 범위 밖
#define LB_E_SYNTAX (-3)
#define LB_E_CHAN   (-4)             // 그 채널에는 없는 항목 (D0 의 src · n · fx)

#ifdef ARDUINO
#include <Arduino.h>
class LedBusClass {
public:
    // 코어 0, setup() 에서: 설정을 플래시에서 읽고(없거나 깨졌으면 기본값) 코어 1 을 풀어 준다
    void begin();
    // 코어 0, 매 스캔: 바뀌었을 때만 넘긴다
    void setInput(const LbInput &in);
    void setTape(const LbTape &t);   // core 0, only when it changed
    void getConfig(LbConfig &c);
    uint8_t btnOut() const;          // LB_BTN_* (core 0)
    bool    topFlip() const;         // LB_TOPU_FLIP (core 0)
    void setConfig(const LbConfig &c);
    bool save();                     // 플래시에 저장 (약 50 ms 동안 USB · 입력이 멈춘다. COM 명령 ls 에서만)
    bool loadedFromFlash() const { return loaded_; }
    void getStats(LbStats &s, uint32_t &frames, uint32_t &render_us);
    bool active() const { return hw_ok_; }      // PIO · DMA 를 잡았는가
    // 코어 0: 전 채널 끄는 프레임이 세 번 다 나갈 때까지 기다린다 (부트로더로 가기 직전). 못 기다렸으면 false
    bool shutdown(uint32_t timeout_ms);
    void print(Print &o);            // 설정과 전류 어림
    // 코어 1
    void begin1();
    void loop1();
private:
    volatile bool ready_ = false, hw_ok_ = false, off_ = false;
    bool loaded_ = false;
    volatile uint32_t frames_ = 0, render_us_ = 0;
};
extern LedBusClass LedBus;
#endif
