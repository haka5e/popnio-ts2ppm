# firmware

[한국어](README.ko.md)

| Folder | Contents |
|---|---|
| `uf2/popnio-ts2ppm-r4-main-1214a.uf2` | firmware for the rev.4 main pcb, build 1214a |
| `html/ledbus-config.html` | LED strip settings page (Web Serial; open in Chrome or Edge) |
| `src/popnio-ts2ppm/` | Arduino sketch (arduino-pico + Adafruit TinyUSB), emulator tests |
| `src/spice2x-preset/` | spice2x binding preset and installer |
| `src/spice2x-popnio/` | patch for spice2x that sends the game's per-LED strip data to the board |

## Flashing

1. Set the board's switch to UPD and plug in USB. A drive appears.
2. Copy the `.uf2` onto it. The board restarts by itself.
3. Set the switch to HID (or KBD for keyboard mode).

## Settings page

Connect, then set per strip: LED count, direction, max brightness, colour order, gamma, "From Top LED" for HID mode, and an effect and colour for keyboard mode; plus current limits and test patterns. "Send" applies at once, "Save" keeps it over power-off.

## Building

arduino-cli, board `rp2040:rp2040:rpipico`, USB stack TinyUSB, extra linker flag `-Wl,--wrap=tud_descriptor_string_cb`. Details in `src/popnio-ts2ppm/README.md` .

The extend pcb has no firmware of its own; the main pcb drives it.
