/*
 * pca9685 — PCA9685 16ch PWM 최소 드라이버 (popnio-ts2ppm: 램프·우퍼·코인 카운터·블로커·코인 램프·팝군 띠 출력 전부가 이 칩 둘로 나간다)
 *
 *  - PWM 1 kHz: 내부 25 MHz 오실레이터, PRESCALE = round(25e6 / (4096 × 1000)) − 1 = 5 (실제 약 1017 Hz)
 *  - MODE2 OUTDRV=1(토템폴), INVRT=0, OCH=0(STOP 에서 16채널 동시 갱신) → 출력은 로우사이드 MOSFET 게이트(액티브 HIGH)
 *  - 채널 값은 0~255: 0 = 완전 OFF(LEDn_OFF_H bit4), 255 = 완전 ON(LEDn_ON_H bit4), 그 밖은 12비트 듀티 v×4095/255
 *  - 전송은 칩당 16채널 64 B 를 레지스터 자동증가(AI) 로 한 트랜잭션(66 B, 400 kHz 에서 약 1.6 ms)에 쓴다. 바뀐 칩만, 칩당 최소 1 ms 간격.
 *    기본(PCA_ASYNC 1)은 arduino-pico Wire 의 DMA 비동기 쓰기(writeAsync/finishedAsync)라 250 µs 스캔 루프를 막지 않는다. 두 칩이 한 버스라
 *    한 번에 하나만 보내고 라운드로빈. PCA_ASYNC 0 이면 endTransmission() 동기(디버그용, 스캔이 약 1.6 ms 멈춤).
 *  - NAK·버스 멈춤: 전송이 20 ms 안에 안 끝나면 abortAsync, TX_ABRT 는 완료 뒤 확인해 CLR_TX_ABRT 로 지운다 (지우지 않으면 TX FIFO 가 리셋에 묶여
 *    이후 전송이 전부 버려진다). 초기화에서 ACK 가 없는 칩은 present=false 로 두고 건드리지 않는다.
 *  - ~OE 핀은 기판에서 GND 에 묶여 있다고 가정 (출력 상시 유효).
 */
#pragma once
#include <Arduino.h>
#include <Wire.h>
#include <hardware/i2c.h>

#define PCA_MAX_CHIPS        2
#define PCA_PWM_HZ           1000
#define PCA_MIN_GAP_MS       1      // 칩당 전송 최소 간격
#define PCA_XFER_TIMEOUT_MS  20     // 전송 완료 감시 (정상 약 1.6 ms)
#ifndef PCA_ASYNC
#define PCA_ASYNC            1      // 1: Wire DMA 비동기 (루프 비블로킹). 0: 동기 endTransmission (디버그)
#endif

class Pca9685Bus {
public:
    // 동기 초기화 (SLEEP → PRESCALE → MODE2 → 깨움 → 500 µs → RESTART). wire 는 setSDA/setSCL/setClock/begin 이 끝난 상태로. 하나라도 ACK 하면 true
    bool begin(TwoWire &wire, i2c_inst_t *hw, const uint8_t *addrs, uint8_t n);
    // 채널 값 기록만 (0~255). 바뀌면 dirty. 실제 전송은 update()
    void set(uint8_t chip, uint8_t ch, uint8_t v);
    // 매 스캔 호출. 진행 중 전송 마무리 확인 + 바뀐 칩 하나 전송 시작. 절대 블로킹하지 않음 (PCA_ASYNC 1)
    void update();
    bool     present(uint8_t chip) const { return chip < n_ && chips_[chip].present; }
    uint16_t errors() const { return errors_; }      // NAK/타임아웃 누적
    uint32_t txCount() const { return tx_count_; }

private:
    struct Chip {
        uint8_t  addr = 0;
        bool     present = false, dirty = false;
        uint32_t last_start_ms = 0;
        uint8_t  want[16];
        uint8_t  txbuf[1 + 64];   // [LED0_ON_L][16 × ON_L ON_H OFF_L OFF_H] — DMA 중 건드리지 않음
    };
    bool writeReg(uint8_t addr, uint8_t reg, uint8_t val);
    void fill(Chip &c);
    TwoWire    *w_ = nullptr;
    i2c_inst_t *hw_ = nullptr;
    Chip        chips_[PCA_MAX_CHIPS];
    uint8_t     n_ = 0, next_ = 0;
    int8_t      busy_ = -1;           // DMA 전송 중인 칩 번호 (-1 = 없음)
    uint32_t    busy_since_ms_ = 0;
    uint16_t    errors_ = 0;
    uint32_t    tx_count_ = 0;
};
