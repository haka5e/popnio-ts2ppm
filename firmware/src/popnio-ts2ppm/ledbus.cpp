#include "ledbus.h"
#include <string.h>

// ================================================================= 순수 계산 (하드웨어 없음 — test_ledbus_emu.py 가 ELF 에서 그대로 부른다)
extern "C" {

// PIO 프로그램 (사이드셋 없음 → 지연 5비트, 명령 하나 = 1 + 지연 틱). OUT 핀 = GP22~29 8개, 오른쪽으로 밀기, 자동 당김 32비트.
//   0: out x, 8         [c-1]  LOW 구간의 끝. 보낼 것이 없으면 여기서 선을 LOW 로 둔 채 멈춘다 (= 프레임 사이 리셋)
//   1: mov pins, !null  [..]   8가닥 전부 HIGH t0h 틱                                       → T0H
//   2: mov pins, x      [..]   데이터 (t1h − t0h) 틱 (1 인 가닥만 HIGH 가 이어진다)         → T1H
//   3: mov pins, null   [a-1]  전부 LOW
//   4: nop (mov y, y)   [b-1]  LOW                                                          → LOW 합 a + b + c = bit − t1h
// 기본값 28 / 60 / 128 틱이면 {0x7F28, 0xBB0B, 0xBF01, 0xBF03, 0xA342}: 28 + 32 + (32 + 4 + 32) = 128 틱.
// 지연이 5비트라 명령 하나는 1~32 틱 → t0h 1~32, t1h − t0h 1~32, LOW 3~96 틱만 만들 수 있다.
__attribute__((noipa)) void lb_build_info(uint32_t o[4]) {
    o[0] = LB_T0H_TICKS; o[1] = LB_T1H_TICKS; o[2] = LB_BIT_TICKS;
#ifdef F_CPU
    o[3] = F_CPU;
#else
    o[3] = 0;
#endif
}
__attribute__((noinline)) uint8_t lb_pio_build(uint8_t t0h, uint8_t t1h, uint8_t bit, uint16_t *prog) {
    if (t0h < 1 || t0h > 32 || t1h <= t0h || (uint8_t)(t1h - t0h) > 32 || bit <= t1h) return 0;
    uint8_t low = (uint8_t)(bit - t1h);
    if (low < 3 || low > 96) return 0;
    uint8_t a = (uint8_t)(low - 2 > 32 ? 32 : low - 2);
    uint8_t c = (uint8_t)(low - a - 1 > 32 ? 32 : low - a - 1);
    uint8_t b = (uint8_t)(low - a - c);
    prog[0] = (uint16_t)(0x6028u | ((uint16_t)(c - 1) << 8));              // out x, 8
    prog[1] = (uint16_t)(0xA00Bu | ((uint16_t)(t0h - 1) << 8));            // mov pins, !null
    prog[2] = (uint16_t)(0xA001u | ((uint16_t)(t1h - t0h - 1) << 8));      // mov pins, x
    prog[3] = (uint16_t)(0xA003u | ((uint16_t)(a - 1) << 8));              // mov pins, null
    prog[4] = (uint16_t)(0xA042u | ((uint16_t)(b - 1) << 8));              // mov y, y
    return 1;
}
// 채널 → 12 V 레일 (extend 기판: 레일 A = 버튼 · D1 · D3 · D5 · D7, 레일 B = D2 · D4 · D6)
const uint8_t lb_rail_of[LB_NCH] = {0, 0, 1, 0, 1, 0, 1, 0};

const uint8_t lb_gamma22[256] = {   // round(255 × (v / 255)^2.2)
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2,
    3, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 6, 6, 6, 6, 7, 7, 7, 8, 8, 8, 9, 9, 9, 10, 10, 11, 11, 11, 12,
    12, 13, 13, 13, 14, 14, 15, 15, 16, 16, 17, 17, 18, 18, 19, 19, 20, 20, 21, 22, 22, 23, 23, 24, 25, 25, 26, 26, 27, 28, 28, 29,
    30, 30, 31, 32, 33, 33, 34, 35, 35, 36, 37, 38, 39, 39, 40, 41, 42, 43, 43, 44, 45, 46, 47, 48, 49, 49, 50, 51, 52, 53, 54, 55,
    56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 73, 74, 75, 76, 77, 78, 79, 81, 82, 83, 84, 85, 87, 88, 89, 90,
    91, 93, 94, 95, 97, 98, 99, 100, 102, 103, 105, 106, 107, 109, 110, 111, 113, 114, 116, 117, 119, 120, 121, 123, 124, 126, 127, 129, 130, 132, 133, 135,
    137, 138, 140, 141, 143, 145, 146, 148, 149, 151, 153, 154, 156, 158, 159, 161, 163, 165, 166, 168, 170, 172, 173, 175, 177, 179, 181, 182, 184, 186, 188, 190,
    192, 194, 196, 197, 199, 201, 203, 205, 207, 209, 211, 213, 215, 217, 219, 221, 223, 225, 227, 229, 231, 234, 236, 238, 240, 242, 244, 246, 248, 251, 253, 255};

// PIO 분주비 × 256 (16.8 고정소수). 200 MHz → 512 (= 2.0, 소수부 0 → 틱이 고르다). 소수부가 생기는 clk_sys 에서는 틱이 clk_sys 한 주기만큼 흔들린다
__attribute__((noinline)) uint32_t lb_clkdiv_q8(uint32_t sys_hz) {
    uint32_t q = ((sys_hz / 100u) * 256u + (LB_TICK_HZ / 200u)) / (LB_TICK_HZ / 100u);
    return q < 256u ? 256u : q;
}

__attribute__((noinline)) uint16_t lb_crc16(const uint8_t *p, uint16_t n) {   // CRC-16/CCITT-FALSE
    uint16_t c = 0xFFFF;
    while (n--) {
        c ^= (uint16_t)(*p++) << 8;
        for (uint8_t i = 0; i < 8; i++) c = (c & 0x8000) ? (uint16_t)((c << 1) ^ 0x1021) : (uint16_t)(c << 1);
    }
    return c;
}

__attribute__((noinline)) uint8_t lb_count(const LbConfig *c, uint8_t ch) { return ch == 0 ? LB_NBTN : c->ch[ch].count; }

// 기본값 (사양서 4장): 팝군 2채널 = 팝군 색 단색 20개, 띠 5채널 = Top 색 루프 60개, 밝기 50 %. 예산 = 24 V 쪽 2 A, 레일마다 3 A
// LEDs the game drives per channel (captured 12-02, popntape): PK L 16, PK R 16, title 44, speaker 40, monitor 18, panel 28, cabinet 22
static const uint8_t LB_ORIG_COUNT[LB_NCH] = {LB_NBTN, 16, 16, 44, 40, 18, 28, 22};

// keyboard-mode items as version 1 behaved (it derived them from the game-mode source): pop-kun strips react to their pop-kun in red / blue,
// a fixed-colour strip shows that colour (breathing if fx was breathe), a strip that is off stays off, every other strip shows the rainbow flow
static void kbd_from_src(LbConfig *c) {
    for (uint8_t ch = 1; ch < LB_NCH; ch++) {
        const LbChan &k = c->ch[ch];
        uint8_t *kc = c->kcol[ch];
        kc[0] = kc[1] = kc[2] = 255;
        if (k.src == LB_SRC_OFF) c->kfx[ch] = LB_KFX_OFF;
        else if (k.src == LB_SRC_PK_RED)  { c->kfx[ch] = LB_KFX_REACT; kc[1] = kc[2] = 0; }
        else if (k.src == LB_SRC_PK_BLUE) { c->kfx[ch] = LB_KFX_REACT; kc[0] = kc[1] = 0; }
        else if (k.src == LB_SRC_FIXED)   { c->kfx[ch] = (uint8_t)(k.fx == LB_FX_BREATHE ? LB_KFX_BREATHE : LB_KFX_SOLID); kc[0] = k.col[0]; kc[1] = k.col[1]; kc[2] = k.col[2]; }
        else c->kfx[ch] = LB_KFX_FLOW;
    }
}
__attribute__((noinline)) void lb_cfg_default(LbConfig *c) {
    memset(c, 0, sizeof(*c));
    c->idle = 128; c->budget_ma = 2000; c->rail_ma[0] = 3000; c->rail_ma[1] = 3000;
    c->led_ua = 25000; c->ledq_ua = 1000; c->loop_ms = 960; c->vin_v = 24;
    c->ch[0].max = 255; c->ch[0].order = LB_ORDER_RGB; c->ch[0].count = LB_NBTN;
    for (uint8_t ch = 1; ch < LB_NCH; ch++) {
        LbChan &k = c->ch[ch];
        k.max = 128; k.order = LB_ORDER_GRB;
        if (ch <= 2) { k.src = (uint8_t)(ch == 1 ? LB_SRC_PK_RED : LB_SRC_PK_BLUE); k.fx = LB_FX_SOLID; }
        else         { k.src = LB_SRC_TOP; k.fx = LB_FX_LOOP; }
        k.count = LB_ORIG_COUNT[ch];             // the game's own LED count per strip (build 1202b): strips cut to these lengths need no setting
    }
    kbd_from_src(c);
    lb_cfg_seal(c);
}

static uint8_t cfg_in_range(const LbConfig *c) {
    if (c->budget_ma < 100 || c->budget_ma > 2600) return 0;
    for (uint8_t i = 0; i < 2; i++) if (c->rail_ma[i] < 100 || c->rail_ma[i] > 3000) return 0;
    if (c->led_ua < 1000 || c->led_ua > 30000 || c->ledq_ua > 5000) return 0;
    if (c->loop_ms < 100 || c->loop_ms > 4000 || c->vin_v < 19 || c->vin_v > 24) return 0;
    if ((c->btn_out & (uint8_t)~LB_TOPU_FLIP) > LB_BTN_EXT) return 0;
    for (uint8_t ch = 0; ch < LB_NCH; ch++) {
        const LbChan &k = c->ch[ch];
        if (k.src >= LB_SRC_COUNT || k.fx >= LB_FX_COUNT || k.order > 3 || k.gamma > 1) return 0;
        if (k.count < 1 || k.count > LB_MAX_LEDS) return 0;
        if (c->kfx[ch] >= LB_KFX_COUNT) return 0;
    }
    return c->ch[0].count == LB_NBTN;
}
__attribute__((noinline)) void lb_cfg_seal(LbConfig *c) {
    c->magic = LB_CFG_MAGIC; c->ver = LB_CFG_VER;
    c->crc = lb_crc16((const uint8_t *)c, (uint16_t)offsetof(LbConfig, crc));
}
__attribute__((noinline)) uint8_t lb_cfg_ok(const LbConfig *c) {
    if (c->magic != LB_CFG_MAGIC || c->ver != LB_CFG_VER) return 0;
    if (c->crc != lb_crc16((const uint8_t *)c, (uint16_t)offsetof(LbConfig, crc))) return 0;
    return cfg_in_range(c);
}

__attribute__((noinline)) uint8_t lb_cfg_from_v1(const uint8_t *raw, LbConfig *out) {
    const uint16_t body = LB_CFG_V1_LEN - 2;                     // version 1: the same fields up to ch[], then the CRC
    if (raw[0] != (LB_CFG_MAGIC & 0xFF) || raw[1] != (LB_CFG_MAGIC >> 8) || raw[2] != 1) return 0;
    if (lb_crc16(raw, body) != (uint16_t)(raw[body] | (raw[body + 1] << 8))) return 0;
    memset(out, 0, sizeof(*out));
    memcpy(out, raw, body);
    kbd_from_src(out);
    lb_cfg_seal(out);
    return lb_cfg_ok(out);
}

// ---- COM 명령 해석. s = 'l' 다음 글자부터.
//   "<채널 0~7> src=1 n=60 fx=1 max=128 ord=0 gam=0 col=ff8800"      채널 하나 (D0 은 max · ord · gam 만)
//   "g budget=2000 raila=3000 railb=3000 led=25000 ledq=1000 vin=24 idle=128 loop=960"
// 하나라도 틀리면 아무것도 바꾸지 않는다.
static const char *skip_sp(const char *p) { while (*p == ' ') p++; return p; }
static uint8_t take_key(const char **pp, const char *key) {      // *pp 가 "key=" 로 시작하면 그 뒤로 옮기고 1
    const char *p = *pp;
    while (*key) { if (*p != *key) return 0; p++; key++; }
    if (*p != '=') return 0;
    *pp = p + 1; return 1;
}
static int take_num(const char **pp, uint32_t *v, uint8_t hex) {
    const char *p = *pp; uint32_t x = 0; uint8_t n = 0;
    for (;; p++, n++) {
        char ch = *p; uint8_t d;
        if (ch >= '0' && ch <= '9') d = (uint8_t)(ch - '0');
        else if (hex && ch >= 'a' && ch <= 'f') d = (uint8_t)(ch - 'a' + 10);
        else if (hex && ch >= 'A' && ch <= 'F') d = (uint8_t)(ch - 'A' + 10);
        else break;
        if (n >= 7) return LB_E_RANGE;
        x = hex ? (x << 4) | d : x * 10u + d;
    }
    if (n == 0 || (*p != ' ' && *p != 0)) return LB_E_SYNTAX;
    if (hex && n != 6) return LB_E_SYNTAX;
    *pp = p; *v = x; return 0;
}
__attribute__((noinline)) int lb_cfg_cmd(LbConfig *c, const char *s) {
    LbConfig t = *c;
    const char *p = skip_sp(s);
    int ch = -1;
    if (*p >= '0' && *p <= '7') ch = *p - '0';
    else if (*p != 'g') return LB_E_SYNTAX;
    p++;
    if (*p != ' ' && *p != 0) return LB_E_SYNTAX;
    uint8_t any = 0;
    for (;;) {
        p = skip_sp(p);
        if (!*p) break;
        uint32_t v = 0; int e;
        #define NUM(lo, hi) { if ((e = take_num(&p, &v, 0)) != 0) return e; if (v < (uint32_t)(lo) || v > (uint32_t)(hi)) return LB_E_RANGE; }
        if (ch >= 0) {
            LbChan &k = t.ch[ch];
            if (take_key(&p, "max"))      { NUM(0, 255) k.max = (uint8_t)v; }
            else if (take_key(&p, "ord")) { NUM(0, 1) k.order = (uint8_t)((k.order & LB_ORDER_REV) | v); }
            else if (take_key(&p, "rev")) { if (ch == 0) return LB_E_CHAN; NUM(0, 1) k.order = (uint8_t)((k.order & 1) | (v ? LB_ORDER_REV : 0)); }
            else if (take_key(&p, "gam")) { NUM(0, 1) k.gamma = (uint8_t)v; }
            else if (take_key(&p, "src")) { if (ch == 0) return LB_E_CHAN; NUM(0, LB_SRC_COUNT - 1) k.src = (uint8_t)v; }
            else if (take_key(&p, "n"))   { if (ch == 0) return LB_E_CHAN; NUM(1, LB_MAX_LEDS) k.count = (uint8_t)v; }
            else if (take_key(&p, "fx"))  { if (ch == 0) return LB_E_CHAN; NUM(0, LB_FX_COUNT - 1) k.fx = (uint8_t)v; }
            else if (take_key(&p, "kfx")) { if (ch == 0) return LB_E_CHAN; NUM(0, LB_KFX_COUNT - 1) t.kfx[ch] = (uint8_t)v; }
            else if (take_key(&p, "kcol")) {
                if (ch == 0) return LB_E_CHAN;
                if ((e = take_num(&p, &v, 1)) != 0) return e;
                t.kcol[ch][0] = (uint8_t)(v >> 16); t.kcol[ch][1] = (uint8_t)(v >> 8); t.kcol[ch][2] = (uint8_t)v;
            }
            else if (take_key(&p, "col")) {
                if (ch == 0) return LB_E_CHAN;
                if ((e = take_num(&p, &v, 1)) != 0) return e;
                k.col[0] = (uint8_t)(v >> 16); k.col[1] = (uint8_t)(v >> 8); k.col[2] = (uint8_t)v;
            } else return LB_E_KEY;
        } else {
            if (take_key(&p, "budget"))     { NUM(100, 2600) t.budget_ma = (uint16_t)v; }
            else if (take_key(&p, "raila")) { NUM(100, 3000) t.rail_ma[0] = (uint16_t)v; }
            else if (take_key(&p, "railb")) { NUM(100, 3000) t.rail_ma[1] = (uint16_t)v; }
            else if (take_key(&p, "ledq"))  { NUM(0, 5000) t.ledq_ua = (uint16_t)v; }
            else if (take_key(&p, "led"))   { NUM(1000, 30000) t.led_ua = (uint16_t)v; }
            else if (take_key(&p, "vin"))   { NUM(19, 24) t.vin_v = (uint8_t)v; }
            else if (take_key(&p, "idle"))  { NUM(0, 255) t.idle = (uint8_t)v; }
            else if (take_key(&p, "loop"))  { NUM(100, 4000) t.loop_ms = (uint16_t)v; }
            else if (take_key(&p, "btn"))   { NUM(0, 2) t.btn_out = (uint8_t)((t.btn_out & LB_TOPU_FLIP) | v); }
            else if (take_key(&p, "topflip")) { NUM(0, 1) t.btn_out = (uint8_t)((t.btn_out & 3) | (v ? LB_TOPU_FLIP : 0)); }
            else return LB_E_KEY;
        }
        #undef NUM
        any = 1;
    }
    if (!any) return LB_E_SYNTAX;
    lb_cfg_seal(&t);
    *c = t;
    return 0;
}

// ---- 그리기
static inline uint8_t scale8(uint8_t v, uint8_t m) { return (uint8_t)(((uint16_t)v * (uint16_t)(m + 1u)) >> 8); }   // m = 255 → 그대로, 0 → 0

// 키보드 모드의 버튼 제 색 (기체의 버튼 뚜껑 색: 흰 · 노 · 초 · 파 · 빨 · 파 · 초 · 노 · 흰)
static const uint8_t BTN_OWN[LB_NBTN][3] = {{255, 255, 255}, {255, 200, 0}, {0, 255, 0}, {0, 0, 255}, {255, 0, 0}, {0, 0, 255}, {0, 255, 0}, {255, 200, 0}, {255, 255, 255}};
// 키보드 모드의 띠 무늬 (실제 기체 대기 화면 영상에서 읽은 색): 하늘색 → 보라 → 분홍 → 연노랑 → (하늘색)
static const uint8_t FLOW_PAL[4][3] = {{0, 160, 255}, {140, 0, 255}, {255, 40, 140}, {255, 220, 80}};

static void finish_channel(uint8_t (*p)[3], uint8_t n, const LbChan &k) {      // 감마 → 밝기 상한
    if (!k.gamma && k.max == 255) return;
    for (uint8_t i = 0; i < n; i++) for (uint8_t j = 0; j < 3; j++) {
        uint8_t v = p[i][j];
        if (k.gamma) v = lb_gamma22[v];
        p[i][j] = scale8(v, k.max);
    }
}

__attribute__((noinline)) void lb_render(const LbInput *in, const LbConfig *c, LbState *st, LbPixels px) {
    st->frame++;
    st->head++;                                                    // 8비트: 256 프레임짜리 고리
    for (uint8_t s = 0; s < LB_SRC_FIXED - 1; s++) for (uint8_t j = 0; j < 3; j++) st->hist[s][st->head][j] = in->fresh ? in->src[s][j] : 0;
    memset(px, 0, (size_t)LB_NCH * LB_MAX_LEDS * 3);
    if (in->blank || in->test == LB_TEST_OFF) return;

    if (in->test == LB_TEST_WALK) {                                // 채널 0 → 7 을 차례로, 채널마다 빨강 · 초록 · 파랑 1 s 씩 (나머지는 끔)
        uint32_t sec = st->frame / 60u;
        uint8_t ch = (uint8_t)((sec / 3u) % LB_NCH), col = (uint8_t)(sec % 3u), n = lb_count(c, ch);
        for (uint8_t i = 0; i < n; i++) px[ch][i][col] = 255;
        return;
    }
    if (in->test == LB_TEST_WHITE) {                               // 전 채널 흰색 최대 — 밝기 상한 없이, 전류 제한만 걸린다 (최대 부하 시험)
        for (uint8_t ch = 0; ch < LB_NCH; ch++) memset(px[ch], 255, (size_t)lb_count(c, ch) * 3);
        return;
    }

    // D0: 버튼 9개
    if (in->fb) {                                                  // 모드 전환 알림: 옛 램프와 같이 흰색으로 깜빡
        if (in->fb == 2) memset(px[0], 255, LB_NBTN * 3);
    } else if (in->fresh) {                                        // 게임 값 그대로. 색 없이 "Button n" 만 오면 흰색
        for (uint8_t i = 0; i < LB_NBTN; i++) {
            const uint8_t *g = &in->btn_rgb[i * 3];
            if ((g[0] | g[1] | g[2]) == 0 && ((in->lamps >> i) & 1)) px[0][i][0] = px[0][i][1] = px[0][i][2] = 255;
            else { px[0][i][0] = g[0]; px[0][i][1] = g[1]; px[0][i][2] = g[2]; }
        }
    } else if (in->kbd) {                                          // 키보드 모드: 제 색으로 켜져 있다가 누르면 밝게
        for (uint8_t i = 0; i < LB_NBTN; i++) {
            uint8_t lv = ((in->pressed >> i) & 1) ? 255 : c->idle;
            for (uint8_t j = 0; j < 3; j++) px[0][i][j] = scale8(BTN_OWN[i][j], lv);
        }
    }
    finish_channel(px[0], LB_NBTN, c->ch[0]);
    if ((c->btn_out & 3) == LB_BTN_M4) memset(px[0], 0, LB_NBTN * 3);   // button light only on the old lamps (M4): RGB buttons stay dark

    // 숨쉬기: 3 s 주기 (10 % ↔ 100 %, 제곱 곡선)
    uint32_t bt = st->frame % 180u;
    uint32_t tri = bt < 90u ? bt : 180u - bt;
    uint8_t breathe = (uint8_t)(26u + tri * tri * 229u / 8100u);
    // 키보드 모드 무늬: 한 자리에서 색이 한 바퀴 도는 데 1 s (1024 = 한 바퀴), 띠 하나에 3/4 바퀴
    uint32_t flow_t = ((st->frame % 60u) * 1024u) / 60u;
    uint32_t loop_frames = (uint32_t)c->loop_ms * 3u / 50u;        // 60 프레임/s
    if (loop_frames < 1) loop_frames = 1;
    if (loop_frames > 240) loop_frames = 240;

    for (uint8_t ch = 1; ch < LB_NCH; ch++) {
        const LbChan &k = c->ch[ch];
        uint8_t n = k.count;
        const uint8_t kfx = c->kfx[ch];
        if (in->fresh ? k.src == LB_SRC_OFF : (!in->kbd || kfx == LB_KFX_OFF)) continue;   // game output alive: src decides. None: dark in HID mode, kfx decides in keyboard mode
        uint8_t (*p)[3] = px[ch];
        uint8_t base[3] = {0, 0, 0}, flat = 1;
        if (in->fresh) {                                           // 게임 출력이 있을 때
            if (k.src == LB_SRC_FIXED) { base[0] = k.col[0]; base[1] = k.col[1]; base[2] = k.col[2]; }
            else if (k.fx == LB_FX_LOOP) flat = 0;
            else { const uint8_t *h = st->hist[k.src - 1][st->head]; base[0] = h[0]; base[1] = h[1]; base[2] = h[2]; }
        } else {                                                   // 키보드 모드, 게임 출력 없음: 전부 펌웨어가 만든다
            if (kfx == LB_KFX_FLOW) flat = 0;
            else {
                // react: D1 follows the red pop-kun, D2 the blue one, every other strip any of the nine buttons
                uint16_t trig = ch == 1 ? (uint16_t)(in->pressed & 0x200u) : ch == 2 ? (uint16_t)(in->pressed & 0x400u) : (uint16_t)(in->pressed & 0x1FFu);
                uint8_t lv = (kfx != LB_KFX_REACT || trig) ? 255 : c->idle;
                for (uint8_t j = 0; j < 3; j++) base[j] = scale8(c->kcol[ch][j], lv);
            }
        }
        if (flat) {
            if (in->fresh ? k.fx == LB_FX_BREATHE : kfx == LB_KFX_BREATHE) for (uint8_t j = 0; j < 3; j++) base[j] = scale8(base[j], breathe);
            for (uint8_t i = 0; i < n; i++) { p[i][0] = base[0]; p[i][1] = base[1]; p[i][2] = base[2]; }
        } else if (in->fresh) {                                    // 루프: LED i 는 (i / n) × loop_ms 전의 색 — 색이 띠 처음에서 끝으로 흘러간다 (상판 레일과 같은 박자)
            uint32_t stepq = loop_frames * 256u / n;
            const uint8_t (*h)[3] = st->hist[k.src - 1];
            for (uint8_t i = 0; i < n; i++) {
                const uint8_t *e = h[(uint8_t)(st->head - (uint8_t)(((uint32_t)i * stepq) >> 8))];
                p[i][0] = e[0]; p[i][1] = e[1]; p[i][2] = e[2];
            }
        } else {                                                   // 무늬
            uint32_t stepq = 768u * 256u / n;
            for (uint8_t i = 0; i < n; i++) {
                uint32_t ph = (flow_t + (((uint32_t)i * stepq) >> 8)) & 1023u;
                const uint8_t *a = FLOW_PAL[ph >> 8], *b = FLOW_PAL[((ph >> 8) + 1) & 3];
                uint32_t f = ph & 255u;
                for (uint8_t j = 0; j < 3; j++) p[i][j] = (uint8_t)((a[j] * (256u - f) + b[j] * f) >> 8);
            }
        }
        finish_channel(p, n, k);
    }
}

// Per-LED game data. Strip LED i of n shows the game's LED at i * (total - 1) / (n - 1), blended between the two neighbours (one divide per LED: the RP2040 divider makes that cheap),
// so a strip longer or shorter than the original keeps the whole picture. Skipped while the frame is blanked, in a test, during the mode-change blink,
// when the game output is not alive, or when the channel is switched off (src=off).
__attribute__((noinline)) void lb_tape_apply(const LbTape *t, const LbInput *in, const LbConfig *c, LbPixels px) {
    if (in->blank || in->test != LB_TEST_NONE || !in->fresh) return;
    for (uint8_t ch = 1; ch < LB_NCH; ch++) {
        const LbChan &k = c->ch[ch];
        uint8_t total = t->n[ch], n = k.count;
        if (!total || k.src == LB_SRC_OFF || !n) continue;
        if (total > LB_TAPE_MAX) total = LB_TAPE_MAX;
        uint8_t (*p)[3] = px[ch];
        for (uint8_t i = 0; i < n; i++) {
            uint32_t q = (n > 1) ? ((uint32_t)i * (uint32_t)(total - 1) * 256u) / (uint32_t)(n - 1) : 0, a = q >> 8, f = q & 255u, b = (a + 1 < total) ? a + 1 : a;
            for (uint8_t j = 0; j < 3; j++) p[i][j] = (uint8_t)((t->px[ch][a][j] * (256u - f) + t->px[ch][b][j] * f) >> 8);
        }
        finish_channel(p, n, k);
    }
}

// ---- 전류 제한. 프레임의 값으로 레일별 전류를 어림하고, 한계를 넘으면 전 채널의 밝기를 같은 배율로 낮춘다.
//   채널 전류 = (R + G + B 합) × 계수 + LED 수 × 꺼진 전류.  버튼: 출력 하나 18 mA / 255.  띠: led_ua / 765 (흰색 최대 = led_ua), 꺼진 전류 ledq_ua.
//   한계 셋: 레일 A ≤ rail_ma[0], 레일 B ≤ rail_ma[1], 두 레일 합 ≤ 24 V 쪽 예산을 12 V 쪽으로 바꾼 값 (budget × vin × 효율 / 11.2 V).
//   꺼진 전류와 로직 전류는 밝기를 낮춰도 안 줄어든다 → (한계 − 고정분) / 가변분 이 배율.
static uint32_t need_k(uint32_t fixed, uint32_t scal, uint32_t lim) {
    if (fixed + scal <= lim) return LB_K_ONE;
    if (lim <= fixed) return 0;
    return (lim - fixed) / ((scal + LB_NCH + LB_K_ONE - 1u) / LB_K_ONE);   // (lim - fixed) x 1024 / (scal + 8) 을 넘지 않는 값 (32비트 안에서)          // + LB_NCH: 채널마다 내림한 것을 되돌려, 낮춘 뒤의 어림이 한계를 넘지 않게
}
__attribute__((noinline)) void lb_limit(LbPixels px, const LbConfig *c, LbState *st, LbStats *out) {
    uint32_t fixed[2] = {LB_FIXED_A_UA, 0}, scal[2] = {0, 0};
    for (uint8_t ch = 0; ch < LB_NCH; ch++) {
        uint8_t n = lb_count(c, ch), r = lb_rail_of[ch];
        if (ch && c->ch[ch].src == LB_SRC_OFF) continue;           // 안 쓰는 채널 (띠가 없음)
        const uint8_t *p = &px[ch][0][0];
        uint32_t s = 0;
        for (uint16_t i = 0; i < (uint16_t)n * 3u; i++) s += p[i];
        if (ch == 0) scal[r] += s * LB_BTN_CH_UA / 255u;
        else { scal[r] += s * (uint32_t)c->led_ua / 765u; fixed[r] += (uint32_t)n * c->ledq_ua; }
    }
    uint32_t lim12 = (uint32_t)c->budget_ma * c->vin_v * 2125u / 28u;        // µA = mA × 1000 × (vin × 1000 mV) × 85 % / 11200 mV
    uint32_t need = need_k(fixed[0], scal[0], (uint32_t)c->rail_ma[0] * 1000u);
    uint32_t kb = need_k(fixed[1], scal[1], (uint32_t)c->rail_ma[1] * 1000u);
    uint32_t kt = need_k(fixed[0] + fixed[1], scal[0] + scal[1], lim12);
    if (kb < need) need = kb;
    if (kt < need) need = kt;
    uint32_t k = st->k;
    if (need <= k) k = need;                                       // 낮출 땐 바로
    else { k += LB_K_RISE; if (k > need) k = need; }               // 올릴 땐 천천히
    st->k = (uint16_t)k;
    if (k < LB_K_ONE) {
        uint8_t *p = &px[0][0][0];
        for (uint32_t i = 0; i < (uint32_t)LB_NCH * LB_MAX_LEDS * 3u; i++) p[i] = (uint8_t)((p[i] * k) >> 10);
    }
    out->need = (uint16_t)need; out->k = (uint16_t)k; out->lim12_ua = lim12;
    out->ua_a = fixed[0] + (((scal[0] >> 4) * k) >> 6);
    out->ua_b = fixed[1] + (((scal[1] >> 4) * k) >> 6);
    out->ua_24 = (out->ua_a + out->ua_b) * 224u / ((uint32_t)c->vin_v * 17u);       // x 11.2 V / (vin x 85 %)
}

// ---- 프레임 묶기: px (채널 · LED · RGB) → 비트 시간마다 1 바이트 (bit c = 채널 c 의 그 비트).
//   순서: LED 0 의 첫 색 바이트의 bit7 부터 (WS281x 는 MSB 먼저). 색 바이트 순서는 채널 설정 (GRB = 띠 WS2815, RGB = 버튼 WS2811).
//   LED 수가 적은 채널은 남는 자리에 0 을 보낸다. 워드(4 바이트) 안에서는 낮은 바이트가 먼저 나간다 (PIO 가 오른쪽으로 밀어 낸다).
__attribute__((noinline)) uint16_t lb_pack(const LbPixels px, const LbConfig *c, uint8_t *out) {
    static const uint8_t ORD[2][3] = {{1, 0, 2}, {0, 1, 2}};
    uint8_t n[LB_NCH], nmax = 0;
    for (uint8_t ch = 0; ch < LB_NCH; ch++) { n[ch] = lb_count(c, ch); if (n[ch] > nmax) nmax = n[ch]; }
    uint8_t *o = out;
    for (uint8_t p = 0; p < nmax; p++) {
        for (uint8_t b = 0; b < 3; b++) {
            uint8_t v[LB_NCH];
            for (uint8_t ch = 0; ch < LB_NCH; ch++) v[ch] = (p < n[ch]) ? px[ch][(c->ch[ch].order & LB_ORDER_REV) ? (uint8_t)(n[ch] - 1 - p) : p][ORD[c->ch[ch].order & 1][b]] : 0;
            for (int8_t k = 7; k >= 0; k--) {
                uint8_t s = 0;
                for (uint8_t ch = 0; ch < LB_NCH; ch++) s |= (uint8_t)(((v[ch] >> k) & 1u) << ch);
                *o++ = s;
            }
        }
    }
    return (uint16_t)nmax * 6u;                                    // 24 바이트 / LED = 6 워드
}

// ---- 프레임을 언제 시작하나: 앞 프레임이 다 나가고 (hw_idle) LB_RESET_US 이상 선이 쉬었고, 앞 프레임 시작에서 LB_FRAME_US 가 지났을 때
__attribute__((noinline)) uint8_t lb_sched(LbSched *s, uint32_t now_us, uint8_t hw_idle) {
    if (!hw_idle) { s->was_idle = 0; return 0; }
    if (!s->was_idle) { s->was_idle = 1; s->idle_since = now_us; }
    if ((uint32_t)(now_us - s->idle_since) < LB_RESET_US) return 0;
    if (s->started && (uint32_t)(now_us - s->last_start) < LB_FRAME_US) return 0;
    s->last_start = now_us; s->started = 1; s->was_idle = 0;
    return 1;
}

}   // extern "C"

// ================================================================= 하드웨어 (PIO · DMA · 플래시 · 두 코어)
#ifdef ARDUINO
#include <EEPROM.h>
#include <hardware/pio.h>
#include <hardware/dma.h>
#include <hardware/clocks.h>
#include <pico/critical_section.h>

static_assert(sizeof(LbChan) == 9, "LbChan layout");
static_assert(sizeof(LbConfig) == 124, "LbConfig layout");
static_assert(offsetof(LbConfig, kfx) == LB_CFG_V1_LEN - 2, "version 1 prefix");
static_assert(LB_T0H_TICKS >= 1 && LB_T0H_TICKS <= 32 && LB_T1H_TICKS - LB_T0H_TICKS >= 1 && LB_T1H_TICKS - LB_T0H_TICKS <= 32, "bit timing: high phases must fit one PIO instruction each");
static_assert(LB_BIT_TICKS - LB_T1H_TICKS >= 3 && LB_BIT_TICKS - LB_T1H_TICKS <= 96, "bit timing: low phase must fit three PIO instructions");

static critical_section_t s_cs;
static LbConfig s_cfg;            // 코어 0 이 고치는 설정 (s_cs 로 보호)
static LbTape   s_tape;           // core 0 -> core 1 (s_cs)
static LbTape   s_tape1;          // core 1 copy
static volatile bool s_tape_dirty = false;
static LbInput  s_in;             // 코어 0 이 넘기는 입력 (s_cs 로 보호)
static LbStats  s_stats;          // 코어 1 → 코어 0 (s_cs)
static volatile bool s_cfg_dirty = false;
// 코어 1 전용
static LbConfig s_cfg1;
static LbState  s_st;
static LbPixels s_px;
static uint32_t s_words[LB_SLICE_WORDS];
static LbSched  s_sched;
static PIO      s_pio;
static uint     s_sm;
static int      s_dma = -1;
static uint16_t s_prog[LB_PIO_LEN];
static uint32_t s_clkdiv_q8 = 0, s_sys_hz = 0;

void LedBusClass::begin() {
    critical_section_init(&s_cs);
    EEPROM.begin(256);
    LbConfig c;
    EEPROM.get(0, c);
    if (lb_cfg_ok(&c)) { s_cfg = c; loaded_ = true; }
    else if (lb_cfg_from_v1((const uint8_t *)&c, &s_cfg)) loaded_ = true;   // settings saved by a build before 1214a: kept, keyboard-mode items filled in (written back at the next "ls")
    else lb_cfg_default(&s_cfg);
    memset(&s_in, 0, sizeof(s_in));
    s_in.blank = 1;                                               // 첫 입력이 올 때까지는 끄는 프레임
    s_cfg_dirty = true;
    ready_ = true;
}

void LedBusClass::setInput(const LbInput &in) {
    if (memcmp(&in, &s_in, sizeof(LbInput)) == 0) return;         // s_in 을 쓰는 것은 코어 0 뿐
    critical_section_enter_blocking(&s_cs);
    s_in = in;
    critical_section_exit(&s_cs);
}
void LedBusClass::setTape(const LbTape &t) {
    critical_section_enter_blocking(&s_cs);
    s_tape = t; s_tape_dirty = true;
    critical_section_exit(&s_cs);
}
uint8_t LedBusClass::btnOut() const { return s_cfg.btn_out & 3; }
bool    LedBusClass::topFlip() const { return (s_cfg.btn_out & LB_TOPU_FLIP) != 0; }   // core 0 is the only writer of s_cfg
void LedBusClass::getConfig(LbConfig &c) { c = s_cfg; }           // 코어 0 만 고치므로 코어 0 에서 읽는 데는 잠금이 필요 없다
void LedBusClass::setConfig(const LbConfig &c) {
    critical_section_enter_blocking(&s_cs);
    s_cfg = c; s_cfg_dirty = true;
    critical_section_exit(&s_cs);
}
bool LedBusClass::save() {
    LbConfig c = s_cfg;
    lb_cfg_seal(&c);
    EEPROM.put(0, c);
    return EEPROM.commit();                                       // 인터럽트를 막고 코어 1 을 세운 채 4 kB 를 지우고 쓴다
}
void LedBusClass::getStats(LbStats &s, uint32_t &frames, uint32_t &render_us) {
    critical_section_enter_blocking(&s_cs);
    s = s_stats;
    critical_section_exit(&s_cs);
    frames = frames_; render_us = render_us_;
}
bool LedBusClass::shutdown(uint32_t timeout_ms) {
    if (!hw_ok_) return true;
    off_ = true;
    uint32_t f0 = frames_, t0 = millis();
    // f0 + 1 번째는 off_ 를 보기 전에 그려졌을 수 있다. f0 + 4 번째가 시작됐으면 끄는 프레임 둘이 끝까지 나갔고 셋째가 나가는 중이다
    while (millis() - t0 < timeout_ms) { if ((uint32_t)(frames_ - f0) >= 4) return true; delay(1); }
    return false;
}

void LedBusClass::begin1() {
    while (!ready_) delay(1);
    s_pio = pio1;                                                 // pio0 은 건드리지 않는다. 상태기계 하나만 쓴다
    uint32_t bi[4];
    lb_build_info(bi);
    if (!lb_pio_build((uint8_t)bi[0], (uint8_t)bi[1], (uint8_t)bi[2], s_prog)) return;
    pio_program_t prog = {};
    prog.instructions = s_prog; prog.length = LB_PIO_LEN; prog.origin = -1;
    if (!pio_can_add_program(s_pio, &prog)) return;
    int sm = pio_claim_unused_sm(s_pio, false);
    if (sm < 0) return;
    int dma = dma_claim_unused_channel(false);
    if (dma < 0) { pio_sm_unclaim(s_pio, (uint)sm); return; }
    s_sm = (uint)sm; s_dma = dma;
    uint off = (uint)pio_add_program(s_pio, &prog);
    const uint32_t mask = 0xFFu << LB_PIN_BASE;
    pio_sm_set_pins_with_mask(s_pio, s_sm, 0, mask);              // 먼저 LOW 로 정해 놓고 출력으로
    pio_sm_set_pindirs_with_mask(s_pio, s_sm, mask, mask);
    for (uint i = 0; i < LB_NCH; i++) pio_gpio_init(s_pio, LB_PIN_BASE + i);
    pio_sm_config cfg = pio_get_default_sm_config();
    sm_config_set_wrap(&cfg, off, off + LB_PIO_LEN - 1);
    sm_config_set_out_pins(&cfg, LB_PIN_BASE, LB_NCH);            // mov pins 도 OUT 핀 배정을 쓴다
    sm_config_set_out_shift(&cfg, true, true, 32);                // 오른쪽으로, 자동 당김, 32비트 (워드의 낮은 바이트가 먼저)
    sm_config_set_fifo_join(&cfg, PIO_FIFO_JOIN_TX);
    s_sys_hz = clock_get_hz(clk_sys);
    uint32_t q8 = s_clkdiv_q8 = lb_clkdiv_q8(s_sys_hz);
    sm_config_set_clkdiv_int_frac8(&cfg, q8 >> 8, (uint8_t)(q8 & 0xFF));
    pio_sm_init(s_pio, s_sm, off, &cfg);
    pio_sm_set_enabled(s_pio, s_sm, true);
    dma_channel_config d = dma_channel_get_default_config((uint)s_dma);
    channel_config_set_transfer_data_size(&d, DMA_SIZE_32);
    channel_config_set_read_increment(&d, true);
    channel_config_set_write_increment(&d, false);
    channel_config_set_dreq(&d, pio_get_dreq(s_pio, s_sm, true));
    dma_channel_configure((uint)s_dma, &d, &s_pio->txf[s_sm], s_words, 0, false);
    s_st.k = LB_K_ONE;
    hw_ok_ = true;
}

void LedBusClass::loop1() {
    if (!hw_ok_) { delay(10); return; }
    bool idle = !dma_channel_is_busy((uint)s_dma) && pio_sm_is_tx_fifo_empty(s_pio, s_sm);
    if (!lb_sched(&s_sched, micros(), idle ? 1 : 0)) { delayMicroseconds(100); return; }
    LbInput in;
    critical_section_enter_blocking(&s_cs);
    in = s_in;
    if (s_cfg_dirty) { s_cfg1 = s_cfg; s_cfg_dirty = false; }
    if (s_tape_dirty) { s_tape1 = s_tape; s_tape_dirty = false; }
    critical_section_exit(&s_cs);
    if (off_) in.blank = 1;
    uint32_t t0 = micros();
    LbStats st;
    lb_render(&in, &s_cfg1, &s_st, s_px);
    lb_tape_apply(&s_tape1, &in, &s_cfg1, s_px);
    lb_limit(s_px, &s_cfg1, &s_st, &st);
    uint16_t nw = lb_pack(s_px, &s_cfg1, (uint8_t *)s_words);
    render_us_ = micros() - t0;
    dma_channel_set_read_addr((uint)s_dma, s_words, false);
    dma_channel_set_trans_count((uint)s_dma, nw, true);           // 여기서부터 DMA 가 혼자 보낸다 (180 개면 5.5 ms)
    frames_ = frames_ + 1;
    critical_section_enter_blocking(&s_cs);
    s_stats = st;
    critical_section_exit(&s_cs);
}

void LedBusClass::print(Print &o) {
    static const char *const SRC[LB_SRC_COUNT] = {"off", "Top", "Speakers", "Monitor", "Control Panel", "Cabinet", "Red Pop-Kun", "Blue Pop-Kun", "fixed"};
    static const char *const FX[LB_FX_COUNT] = {"solid", "loop", "breathe"};
    LbConfig c; getConfig(c);
    LbStats s; uint32_t frames, rus; getStats(s, frames, rus);
    o.print("LED bus: "); o.print(hw_ok_ ? "running" : "NOT running (no free PIO / DMA)");
    o.print(", config "); o.print(loaded_ ? "from flash" : "defaults");
    o.print(", frames "); o.print(frames); o.print(", render "); o.print(rus); o.println(" us");
    // 비트 타이밍: 틱 = clkdiv / clk_sys. clkdiv 의 소수부(아래 8비트)가 0 이 아니면 틱이 고르지 않다 — 빌드할 때의 clk_sys (200 MHz) 와 다른 경우
    uint32_t bi[4];
    lb_build_info(bi);
    o.print("  bit timing: T0H "); o.print(bi[0]); o.print(" T1H "); o.print(bi[1]); o.print(" bit "); o.print(bi[2]);
    o.print(" ticks, clk_sys "); o.print(s_sys_hz); o.print(" Hz (build "); o.print(bi[3]); o.print("), clkdiv "); o.print(s_clkdiv_q8 >> 8);
    o.print(" + "); o.print(s_clkdiv_q8 & 0xFF); o.println("/256");
    o.print("  g budget="); o.print(c.budget_ma); o.print(" raila="); o.print(c.rail_ma[0]); o.print(" railb="); o.print(c.rail_ma[1]);
    o.print(" led="); o.print(c.led_ua); o.print(" ledq="); o.print(c.ledq_ua); o.print(" vin="); o.print(c.vin_v);
    o.print(" idle="); o.print(c.idle); o.print(" loop="); o.print(c.loop_ms); o.print(" btn="); o.print(c.btn_out & 3); o.print(" topflip="); o.print((c.btn_out & LB_TOPU_FLIP) ? 1 : 0);
    o.println((c.btn_out & 3) == LB_BTN_M4 ? "   (button light: M4 only)" : (c.btn_out & 3) == LB_BTN_EXT ? "   (button light: extend only, M4 off)" : "   (button light: M4 + extend)");
    for (uint8_t ch = 0; ch < LB_NCH; ch++) {
        const LbChan &k = c.ch[ch];
        o.print("  "); o.print(ch);
        if (ch) { o.print(" src="); o.print(k.src); o.print(" n="); o.print(k.count); o.print(" fx="); o.print(k.fx); }
        o.print(" max="); o.print(k.max); o.print(" ord="); o.print(k.order & 1); o.print(" gam="); o.print(k.gamma);
        if (ch) { o.print(" rev="); o.print((k.order & LB_ORDER_REV) ? 1 : 0); }
        if (ch) {
            char hex[8]; static const char H[] = "0123456789abcdef";
            for (uint8_t j = 0; j < 3; j++) { hex[j * 2] = H[k.col[j] >> 4]; hex[j * 2 + 1] = H[k.col[j] & 15]; }
            hex[6] = 0;
            o.print(" col="); o.print(hex);
            for (uint8_t j = 0; j < 3; j++) { hex[j * 2] = H[c.kcol[ch][j] >> 4]; hex[j * 2 + 1] = H[c.kcol[ch][j] & 15]; }
            o.print(" kfx="); o.print(c.kfx[ch]); o.print(" kcol="); o.print(hex);
            o.print("   ("); o.print(SRC[k.src]); o.print(", "); o.print(FX[k.fx]); o.print((k.order & 1) ? ", RGB" : ", GRB"); if (k.order & LB_ORDER_REV) o.print(", reversed");
            o.print(lb_rail_of[ch] ? ", rail B)" : ", rail A)");
        } else o.print("   (buttons 1-9, WS2811 x9, rail A)");
        o.println();
    }
    o.print("  estimate: rail A "); o.print(s.ua_a / 1000u); o.print(" mA, rail B "); o.print(s.ua_b / 1000u);
    o.print(" mA, 24 V side "); o.print(s.ua_24 / 1000u); o.print(" mA (limit 12 V total "); o.print(s.lim12_ua / 1000u);
    o.print(" mA), brightness scale "); o.print(s.k); o.println("/1024");
}

LedBusClass LedBus;
#endif
