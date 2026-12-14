// popnio-ts2ppm: send the game's per-LED tape data to the board (HID output report ID 3).
// The board (USB 239A:CAFE, product "popnio-ts2ppm", firmware build 1202a or later) declares output ID 3 as 61 bytes:
//   [channel 1..7 = game pin][LEDs on this channel][offset][count <= 19][19 x R G B]
// Boards with older firmware have no report ID 3 (output report shorter than 62 bytes) and are left alone.
#include "popnio_tape.h"

#include <windows.h>
#include <setupapi.h>
#include <atomic>
#include <cstring>
#include <mutex>
#include <string>
#include <thread>

extern "C" {
#include <hidsdi.h>
#include <hidpi.h>
}

#include "util/logging.h"

namespace games::popn::popnio_tape {

    static constexpr int CHANNELS = 8;
    static constexpr int MAX_LEDS = 64;
    static constexpr int PKT_LEDS = 19;
    static constexpr USHORT REPORT_LEN = 62;
    static constexpr DWORD SEND_INTERVAL_MS = 16;

    static std::mutex staging_mutex;
    static uint8_t staging[CHANNELS][MAX_LEDS * 3];
    static uint8_t staging_count[CHANNELS];
    static bool staging_dirty[CHANNELS];
    static std::atomic<bool> started{false};

    static HANDLE open_board() {
        GUID guid;
        HidD_GetHidGuid(&guid);
        HDEVINFO info = SetupDiGetClassDevsA(&guid, nullptr, nullptr, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE);
        if (info == INVALID_HANDLE_VALUE) {
            return INVALID_HANDLE_VALUE;
        }
        HANDLE found = INVALID_HANDLE_VALUE;
        SP_DEVICE_INTERFACE_DATA ifd {};
        ifd.cbSize = sizeof(ifd);
        for (DWORD i = 0; found == INVALID_HANDLE_VALUE && SetupDiEnumDeviceInterfaces(info, nullptr, &guid, i, &ifd); i++) {
            union {
                SP_DEVICE_INTERFACE_DETAIL_DATA_A detail;
                char raw[1024];
            } buf {};
            buf.detail.cbSize = sizeof(SP_DEVICE_INTERFACE_DETAIL_DATA_A);
            if (!SetupDiGetDeviceInterfaceDetailA(info, &ifd, &buf.detail, sizeof(buf), nullptr, nullptr)) {
                continue;
            }
            HANDLE h = CreateFileA(buf.detail.DevicePath, GENERIC_WRITE | GENERIC_READ,
                    FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, 0, nullptr);
            if (h == INVALID_HANDLE_VALUE) {
                continue;
            }
            bool ok = false;
            HIDD_ATTRIBUTES attr {};
            attr.Size = sizeof(attr);
            PHIDP_PREPARSED_DATA pp = nullptr;
            if (HidD_GetAttributes(h, &attr) && attr.VendorID == 0x239A && attr.ProductID == 0xCAFE
                    && HidD_GetPreparsedData(h, &pp)) {
                HIDP_CAPS caps {};
                if (HidP_GetCaps(pp, &caps) == HIDP_STATUS_SUCCESS && caps.UsagePage == 0x01 && caps.Usage == 0x05
                        && caps.OutputReportByteLength == REPORT_LEN) {
                    ok = true;
                }
                HidD_FreePreparsedData(pp);
            }
            if (ok) {
                found = h;
                log_info("popnio_tape", "board found, sending per-LED tape data: {}", buf.detail.DevicePath);
            } else {
                CloseHandle(h);
            }
        }
        SetupDiDestroyDeviceInfoList(info);
        return found;
    }

    static void sender() {
        HANDLE board = INVALID_HANDLE_VALUE;
        DWORD last_try = 0;
        DWORD last_sent[CHANNELS] {};
        bool said_missing = false;
        uint8_t data[CHANNELS][MAX_LEDS * 3];
        uint8_t count[CHANNELS];
        bool dirty[CHANNELS];

        while (true) {
            Sleep(SEND_INTERVAL_MS);
            DWORD now = GetTickCount();

            if (board == INVALID_HANDLE_VALUE) {
                if (last_try != 0 && now - last_try < 2000) {
                    continue;
                }
                last_try = now ? now : 1;
                board = open_board();
                if (board == INVALID_HANDLE_VALUE) {
                    if (!said_missing) {
                        said_missing = true;
                        log_info("popnio_tape", "no popnio-ts2ppm board with per-LED support found (will keep looking)");
                    }
                    continue;
                }
                said_missing = false;
            }

            {
                std::lock_guard<std::mutex> lock(staging_mutex);
                memcpy(data, staging, sizeof(data));
                memcpy(count, staging_count, sizeof(count));
                memcpy(dirty, staging_dirty, sizeof(dirty));
                memset(staging_dirty, 0, sizeof(staging_dirty));
            }

            for (int ch = 1; ch < CHANNELS && board != INVALID_HANDLE_VALUE; ch++) {
                if (!count[ch]) {
                    continue;
                }
                // the game stops calling for strips it does not animate: those are sent once and then left to go stale,
                // so the firmware falls back to its own effect. A strip the game keeps writing is repeated while it is alive.
                if (!dirty[ch]) {
                    continue;
                }
                if (now - last_sent[ch] < SEND_INTERVAL_MS / 2) {
                    continue;
                }
                last_sent[ch] = now;
                for (int off = 0; off < count[ch]; off += PKT_LEDS) {
                    uint8_t report[REPORT_LEN] {};
                    int n = count[ch] - off;
                    if (n > PKT_LEDS) {
                        n = PKT_LEDS;
                    }
                    report[0] = 0x03;
                    report[1] = (uint8_t) ch;
                    report[2] = count[ch];
                    report[3] = (uint8_t) off;
                    report[4] = (uint8_t) n;
                    memcpy(&report[5], &data[ch][off * 3], (size_t) n * 3);
                    DWORD written = 0;
                    if (!WriteFile(board, report, sizeof(report), &written, nullptr)) {
                        log_warning("popnio_tape", "write failed (error {}), will look for the board again", GetLastError());
                        CloseHandle(board);
                        board = INVALID_HANDLE_VALUE;
                        last_try = now ? now : 1;
                        break;
                    }
                }
            }
        }
    }

    void update(uint32_t pin, const uint8_t *rgb, uint32_t led_count) {
        if (pin < 1 || pin >= CHANNELS || rgb == nullptr || led_count == 0) {
            return;
        }
        if (led_count > MAX_LEDS) {
            led_count = MAX_LEDS;
        }
        {
            std::lock_guard<std::mutex> lock(staging_mutex);
            if (pin >= 4) {
                // speaker / monitor / panel / cabinet strips use 0..127 (seen 12-02 with dest U): bring them to 0..255 like the others
                // and they come in G R B order (spice2x popn.cpp TAPELED_MAPPING maps byte 0 to *_G for pins 4-7): send R G B
                static const int from[3] = {1, 0, 2};
                for (size_t i = 0; i < (size_t) led_count; i++) {
                    for (int j = 0; j < 3; j++) {
                        uint8_t v = rgb[i * 3 + from[j]];
                        if (v > 127) {
                            v = 127;
                        }
                        staging[pin][i * 3 + j] = (uint8_t) (v * 2 + (v >> 6));
                    }
                }
            } else {
                memcpy(staging[pin], rgb, (size_t) led_count * 3);
            }
            staging_count[pin] = (uint8_t) led_count;
            staging_dirty[pin] = true;
        }
        if (!started.exchange(true)) {
            std::thread(sender).detach();
        }
    }
}
