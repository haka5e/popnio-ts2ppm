# spice2x-popnio: per-LED strip data for the popnio-ts2ppm board

spice2x is a separate project under the GPL. This folder does not contain it; it holds only a patch against the spice2x source and two added source files.

## What it adds

The game sends its LED strips LED by LED. Stock spice2x reduces each strip to a single colour and exposes only that as a light. This patch passes the per-LED data, before that reduction, to the popnio-ts2ppm board as HID output report ID 3. The existing single-colour lights are left as they are.

The patch also contains a set of pop'n windowed-subscreen and audio options (see "Files").

## What the game sends

| Pin | Strip | LEDs | Notes |
|---|---|---|---|
| 0 | Buttons | 9 | Not forwarded by this patch |
| 1, 2 | Pop-kun left, right | 16, 16 | Per-LED colours, values 0-255 |
| 3 | Title | 44 | Per-LED colours |
| 4, 5, 6, 7 | Speaker, monitor, panel, cabinet | 40, 18, 28, 22 | Animated only when the region code is U; otherwise the game writes zeros once at start. Values 0-127, colour order G R B |

The size argument the game passes is the LED count; the data is 3 bytes per LED.

## Report

Output report ID 3, 61 bytes after the ID. It must match `hid2.h` in the firmware.

`[channel 1-7 = game pin] [LEDs on this channel] [offset] [count <= 19] [19 x R G B]`

- A strip longer than 19 LEDs is split over several reports.
- Sent about every 16 ms, and only for channels the game has written since the last pass. A strip the game stops writing goes stale, and the firmware returns to its own effect after 500 ms.
- Pins 4-7 are converted to R G B order and scaled from 0-127 to 0-255 before sending.

On the board, LED bus strips show the picture stretched or shrunk to their configured LED count, and the 32-cell top LED unit shows the 44-LED title strip reduced to 32 cells and 7 colours (see `firmware/src/popnio-ts2ppm/README.md`).

## What the board needs

Firmware build 1202a or later (the current build is 1213a). The sender looks for a HID gamepad with VID:PID 239A:CAFE whose output report is 62 bytes long including the ID. Boards with other firmware do not match and receive nothing. If no board is found, or a write fails, it looks again every 2 s.

## Files

| File | Contents |
|---|---|
| `popnio_tape.cpp`, `popnio_tape.h` | New files for `games/popn/`: find the board, collect the per-LED data, send it from a background thread |
| `spice2x.patch` | Changes to existing spice2x files (below) |
| `zig-wrap.c` | Small Windows launcher used to build with zig (below) |

`spice2x.patch` changes:

| File | Change |
|---|---|
| `games/popn/bi3a_hook.cpp` | Calls `popnio_tape::update()` from the tape LED hook for pins 1-7 |
| `CMakeLists.txt` | Adds `popnio_tape.cpp`; turns link-time optimisation off and silences the `__DATE__`/`__TIME__` error for a zig build |
| `hooks/graphics/graphics.cpp`, `launcher/launcher.cpp`, `launcher/options.cpp`, `launcher/options.h` | Options for the pop'n subscreen window and audio: `-popnwsubsize`, `-popnwsubpos`, `-popnwsubborderless`, `-popnwsubtop`, `-popnmute` |

## Applying and building

1. Get the spice2x source.
2. Copy `popnio_tape.cpp` and `popnio_tape.h` into `games/popn/`.
3. Apply `spice2x.patch` from the source root (`patch -p1 < spice2x.patch` or `git apply`).
4. Build the 64-bit target `spicetools_spice64` with the project's normal toolchain. The LTO and `-Wno-date-time` hunks in `CMakeLists.txt` are only needed for the zig build and can be dropped otherwise.

The patch was built with zig as the C/C++ compiler (cmake + Ninja), without MSVC:

- cmake wants each tool as a single executable. `zig-wrap.c` is compiled once and copied to `zig-cc.exe`, `zig-c++.exe`, `zig-ar.exe`, `zig-ranlib.exe`, `zig-rc.exe`; each copy runs `zig <tool> ...` and, for `cc` / `c++`, adds `-target x86_64-windows-gnu`. The path to `zig.exe` is hard-coded in `zig-wrap.c` and must be edited.
- Configure and build:

```
cmake -S <spice2x source> -B b64 -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_SYSTEM_NAME=Windows -DCMAKE_SYSTEM_PROCESSOR=AMD64 \
  -DCMAKE_C_COMPILER=<wrap>/zig-cc.exe -DCMAKE_CXX_COMPILER=<wrap>/zig-c++.exe \
  -DCMAKE_AR=<wrap>/zig-ar.exe -DCMAKE_RANLIB=<wrap>/zig-ranlib.exe -DCMAKE_RC_COMPILER=<wrap>/zig-rc.exe
cmake --build b64 --target spicetools_spice64
```

The result is `b64/spicetools/64/spice64.exe`.

## Limits and status

- Only the 64-bit build was made.
- Button data (pin 0) is not forwarded; the buttons use the normal `Button n R/G/B` lights.
- The patch is written against one snapshot of the spice2x source and may need adjusting for other versions.
- Not yet verified on hardware: the build compiles, but it has not been run with the game or with the board.
