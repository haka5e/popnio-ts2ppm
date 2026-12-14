#include "hid2.h"
#include <string.h>
#include <stdio.h>
#include "device/usbd_pvt.h"          // usbd_edpt_stall / clear_stall / release (build 1129b)
#include "hardware/structs/usb.h"     // usb_hw->abort / abort_done
#include "pico/platform.h"            // rp2040_chip_version

// ---- HID 리포트 디스크립터 (부팅 시 조립) — popn_bridge v0.11 popn_hid.cpp 와 바이트 단위로 동일
// 입력 ID1: 버튼 16 + 패딩.  출력 ID2: on/off 48개(16 + 상판 LED 32) + 값 51개 (rev 6: 39 + 띠 4곳 12). 이름은 spice2x 팝픈 라이트와 동일.
// spice2x 는 범위형(Usage Min/Max + String Min/Max) 항목의 문자열 인덱스를 앞 그룹 개수를 누적해 계산해서 이름이 밀리므로,
// 출력은 항목마다 Usage + String Index(0x79) 를 따로 박는다 (spice2x 는 NotRange.StringIndex 를 그대로 씀).
static const char *const kBitNames[16] = {
    "Button 1", "Button 2", "Button 3", "Button 4", "Button 5", "Button 6", "Button 7", "Button 8", "Button 9",
    "Coin Blocker", "Coin Counter", "Coin Lamp", "Spare Out 1", "Spare Out 2", "Spare Out 3", "Spare Out 4"};
static char kName[20];
#define STR_BIT0    0x10    // 문자열 인덱스: on/off 16 → 0x10~0x1F, Top LED 32 → 0x20~0x3F, Button RGB 27 → 0x40~0x5A, 우퍼 3 → 0x5B~0x5D, 탑 RGB 3 → 0x5E~0x60, 팝군 RGB 6 → 0x61~0x66
#define STR_TOP0    0x20
#define STR_BRGB0   0x40
#define STR_WOOF0   0x5B
#define STR_TRGB0   0x5E
#define STR_POPK0   0x61
#define STR_STRIP0  0x67    // 띠 4곳 RGB 12 → 0x67~0x72 (rev 6)
#define N_VALUES    51      // 값 항목 수 (Usage 0x61.. 연속, 문자열 인덱스 STR_BRGB0.. 연속)
static const char *const kStripNames[4] = {"Speakers", "Monitor", "Control Panel", "Cabinet"};   // spice2x games/popn/io.cpp 와 글자까지 같게

static uint8_t  kReportDesc[900];
static uint16_t kReportLen = 0;
static void put(uint8_t b) { if (kReportLen < sizeof(kReportDesc)) kReportDesc[kReportLen++] = b; }
static void put2(uint8_t a, uint8_t b) { put(a); put(b); }
static void buildReportDesc() {
    if (kReportLen) return;
    put2(0x05, 0x01); put2(0x09, 0x05); put2(0xA1, 0x01);          // Generic Desktop / Game Pad / Collection(App)
    // 입력 ID1
    put2(0x85, 0x01); put2(0x05, 0x09); put2(0x19, 0x01); put2(0x29, 0x10);
    put2(0x15, 0x00); put2(0x25, 0x01); put2(0x75, 0x01); put2(0x95, 0x10); put2(0x81, 0x02);
    put2(0x75, 0x08); put2(0x95, 0x01); put2(0x81, 0x03);          // 패딩 8bit
    // 출력 ID2: on/off 48 (Usage Page LED, 항목마다 Usage + String Index)
    put2(0x85, 0x02); put2(0x05, 0x08); put2(0x15, 0x00); put2(0x25, 0x01); put2(0x75, 0x01); put2(0x95, 0x01);
    for (uint8_t i = 0; i < 16; i++) { put2(0x09, 0x01 + i); put2(0x79, STR_BIT0 + i); put2(0x91, 0x02); }
    for (uint8_t i = 0; i < 32; i++) { put2(0x09, 0x41 + i); put2(0x79, STR_TOP0 + i); put2(0x91, 0x02); }
    // 출력 ID2: 값 51 (0~255): Button 1~9 R/G/B, Woofer LED R/G/B, Top LED R/G/B, Red/Blue Pop-Kun R/G/B,
    //   Speakers · Monitor · Control Panel · Cabinet R/G/B  (Usage 0x61.. 연속)
    put(0x26); put(0xFF); put(0x00); put2(0x75, 0x08);            // Logical Max 255, 8bit
    for (uint8_t i = 0; i < N_VALUES; i++) { put2(0x09, 0x61 + i); put2(0x79, STR_BRGB0 + i); put2(0x91, 0x02); }
    // output ID3: per-LED tape data, one vendor value of 61 bytes (appended last so the items above keep their order)
    put2(0x85, 0x03); put(0x06); put(0x00); put(0xFF); put2(0x09, 0x01); put2(0x15, 0x00); put(0x26); put(0xFF); put(0x00);
    put2(0x75, 0x08); put2(0x95, POPN_TAPE_LEN); put2(0x91, 0x02);
    put(0xC0);
}

// 키보드 (두 번째 인터페이스): 모디파이어 8bit + 사용 코드 0x04~0x4B 비트맵 72bit. 부트 프로토콜 아님(BIOS 에선 안 됨, Windows 는 그대로 인식)
static const uint8_t kKbdDesc[] = {
    0x05, 0x01, 0x09, 0x06, 0xA1, 0x01,                      // Generic Desktop / Keyboard / Collection(App)
    0x05, 0x07, 0x19, 0xE0, 0x29, 0xE7, 0x15, 0x00, 0x25, 0x01, 0x75, 0x01, 0x95, 0x08, 0x81, 0x02,   // 모디파이어 8
    0x19, 0x04, 0x29, 0x4B, 0x95, 0x48, 0x81, 0x02,          // 키 비트맵 72 (bit i = 사용 코드 0x04 + i)
    0xC0};

// 문자열 인덱스 → 램프 이름 (우리 범위 밖이면 nullptr). Due getDescriptor() 의 문자열 분기와 동일
static const char *lampName(uint8_t idx) {
    static const char rgb[3] = {'R', 'G', 'B'};
    if (idx >= STR_BIT0 && idx < STR_BIT0 + 16) return kBitNames[idx - STR_BIT0];
    if (idx >= STR_TOP0 && idx < STR_TOP0 + 32) { snprintf(kName, sizeof(kName), "Top LED %u", idx - STR_TOP0 + 1); return kName; }
    if (idx >= STR_BRGB0 && idx < STR_BRGB0 + 27) { uint8_t k = idx - STR_BRGB0; snprintf(kName, sizeof(kName), "Button %u %c", k / 3 + 1, rgb[k % 3]); return kName; }
    if (idx >= STR_WOOF0 && idx < STR_WOOF0 + 3) { snprintf(kName, sizeof(kName), "Woofer LED %c", rgb[idx - STR_WOOF0]); return kName; }
    if (idx >= STR_TRGB0 && idx < STR_TRGB0 + 3) { snprintf(kName, sizeof(kName), "Top LED %c", rgb[idx - STR_TRGB0]); return kName; }
    if (idx >= STR_POPK0 && idx < STR_POPK0 + 6) { uint8_t k = idx - STR_POPK0; snprintf(kName, sizeof(kName), "%s Pop-Kun %c", k < 3 ? "Red" : "Blue", rgb[k % 3]); return kName; }
    if (idx >= STR_STRIP0 && idx < STR_STRIP0 + 12) { uint8_t k = idx - STR_STRIP0; snprintf(kName, sizeof(kName), "%s %c", kStripNames[k / 3], rgb[k % 3]); return kName; }
    return nullptr;
}

// 시험용 (test_ledbus_emu.py 가 부른다): 조립한 리포트 디스크립터
extern "C" __attribute__((noinline, used)) const uint8_t *popn_hid_report_desc(uint16_t *len) { buildReportDesc(); *len = kReportLen; return kReportDesc; }

// ---- 문자열 디스크립터 가로채기 (링커 -Wl,--wrap=tud_descriptor_string_cb 필수)
// TinyUSB usbd.c 가 GET_DESCRIPTOR(STRING) 때 부르는 tud_descriptor_string_cb 를 여기로 돌린다. 램프 이름 범위(0x10~0x72)는 UTF-16 으로 직접 만들고
// (Due sendString 과 같이 30자 상한, wLength 자르기는 TinyUSB), 그 밖(언어·제조사·제품·시리얼·인터페이스)은 라이브러리 원본(__real_)에 맡긴다.
extern "C" const uint16_t *__real_tud_descriptor_string_cb(uint8_t index, uint16_t langid);
extern "C" const uint16_t *__wrap_tud_descriptor_string_cb(uint8_t index, uint16_t langid) {
    const char *s = lampName(index);
    if (!s) return __real_tud_descriptor_string_cb(index, langid);
    static uint16_t desc[1 + 32];
    uint8_t n = (uint8_t)strlen(s); if (n > 30) n = 30;
    for (uint8_t i = 0; i < n; i++) desc[1 + i] = (uint8_t)s[i];
    desc[0] = (uint16_t)((TUSB_DESC_STRING << 8) | (2 * n + 2));   // [길이(헤더 포함)][타입 3]
    return desc;
}

// ---- Adafruit_USBD_HID 콜백 (USB 태스크 컨텍스트)
static uint16_t getReportCb(uint8_t report_id, hid_report_type_t type, uint8_t *buf, uint16_t reqlen) {
    return PopnHID.onGetReport(report_id, type, buf, reqlen);
}
static void setReportCb(uint8_t report_id, hid_report_type_t type, const uint8_t *buf, uint16_t len) {
    PopnHID.onSetReport(report_id, type, buf, len);
}

// --wrap 빠진 빌드 방지: 아무도 __wrap_ 를 참조하지 않으면 --gc-sections 가 그 섹션(과 __real_ 참조)을 통째로 버려 플래그 없이도 조용히 링크된다
// (이름 없는 램프 장치가 됨). 참조를 살려 두면 플래그 없는 빌드는 "undefined reference to __real_tud_descriptor_string_cb" 로 확실히 실패한다.
static const void *volatile g_keep_wrap_ref = nullptr;

// ---------------------------------------------------------------- PopnHID2
void PopnHID2::begin() {
    g_keep_wrap_ref = (const void *)&__wrap_tud_descriptor_string_cb;
    memset(&out_, 0, sizeof(out_));
    memset(tapePx_, 0, sizeof(tapePx_)); for (uint8_t i = 0; i < POPN_TAPE_CH; i++) { tapeN_[i] = 0; tapeMs_[i] = 0; }
    uint16_t desc_len = 0;
    const uint8_t *desc = popn_hid_report_desc(&desc_len);       // 조립 (시험 스크립트도 같은 함수를 부른다)
    if (!TinyUSBDevice.isInitialized()) TinyUSBDevice.begin(0);   // arduino-pico 는 main() 에서 이미 해 둠 (CDC Serial 포함)
    TinyUSBDevice.setProductDescriptor("popnio-ts2ppm");                 // VID/PID 는 Adafruit TinyUSB 기본값(239A:CAFE) 그대로
    TinyUSBDevice.setDeviceVersion(POPN_HID_BCD);                        // 출력 리포트 구성이 바뀌었음을 호스트에 알린다 (rev 6)
    hid_.setReportDescriptor(desc, desc_len);
    hid_.setBootProtocol(HID_ITF_PROTOCOL_NONE);
    hid_.setPollInterval(1);                                       // bInterval 1 ms (Due 와 동일)
    hid_.enableOutEndpoint(true);                                  // 인터럽트 OUT 64 B: WriteFile 경로도 받는다
    hid_.setReportCallback(getReportCb, setReportCb);
    hid_.begin();
    memset(lastKeys_, 0, sizeof(lastKeys_));
    kbd_.setReportDescriptor(kKbdDesc, sizeof(kKbdDesc));
    kbd_.setBootProtocol(HID_ITF_PROTOCOL_NONE);
    kbd_.setPollInterval(1);
    kbd_.begin();                                                  // 게임패드 다음에 등록 (게임패드 인터페이스 번호가 앞)
    // 이미 열거된 뒤라면(코어가 setup() 전에 USB 를 켠다) HID 인터페이스가 반영되게 재접속
    if (TinyUSBDevice.mounted()) { TinyUSBDevice.detach(); delay(10); TinyUSBDevice.attach(); }
}

uint16_t PopnHID2::onGetReport(uint8_t report_id, hid_report_type_t type, uint8_t *buf, uint16_t reqlen) {
    // TinyUSB 가 ID 바이트를 앞에 붙이고 reqlen = wLength-1(≤63) 로 준다. 0 을 돌려주면 STALL
    uint8_t tmp[POPN_HID_OUT_LEN]; uint16_t n;
    if (type == HID_REPORT_TYPE_INPUT && report_id == 1) {            // 입력 ID1: 현재 버튼 상태
        tmp[0] = (uint8_t)(curButtons_ & 0xFF); tmp[1] = (uint8_t)(curButtons_ >> 8); tmp[2] = 0;
        n = POPN_HID_IN_LEN;
    } else if (type == HID_REPORT_TYPE_OUTPUT && report_id == 2) {    // 출력 ID2: 마지막으로 받은 출력 리포트
        memcpy(tmp, &out_, POPN_HID_OUT_LEN);
        n = POPN_HID_OUT_LEN;
    } else return 0;                                                   // 그 밖(피처 등) → STALL
    if (n > reqlen) n = reqlen;
    memcpy(buf, tmp, n);
    return n;
}

void PopnHID2::onSetReport(uint8_t report_id, hid_report_type_t type, const uint8_t *buf, uint16_t len) {
    if (type != HID_REPORT_TYPE_OUTPUT && type != HID_REPORT_TYPE_INVALID) return;   // 피처 등은 무시 (Due 는 STALL)
    if (report_id == 0 && len >= 5 && buf[0] == 0x03) { onTape(buf + 1, (uint16_t)(len - 1)); return; }   // interrupt OUT: [ID][61 B]
    if (report_id == 3) { onTape(buf, len); return; }
    const uint8_t *d = nullptr;
    if (report_id == 0) {                                              // 인터럽트 OUT: [ID][57 B] 그대로
        if (len >= 1 + POPN_HID_OUT_LEN && buf[0] == 0x02) d = buf + 1;
    } else if (report_id == 2) {                                       // SET_REPORT: TinyUSB 가 ID 바이트를 떼어 줌 (호스트가 안 붙였으면 원래 57 B)
        if (len >= POPN_HID_OUT_LEN) d = buf;
    }
    if (!d) return;
    memcpy(pending_, d, POPN_HID_OUT_LEN);
    pendingMs_ = millis();
    pendingValid_ = true;
}

void PopnHID2::onTape(const uint8_t *p, uint16_t len) {
    if (len < 4) return;
    uint8_t ch = p[0], total = p[1], off = p[2], cnt = p[3];
    if (ch == 0 || ch >= POPN_TAPE_CH || total == 0) return;            // ch 0 = nothing (stock spice2x writes this report as zeros)
    if (total > POPN_TAPE_MAX) total = POPN_TAPE_MAX;
    if (cnt > POPN_TAPE_PKT) cnt = POPN_TAPE_PKT;
    if ((uint16_t)(4 + cnt * 3) > len) cnt = (uint8_t)((len - 4) / 3);
    if (off >= total) return;
    if ((uint16_t)off + cnt > total) cnt = (uint8_t)(total - off);
    memcpy(tapePx_[ch][off], p + 4, (size_t)cnt * 3);
    tapeN_[ch] = total; tapeMs_[ch] = millis(); tapeSeq_ = tapeSeq_ + 1;
}

void PopnHID2::poll() {
    if (!pendingValid_) return;
    noInterrupts();                                                    // USB 태스크(소프트 IRQ)가 pending_ 을 덮어쓰지 못하게
    memcpy(&out_, pending_, POPN_HID_OUT_LEN);
    lastOutMs_ = pendingMs_;
    pendingValid_ = false;
    interrupts();
    gotOut_ = true;
}

bool PopnHID2::connected() const { return TinyUSBDevice.mounted(); }
bool PopnHID2::suspended() const { return TinyUSBDevice.suspended(); }

void PopnHID2::sendButtons(uint16_t buttons) {
    curButtons_ = buttons;                               // GET_REPORT(입력) 용 현재 상태 (전송 여부와 무관)
    if (buttons == lastButtons_ && forceSend_ == 0) { if (!kicked_) inPend_ = false; return; }
    if (!TinyUSBDevice.mounted()) { inPend_ = false; kicked_ = false; forceSend_ = 0; return; }   // USB 미연결
    // (build 1129a) hid_.ready() 로 미리 거르지 않는다. ready() 는 tud_ready() = mounted && !suspended 를 보는데, TinyUSB 는 버스가 3 ms 조용하면
    // suspended = 1 로 두고 호스트의 RESUME 신호 · 버스 리셋 · SOF 인터럽트로만 푼다. RP2040 포트는 SOF 인터럽트를 평소 꺼 두므로 잘못 걸리면 안 풀린다.
    // sendReport 는 엔드포인트를 잡을 수 있을 때만(usbd_edpt_claim: 바쁘지 않음) 보내고 아니면 false 라, 다음 스캔에 다시 온다.
    uint8_t p[POPN_HID_IN_LEN] = {(uint8_t)(buttons & 0xFF), (uint8_t)(buttons >> 8), 0};
    if (hid_.sendReport(1, p, sizeof(p))) {
        lastButtons_ = buttons;
        if (forceSend_) forceSend_--;
        if (tud_suspended()) sentSusp_++;                // 표시가 잘못 걸려 있던 동안에도 나갔다는 기록
        // 엔드포인트가 비어 있었다 = 앞 리포트를 호스트가 가져갔다. 단, 방금 우리가 억지로 비운 것(kicked_)이면 아직 확인된 게 아니다
        if (kicked_) kicked_ = false; else { inPend_ = false; kickTries_ = 0; }
    } else if (!inPend_) { inPend_ = true; inPendMs_ = millis(); }
}

void PopnHID2::sendKeys(const uint8_t *usages, uint8_t n) {
    uint8_t r[POPN_KBD_LEN] = {0};
    for (uint8_t i = 0; i < n; i++) {
        uint8_t u = usages[i];
        if (u >= 0x04 && u <= 0x4B) { uint8_t b = u - 0x04; r[1 + (b >> 3)] |= (uint8_t)(1u << (b & 7)); }
    }
    if (keysSent_ && memcmp(r, lastKeys_, sizeof(r)) == 0) return;
    if (!TinyUSBDevice.mounted()) return;                                // kbd_.ready() 를 안 보는 까닭은 sendButtons 와 같다
    if (kbd_.sendReport(0, r, sizeof(r))) { memcpy(lastKeys_, r, sizeof(r)); keysSent_ = true; }
}

// 구성 디스크립터에서 첫 HID 인터페이스(게임패드)의 인터럽트 IN 엔드포인트 주소를 찾는다
void PopnHID2::findEp() {
    const uint8_t *d = tud_descriptor_configuration_cb(0);
    if (!d) return;
    uint16_t total = (uint16_t)(d[2] | (d[3] << 8)), i = 0; uint8_t cls = 0, hidN = 0;
    while ((uint16_t)(i + 2) <= total) {
        uint8_t len = d[i], type = d[i + 1];
        if (len < 2) break;
        if (type == 0x04 && (uint16_t)(i + 6) <= total) { cls = d[i + 5]; if (cls == 0x03) hidN++; }
        else if (type == 0x05 && (uint16_t)(i + 3) <= total && cls == 0x03 && hidN == 1 && (d[i + 2] & 0x80)) { epIn_ = d[i + 2]; return; }
        i = (uint16_t)(i + len);
    }
}

// 멈춘 IN 전송을 거둬들이고 엔드포인트를 빈 상태로 되돌린다 (호스트 쪽은 건드리지 않는다). false = 칩이 취소를 끝내 주지 않아 손대지 않음.
// RP2040-E15: 장치가 IN 데이터를 보낸 뒤 ACK 자리에 깨진 패킷을 받으면 컨트롤러가 그 전송에서 못 빠져나온다 (TinyUSB 의 우회책은 벌크 IN 에만 걸려 있다).
// USB 신호에 오류가 섞이는 환경(11-29 캐비닛: 가만히 둬도 GET_REPORT 실패 · 포트 리셋)에서 인터럽트 IN 이 그렇게 멈추면 버튼만 안 나간다.
bool PopnHID2::kickIn() {
    if (!epIn_) findEp();
    if (!epIn_) return false;
    const uint32_t mask = 1u << ((epIn_ & 0x0Fu) << 1);              // EP_ABORT 비트: IN 엔드포인트 n = 비트 2n
    noInterrupts();                                                 // USB 인터럽트가 같은 엔드포인트를 건드리지 못하게 (수십 µs)
    if (rp2040_chip_version() >= 2) {                               // B2 이상에서만 취소 비트가 쓸 수 있다 (RP2040-E2). 라이브러리는 끝날 때까지 무한정 기다리므로 먼저 2 ms 만 기다려 본다
        hw_set_bits(&usb_hw->abort, mask);
        uint32_t t0 = time_us_32(); bool done = false;
        while ((uint32_t)(time_us_32() - t0) < 2000u) { if (usb_hw->abort_done & mask) { done = true; break; } }
        if (!done) { hw_clear_bits(&usb_hw->abort, mask); interrupts(); return false; }
    }
    usbd_edpt_stall(0, epIn_);            // 라이브러리의 취소 + 버퍼 정리 (취소 완료 비트가 이미 서 있어 바로 지나간다)
    usbd_edpt_clear_stall(0, epIn_);      // STALL 을 호스트가 보기 전에 풀고, PID 를 DATA0 으로, busy 해제
    interrupts();
    usbd_edpt_release(0, epIn_);          // 전송 중이던 claimed 표시도 내린다 (안 내리면 다음 claim 이 영영 실패)
    return true;
}

// USB 자가 복구. 스캔마다 호출.
//  ① (1129a) 절전 표시(suspended)가 걸려 있는 동안 SOF 인터럽트를 켜 둔다: 버스가 살아 있으면 1 ms 안에 SOF 가 와서 usbd 가 스스로 표시를 지운다.
//     버스 리셋이 usbd 의 SOF 소비자 표시를 지우므로, 걸려 있는 동안은 스캔마다 다시 켠다.
//  ② (1129b) 보낼 리포트가 30 ms 넘게 못 나가면(호스트는 1 ms 마다 가져간다) IN 엔드포인트가 멈춘 것으로 보고 되살린 뒤 현재 상태를 두 번 보낸다.
//     100 ms 간격으로 세 번까지. 그래도 1.5 s 넘게 막혀 있으면 USB 를 뗐다 붙인다 (5 s 에 한 번까지) — 호스트가 처음부터 다시 열거한다.
void PopnHID2::service() {
    bool susp = tud_suspended();
    if (susp) { tud_sof_cb_enable(true); if (!sofWatch_) { sofWatch_ = true; suspCount_++; } }
    else if (sofWatch_) { sofWatch_ = false; tud_sof_cb_enable(false); }

    if (!inPend_ || susp || !TinyUSBDevice.mounted()) return;
    uint32_t now = millis(), age = now - inPendMs_;
    if (age >= 30u && kickTries_ < 3 && (uint32_t)(now - kickMs_) >= 100u) {
        kickMs_ = now; kickTries_++;
        if (kickIn()) { kickCount_++; kicked_ = true; forceSend_ = 2; } else kickFail_++;
    } else if (age >= 1500u && now >= 5000u && (uint32_t)(now - reattachMs_) >= 5000u) {
        reattachMs_ = now; reattachCount_++;
        TinyUSBDevice.detach(); delay(20); TinyUSBDevice.attach();
        lastButtons_ = 0xFFFF; keysSent_ = false; inPend_ = false; kicked_ = false; forceSend_ = 0; kickTries_ = 0;
    }
}

uint32_t PopnHID2::outputAge() const { return gotOut_ ? millis() - lastOutMs_ : 0xFFFFFFFFu; }

PopnHID2 PopnHID;
