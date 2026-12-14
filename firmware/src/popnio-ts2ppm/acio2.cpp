#include "acio2.h"
#include <string.h>
#include <hardware/structs/uart.h>

#define AC_SOF 0xAA
#define AC_ESC 0xFF
#define AC_CMD_ASSIGN_ADDRS 0x0001
#define AC_CMD_GET_VERSION  0x0002
#define AC_CMD_START_UP     0x0003
#define AC_RESET_ZEROS      525          // aciodrv_device_reset: 0x00 ×525 뒤 브레이크

AcioHost Acio;

void AcioHost::begin(SerialUART &port, uart_inst_t *uart, uint8_t tx_pin, uint8_t rx_pin) {
    port_ = &port; uart_ = uart; rx_pin_ = rx_pin;
    // 핀은 여기서 한 번만 UART 기능으로 잡는다. 이 파일은 그 뒤로 핀 모드를 절대 건드리지 않는다 — 브레이크는 UART 자체 기능(LCR_H.BRK)으로 만든다
    port_->setTX(tx_pin);
    port_->setRX(rx_pin);
    port_->setFIFOSize(256);           // IRQ 수신 큐 (GET_VERSION 응답 44 B 등 여유 있게)
    port_->begin(ACIO_BAUD);
    txq_head_ = txq_tail_ = 0;
    resetParser();
    state_ = IDLE;
    next_retry_ms_ = millis() + ACIO_FIRST_TRY_MS;
}

// ---------------------------------------------------------------- 수신 경로 자가진단 (acio2.h)
static uint8_t st_send4(SerialUART *port) {
    while (port->available() > 0) port->read();
    static const uint8_t pat[4] = {0x55, 0x33, 0x0F, 0x5A};
    for (uint8_t i = 0; i < 4; i++) port->write(pat[i]);          // FIFO 32 B 라 블로킹 없음
    delay(4);                                                      // 4 B = 0.7 ms , 넉넉히
    uint8_t n = 0;
    for (uint8_t i = 0; i < 4 && port->available() > 0; i++) if ((uint8_t)port->read() == pat[i]) n++;
    while (port->available() > 0) port->read();
    return n;
}

AcioHost::SelfTest AcioHost::selfTest() {
    SelfTest r = {false, 0, 0, 0, 0};
    if (!port_ || state_ != IDLE) return r;
    r.ran = true;
    r.rx_idle = gpio_get(rx_pin_) ? 1 : 0;
    hw_set_bits(&uart_get_hw(uart_)->cr, UART_UARTCR_LBE_BITS);   // 내부 루프백: TX → RX 를 칩 안에서 잇는다 (핀 무관)
    r.internal = st_send4(port_);
    hw_clear_bits(&uart_get_hw(uart_)->cr, UART_UARTCR_LBE_BITS);
    delay(2);
    r.external = st_send4(port_);
    uart_set_break(uart_, true); delay(3);
    r.rx_break = gpio_get(rx_pin_) ? 1 : 0;
    uart_set_break(uart_, false); delay(3);
    while (port_->available() > 0) port_->read();
    return r;
}

// ---------------------------------------------------------------- 유닛 탐색 (acio2.h, 진단 전용·블로킹)
struct ProbeAcc { uint32_t edges; uint16_t total; uint8_t n; uint8_t buf[24]; };
static void pr_listen(SerialUART *p, uint8_t pin, uint32_t ms, ProbeAcc &a) {
    uint32_t t = millis(); bool last = gpio_get(pin);
    do {
        bool v = gpio_get(pin); if (v != last) { a.edges++; last = v; }
        while (p->available() > 0) { uint8_t c = (uint8_t)p->read(); a.total++; if (a.n < sizeof(a.buf)) a.buf[a.n++] = c; }
    } while (millis() - t < ms);
}
static void pr_print(Print &out, uint32_t baud, const char *tag, const ProbeAcc &a) {
    out.print("ACIO probe "); out.print(baud); out.print(' '); out.print(tag); out.print(": edges "); out.print(a.edges);
    out.print(", rx "); out.print(a.total); out.print(':');
    for (uint8_t i = 0; i < a.n; i++) { out.print(' '); if (a.buf[i] < 16) out.print('0'); out.print(a.buf[i], HEX); }
    out.println();
}
// 0xAA ×ACIO_SOF_BURST 를 틈 없이 (FIFO 32 B 에 한 번에 들어간다 — 직전 묶음은 100 ms 전이라 FIFO 는 비어 있음)
static void pr_burst(SerialUART *p) { for (uint8_t i = 0; i < ACIO_SOF_BURST; i++) p->write((uint8_t)0xAA); }
// 번호 배정 프레임(AA 00 00 01 seq 01 00 sum)을 에코와 무관하게 한 번
static void pr_assign(SerialUART *p, uint8_t pin, Print &out, uint32_t baud, const char *tag) {
    static const uint8_t assign[8] = {0xAA, 0x00, 0x00, 0x01, 0x01, 0x01, 0x00, 0x03};
    ProbeAcc b = {};
    p->write(assign, sizeof(assign)); pr_listen(p, pin, 300, b);
    pr_print(out, baud, tag, b);
}

void AcioHost::probe(Print &out) {
    if (!port_ || state_ != IDLE) { out.println("ACIO probe: busy (init running or unit ready) - send 'p' again in 10 s"); return; }
    static const uint32_t bauds[5] = {57600, 38400, 115200, 19200, 9600};
    out.println("ACIO probe: start (up to 30 s, inputs paused)");
    for (uint8_t k = 0; k < 5; k++) {
        uart_set_baudrate(uart_, bauds[k]); delay(5);
        while (port_->available() > 0) port_->read();
        ProbeAcc a = {}; pr_listen(port_, rx_pin_, 300, a); pr_print(out, bauds[k], "listen", a);
        ProbeAcc s = {};                                                          // 예전 방식: 0xAA 하나씩, 20 ms 간격
        for (uint8_t i = 0; i < 10; i++) { port_->write((uint8_t)0xAA); pr_listen(port_, rx_pin_, 20, s); }
        pr_print(out, bauds[k], "AA single x10 (no reset)", s);
        ProbeAcc g = {};                                                          // 게임 방식: 0xAA ×20 묶음, 100 ms 간격
        for (uint8_t i = 0; i < 5; i++) { pr_burst(port_); pr_listen(port_, rx_pin_, ACIO_SOF_PERIOD_MS, g); }
        pr_print(out, bauds[k], "AAx20 burst x5 (no reset)", g);
        pr_assign(port_, rx_pin_, out, bauds[k], "assign (no echo wait)");
    }
    uart_set_baudrate(uart_, ACIO_BAUD); delay(5);
    for (uint16_t i = 0; i < AC_RESET_ZEROS; i++) port_->write((uint8_t)0);      // FIFO 가 차면 잠깐씩 블로킹 (약 90 ms)
    delay(20);
    ProbeAcc z = {}; uart_set_break(uart_, true); pr_listen(port_, rx_pin_, ACIO_BREAK_MS, z); uart_set_break(uart_, false);
    pr_print(out, ACIO_BAUD, "reset: during break", z);
    ProbeAcc w = {}; pr_listen(port_, rx_pin_, ACIO_AFTER_BREAK_MS, w); pr_print(out, ACIO_BAUD, "reset: after break", w);
    {   // 게임과 같은 동기: 0xAA ×20 묶음을 100 ms 마다, 0xAA 가 ACIO_SOF_NEED 개 쌓이거나 16 s 가 지날 때까지
        ProbeAcc g = {}; uint32_t t = millis(); int32_t first_ms = -1; uint16_t bursts = 0;
        while (millis() - t < ACIO_SOF_TIMEOUT_MS && g.total < ACIO_SOF_NEED) {
            pr_burst(port_); bursts++;
            pr_listen(port_, rx_pin_, ACIO_SOF_PERIOD_MS, g);
            if (first_ms < 0 && g.total > 0) first_ms = (int32_t)(millis() - t);
        }
        pr_print(out, ACIO_BAUD, "reset: AAx20 burst", g);
        out.print("ACIO probe reset: bursts sent "); out.print(bursts); out.print(", first rx after "); out.print(first_ms); out.println(" ms (-1 = none)");
        ProbeAcc d = {}; pr_listen(port_, rx_pin_, ACIO_SOF_DRAIN_MS, d);         // 남은 에코 버림
    }
    pr_assign(port_, rx_pin_, out, ACIO_BAUD, "reset: assign");
    while (port_->available() > 0) port_->read();
    resetParser();
    next_retry_ms_ = millis() + 5000;                                             // 5 s 뒤 평소 초기화를 다시 시도
    out.println("ACIO probe: done");
}

// ---------------------------------------------------------------- 칸별 색 명령 시험 (acio2.h, 진단 전용·블로킹)
// libacio 의 ac_io_hdxs_led_set_rgb_mask 는 raw[0] = 0x40 | (flag ? 8 : 0) | mask(3비트), raw[1..2] = 0, raw[3..9] = LED 비트 로 보낸다.
// 게임(popn22.dll · popn21.dll · popn20.dll)은 이 명령을 부르지 않아 뜻을 알 길이 없다 → 유닛에 직접 보내고 사람이 눈으로 본다.
// 1차 시험(11-15, build 1115f~i): 칸을 하나도 켜지 않은 채 rgb_mask 만 보냈더니 아무것도 안 켜졌고, 끝의 set_pattern 빨강 4칸만 보였다.
//   → rgb_mask 는 칸을 켜는 명령이 아니다. 이름대로 "켜진 칸의 색 채널을 가리는 마스크"일 수 있다 → 2차 시험은 32칸을 흰색으로 다 켜 놓고 마스크를 건다.
// 2차 시험 끝에는 set_pattern 두 가지 · 세 가지를 번갈아 빠르게 보내는 단계도 있다 (마스크가 안 되면 남는 길 = 번갈아 보내기. 깜빡임이 어느 정도인지 본다).
static void hx_frame(uint8_t b0, uint8_t b1, uint8_t b2, uint32_t leds, uint8_t raw[10]) {   // leds: bit n-1 = Top LED n
    uint32_t hi = 0;                                                                         // hi 의 bit31 = Top LED 1 (sendLedFrame 과 같은 배치)
    for (uint8_t i = 0; i < 32; i++) if (leds & (1u << i)) hi |= 1u << (31 - i);
    raw[0] = b0; raw[1] = b1; raw[2] = b2;
    raw[3] = (uint8_t)(hi >> 24); raw[4] = (uint8_t)(hi >> 16); raw[5] = (uint8_t)(hi >> 8); raw[6] = (uint8_t)hi;
    raw[7] = raw[8] = raw[9] = 0;
}

void AcioHost::rgbTest(Print &out) {
    if (!port_ || state_ != READY) { out.println("ACIO rgbtest: unit not ready (wait for 'ACIO top LED: ready')"); return; }
    struct Step { const char *name; uint8_t b0, b1, b2; uint32_t leds; };
    static const Step steps[] = {
        {"1  pattern WHITE, all 32 lit",                    0x3F, 0xFF, 0xFF, 0xFFFFFFFFu},
        {"2  rgbmask flag=1 mask=1, LED 1-8",               0x49, 0x00, 0x00, 0x000000FFu},
        {"3  rgbmask flag=1 mask=2, LED 9-16",              0x4A, 0x00, 0x00, 0x0000FF00u},
        {"4  rgbmask flag=1 mask=4, LED 17-24",             0x4C, 0x00, 0x00, 0x00FF0000u},
        {"5  rgbmask flag=0 mask=7, LED 25-32",             0x47, 0x00, 0x00, 0xFF000000u},
        {"6  pattern WHITE, all 32 lit again",              0x3F, 0xFF, 0xFF, 0xFFFFFFFFu},
        {"7  pattern off",                                  0x20, 0x00, 0x00, 0x00000000u},
    };
    out.println("ACIO rgbtest: start (7 steps x 4 s, then 2 fast-alternate steps x 6 s; inputs paused) - watch the top LEDs");
    led_outstanding_ = false; wait_cmd_ = 0;
    for (uint8_t k = 0; k < sizeof(steps) / sizeof(steps[0]); k++) {
        const Step &s = steps[k];
        uint8_t raw[10]; hx_frame(s.b0, s.b1, s.b2, s.leds, raw);
        uint8_t p[10]; encodeHdxs(raw, p);
        while (port_->available() > 0) port_->read();
        out.print("ACIO rgbtest step "); out.print(s.name); out.print(" : raw");
        for (uint8_t i = 0; i < 7; i++) { out.print(' '); if (raw[i] < 16) out.print('0'); out.print(raw[i], HEX); }
        bool sent = sendFrame(1, AC_CMD_HDXS_SET_PATTERN, p, sizeof(p));
        uint8_t rx[12], n = 0;
        uint32_t t = millis();
        while (millis() - t < 4000) {
            pumpTx();
            while (port_->available() > 0) { uint8_t c = (uint8_t)port_->read(); rx_count_++; if (n < sizeof(rx)) rx[n++] = c; }
        }
        out.print(sent ? " -> reply" : " -> NOT SENT, reply");
        for (uint8_t i = 0; i < n; i++) { out.print(' '); if (rx[i] < 16) out.print('0'); out.print(rx[i], HEX); }
        out.println(n ? "" : " (none)");
    }
    // 번갈아 보내기: set_pattern 을 색마다 한 프레임씩, 회신이 오는 대로(최대 15 ms 기다림) 다음 프레임. 6 s 동안 몇 프레임 갔는지 적는다
    static const Step mux2[] = { {"", 0x3F, 0xC0, 0x00, 0x0000FFFFu},     // 빨강, LED 1-16
                                 {"", 0x20, 0x00, 0x7F, 0xFFFF0000u} };   // 파랑, LED 17-32
    static const Step mux3[] = { {"", 0x3F, 0xC0, 0x00, 0x000003FFu},     // 빨강, LED 1-10
                                 {"", 0x20, 0x3F, 0x80, 0x003FFC00u},     // 초록, LED 11-22
                                 {"", 0x20, 0x00, 0x7F, 0xFFC00000u} };   // 파랑, LED 23-32
    for (uint8_t m = 0; m < 2; m++) {
        const Step *set = m == 0 ? mux2 : mux3; uint8_t cnt = m == 0 ? 2 : 3;
        out.println(m == 0 ? "ACIO rgbtest step 8  fast alternate: RED LED 1-16 / BLUE LED 17-32 (6 s)"
                           : "ACIO rgbtest step 9  fast alternate: RED 1-10 / GREEN 11-22 / BLUE 23-32 (6 s)");
        uint32_t frames = 0, replies = 0, t = millis(); uint8_t k = 0;
        while (millis() - t < 6000) {
            uint8_t raw[10]; hx_frame(set[k].b0, set[k].b1, set[k].b2, set[k].leds, raw);
            uint8_t p[10]; encodeHdxs(raw, p);
            if (!sendFrame(1, AC_CMD_HDXS_SET_PATTERN, p, sizeof(p))) { pumpTx(); continue; }
            frames++; k = (uint8_t)((k + 1) % cnt);
            uint32_t t1 = millis(); uint8_t got = 0; uint32_t last_rx = 0;
            while (millis() - t1 < 15) {                                  // 회신(9 B 안팎)이 다 오고 1 ms 조용하면 다음 프레임
                pumpTx();
                while (port_->available() > 0) { port_->read(); rx_count_++; got++; last_rx = millis(); }
                if (got >= 8 && millis() - last_rx >= 1) break;
            }
            if (got >= 8) replies++;
        }
        out.print("ACIO rgbtest   frames sent "); out.print(frames); out.print(", replies "); out.print(replies); out.println(" in 6 s");
    }
    {   // 끄기
        uint8_t raw[10]; hx_frame(0x20, 0, 0, 0, raw); uint8_t p[10]; encodeHdxs(raw, p);
        sendFrame(1, AC_CMD_HDXS_SET_PATTERN, p, sizeof(p));
        uint32_t t = millis(); while (millis() - t < 50) { pumpTx(); while (port_->available() > 0) { port_->read(); rx_count_++; } }
    }
    resetParser();
    sent_bits_ = 0xFFFFFFFFu; led_dirty_ = true; led_misses_ = 0;                    // 평소 패턴을 다음 poll 에서 다시 보낸다
    last_send_ms_ = millis(); t0_ = last_send_ms_;
    out.println("ACIO rgbtest: done");
}

// ---------------------------------------------------------------- 원시 프레임 (acio2.h): 큐 · 바로 보내기 · 멈춤
void AcioHost::setRawMode(bool on) {
    if (on == raw_mode_) return;
    raw_mode_ = on; rawq_head_ = 0; rawq_n_ = 0;
    if (!on) { sent_bits_ = ~want_bits_; led_dirty_ = true; }   // 평소 경로로 돌아오면 지금 패턴을 무조건 다시 보낸다
}
bool AcioHost::rawQueue(const uint8_t raw[10]) {
    if (state_ != READY || !raw_mode_ || rawq_n_ >= ACIO_RAWQ_SIZE) return false;
    memcpy(rawq_[(uint8_t)((rawq_head_ + rawq_n_) % ACIO_RAWQ_SIZE)], raw, 10);
    rawq_n_++;
    return true;
}
void AcioHost::sendRawFrame(uint32_t now) {
    uint8_t p[10]; encodeHdxs(rawq_[rawq_head_], p);
    if (!sendFrame(1, AC_CMD_HDXS_SET_PATTERN, p, sizeof(p))) return;   // 송신 링이 모자라면 다음 poll 에
    rawq_head_ = (uint8_t)((rawq_head_ + 1) % ACIO_RAWQ_SIZE); rawq_n_--;
    led_outstanding_ = true; wait_cmd_ = AC_CMD_HDXS_SET_PATTERN;
    last_send_ms_ = now; t0_ = now;
}
void AcioHost::hold(uint32_t ms) {
    hold_ = ms != 0; hold_until_ = millis() + ms;
    if (!hold_) { sent_bits_ = ~want_bits_; led_dirty_ = true; }
}
// 진단: raw 10 B 를 바로 보내고 회신을 60 ms 기다려 찍는다 (블로킹). 그 뒤 60 s 동안 평소 LED 프레임 · 레일 프레임을 멈춘다
void AcioHost::rawSendNow(const uint8_t raw[10], Print &out) {
    if (!port_ || state_ != READY) { out.println("ACIO raw: unit not ready (wait for 'ACIO top LED: ready')"); return; }
    uint32_t t = millis();
    while (millis() - t < 40 && (led_outstanding_ || !txIdle())) {      // 가던 프레임과 그 회신이 지나가길 잠깐 기다림
        pumpTx();
        while (port_->available() > 0) { rx_count_++; if (feed((uint8_t)port_->read())) handleFrame(millis()); }
    }
    led_outstanding_ = false; wait_cmd_ = 0; rawq_head_ = 0; rawq_n_ = 0;
    while (port_->available() > 0) port_->read();
    uint8_t p[10]; encodeHdxs(raw, p);
    out.print("ACIO raw:");
    for (uint8_t i = 0; i < 10; i++) { out.print(' '); if (raw[i] < 16) out.print('0'); out.print(raw[i], HEX); }
    bool sent = sendFrame(1, AC_CMD_HDXS_SET_PATTERN, p, sizeof(p));
    uint8_t rx[12], n = 0;
    t = millis();
    while (millis() - t < 60) {
        pumpTx();
        while (port_->available() > 0) { uint8_t c = (uint8_t)port_->read(); rx_count_++; if (n < sizeof(rx)) rx[n++] = c; }
    }
    out.print(sent ? " -> reply" : " -> NOT SENT, reply");
    for (uint8_t i = 0; i < n; i++) { out.print(' '); if (rx[i] < 16) out.print('0'); out.print(rx[i], HEX); }
    out.println(n ? "  (normal LED frames held 60 s; send x alone to release)" : " (none)");
    resetParser();
    led_misses_ = 0;
    hold(60000);
    last_send_ms_ = millis(); t0_ = last_send_ms_;
}

// ---------------------------------------------------------------- 송신
static uint8_t put_esc(uint8_t *dst, uint8_t b) {
    if (b == AC_SOF || b == AC_ESC) { dst[0] = AC_ESC; dst[1] = (uint8_t)~b; return 2; }
    dst[0] = b; return 1;
}

// 프레임을 통째로 조립해 송신 링에 넣는다. flush() 없음. 링 여유가 모자라면 아무것도 쓰지 않고 false (seq 도 안 올림)
bool AcioHost::sendFrame(uint8_t addr, uint16_t cmd, const uint8_t *payload, uint8_t n) {
    if (!port_ || n > ACIO_MAX_PAYLOAD) return false;
    uint8_t buf[1 + 2 * (5 + ACIO_MAX_PAYLOAD + 1)];   // 전부 이스케이프돼도 들어가는 크기
    uint8_t hdr[5] = {addr, (uint8_t)(cmd >> 8), (uint8_t)(cmd & 0xFF), seq_, n};
    uint8_t sum = 0, len = 0;
    buf[len++] = AC_SOF;
    for (uint8_t i = 0; i < 5; i++) { len += put_esc(&buf[len], hdr[i]); sum += hdr[i]; }
    for (uint8_t i = 0; i < n; i++) { len += put_esc(&buf[len], payload[i]); sum += payload[i]; }
    len += put_esc(&buf[len], sum);
    if (txFree() < len) return false;
    for (uint8_t i = 0; i < len; i++) txPush(buf[i]);
    seq_++; tx_count_++;
    pumpTx();
    return true;
}

// 송신 링 → UART FIFO. 자리가 있는 만큼만, 블로킹 없음
void AcioHost::pumpTx() {
    while (txq_head_ != txq_tail_ && port_->availableForWrite() > 0) {
        port_->write(txq_[txq_tail_]);
        txq_tail_ = (uint8_t)((txq_tail_ + 1) & (ACIO_TXQ_SIZE - 1));
    }
}

bool AcioHost::txIdle() const {
    uint32_t fr = uart_get_hw(uart_)->fr;
    return txq_head_ == txq_tail_ && (fr & UART_UARTFR_TXFE_BITS) && !(fr & UART_UARTFR_BUSY_BITS);
}

// ---------------------------------------------------------------- 수신 파서
void AcioHost::resetParser() { rx_n_ = 0; rx_expected_ = 5; rx_in_frame_ = false; rx_esc_ = false; }

// 한 바이트씩. 0xAA 는 항상 새 프레임 시작(연속 0xAA 도 됨), 0xFF 는 이스케이프(다음 바이트의 보수가 실제 값).
// 본문 안의 0xAA/0xFF 는 반드시 이스케이프돼 오므로 날 0xAA 가 중간에 오면 깨진 프레임을 버리고 새로 시작한다.
// nbytes 가 ACIO_MAX_PAYLOAD 를 넘거나 버퍼를 넘치려 하면 프레임을 버린다 (버퍼 밖을 절대 쓰지 않음)
bool AcioHost::feed(uint8_t c) {
    if (c == AC_SOF) { rx_n_ = 0; rx_expected_ = 5; rx_in_frame_ = true; rx_esc_ = false; return false; }
    if (!rx_in_frame_) return false;
    if (c == AC_ESC && !rx_esc_) { rx_esc_ = true; return false; }
    if (rx_esc_) { c = (uint8_t)~c; rx_esc_ = false; }
    if (rx_n_ >= sizeof(rx_buf_)) { resetParser(); return false; }
    rx_buf_[rx_n_++] = c;
    if (rx_n_ == 5) {
        uint8_t nb = rx_buf_[4];
        if (nb > ACIO_MAX_PAYLOAD) { resetParser(); return false; }
        rx_expected_ = 5 + nb;
    }
    if (rx_n_ == rx_expected_ + 1) {              // 체크섬까지 다 옴
        rx_in_frame_ = false;
        uint8_t sum = 0;
        for (uint8_t i = 0; i < rx_expected_; i++) sum += rx_buf_[i];
        return sum == rx_buf_[rx_expected_];
    }
    return false;
}

// ---------------------------------------------------------------- 상태 머신
void AcioHost::startInit(uint32_t now) {
    node_count_ = 0; enum_count_ = 0; cur_node_ = 0; wait_cmd_ = 0;
    led_outstanding_ = false; led_misses_ = 0;
    rawq_head_ = 0; rawq_n_ = 0; fast_ok_ = false; hold_ = false;
    resetParser();
    zeros_left_ = AC_RESET_ZEROS;
    state_ = ZEROS; t0_ = now;
}

void AcioHost::fail(uint32_t now, uint8_t ev) {
    last_fail_state_ = (uint8_t)state_;
    node_count_ = 0; wait_cmd_ = 0; led_outstanding_ = false;
    state_ = IDLE; next_retry_ms_ = now + ACIO_RETRY_MS;
    if (ev == EV_INIT_FAIL && init_fail_count_ < 255) init_fail_count_++;
    events_ |= ev;
}

// 완성된 응답 프레임 처리. rx_buf_ = addr | cmd hi | cmd lo | seq | nbytes | payload…
void AcioHost::handleFrame(uint32_t now) {
    uint16_t cmd = ((uint16_t)rx_buf_[1] << 8) | rx_buf_[2];
    uint8_t  nb  = rx_buf_[4];
    const uint8_t *pl = &rx_buf_[5];
    // 응답 가려내기 — libacio 수신부(0x1000595e)와 같은 규칙: 주소의 bit7 이 선 프레임만 응답이다. 예외는 번호 배정(주소 0, cmd 0x0001)의 회신 하나.
    // bit7 이 없는 나머지는 우리가 보낸 요청이 돌아온 것 등이라 버린다. 그리고 기다리는 명령과는 cmd 아래 바이트만 견준다 — LED 명령(0x0112)은
    // 요청의 윗바이트가 0x01 인데 유닛이 회신에 그 바이트를 무엇으로 돌려주는지는 실물에서 본 적이 없다 (libacio 는 seq 와 주소로만 짝짓는다).
    if (!(rx_buf_[0] & 0x80) && !(rx_buf_[0] == 0 && cmd == AC_CMD_ASSIGN_ADDRS)) return;
    if (wait_cmd_ == 0 || rx_buf_[2] != (uint8_t)wait_cmd_) return;   // 기다리는 응답이 아니면 무시 (늦게 도착한 옛 응답 등)
    switch (state_) {
    case ASSIGN: {
        uint8_t count = nb >= 1 ? pl[0] : 0;
        if (count == 0) return;                           // 노드가 하나도 세지 않은 프레임 = 우리 요청이 그대로 돌아온 것. 진짜 회신을 더 기다린다 (없으면 500 ms 뒤 실패)
        if (count > ACIO_MAX_NODES) { fail(now, EV_INIT_FAIL); return; }
        enum_count_ = count; cur_node_ = 0;
        memset(nodes_, 0, sizeof(nodes_));
        wait_cmd_ = 0; state_ = VERSION; t0_ = now;
        break; }
    case VERSION: {
        // ac_io_version: type u32 BE, flag, major, minor, revision, product[4], date[16], time[16]
        if (nb >= 16) {
            AcioNodeInfo &ni = nodes_[cur_node_];
            ni.type = ((uint32_t)pl[0] << 24) | ((uint32_t)pl[1] << 16) | ((uint32_t)pl[2] << 8) | pl[3];
            ni.major = pl[5]; ni.minor = pl[6]; ni.revision = pl[7];
            memcpy(ni.product, &pl[8], 4); ni.product[4] = 0;
        }
        wait_cmd_ = 0; t0_ = now;
        if (++cur_node_ >= enum_count_) { cur_node_ = 0; state_ = STARTUP; }
        break; }
    case STARTUP:
        wait_cmd_ = 0; t0_ = now;
        if (++cur_node_ >= enum_count_) {
            node_count_ = enum_count_; init_fail_count_ = 0;
            led_misses_ = 0; led_outstanding_ = false;
            led_dirty_ = true;                              // 첫 패턴은 무조건 보냄
            last_send_ms_ = now - ACIO_LED_MIN_GAP_MS;
            state_ = READY; events_ |= EV_READY;
        }
        break;
    case READY:
        if (led_outstanding_) { led_outstanding_ = false; wait_cmd_ = 0; led_misses_ = 0; fast_ok_ = true; }
        break;
    default: break;
    }
}

void AcioHost::poll() {
    if (!port_) return;
    uint32_t now = millis();

    // 0) 송신 링에 남은 것을 FIFO 로
    pumpTx();

    // 1) 수신: 들어온 만큼만 처리
    while (port_->available() > 0) {
        uint8_t c = (uint8_t)port_->read();
        rx_count_++;
        switch (state_) {
        case SOF:                                                   // 0xAA 가 연속 ACIO_SOF_NEED 개 돌아오면 동기 성공 (다른 바이트가 끼면 다시 0 부터)
            if (c == AC_SOF) { if (++sof_seen_ >= ACIO_SOF_NEED) { t0_ = now; state_ = SOF_DRAIN; } }
            else sof_seen_ = 0;
            break;
        case SOF_DRAIN:                                             // 남은 에코를 버린다. 들어오는 동안은 조용한 시간을 다시 잰다
            t0_ = now;
            break;
        case ASSIGN: case VERSION: case STARTUP: case READY:
            if (feed(c)) handleFrame(now);
            break;
        default: break;                                             // IDLE/ZEROS/BREAK/AFTER_BREAK: 버림
        }
    }

    // 2) 상태 머신 한 단계
    switch (state_) {
    case IDLE:
        if ((int32_t)(now - next_retry_ms_) >= 0) startInit(now);
        break;
    case ZEROS:                                                     // 0x00 ×525 를 FIFO 여유만큼 나눠 넣는다 (링은 비어 있음)
        while (zeros_left_ > 0 && port_->availableForWrite() > 0) { port_->write((uint8_t)0); zeros_left_--; }
        if (zeros_left_ == 0 && txIdle()) {                         // 다 나간 뒤 UART 브레이크 시작 (TX 가 LOW 로 유지됨)
            uart_set_break(uart_, true); t0_ = now; state_ = BREAK;
        }
        break;
    case BREAK:
        if ((int32_t)(now - t0_) >= ACIO_BREAK_MS) { uart_set_break(uart_, false); t0_ = now; state_ = AFTER_BREAK; }
        break;
    case AFTER_BREAK:
        if ((int32_t)(now - t0_) >= ACIO_AFTER_BREAK_MS) {
            sof_round_ = 0; sof_seen_ = 0; sof_t0_ = now; t0_ = now - ACIO_SOF_PERIOD_MS; state_ = SOF;
        }
        break;
    case SOF:                                                       // 100 ms 마다 0xAA ×20 을 틈 없이 (송신 링 → FIFO), 한 회 16 s, 3회
        if ((int32_t)(now - sof_t0_) >= ACIO_SOF_TIMEOUT_MS) {
            if (++sof_round_ >= ACIO_SOF_ROUNDS) { fail(now, EV_INIT_FAIL); break; }
            sof_seen_ = 0; sof_t0_ = now;                           // libacio "init retry": 리셋 없이 동기만 다시
        }
        if ((int32_t)(now - t0_) >= ACIO_SOF_PERIOD_MS && txFree() >= ACIO_SOF_BURST) {
            for (uint8_t i = 0; i < ACIO_SOF_BURST; i++) txPush(AC_SOF);
            pumpTx(); t0_ = now;
        }
        break;
    case SOF_DRAIN:                                                 // 수신이 50 ms 조용해지면 번호 배정으로 (보내던 묶음의 에코가 다 지나간 뒤)
        if ((int32_t)(now - t0_) >= ACIO_SOF_DRAIN_MS) { resetParser(); wait_cmd_ = 0; state_ = ASSIGN; t0_ = now; }
        break;
    case ASSIGN: case VERSION: case STARTUP:
        if (wait_cmd_ == 0) {                                       // 이 단계의 명령을 보낼 차례 (링이 모자라면 다음 poll 에)
            uint16_t cmd = (state_ == ASSIGN) ? AC_CMD_ASSIGN_ADDRS : (state_ == VERSION) ? AC_CMD_GET_VERSION : AC_CMD_START_UP;
            uint8_t addr = (state_ == ASSIGN) ? 0x00 : (uint8_t)(cur_node_ + 1);
            uint8_t p0 = 0;
            bool ok = (state_ == ASSIGN) ? sendFrame(addr, cmd, &p0, 1) : sendFrame(addr, cmd, nullptr, 0);
            if (ok) { wait_cmd_ = cmd; t0_ = now; }
        }
        // t0_ = 이 단계에 들어온 시각 또는 마지막 송신 시각. 응답이 없든 송신을 못 하든 500 ms 넘으면 실패
        if ((int32_t)(now - t0_) >= ACIO_INIT_REPLY_MS) fail(now, EV_INIT_FAIL);
        break;
    case READY:
        if (led_outstanding_ && (int32_t)(now - t0_) >= ACIO_LED_REPLY_MS) {   // 응답 없음 = 1회 실패
            led_outstanding_ = false; wait_cmd_ = 0; fast_ok_ = false;
            if (++led_misses_ >= ACIO_LED_MISS_LIMIT) { fail(now, EV_LOST); break; }
        }
        if (hold_ && (int32_t)(now - hold_until_) >= 0) { hold_ = false; sent_bits_ = ~want_bits_; led_dirty_ = true; }
        if (led_outstanding_ || hold_) break;                           // 멈춤(진단 x 명령 뒤 60 s): 아무 LED 프레임도 안 보낸다
        if (raw_mode_) {                                                // 원시 모드: 큐에 든 것만, 회신을 받았으면 바로 이어서
            if (rawq_n_ && (int32_t)(now - last_send_ms_) >= (fast_ok_ ? ACIO_RAW_FAST_GAP_MS : ACIO_LED_MIN_GAP_MS)) sendRawFrame(now);
        } else if ((int32_t)(now - last_send_ms_) >= ACIO_LED_MIN_GAP_MS) {
            if (led_dirty_ || (int32_t)(now - last_send_ms_) >= ACIO_LED_KEEPALIVE_MS) sendLedFrame(now);
        }
        break;
    }
}

// ---------------------------------------------------------------- 상판 LED
void AcioHost::encodeHdxs(const uint8_t raw[10], uint8_t out[10]) {
    // libacio.dll sub_10019180 을 그대로: 80비트 값을 32/24/24 비트 세 조각으로 두고 254 로 10번 나눈 나머지를 뒤에서부터 채움
    uint32_t a = ((uint32_t)raw[0] << 24) | ((uint32_t)raw[1] << 16) | ((uint32_t)raw[2] << 8) | raw[3];
    uint32_t b = ((uint32_t)raw[4] << 16) | ((uint32_t)raw[5] << 8) | raw[6];
    uint32_t c = ((uint32_t)raw[7] << 16) | ((uint32_t)raw[8] << 8) | raw[9];
    for (int i = 0; i < 10; i++) {
        uint32_t r1 = a % 254; a /= 254;
        b += r1 << 24;
        uint32_t r2 = b % 254; b /= 254;
        c += r2 << 24;
        uint32_t d = c % 254; c /= 254;
        if (d >= 0xAA) d++;
        out[9 - i] = (uint8_t)d;
    }
}

// 기록만. 유닛에 실제로 간 값(7비트 색 기준)과 같으면 보낼 게 없다
void AcioHost::setTopLed(uint32_t bits, uint8_t r, uint8_t g, uint8_t b) {
    want_bits_ = bits; want_rgb_[0] = r; want_rgb_[1] = g; want_rgb_[2] = b;
    led_dirty_ = !(bits == sent_bits_ && (r >> 1) == (sent_rgb_[0] >> 1) && (g >> 1) == (sent_rgb_[1] >> 1) && (b >> 1) == (sent_rgb_[2] >> 1));
}

void AcioHost::sendLedFrame(uint32_t now) {
    // ac_io_hdxs_led_set_pattern(index, r, g, b, led_bits): r,g,b 0~127 → 우리 0~255 를 반으로
    uint8_t r7 = want_rgb_[0] >> 1, g7 = want_rgb_[1] >> 1, b7 = want_rgb_[2] >> 1;
    // led_bits: Top LED n (bits 의 bit n-1) → 64비트의 bit (56-n). 상위 7바이트만 쓰임 → raw[3..9] 는 bit55..0
    uint32_t hi = 0;   // bit55..24 (Top LED 1..32) — hi 의 bit31 = Top LED 1
    for (uint8_t i = 0; i < 32; i++) if (want_bits_ & (1u << i)) hi |= 1u << (31 - i);
    uint8_t raw[10] = {
        (uint8_t)(0x20 | ((r7 & 0x7C) >> 2)),
        (uint8_t)(((r7 & 3) << 6) | ((g7 & 0x7E) >> 1)),
        (uint8_t)(((g7 & 1) << 7) | (b7 & 0x7F)),
        (uint8_t)(hi >> 24), (uint8_t)(hi >> 16), (uint8_t)(hi >> 8), (uint8_t)hi,
        0, 0, 0 };
    uint8_t p[10]; encodeHdxs(raw, p);                 // base-254 → payload 에 0xAA/0xFF 없음 → 프레임 ≤ 19 B
    if (!sendFrame(1, AC_CMD_HDXS_SET_PATTERN, p, sizeof(p))) return;   // 링이 모자라면 다음 poll 에
    sent_bits_ = want_bits_; memcpy(sent_rgb_, want_rgb_, 3);
    led_dirty_ = false; led_outstanding_ = true; wait_cmd_ = AC_CMD_HDXS_SET_PATTERN;
    last_send_ms_ = now; t0_ = now;
}
