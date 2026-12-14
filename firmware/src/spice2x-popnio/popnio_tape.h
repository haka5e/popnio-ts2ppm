#pragma once

#include <cstdint>

namespace games::popn::popnio_tape {

    // called from the tape LED hook: pin 1..7, led_count LEDs, 3 bytes (R G B) each
    void update(uint32_t pin, const uint8_t *rgb, uint32_t led_count);
}
