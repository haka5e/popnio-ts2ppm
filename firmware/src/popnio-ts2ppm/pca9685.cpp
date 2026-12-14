#include "pca9685.h"
#include <string.h>

#define REG_MODE1          0x00
#define REG_MODE2          0x01
#define REG_LED0_ON_L      0x06
#define REG_ALL_LED_OFF_H  0xFD
#define REG_PRESCALE       0xFE
#define MODE1_RESTART      0x80
#define MODE1_AI           0x20
#define MODE1_SLEEP        0x10
#define MODE2_OUTDRV       0x04
#define PCA_OSC_HZ         25000000UL

bool Pca9685Bus::writeReg(uint8_t addr, uint8_t reg, uint8_t val) {
    w_->beginTransmission(addr); w_->write(reg); w_->write(val);
    return w_->endTransmission() == 0;
}

bool Pca9685Bus::begin(TwoWire &wire, i2c_inst_t *hw, const uint8_t *addrs, uint8_t n) {
    w_ = &wire; hw_ = hw; n_ = n > PCA_MAX_CHIPS ? PCA_MAX_CHIPS : n;
    // PRESCALE = round(osc / (4096 × f)) − 1  → 1 kHz: 5 (실제 25e6 / (4096 × 6) ≈ 1017 Hz)
    const uint32_t div = 4096UL * PCA_PWM_HZ;
    uint8_t prescale = (uint8_t)((PCA_OSC_HZ + div / 2) / div - 1);
    if (prescale < 3) prescale = 3;
    bool any = false;
    for (uint8_t i = 0; i < n_; i++) {
        Chip &c = chips_[i];
        c.addr = addrs[i]; memset(c.want, 0, sizeof(c.want)); c.dirty = true; c.last_start_ms = 0;
        bool ok = writeReg(c.addr, REG_ALL_LED_OFF_H, 0x10);          // 전채널 완전 OFF 부터
        ok = writeReg(c.addr, REG_MODE1, MODE1_AI | MODE1_SLEEP) && ok;   // PRESCALE 은 SLEEP 중에만 쓸 수 있다
        ok = writeReg(c.addr, REG_PRESCALE, prescale) && ok;
        ok = writeReg(c.addr, REG_MODE2, MODE2_OUTDRV) && ok;          // 토템폴, 비반전, STOP 에서 갱신, OUTNE=00
        ok = writeReg(c.addr, REG_MODE1, MODE1_AI) && ok;              // 깨움
        c.present = ok; any = any || ok;
    }
    delayMicroseconds(500);                                            // 오실레이터 기동 (데이터시트 §7.3.1.1)
    for (uint8_t i = 0; i < n_; i++) if (chips_[i].present) writeReg(chips_[i].addr, REG_MODE1, MODE1_AI | MODE1_RESTART);
    return any;
}

void Pca9685Bus::set(uint8_t chip, uint8_t ch, uint8_t v) {
    if (chip >= n_ || ch >= 16) return;
    Chip &c = chips_[chip];
    if (c.want[ch] == v) return;
    c.want[ch] = v; c.dirty = true;
}

// want[] → 레지스터 블록. 0 = 완전 OFF, 255 = 완전 ON, 그 밖은 ON=0 / OFF=v×4095/255
void Pca9685Bus::fill(Chip &c) {
    uint8_t *p = c.txbuf;
    *p++ = REG_LED0_ON_L;
    for (uint8_t ch = 0; ch < 16; ch++) {
        uint8_t v = c.want[ch]; uint16_t on = 0, off = 0;
        if (v == 0) off = 0x1000;
        else if (v == 255) on = 0x1000;
        else off = (uint16_t)(((uint32_t)v * 4095 + 127) / 255);
        *p++ = (uint8_t)on; *p++ = (uint8_t)(on >> 8); *p++ = (uint8_t)off; *p++ = (uint8_t)(off >> 8);
    }
}

void Pca9685Bus::update() {
    if (!w_ || n_ == 0) return;
    uint32_t now = millis();
#if PCA_ASYNC
    if (busy_ >= 0) {
        if (w_->finishedAsync()) {                                     // DMA 가 FIFO 에 다 넣음 (STOP 은 조금 뒤 — writeAsync 가 busIdle 로 확인)
            if (hw_->hw->tx_abrt_source) { (void)hw_->hw->clr_tx_abrt; errors_++; }   // NAK 등: 지워야 TX FIFO 가 풀린다
            busy_ = -1;
        } else if (now - busy_since_ms_ >= PCA_XFER_TIMEOUT_MS) {      // 끝나지 않음 → 버리고 복구
            w_->abortAsync(); (void)hw_->hw->clr_tx_abrt; errors_++;
            busy_ = -1;
        } else return;
    }
    for (uint8_t k = 0; k < n_; k++) {                                 // 라운드로빈으로 바뀐 칩 하나
        uint8_t i = (uint8_t)((next_ + k) % n_);
        Chip &c = chips_[i];
        if (!c.present || !c.dirty || (now - c.last_start_ms) < PCA_MIN_GAP_MS) continue;
        fill(c);
        if (!w_->writeAsync(c.addr, c.txbuf, sizeof(c.txbuf), true)) return;   // 버스가 아직 바쁨 → 다음 스캔에 (dirty 유지)
        c.dirty = false; c.last_start_ms = now;
        busy_ = (int8_t)i; busy_since_ms_ = now; tx_count_++; next_ = (uint8_t)(i + 1);
        return;
    }
#else
    for (uint8_t i = 0; i < n_; i++) {
        Chip &c = chips_[i];
        if (!c.present || !c.dirty || (now - c.last_start_ms) < PCA_MIN_GAP_MS) continue;
        fill(c);
        w_->beginTransmission(c.addr); w_->write(c.txbuf, sizeof(c.txbuf));
        if (w_->endTransmission() != 0) errors_++;
        c.dirty = false; c.last_start_ms = now; tx_count_++;
    }
#endif
}
