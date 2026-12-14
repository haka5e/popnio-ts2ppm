# popnio ts2ppm rev.4

[한국어](README.ko.md)

[Purpose]
A new I/O board that lets the HD cabinet used from tunestreet to jam&fizz run High Cheers.
1. Do not touch the official PCB
2. Use the harness as it is

These two rules were set so that an older version can later be swapped back in as it is.
For that reason the usbio2 of the official PCB is not used: the board is recognised as a separate HID device and used from spice2x.

[Contents]
| Folder | Contents |
|---|---|
| [firmware/](firmware/) | `uf2/` ready-to-flash firmware, `html/` LED strip settings page, `src/` source |
| [kicad_main/](kicad_main/) | main board: gerbers, BOM, CPL, renders. KiCad project in `src/` |
| [kicad_extend/](kicad_extend/) | extend board (RGB buttons + LED strips): same layout |
| [enclosure_main/](enclosure_main/) | 3D-printed tray and lid for the main board |
| [enclosure_extend/](enclosure_extend/) | 3D-printed tray and lid for the extend board |
| [enclosure_adapter/](enclosure_adapter/) | harness adapter (3D-printed parts that hold the M connectors and the Dupont pins together) |
| [manual/](manual/) | assembly manual, `kor/` and `eng/` |

Each folder has the finished files at the top with a short README, and the development material under `src/`.
The `.gcode.3mf` files in `enclosure_*/print/` are sliced and optimised for the Bambu Lab P1S Combo (P1SC). On any other printer, slice the `.3mf` plate or the STL files yourself.
The detailed assembly steps and pin tables are in [manual/eng/manual.md](manual/eng/manual.md).

[Constraints]
How you use it depends on which type your PCB is.
1. The type where 24V DC goes into the main PCB (Sunnypark, Lapistoria and later): power the PC from a separate supply and use the 24V DC as it is for the I/O board. (24V terminal = JST VL 2-pin, the cabinet plug fits as it is.)
2. The type where 100V AC goes into the main PCB (Tunestreet): use the 100V AC for the PC supply and feed the I/O board from a separate external 24V supply. (24V IN jack = 5.5 × 2.1 mm, centre positive. 24V 3A for the main board alone, 24V 5A with every LED strip on the extend board.)

The developer has type 1, so operation on type 2 has not been checked.

- The board's logic runs from USB 5V only. With only USB plugged in, button input and firmware update work but no lamp lights.
- The board makes its 12V from the 24V itself. Do not feed a separate external 12V supply into 12V OUT or the cabinet 12V wires.
- Plug and unplug M10, 12V OUT and the extend cables with the 24V off.

[Conversion]
It would be nice if every wire could be plugged in as it is, but that was not the case.
1. COM1 (IC Card Unit) connects to the PC over USB through an RS232-USB converter. (It does not go through the board.)
2. The M~ connectors are JST XM connectors. They are hard to get in Korea, so Dupont pins are pushed into them and received with JST XH connectors. This needs ready-made "JST XH female housing – Dupont male pin" leads, and separate 3D-printed parts that hold the M connector and the Dupont pins together.
   - Leads needed: 12P (M3) · 11P (M4) · 9P (M9) · 7P (M10) · 5P (M6) · 3P (M11) · 2P (M7), one each
   - The pop-kun switches go to the 2-pin XH terminals (PK L · PK R).
3. 12V OUT is a JST YL connector, which is also hard to get and is not a board-mount type, so buy a YL extension lead, cut it and connect it to the push-in terminal block. (What is cut is the newly bought extension lead, not the cabinet harness.) The terminal order is the same as the official PCB: 1–3 = +12V, 4–6 = GND.
4. The extend board is there for SW_L, SW_R, LED strips and RGB buttons. If you do not need it, the main board works alone without it.

[Harness adapter]
One side takes the M connector, the other the Dupont pins, and the two are fixed so they cannot pull apart.
Cable ties, magnets and a separate holder (C-clip) were all tested as the fixing method; cable ties were the best. `enclosure_adapter/` holds both the guides and the C-clips.
It is a good idea to put dummy Dupont pins into the positions that have no wire.
Mind the left/right direction.

[Main]
Connects to: M3 (buttons), M4 (button lamps), M6 (TEST · SERVICE · COIN), M7 (counter), M9 (woofer LED), M10 (Top LED), M11 (coin door), pop-kun L · R, 24V input, 12V OUT, USB-C.

A toggle switch selects one of three modes.
- UPD: for updates. A removable disk (RPI-RP2) appears; putting a uf2 firmware file on it changes the firmware. White stays on while red blinks.
- HID: recognised as HID, for use with spice2x and the like. Steady green is normal (Top LED recognised), a slow blink (once a second) means the Top LED is not recognised, a fast blink (4 times a second) means the PC has not picked up the USB device.
- KBD: recognised as a keyboard. The light is blue. Blinking means the same as in HID.
  - Buttons 1–9 = `Z S X D C F V G B`, TEST = F1, SERVICE = F2, COIN = F3, red pop-kun = Q, blue pop-kun = T
  - While no game is running, the lamp of a pressed button lights.

Input reaches the PC at a USB polling interval of 1 ms, that is 1000 Hz (HID and keyboard alike). A press is sent at once with no delay; only a release waits until the contact has been stable for 5 ms (against contact bounce). The coin switch uses 20 ms.

[Extend]
The extend board is a separate board for High Cheers that adds LED strips and Sanwa RGB LED buttons for the pika-pika pop-kun buttons.
It connects to Main with JST PHD (2.0 mm) 2×10 and 2×6 cables. Both are 1:1 cables.
- 2×10 (Extend-LED): 24V and LED data. The extend board makes its own 12V from the 24V, so it needs no supply of its own.
- 2×6 (Extend-Key): the switches of the nine RGB buttons and the two pop-kuns.
- The LED strips are 12V WS2815; the bare wire ends of a strip are pushed into the push-in terminals. The terminals are D1 PK L · D2 PK R · D3 TOP · D4 SPK · D5 MON · D6 PANEL · D7 CAB.

The game sends a colour for every single LED of a strip, but spice2x turns each strip into one colour before sending it on. Making it the same as the original requires modifying spice2x. (A modified version is in `firmware/src/spice2x-popnio/`.)
Strips D4 to D7 get a pattern from the game only when the game region is U. When it is not U, turn on From Top LED on the settings page so they follow the Top LED colour.

`firmware/html/ledbus-config.html` adjusts the settings. Open it in Chrome or Edge and pick the board's COM port with Connect.
- Per strip: LED count, direction, maximum brightness, colour order, gamma
- HID mode: From Top LED
- Keyboard mode: per strip an effect (off / solid colour / breathe / rainbow flow / react to buttons) and a colour
- Current limits, test patterns
- Send takes effect at once but is lost at power-off. Press Save to keep it.

[How to use]
1. Make the harness adapters.
2. Connect main to USB in the UPD position.
3. Put the firmware (`firmware/uf2/`) on it and switch to HID.
4. Plug in the harness with the 24V off, then switch the 24V on.
5. Assign the buttons in the spice2x config. The device name is `popnio-ts2ppm`. (You can also apply the preset: `firmware/src/spice2x-preset/`.)
6. Go to the lights tab and use auto match.
7. Start the game and check that everything works.

[Not checked]
- Operation on a type 2 (100V AC) cabinet
- The extend board and LED strip firmware, the settings page and the modified spice2x on real hardware
- Fit of the printed cases
- The protection circuits (over-voltage cut-off and so on) in actual operation

pnm is a trademark of Konami. This is an unofficial hobby project and is not affiliated with Konami.
