# popnio-ts2ppm firmware (rev.4 main pcb)

Firmware for the RP2040 on the popnio ts2ppm rev.4 main pcb. Arduino sketch built with arduino-pico and Adafruit TinyUSB.

Current build: **1214a** (`TS2PPM_FW_BUILD`, printed in the serial banner). Prebuilt image: `firmware/uf2/`.

What it does:

- Enumerates as one USB device: HID gamepad (buttons) + HID lamp outputs + HID keyboard + CDC serial (log and settings). No driver or helper program on the PC; spice2x binds to the device directly.
- Scans the cabinet inputs at 4 kHz and reports them as gamepad buttons or keyboard keys.
- Drives the cabinet lamps, woofer LED and coin counter through a PCA9685.
- Drives the original top LED unit (an ACIO node) over a UART.
- Drives the extend pcb (9 RGB buttons + 7 LED strips) over the 8-line LED bus.

## Source files

| File | Contents |
|---|---|
| `popnio-ts2ppm.ino` | Main sketch: input scan and debounce, mode switch, outputs to the PCA9685, top LED logic, status LED, serial commands |
| `hid2.h/.cpp` | USB HID: gamepad + output reports, lamp name strings, keyboard interface, USB self-recovery |
| `acio2.h/.cpp` | ACIO host for the top LED unit (UART1, non-blocking state machine) |
| `pca9685.h/.cpp` | Minimal PCA9685 driver (asynchronous I2C writes) |
| `ledbus.h/.cpp` | LED bus: 8 WS281x lines from one PIO state machine + DMA, effects, current limit, stored settings. Rendering runs on core 1 |
| `test_ledbus_emu.py` | Runs the built `lb_*` functions in an emulator and checks bit timing, frame layout, current limit, effects, settings commands, HID report |
| `test_acio_emu.py` | Runs the built ACIO host in an emulator against a model of the top LED unit |
| `check_pins_r4.py` | Compares the firmware's pin, channel and rail tables with the two board files |

## Pins

| GPIO | Use |
|---|---|
| GP0-GP8 | Buttons 1-9 (active low) |
| GP9 / GP10 / GP11 | TEST / SERVICE / coin switch (active low) |
| GP12 / GP13 | Status LED green / blue (low = on) |
| GP14 / GP15 | Mode switch: HID position / KBD position (the selected one is high; both low = UPD position) |
| GP16 / GP17 | Pop-kun switch left (red) / right (blue) (active low) |
| GP18 / GP19 | I2C1 SDA / SCL, 400 kHz, PCA9685 at 0x40 (`Wire1`) |
| GP20 / GP21 | UART1 TX / RX to the top LED unit, 57600 8N1 (`Serial2`) |
| GP22-GP29 | LED bus data D0-D7 (PIO) |

All inputs are read with one `gpio_get_all()` per scan. Internal pull-ups are enabled in addition to the pull-ups on the board (`USE_INTERNAL_PULLUP`).

## Modes

The 3-position slide switch selects the mode. It is read at power-up and every 50 ms afterwards (two equal readings confirm a change), so the mode changes without a reboot and without a USB reconnect. Nothing is stored.

| | HID (status LED green) | KBD (status LED blue) |
|---|---|---|
| Buttons | Gamepad buttons 1-14; the keyboard sends nothing | Keyboard keys; the gamepad reports nothing pressed |
| Lamps, woofer | Game output only. Off when the game output stops for 2 s | Game output if present, otherwise the lamps follow the buttons |
| Top LED unit | Game output (see "Top LED unit") | Always follows the buttons; game output for the top LEDs is ignored |
| LED bus | Game output; off without it | Game output if present, otherwise firmware patterns |

**UPD position.** The hardware holds BOOTSEL in this position and resets the board when the switch leaves it. When the firmware sees the UPD position for 0.5 s it turns off the lamps, the top LED unit and the LED bus, then reboots into the bootloader (`RPI-RP2` drive). Copy the `.uf2`, then move the switch back to HID or KBD. Do not use the Arduino IDE "Upload" (1200 baud touch) with an extend pcb attached: it skips the blank frames and the LEDs freeze at their last colour.

**Mode change indication.** The nine button lamps (and the RGB buttons on the LED bus, in white) blink: three short blinks = keyboard mode, one long blink = HID mode.

**Keyboard mode keys.** Buttons 1-9 = `Z S X D C F V G B`, TEST = F1, SERVICE = F2, coin = F3, red pop-kun = Q, blue pop-kun = T (`KEY_*` in the sketch). The keyboard report is an NKRO bitmap, so there is no limit on simultaneous keys.

**Status LED.** Steady in the mode colour = normal. Blinking at 4 Hz = USB not configured or PCA9685 not answering. Blinking at 1 Hz = top LED unit not answering. 4 Hz takes priority.

**Input timing.** Scan period 250 us. A press is reported immediately, a release after 5 ms stable; the coin switch needs 20 ms stable. TEST and SERVICE behave like any other button.

## USB HID layout

Device: product string `popnio-ts2ppm`, VID:PID 239A:CAFE (Adafruit TinyUSB defaults), `bcdDevice` 0x0601, full speed. Call `TinyUSBDevice.setID()` in `PopnHID2::begin()` if a dedicated ID is wanted.

| Report | Direction | Length (without ID) | Contents |
|---|---|---|---|
| ID 1 | in | 3 B | 16 button bits + 1 padding byte |
| ID 2 | out | 57 B | 16 on/off bits, 32 top LED bits, 51 values (0-255) |
| ID 3 | out | 61 B | Per-LED strip data (vendor usage), see below |
| keyboard (2nd interface, no ID) | in | 10 B | Modifier byte + 72-key bitmap (usages 0x04-0x4B). Not a boot keyboard |

Gamepad buttons: 1-9 = buttons, 10 TEST, 11 SERVICE, 12 coin, 13 red pop-kun (left), 14 blue pop-kun (right), 15-16 unused.

Output report ID 2 (`PopnHidOut` in `hid2.h`):

| Field | Size | Light names |
|---|---|---|
| `lamps` | 16 bits | `Button 1`-`Button 9`, `Coin Blocker`, `Coin Counter`, `Coin Lamp`, `Spare Out 1`-`Spare Out 4` |
| `top_bits` | 32 bits | `Top LED 1`-`Top LED 32` |
| `btn_rgb` | 27 B | `Button n R/G/B` |
| `woofer` | 3 B | `Woofer LED R/G/B` |
| `top` | 3 B | `Top LED R/G/B` |
| `popkun` | 6 B | `Red Pop-Kun R/G/B`, `Blue Pop-Kun R/G/B` |
| `strip` | 12 B | `Speakers R/G/B`, `Monitor R/G/B`, `Control Panel R/G/B`, `Cabinet R/G/B` |

The names are served as HID string descriptors (indexes 0x10-0x72) and are spelled exactly as the spice2x pop'n light names, so "Auto Match Lights" binds them. Each output item carries its own usage and string index, because spice2x miscounts string indexes of ranged items.

Output reports arrive either as SET_REPORT or on the interrupt OUT endpoint; both are handled. GET_REPORT returns the current buttons (input 1) and the last output report (output 2).

**Per-LED strip report (ID 3).** `[channel 1-7][LEDs on this channel][offset][count <= 19][19 x R G B]`. It is sent by the patched spice2x in `firmware/src/spice2x-popnio/`. The channel number is the game's pin number, the same as the LED bus channel. Up to 64 LEDs are kept per channel. Data older than 500 ms is ignored and the channel returns to the firmware effect. Channel 0 is ignored.

### spice2x setup

- Buttons: use the preset in `firmware/src/spice2x-preset/`, or bind by hand in spicecfg (Red Pop-Kun = left switch, Blue Pop-Kun = right switch).
- Lights: spicecfg, Lights, "Auto Match Lights".
- If Auto Match finds only generic names, Windows has cached an older descriptor for the same VID:PID. Remove the device in Device Manager (with "delete driver") and plug it in again.

## Outputs through the PCA9685 (0x40)

Low-side MOSFET gates, active high, PWM about 1017 Hz.

| Channel | Output | Source |
|---|---|---|
| 8, 9, 10, 11, 7, 6, 5, 4, 3 | Button lamps 1-9 | `Button n` bit, or max of `Button n R/G/B` >= 128. Keyboard mode without game output: the button itself |
| 2, 1, 0 | Woofer LED R / G / B (PWM) | `Woofer LED R/G/B` |
| 12 | Coin counter | One 50 ms pulse per coin switch closure, and one per rising edge of `Coin Counter` |
| 13 | Left pop-kun switch lamp (the coin blocker channel) | `Coin Blocker` bit, or max of `Red Pop-Kun R/G/B` >= 128. Keyboard mode: the switch itself |
| 14 | Right pop-kun switch lamp (the coin lamp channel) | `Coin Lamp` bit, or max of `Blue Pop-Kun R/G/B` >= 128. Keyboard mode: the switch itself |

Value 0 is fully off, 255 fully on, anything else a 12-bit duty. Only a chip whose values changed is written, all 16 channels in one transaction, at most once per millisecond, with a DMA write that does not block the scan loop. The driver assumes the chip's `~OE` pin is tied to ground.

The game output counts as present while reports keep arriving; after 2 s without one it counts as stopped (spice2x sends a keep-alive roughly every 495 ms).

With `lg btn=2` (see "LED bus") the old button lamps stay dark and only the RGB buttons on the extend pcb light.

At boot the firmware also probes a second PCA9685 at 0x41. The rev.4 main pcb has none; the banner then shows `board rev4-main` and the analog pop-kun strip outputs of that chip are not used (the pop-kun strips are on the LED bus).

## Top LED unit (ACIO)

The cabinet's original top LED unit is an ACIO node with 32 LED cells. The firmware acts as its host on UART1, 57600 8N1. Everything is a non-blocking state machine; inputs, HID and lamps never wait for the unit, and a missing unit is harmless.

**Start-up**, as the game's own ACIO library does it:

1. Send 0x00 x 525, hold a break for 1450 ms, wait 1200 ms.
2. Send 0xAA x 20 in one burst every 100 ms until 10 consecutive 0xAA come back (16 s per round, 3 rounds).
3. Assign addresses, then GET_VERSION and START_UP for each node.

The burst matters: single 0xAA bytes sent one at a time never got an answer from the real unit.

The first attempt starts 2 s after boot. After a failure, or after 5 consecutive missing replies, the firmware retries 60 s later.

**LED command.** Command 0x0112 with a 10-byte body, base-254 encoded so that 0xAA and 0xFF never appear in the payload. Body before encoding:

| Command | Body | Meaning |
|---|---|---|
| `set_pattern` | `[0x20 \| r>>2] [(r&3)<<6 \| g>>1] [(g&1)<<7 \| b] [cell bits, 7 B]` | One colour (r, g, b 0-127) for all cells whose bit is set. Bit 7 of the first cell byte = cell 1 |
| `set_rgb_mask` | `[0x48 \| ch] 00 00 [cell bits, 7 B]` | `ch` 0 = red, 1 = green, 2 = blue. That component is allowed only in the listed cells |

`set_pattern` carries one colour for the whole unit. The game itself only uses `set_pattern`. `set_rgb_mask` was worked out on a real unit: the mask stays in the unit until it is overwritten or the unit loses power, and the visible colour of a cell is the `set_pattern` colour limited to the components allowed there. Cell 1 is the left end seen from the front.

Frames are sent at most every 20 ms, a reply is expected within 30 ms, and an unchanged pattern is repeated every second.

**HID mode.**

- If the game sets `Top LED 1-32` bits, bits and colour go to the unit as they are.
- If the bits are all zero (spice2x gives the current game's top light only as one `Top LED R/G/B` colour), the firmware builds a **rail**: a history of 32 cells that shifts one cell towards cell 32 every 30 ms, with the current colour, reduced to the nearest of 7 colours, entering at cell 1. A cell keeps its colour all the way to cell 32. The firmware sends white with `set_pattern` once and then three `set_rgb_mask` frames per step.
- If per-LED data for the title strip (report ID 3, channel 3) is fresh, the unit shows that picture instead: the game's 44 LEDs reduced to 32 cells and 7 colours. `lg topflip=1` mirrors it left to right.
- When the rail is no longer used, the firmware resets the masks to "all components everywhere" so that later `set_pattern` frames are not masked.

**Keyboard mode.** The nine buttons are spread over the 32 cells (4 cells each, starting at cells 1, 4, 8, 11, 15, 18, 22, 25, 29). A pressed button lights its cells and stays lit 150 ms after release. Every press picks a new random hue out of 12. Because `set_pattern` has one colour, all lit cells show the colour of the latest press. Build with `TOP_LED_MIRROR` 1 if the cell numbering runs opposite to the buttons.

## LED bus (extend pcb)

The extend pcb has no MCU. This firmware decides everything the 9 RGB buttons and 7 strips show.

### Channels

| Data | GPIO | Output on the extend pcb | 12 V rail | Default |
|---|---|---|---|---|
| D0 | GP22 | WS2811 x 9: buttons 1-9 (colour order RGB) | A | `Button n R/G/B` |
| D1 | GP23 | PK L (left pop-kun strip) | A | `Red Pop-Kun` colour, solid, 16 LEDs |
| D2 | GP24 | PK R (right pop-kun strip) | B | `Blue Pop-Kun` colour, solid, 16 LEDs |
| D3 | GP25 | TOP | A | `Top LED` colour, loop, 44 LEDs |
| D4 | GP26 | SPK | B | `Top LED` colour, loop, 40 LEDs |
| D5 | GP27 | MON | A | `Top LED` colour, loop, 18 LEDs |
| D6 | GP28 | PANEL | B | `Top LED` colour, loop, 28 LEDs |
| D7 | GP29 | CAB | A | `Top LED` colour, loop, 22 LEDs |

The channel numbers are the game's pin numbers. The default LED counts are the counts the game drives on each strip. Strips are 12 V WS2815 (colour order GRB), default brightness cap 128 of 255.

The bus EN line is not a GPIO. It follows USB 5 V, so the 12 V rails of the extend pcb are up whenever the main pcb has USB power, including in the bootloader. The firmware therefore sends blank frames before it stops sending, and keeps resending frames because 12 V comes up later than EN.

### Signal

- One PIO state machine (`pio1`) drives all eight lines; a DMA channel feeds it. If no PIO state machine or DMA channel is free, only the LED bus stays off (`l` shows `NOT running`).
- Bit timing: T0H 0.28 us, T1H 0.60 us, bit period 1.28 us (PIO tick 10 ns; 28 / 60 / 128 ticks). At least 400 us low between frames.
- The period is 1.28 us and not 1.25 us because the buffer and series resistors on the extend pcb lengthen the high phase by 0.02-0.08 us and shorten the low phase by the same amount. At 1.28 us all four phases stay inside the ranges of both chips (WS2811 and WS2815B) in every case; the margin is 0-20 ns. `test_ledbus_emu.py` computes this. To change the timing, edit `LB_T0H_TICKS`, `LB_T1H_TICKS`, `LB_BIT_TICKS` in `ledbus.h`; the PIO program is assembled from them.
- Frames are sent at 60 Hz all the time, also when everything is off. The frame length follows the longest channel; shorter channels are padded with zeros.
- Rendering, current limiting and frame packing run on core 1 and do not touch the 250 us scan loop on core 0.

### Behaviour

| State | Buttons (D0) | Pop-kun strips (D1, D2) | Strips D3-D7 |
|---|---|---|---|
| HID mode, game output present | `Button n R/G/B`; white if only the `Button n` bit is set | As configured (default: pop-kun colour) | As configured (default: `Top LED` colour, loop) |
| HID mode, no game output | Off | Off | Off |
| Keyboard mode, no game output | Own colour (white, yellow, green, blue, red, blue, green, yellow, white) at idle brightness, full when pressed | Per strip, the keyboard-mode effect `kfx` (default: react in red / blue) | Per strip, `kfx` (default: rainbow flow in sky blue, purple, pink, light yellow) |
| Keyboard mode, game output present | Game values | Game values | Game values |
| Mode change | All channels blank for 50 ms, then the buttons blink white like the lamps | | |
| UPD position | Off | Off | Off |

When a channel has fresh per-LED data (report ID 3), that picture replaces the configured effect, stretched or shrunk by interpolation to the configured LED count. This applies only while the game output is present, the channel source is not 0 and no test pattern is running.

**Blank frames** (all channels zero) are sent for 0.3 s after boot, for 50 ms after a mode change, while USB is suspended (PC asleep or shut down), and before entering the bootloader. A WS281x LED keeps its last colour when the data stops, hence the blanking.

### Colour sources and effects

| `src` | Source | | `fx` | Effect |
|---|---|---|---|---|
| 0 | Off (the strip is treated as absent) | | 0 | Solid |
| 1 | `Top LED R/G/B` | | 1 | Loop: the colour travels from the first LED to the last in `loop` ms |
| 2 | `Speakers R/G/B` | | 2 | Breathe: 3 s cycle |
| 3 | `Monitor R/G/B` | | | |
| 4 | `Control Panel R/G/B` | | | |
| 5 | `Cabinet R/G/B` | | | |
| 6 | `Red Pop-Kun R/G/B` | | | |
| 7 | `Blue Pop-Kun R/G/B` | | | |
| 8 | Fixed colour `col` | | | |

The game fills `Speakers`, `Monitor`, `Control Panel` and `Cabinet` only under region U, which is why strips D3-D7 default to the `Top LED` colour.

### Current limit

Every frame the firmware estimates the current from the values it is about to send. If a limit would be exceeded it scales the brightness of all channels by the same factor (down at once, back up by 1/64 per frame to avoid flicker).

- Estimate: a button output draws 18 mA x value / 255. A strip LED draws `led` uA at full white, scaled by (R+G+B)/765, plus `ledq` uA when off. 60 mA of 5 V logic on the extend pcb is counted on rail A. A channel with `src=0` is not counted.
- Limits, all enforced: rail A (D0, D1, D3, D5, D7) <= `raila`; rail B (D2, D4, D6) <= `railb`; both rails together <= the 24 V budget converted to the 12 V side (rail voltage 11.2 V, converter efficiency 85 %).
- Defaults: 3 A per rail, 2 A at 24 V. The 2 A budget is set by the heat in the LED bus diodes on the main pcb. The command accepts up to 2.6 A, but do not raise it before measuring the diode temperature.
- With a 19 V supply set `lg vin=19`; with a small supply lower `lg budget=`.
- The coefficients (current per LED, efficiency) are estimates, not measurements. Measure the strips in use and set `lg led=`.

### Settings (serial commands, stored in flash)

The keyboard-mode items (`kfx`, `kcol`) are independent of the game-mode items (`src`, `fx`, `col`): a strip can be off in one mode and lit in the other. The stored record is version 2 (124 bytes); a version 1 record saved by a build before 1214a is converted at start-up, with the keyboard-mode items set to what that build showed.

Lines starting with `l` must end with Enter (an unfinished line is dropped after 30 s). A change applies at once; `ls` makes it permanent. `firmware/html/ledbus-config.html` is a page that sends the same commands over Web Serial.

| Command | Action |
|---|---|
| `l` | Show settings, current estimate (rail A, rail B, 24 V side, applied scale), frame count, render time, bit timing |
| `l<1-7> src= n= fx= max= ord= gam= rev= col= kfx= kcol=` | Channel settings; give only the items to change. Example: `l3 src=1 n=44 fx=1 max=128` |
| `l0 max= ord= gam=` | Buttons (D0); source and count are fixed |
| `lg budget= raila= railb= led= ledq= vin= idle= loop= btn= topflip=` | Global settings |
| `ls` | Save to flash (inputs and USB stall for about 50 ms) |
| `ld` | Load defaults (not saved until `ls`) |
| `lt<0-3>` | Test pattern, not saved: 0 end, 1 all off, 2 walk channels 0-7 in red / green / blue, 1 s each, 3 all channels full white (no brightness cap, current limit still applies) |
| `l?` | Help |

| Item | Range | Default | Meaning |
|---|---|---|---|
| `src` | 0-8 | 6, 7, then 1 | Colour source |
| `n` | 1-180 | 16, 16, 44, 40, 18, 28, 22 | LED count |
| `fx` | 0-2 | 0 for D1-D2, 1 for D3-D7 | Effect |
| `max` | 0-255 | 128 (buttons 255) | Brightness cap |
| `ord` | 0-1 | 0 (buttons 1) | Colour order: 0 = GRB, 1 = RGB |
| `gam` | 0-1 | 0 | 1 = gamma 2.2. Off by default: game values go to the LEDs unchanged |
| `rev` | 0-1 | 0 | 1 = the strip is sent last LED first (strip mounted the other way round) |
| `col` | `rrggbb` | 000000 | Fixed colour for `src=8` |
| `kfx` | 0-4 | 4 (D1, D2), 3 (D3-D7) | Keyboard mode, no game output: 0 = off, 1 = solid `kcol`, 2 = `kcol` breathing, 3 = rainbow flow, 4 = react (`kcol` at `idle` brightness, full while pressed: D1 follows the red pop-kun, D2 the blue one, D3-D7 any of the nine buttons) |
| `kcol` | `rrggbb` | ff0000 (D1), 0000ff (D2), ffffff | Keyboard mode colour for `kfx` 1, 2, 4 |
| `budget` | 100-2600 mA | 2000 | Current budget at the 24 V input |
| `raila`, `railb` | 100-3000 mA | 3000 | Limit of each 12 V rail |
| `led` | 1000-30000 uA | 25000 | Strip LED current at full white |
| `ledq` | 0-5000 uA | 1000 | Strip LED current when off |
| `vin` | 19-24 V | 24 | Supply voltage |
| `idle` | 0-255 | 128 | Keyboard mode brightness of buttons and pop-kun strips that are not pressed |
| `loop` | 100-4000 ms | 960 | Loop effect: time from the first LED to the last |
| `btn` | 0-2 | 0 | Button light: 0 = old lamps + extend pcb, 1 = old lamps only, 2 = extend pcb only |
| `topflip` | 0-1 | 0 | 1 = the top LED unit shows the game's title-strip picture mirrored |

If any value in a line is out of range or unknown, the whole line is ignored and the reason is printed.

## Other serial commands

The CDC port is for the log and commands (any baud rate; the terminal must assert DTR). On connect the firmware prints a banner: build, board, PCA9685 presence, LED bus state and settings, USB recovery counters, mode switch, ACIO state.

| Command | Action |
|---|---|
| `p` | Probe the top LED unit at several baud rates. Blocks for up to about 30 s; buttons and lamps stop meanwhile. Runs at once, no Enter |
| `m` | `set_rgb_mask` test sequence on the top LED unit, about 40 s, blocking. Runs at once |
| `x<20 hex digits>` | Send a raw 10-byte body to the unit (command 0x0112; the firmware does the encoding), print the reply, then hold normal LED frames for 60 s. Example: `x3FFFFFFFFFFFFF000000` = white on 32 cells |
| `x` | Release the hold |
| `r<mode> [ms]` | Rail: mode 1 = 7 colours per cell (default), mode 0 = one colour for all lit cells. Optional step time 10-500 ms (default 30) |
| `b<0-127>` | Brightness of the rail's white in mode 1 (default 127) |
| `?` | Current rail settings and help |

`x`, `r`, `b`, `?` run on Enter or after 0.3 s of silence. Rail settings are not stored.

When ACIO initialisation fails the log shows `ACIO diag: rx bytes N, last fail at state S` (4 = no 0xAA echo, 6 = address assignment, 7 = GET_VERSION, 8 = START_UP) and a UART self-test line.

## USB self-recovery

Two faults can leave the buttons dead while the lamps still work. The firmware recovers from both; `PopnHID2::service()` runs every scan.

1. **False suspend flag.** TinyUSB marks the bus suspended after 3 ms of silence and clears the flag only on a resume signal, a bus reset or an SOF interrupt, and the RP2040 port normally has the SOF interrupt off. Reports are therefore sent without checking `ready()`, and while the flag is set the SOF interrupt is kept enabled so that a live bus clears it.
2. **Stuck IN endpoint (RP2040-E15).** If a report cannot be sent for 30 ms, the firmware aborts the transfer on the gamepad IN endpoint, returns the endpoint to an empty state and sends the current button state twice. It tries up to 3 times, 100 ms apart. If the endpoint is still blocked after 1.5 s it detaches and re-attaches USB (at most once per 5 s).

That these two are the actual causes of the observed dropouts is an inference from the code and the symptoms; it was not confirmed by reading the controller state. The banner line `USB: suspend flag set N x, reports sent while flagged N, IN endpoint revived N x (could not N), re-attached N x` shows how often each path ran. USB signal errors themselves are not removed by this; it only keeps the buttons from staying dead.

## Building

Requirements: arduino-cli, the arduino-pico core (`rp2040:rp2040`; built with 6.1.1 and its bundled Adafruit TinyUSB), board Raspberry Pi Pico, USB stack Adafruit TinyUSB.

```
arduino-cli compile --fqbn rp2040:rp2040:rpipico --board-options usbstack=tinyusb \
  --build-property "compiler.c.elf.extra_flags=-Wl,--wrap=tud_descriptor_string_cb" \
  --export-binaries firmware/src/popnio-ts2ppm
```

The output is `build/rp2040.rp2040.rpipico/popnio-ts2ppm.ino.uf2` inside the sketch folder. If the command stops with `cleaning build path: ... is a directory`, add `--build-path <empty folder>`.

**The linker flag is required.** The lamp names are HID string descriptors at indexes 0x10-0x72. The library's `tud_descriptor_string_cb` only serves a 12-entry table and is a strong symbol, so the sketch cannot define its own. `--wrap` redirects it to `__wrap_tud_descriptor_string_cb` in `hid2.cpp`, which serves the lamp names and passes everything else to the original. Without the flag the link fails with `undefined reference to __real_tud_descriptor_string_cb`; this is deliberate, so that a build without lamp names cannot be produced by accident.

To build in the Arduino IDE, put the line `compiler.c.elf.extra_flags=-Wl,--wrap=tud_descriptor_string_cb` into a `platform.local.txt` in the core's folder. Other TinyUSB sketches then fail to link until the file is removed, so arduino-cli is the better choice.

Build options at the top of the sketch: `ENABLE_ACIO_TOP`, `DEBUG_SERIAL`, `USE_INTERNAL_PULLUP`, `TOP_LED_MIRROR`.

## Tests (no hardware needed)

```
pip install unicorn pyelftools
python -I -X utf8 test_ledbus_emu.py
python -I -X utf8 test_acio_emu.py
python -I -X utf8 check_pins_r4.py
```

The two emulator tests load `build/rp2040.rp2040.rpipico/popnio-ts2ppm.ino.elf` from the sketch folder (build with `--export-binaries` first) and run the real machine code in Unicorn. They fail if a source file is newer than the ELF.

- `test_ledbus_emu.py`: bit timing against both chips' ranges (PIO program run in a Python PIO model), frame layout, current limit (recomputed with exact fractions), rendering per mode, defaults / CRC / command parsing, frame spacing, HID report length and lamp names, per-LED data, button light routing, strip direction and top unit flip.
- `test_acio_emu.py`: checks that the bytes, break and timing on the serial line match what the game's ACIO library does, and runs start-up and LED commands against a model of the unit. The model only does what that library expects of a unit.
- `check_pins_r4.py`: reads the pin and channel tables from the sources and compares them with the two `.kicad_pcb` files. The board paths at the top of the script (`MAIN`, `EXT`) point at the original working tree and must be changed to `kicad_main/src/ts2ppm-r4-main.kicad_pcb` and `kicad_extend/src/ts2ppm-r4-extend.kicad_pcb`.

PIO, DMA, flash storage and the hand-over between the two cores are not emulated.

## Hardware verification status

Verified on a real cabinet, with an earlier build of this firmware:

- The top LED unit starts up and responds with the ACIO start-up sequence described above.
- The meaning of `set_rgb_mask` (component numbers, overwrite behaviour, persistence), checked step by step on a real unit with raw frames sent from a PC.
- USB enumeration as 239A:CAFE and binding in spice2x.

Not yet verified on hardware:

- Build 1214a as a whole.
- The LED bus: PIO and DMA on the real chip (GP26-GP29 are also ADC pins), the bit timing as seen by the LEDs after the cable, buffer and resistors, colour order of the strips, behaviour of the LEDs right after power-up.
- The current limit against measured current. Only the arithmetic is tested; the coefficients are estimates.
- Saving settings to flash (`ls`), the UPD position entering the bootloader, USB suspend detection. A PC that keeps 5 V on its ports without suspending the bus when it shuts down will leave the LEDs lit.
- Per-LED strip data from the patched spice2x, strip direction (`rev=`) and `topflip=`.
- The rail on the top LED unit as produced by the firmware, including its real frame rate. The same frame sequence sent from a PC looked right but ran slower.
- USB self-recovery: whether the endpoint revival works, whether 30 ms is a good threshold, and whether spice2x picks the device up again after a re-attach.
- Whether the keyboard mode strip pattern resembles a real cabinet. Its colours and speed are estimates.
