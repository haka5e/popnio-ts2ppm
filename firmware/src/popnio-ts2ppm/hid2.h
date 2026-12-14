/*
 * hid2 — popnio-ts2ppm(RP2040, Adafruit TinyUSB) 용 HID 게임패드 + 램프 출력 장치. popn_bridge v0.11 popn_hid.h/.cpp 의 이식.
 *
 *  입력 리포트(ID 1): 버튼 16개  = 팝픈 1~9, TEST, SERVICE, COIN, JOYL, JOYR, SPARE1, SPARE2
 *  출력 리포트(ID 2): on/off 16(Button 1~9, Coin Blocker/Counter/Lamp, Spare Out 1~4) + Top LED 1~32 on/off
 *                    + 값 51(Button 1~9 R/G/B, Woofer LED R/G/B, Top LED R/G/B, Red/Blue Pop-Kun R/G/B,
 *                            rev 6 부터: Speakers · Monitor · Control Panel · Cabinet R/G/B — LED 버스 띠의 색 출처, 0~255)
 *  앞 39개까지의 디스크립터 바이트·문자열 인덱스(0x10~0x66)·이름은 Due 판과 같고, rev 6 이 뒤에 12개(0x67~0x72)를 붙였다.
 *  출력 리포트 길이가 45 → 57 B 로 바뀌었으므로 장치 버전(bcdDevice)을 0x0600 으로 올렸다 (Windows 가 옛 구성을 기억하지 않게). spicecfg 는 Auto Match 한 번 더.
 *  두 번째 HID 인터페이스 = 키보드(NKRO 비트맵, 리포트 ID 없음 10 B). 키보드 모드(3단 스위치 KBD 칸)에서만 키를 보낸다. (rev 4 에서 뺐다가 rev 5 에서 되살림)
 *
 *  TinyUSB 쪽 대응 (Due PluggableUSB 와의 차이):
 *   - 리포트 디스크립터·인터럽트 IN/OUT 64 B·bInterval 1 ms 는 Adafruit_USBD_HID 가 디스크립터를 만들어 준다 (enableOutEndpoint).
 *   - 출력 리포트는 두 경로 모두 set_report 콜백으로 온다: SET_REPORT(HidD_SetOutputReport) 는 report_id=2, type=OUTPUT, ID 바이트는
 *     TinyUSB 가 떼어서 45 B / 인터럽트 OUT(WriteFile) 은 report_id=0, 버퍼 [0x02][45 B]. 콜백은 USB 태스크(소프트 IRQ) 안에서 불리므로
 *     대기 버퍼에만 적고, 루프 맨 앞 poll() 이 인터럽트를 잠깐 막고 out_ 로 옮긴다 (Due 의 poll() 과 같은 자리).
 *   - GET_REPORT(get_report 콜백): 입력(1,1) = 현재 버튼 3 B, 출력(2,2) = 마지막 출력 리포트 45 B, 그 밖은 0 을 돌려줘 STALL. ID 바이트와 wLength 자르기는
 *     TinyUSB 가 한다. GET/SET_IDLE·GET/SET_PROTOCOL 도 TinyUSB 가 처리.
 *   - 램프 이름 문자열(인덱스 0x10~0x66): Adafruit 라이브러리의 tud_descriptor_string_cb 는 12칸짜리 표라 못 쓴다. 링커 --wrap 으로 가로채
 *     (__wrap_tud_descriptor_string_cb) 우리 범위는 직접 만들고 나머지는 __real_ 로 넘긴다. 빌드 시 반드시
 *     -Wl,--wrap=tud_descriptor_string_cb 가 필요하다 (README). 없으면 __real_ 심볼이 없어 링크가 실패한다 — 조용히 이름 없는 장치가 되는 것보다 낫다.
 */
#pragma once
#include <Arduino.h>
#include <Adafruit_TinyUSB.h>

#define POPN_HID_IN_LEN   3     // 버튼 16비트 + 패딩 1바이트 (리포트 ID 제외)
#define POPN_KBD_LEN      10    // 키보드 리포트: 모디파이어 1 + 키 비트맵 9 (사용 코드 0x04~0x4B, 72키, 동시 입력 제한 없음)
#define POPN_HID_OUT_LEN  57   // on/off 16비트 + 상판 LED 32비트 + 값 51바이트(버튼 RGB 27 + 우퍼 3 + 탑 3 + 팝군 RGB 6 + 띠 4곳 RGB 12)  (리포트 ID 제외)
#define POPN_HID_BCD      0x0601  // USB bcdDevice: 출력 리포트 구성이 바뀔 때마다 올린다 (rev 6: 값 39 → 51)

struct __attribute__((packed)) PopnHidOut {   // HID 출력 리포트와 바이트 단위로 일치해야 함 (패딩 금지)
    uint16_t lamps;      // bit0~8 "Button 1~9"(구세대 단색), bit9 Coin Blocker, bit10 Coin Counter, bit11 Coin Lamp, bit12~15 Spare Out
    uint32_t top_bits;   // "Top LED 1~32"
    uint8_t  btn_rgb[27];// "Button n R/G/B" (High☆Cheers Pika) — 램프 n = bit n || max(R,G,B) >= 128
    uint8_t  woofer[3];  // "Woofer LED R/G/B"
    uint8_t  top[3];     // "Top LED R/G/B"
    uint8_t  popkun[6];  // "Red Pop-Kun R/G/B", "Blue Pop-Kun R/G/B" (Pika, SW_L/SW_R 램프) — 램프 = max(R,G,B) >= 128
    uint8_t  strip[12];  // "Speakers R/G/B", "Monitor R/G/B", "Control Panel R/G/B", "Cabinet R/G/B" (Pika, rev 6) — LED 버스 띠의 색 출처
};

#define POPN_TAPE_CH   8     // tape channel = game pin (1 PK L, 2 PK R, 3 title, 4 speaker, 5 monitor, 6 panel, 7 cabinet), 0 unused
#define POPN_TAPE_MAX  64    // LEDs kept per channel (the game sends at most 44)
#define POPN_TAPE_PKT  19    // LEDs in one report: output ID3 = [ch][total][offset][count][19 x RGB] = 61 B
#define POPN_TAPE_LEN  61

class PopnHID2 {
public:
    // per-LED tape data (output report ID3, sent by our spice2x build). Written from the USB task, read anywhere: a torn read only mixes two frames.
    uint8_t  tapeCount(uint8_t ch) const { return ch < POPN_TAPE_CH ? tapeN_[ch] : 0; }      // LEDs the game drives on this channel, 0 = never received
    uint32_t tapeAge(uint8_t ch) const { return (ch < POPN_TAPE_CH && tapeN_[ch]) ? millis() - tapeMs_[ch] : 0xFFFFFFFFu; }
    const uint8_t (*tapePx(uint8_t ch) const)[3] { return tapePx_[ch < POPN_TAPE_CH ? ch : 0]; }
    uint32_t tapeSeq() const { return tapeSeq_; }                                           // goes up with every report
    void     onTape(const uint8_t *p, uint16_t len);

    // setup() 에서 한 번. 리포트 디스크립터 조립, 제품 문자열 "popnio-ts2ppm", HID 인터페이스 등록. 호스트가 이미 열거해 버렸으면 재접속.
    void begin();
    // 버튼 비트가 바뀌었을 때만 리포트 전송 (호출은 자유롭게, 내부에서 변화 검사). IN 엔드포인트가 바쁘면 다음 스캔에 재시도
    void sendButtons(uint16_t buttons);
    // 콜백이 받아 둔 출력 리포트를 out_ 로 옮긴다. 루프에서 매번(스캔 맨 앞) 호출
    void poll();
    // 마지막 출력 리포트 수신 후 경과 ms (한 번도 없으면 0xFFFFFFFF)
    uint32_t outputAge() const;
    const PopnHidOut &out() const { return out_; }
    // USB 가 호스트에 구성(mounted)됐나 (LINK LED 용)
    bool connected() const;
    // 호스트가 버스를 재웠나 (PC 절전 · 종료). LED 버스를 끄는 데 쓴다
    bool suspended() const;
    // 키보드 인터페이스(두 번째 HID, NKRO 비트맵): 눌린 키의 HID 사용 코드(0x04~0x4B) 목록. 바뀌었을 때만 전송, 바쁘면 다음 스캔에 재시도
    void sendKeys(const uint8_t *usages, uint8_t n);
    // USB 자가 복구 (build 1129a). loop 스캔마다 호출. 아래 "잘못 걸린 절전 표시" 를 스스로 푼다
    void service();
    // 진단용 (COM 배너에 찍는다): 절전 표시가 걸린 횟수 / 그 표시 중에 보낸 리포트 수 / IN 이 2 s 넘게 안 나간 횟수
    void usbStats(uint32_t &susp, uint32_t &sentSusp, uint32_t &kick, uint32_t &kickFail, uint32_t &reattach) const {
        susp = suspCount_; sentSusp = sentSusp_; kick = kickCount_; kickFail = kickFail_; reattach = reattachCount_; }

    // TinyUSB 콜백에서 호출 (USB 태스크 컨텍스트). 직접 부르지 말 것
    uint16_t onGetReport(uint8_t report_id, hid_report_type_t type, uint8_t *buf, uint16_t reqlen);
    void     onSetReport(uint8_t report_id, hid_report_type_t type, const uint8_t *buf, uint16_t len);

private:
    uint8_t  tapePx_[POPN_TAPE_CH][POPN_TAPE_MAX][3];
    volatile uint8_t  tapeN_[POPN_TAPE_CH];
    volatile uint32_t tapeMs_[POPN_TAPE_CH];
    volatile uint32_t tapeSeq_ = 0;
    Adafruit_USBD_HID hid_;
    Adafruit_USBD_HID kbd_;           // 키보드 모드용. 항상 열거되고, HID 모드에선 아무 키도 안 보냄
    uint8_t  lastKeys_[POPN_KBD_LEN]; // 마지막으로 보낸 키보드 리포트
    bool     keysSent_ = false;
    uint16_t lastButtons_ = 0xFFFF;   // 마지막으로 호스트에 보낸 값 (0xFFFF = 아직 없음)
    uint16_t curButtons_ = 0;         // 현재 버튼 상태 (GET_REPORT 입력 응답용)
    PopnHidOut out_;                  // begin() 에서 0 으로
    uint32_t lastOutMs_ = 0;
    bool     gotOut_ = false;
    // 콜백(IRQ) → 루프 전달용 대기 리포트
    volatile bool pendingValid_ = false;
    uint8_t  pending_[POPN_HID_OUT_LEN];
    uint32_t pendingMs_ = 0;
    // USB 자가 복구 (build 1129a)
    bool     sofWatch_ = false;       // 절전 표시가 걸려 있어 SOF 인터럽트를 켜 둔 상태
    uint32_t suspCount_ = 0, sentSusp_ = 0;
    // (build 1129b) IN 엔드포인트가 멈췄을 때 되살리기
    bool     inPend_ = false;         // 보낼 리포트가 엔드포인트가 바빠서 밀려 있거나, 되살린 뒤 아직 전달이 확인되지 않음
    bool     kicked_ = false;         // 방금 되살렸다 — 다음 sendReport 성공은 전달 확인이 아니다
    uint32_t inPendMs_ = 0;           // 밀리기 시작한 시각
    uint8_t  epIn_ = 0;               // 게임패드 인터럽트 IN 엔드포인트 주소 (구성 디스크립터에서 찾는다)
    uint8_t  forceSend_ = 0;          // 되살린 뒤 현재 상태를 이만큼 더 보낸다 (PID 가 어긋났어도 둘 중 하나는 받아들여진다)
    uint8_t  kickTries_ = 0;
    uint32_t kickMs_ = 0, reattachMs_ = 0;
    uint32_t kickCount_ = 0, kickFail_ = 0, reattachCount_ = 0;
    void findEp();
    bool kickIn();
};

extern PopnHID2 PopnHID;
