/*
 * acio2 — popnio-ts2ppm(RP2040) UART1(GP20 TX / GP21 RX, arduino-pico Serial2) 로 캐비닛 상판 LED 유닛(Konami ACIO 노드, 원판에서는 PC COM 포트에
 * 연결)을 호스트로서 구동한다. popn_bridge v0.11 acio_host.h/.cpp 의 이식 — 프레이밍/체크섬/열거 순서/상태 머신/타이밍 상수 전부 동일.
 *
 *   프레임: 0xAA | addr | cmd(u16 BE) | seq | nbytes | payload… | sum8(addr..payload)   (본문 안의 0xAA/0xFF 는 0xFF, ~byte 로 이스케이프)
 *   초기화: TX 로 0x00 ×525 + 브레이크 1.45 s → 1.2 s 대기 → 0xAA ×20 묶음을 100 ms 마다, 0xAA 가 연속 10개 돌아올 때까지(16 s ×3회)
 *           → ASSIGN_ADDRS(0x0001) → 노드별 GET_VERSION(0x0002) → 노드별 START_UP(0x0003)
 *   호스트 절차의 근거 (2026-11-15, 팝픈 M39 2024 판 libacio.dll 1.25.0 + popn22.dll 디스어셈블, 참고자료/re/hdxs_protocol.md):
 *     게임은 상판 유닛을 COM2 에 혼자 물려 연다 (ac_io_begin(2, "1.25.0", &err, 1<<12, 1) — 카드 리더는 COM1, 다른 체인). 노드 번호 1.
 *     57600 8N1, 흐름 제어 없음, DTR·RTS 켬 (0x1000d400). 리셋 = 0x00 ×525 → SETBREAK 1450 ms → CLRBREAK → 1200 ms (0x100095d0, 0x10009780).
 *     동기 = 0xAA 20개를 한 번에 쓰기를 100 ms 마다, 받은 0xAA 가 연속 10개면 통과, 16 s 안에 안 되면 리셋 없이 두 번 더 (0x10009960, 0x10009cb0).
 *     rev 5 첫 빌드까지는 0xAA 를 20 ms 마다 하나씩 보내고 에코 하나를 기다렸다 — 캡처 없이 만든 가정이었고 실물 유닛은 한 번도 답하지 않았다.
 *
 * 전부 비블로킹 상태 머신. poll() 을 루프마다(250 µs 스캔마다) 부르면 한 단계씩만 진행하고 바로 돌아온다. delay()·busy-wait 가 없다.
 *   상태: IDLE → ZEROS(0x00 ×525 를 UART FIFO 여유만큼 나눠 씀) → BREAK(UART LCR_H BRK 비트, 1450 ms) → AFTER_BREAK(1200 ms)
 *         → SOF(100 ms 마다 0xAA ×20, 연속 10개가 돌아오면 통과, 16 s ×3회) → SOF_DRAIN(수신이 50 ms 조용해질 때까지 버림) → ASSIGN → VERSION(i)
 *         → STARTUP(i) → READY
 *   재시도: 부팅 2 s 뒤 첫 시도. 실패하거나(응답 없음, 노드 0개) READY 중 노드를 잃으면 60 s 뒤 다시 IDLE 에서 시작.
 *   READY 에서 setTopLed() 는 원하는 패턴만 기록. poll() 이 미처리 명령이 없고 마지막 송신 후 20 ms 지났을 때 프레임 하나(≤ 19 B)를 넣는다.
 *   30 ms 안에 응답이 없으면 1회 실패, 연속 5회 실패면 노드 상실 → 60 s 뒤 재초기화. 패턴이 안 바뀌어도 1 s 마다 킵얼라이브.
 *
 * Due 와 다른 점 (RP2040 이식):
 *   - 송신: arduino-pico SerialUART 는 소프트웨어 송신 링이 없고(availableForWrite() 는 하드웨어 FIFO 32 B 에 자리가 있으면 1), write() 는 FIFO 가 차면
 *     블로킹한다. 그래서 여기서 256 B 송신 링(txq_)을 두고 sendFrame() 은 링에만 넣으며, poll() 이 availableForWrite() > 0 인 동안 한 바이트씩 FIFO 로
 *     옮긴다(pumpTx). 32 B FIFO 는 57600 에서 5.5 ms 분량이라 250 µs 마다 채우면 비지 않는다. ZEROS 상태의 0x00 은 링을 거치지 않고 FIFO 로 직접.
 *   - 브레이크: pico-sdk uart_set_break() = UARTLCR_H.BRK. 핀을 GPIO 로 바꾸지 않는다. (sdk 가 LCR 을 쓰기 전에 UART 를 잠깐 끄며 15 보드 시간
 *     ≈ 260 µs 를 기다린다 — 브레이크 시작·끝 각 1회, 60 s 마다, 무시할 수준.)
 *   - txIdle(): 링 비었음 + UARTFR.TXFE + !UARTFR.BUSY.
 *   - 수신: SerialUART 의 IRQ 수신 큐(setFIFOSize 256) 에서 available()/read() 로 한 바이트씩.
 *
 * 상판 LED 명령 형식 — 팝픈(M39) libacio.dll 의 ac_io_hdxs_led_set_pattern() 디스어셈블로 확정 (2026-09-27, 참고자료/re/):
 *   cmd 0x0112, payload 10 B. 원본 10 B = [0x20|r>>2][(r&3)<<6|g>>1][(g&1)<<7|b][led_bits 55..0 big-endian 7 B] (r,g,b 는 0~127)
 *   led_bits: Top LED 1 = bit55 … Top LED 32 = bit24, bit23..0 은 0. 그 10 B 를 80비트 수로 보고 base-254 로 10자리 인코딩(자리 ≥0xAA 면 +1)
 *   → 0xAA/0xFF 가 절대 안 나오는 payload. 유닛은 UART 57600 8N1, RS-232 레벨 (11-15 실측: 유닛 TXD0 유휴 −7.14 V. r0.3 기판은 MAX3232).
 */
#pragma once
#include <Arduino.h>
#include <hardware/uart.h>

#define ACIO_BAUD            57600
#define AC_CMD_HDXS_SET_PATTERN 0x0112   // libacio: ac_io_hdxs_led_set_pattern → cmd byte 0x12, 상위 0x01
#define AC_CMD_HDXS_GET_STATUS  0x0041   // libacio: ac_io_hdxs_req_get_control_status → 0x41, 상위 0x00

#define ACIO_MAX_PAYLOAD     64          // 수신 payload 상한 (GET_VERSION 응답 44 B 가 가장 큼). 넘는 nbytes 는 프레임 거부
#define ACIO_MAX_NODES       4
#define ACIO_TXQ_SIZE        256         // 송신 링 (2의 거듭제곱). 프레임 최대 2×(5+64+1)+1 = 141 B

#define ACIO_FIRST_TRY_MS    2000        // 부팅 후 첫 초기화 시도
#define ACIO_RETRY_MS        60000       // 실패·상실 후 재시도 간격
#define ACIO_BREAK_MS        1450        // 브레이크 길이 (aciodrv_device_reset)
#define ACIO_AFTER_BREAK_MS  1200        // 브레이크 뒤 대기
#define ACIO_SOF_PERIOD_MS   100         // 0xAA 묶음 간격 (libacio 0x10009a8c)
#define ACIO_SOF_BURST       20          // 한 묶음의 0xAA 수 — 틈 없이 이어서 보낸다 (libacio 0x10009ac0)
#define ACIO_SOF_NEED        10          // 연속으로 돌아와야 하는 0xAA 수 (libacio 0x10009c42)
#define ACIO_SOF_TIMEOUT_MS  16000       // 한 회의 동기 제한 시간 (libacio 0x100099ee)
#define ACIO_SOF_ROUNDS      3           // 동기 시도 횟수: 처음 + "init retry" 2번, 리셋은 다시 하지 않는다 (libacio 0x10009cb0)
#define ACIO_SOF_DRAIN_MS    50          // 동기 뒤 수신이 이만큼 조용해지면 번호 배정으로 (libacio 는 읽을 것이 없어질 때까지 읽고 넘어간다)
#define ACIO_INIT_REPLY_MS   500         // 초기화 명령 응답 대기
#define ACIO_LED_REPLY_MS    30          // SET_PATTERN 응답 대기 (넘으면 1회 실패)
#define ACIO_LED_MISS_LIMIT  5           // 연속 실패 → 노드 상실
#define ACIO_LED_MIN_GAP_MS  20          // SET_PATTERN 최소 간격
#define ACIO_LED_KEEPALIVE_MS 1000       // 패턴이 안 바뀌어도 이 간격으로 다시 보냄
#define ACIO_RAWQ_SIZE       8           // 원시 프레임 큐 (레일 mode 1: 한 번 그릴 때 최대 7 프레임)
#define ACIO_RAW_FAST_GAP_MS 2           // 원시 큐: 앞 프레임의 회신을 받았으면 이만큼만 쉬고 다음 프레임 (회신이 없었으면 ACIO_LED_MIN_GAP_MS)

struct AcioNodeInfo { char product[5]; uint8_t major, minor, revision; uint32_t type; };

class AcioHost {
public:
    enum State : uint8_t { IDLE, ZEROS, BREAK, AFTER_BREAK, SOF, SOF_DRAIN, ASSIGN, VERSION, STARTUP, READY };
    enum Event : uint8_t { EV_READY = 1, EV_LOST = 2, EV_INIT_FAIL = 4 };

    // port 는 그 uart 의 SerialUART(Serial1 = uart0, Serial2 = uart1). 핀을 설정하고 57600 으로 연다. 브레이크는 uart 레지스터로
    void begin(SerialUART &port, uart_inst_t *uart, uint8_t tx_pin, uint8_t rx_pin);
    // 매 루프 호출. 송신 링 비우기 + 초기화 상태 머신 한 단계 + RX 파싱 + 밀린 LED 프레임 송신. 절대 블로킹하지 않음
    void poll();
    // 노드가 열거·기동됐고 최근 응답이 끊기지 않았을 때만 true
    bool ready() const { return state_ == READY && node_count_ > 0; }
    State state() const { return state_; }
    uint8_t nodeCount() const { return node_count_; }
    const AcioNodeInfo &node(uint8_t i) const { return nodes_[i]; }
    // 상판 LED: 32 비트 패턴 + 색. 기록만 하고 송신은 poll() 이 한다 (마지막 값만 유효, 변화 없으면 안 보냄)
    void setTopLed(uint32_t bits, uint8_t r, uint8_t g, uint8_t b);
    uint32_t txCount() const { return tx_count_; }
    uint8_t  initFailCount() const { return init_fail_count_; }
    // 진단: 지금까지 유닛에서 받은 바이트 수(0 이면 RX 선이 죽었거나 유닛이 말이 없음)와 마지막 실패가 난 단계(State 값. 4 = SOF: 0xAA 에코 없음)
    uint32_t rxCount() const { return rx_count_; }
    uint8_t  lastFailState() const { return last_fail_state_; }
    // 수신 경로 자가진단 (IDLE 에서만 동작, 약 20 ms 블로킹 — 초기화 실패 직후 한 번 부른다). 결과:
    //   rx_idle   = RX 핀(GP21) 유휴 레벨 (1 이어야 함. 0 이면 R1OUT 이 LOW 로 붙었거나 선이 브레이크 상태)
    //   internal  = UART 내부 루프백(UARTCR.LBE)으로 4 B 보내 받은 수 (4 여야 함 → 펌웨어·UART 블록·IRQ 수신 정상)
    //   external  = 실제 핀으로 4 B 보내 받은 수 (M10 5↔6 점퍼면 4, 유닛이 물려 있으면 보통 0)
    //   rx_break  = 브레이크를 건 동안의 RX 핀 레벨 (5↔6 점퍼면 0 으로 내려가야 함 → MAX3232 수신 경로 정상)
    struct SelfTest { bool ran; uint8_t rx_idle, internal, external, rx_break; };
    SelfTest selfTest();
    // 유닛 탐색 (진단 전용, 최대 약 30 s 블로킹 — 그동안 버튼·램프가 멈춘다. COM 터미널에서 'p' 를 보냈을 때만 부른다). IDLE(재시도 대기)에서만 동작.
    //   속도 57600·38400·115200·19200·9600 마다: 듣기만 300 ms / 리셋 없이 0xAA 하나씩 ×10(20 ms 간격) / 0xAA ×20 묶음 ×5(100 ms 간격, 게임 방식)
    //   / 에코를 기다리지 않고 번호 배정 프레임 직접.
    //   끝으로 57600 에서 원래 리셋 절차(0x00 ×525 + 브레이크 1.45 s + 1.2 s) 뒤 0xAA ×20 묶음을 100 ms 마다 최대 16 s (첫 0xAA 가 온 시각 = 유닛 부팅 시간), 번호 배정.
    //   줄마다 edges(RX 핀 레벨이 바뀐 횟수 — 속도가 안 맞아 바이트로 안 잡혀도 유닛이 뭔가 보내면 늘어난다) + 받은 바이트 수 + 앞 24 B 16진.
    void probe(Print &out);
    // 칸별 색 명령(libacio ac_io_hdxs_led_set_rgb_mask: raw[0] = 0x40 | flag<<3 | mask) 시험 — 진단 전용, 약 40 s 블로킹, READY 에서만.
    //   게임은 이 명령을 쓰지 않아 뜻을 모른다. COM 터미널에서 'm' 을 보내면 2차 시험(11-15): 32칸을 흰색으로 켜 놓고 마스크를 거는 7단계(4 s 씩)
    //   + set_pattern 두 가지·세 가지를 번갈아 빠르게 보내는 2단계(6 s 씩). 약 40 s. 사람이 단계마다 상판을 보고(찍고) 알려 준다.
    void rgbTest(Print &out);
    // --- 원시 프레임 (11-15, 레일 실험용). raw 10 B = base-254 인코딩 전의 HDXS 명령 본문 (raw[0] 0x20 set_pattern · 0x40 set_rgb_mask · 0x60 led_scroll) ---
    // 원시 모드: 켜면 setTopLed() 의 평소 경로(패턴·킵얼라이브)가 멈추고 rawQueue() 로 넣은 프레임만 나간다. 끄면 평소 패턴을 다시 보낸다
    void setRawMode(bool on);
    bool rawMode() const { return raw_mode_; }
    // 큐에 넣기 (READY · 원시 모드에서만, 꽉 차면 false). poll() 이 회신을 받는 대로 하나씩 보낸다. 30 ms 안에 회신이 없으면 평소처럼 1회 실패로 센다
    bool rawQueue(const uint8_t raw[10]);
    uint8_t rawFree() const { return (uint8_t)(ACIO_RAWQ_SIZE - rawq_n_); }
    bool rawIdle() const { return rawq_n_ == 0 && !led_outstanding_; }   // 큐가 비었고 마지막 프레임의 회신도 받았다(또는 기다리기를 그만뒀다)
    // 진단: 바로 보내고 회신을 찍는다 (약 0.1 s 블로킹). 그 뒤 60 s 동안 LED 프레임을 전부 멈춘다 (실험 결과가 덮이지 않게). hold(0) = 해제
    void rawSendNow(const uint8_t raw[10], Print &out);
    void hold(uint32_t ms);
    // 마지막 호출 뒤 쌓인 이벤트 비트(EV_*)를 돌려주고 지움 (로그용)
    uint8_t  takeEvents() { uint8_t e = events_; events_ = 0; return e; }
private:
    static void encodeHdxs(const uint8_t raw[10], uint8_t out[10]);   // libacio sub_10019180 과 동일한 base-254 인코딩
    bool sendFrame(uint8_t addr, uint16_t cmd, const uint8_t *payload, uint8_t n);   // 링 여유가 모자라면 false (다음 poll 에 재시도)
    bool feed(uint8_t c);          // RX 한 바이트. 완전한(체크섬 맞는) 프레임이 rx_buf_ 에 완성되면 true
    void resetParser();
    void handleFrame(uint32_t now);
    void startInit(uint32_t now);
    void fail(uint32_t now, uint8_t ev);
    void sendLedFrame(uint32_t now);
    void sendRawFrame(uint32_t now);
    bool txIdle() const;           // 송신 링·FIFO·시프트 레지스터가 모두 비었나 (브레이크 시작 전 확인)
    // 송신 링
    uint16_t txUsed() const { return (uint16_t)((txq_head_ - txq_tail_) & (ACIO_TXQ_SIZE - 1)); }
    uint16_t txFree() const { return (uint16_t)(ACIO_TXQ_SIZE - 1 - txUsed()); }
    void     txPush(uint8_t b) { txq_[txq_head_] = b; txq_head_ = (uint8_t)((txq_head_ + 1) & (ACIO_TXQ_SIZE - 1)); }
    void     pumpTx();

    SerialUART  *port_ = nullptr;
    uart_inst_t *uart_ = nullptr;
    uint8_t  txq_[ACIO_TXQ_SIZE];
    uint8_t  txq_head_ = 0, txq_tail_ = 0;
    State    state_ = IDLE;
    uint32_t t0_ = 0;              // 현재 상태에 들어온(또는 마지막 송신한) 시각
    uint32_t next_retry_ms_ = 0;
    uint16_t zeros_left_ = 0;
    uint8_t  sof_round_ = 0, sof_seen_ = 0;   // 동기: 몇 회째인가 / 지금까지 연속으로 받은 0xAA 수
    uint32_t sof_t0_ = 0;                     // 이번 회를 시작한 시각
    uint8_t  seq_ = 1;
    uint8_t  node_count_ = 0, enum_count_ = 0, cur_node_ = 0;
    uint16_t wait_cmd_ = 0;        // 응답을 기다리는 명령 코드 (0 = 없음)
    AcioNodeInfo nodes_[ACIO_MAX_NODES];
    // RX 파서
    uint8_t  rx_buf_[5 + ACIO_MAX_PAYLOAD + 1];
    uint8_t  rx_n_ = 0, rx_expected_ = 5;
    bool     rx_in_frame_ = false, rx_esc_ = false;
    // 상판 LED
    uint32_t want_bits_ = 0;  uint8_t want_rgb_[3] = {0, 0, 0};
    uint32_t sent_bits_ = 0;  uint8_t sent_rgb_[3] = {0, 0, 0};
    bool     led_dirty_ = false, led_outstanding_ = false;
    uint8_t  led_misses_ = 0;
    uint32_t last_send_ms_ = 0, tx_count_ = 0;
    uint8_t  init_fail_count_ = 0, events_ = 0;
    uint32_t rx_count_ = 0;
    uint8_t  last_fail_state_ = 0;
    uint8_t  rx_pin_ = 0;
    // 원시 프레임
    uint8_t  rawq_[ACIO_RAWQ_SIZE][10];
    uint8_t  rawq_head_ = 0, rawq_n_ = 0;
    bool     raw_mode_ = false, fast_ok_ = false, hold_ = false;
    uint32_t hold_until_ = 0;
};

extern AcioHost Acio;
