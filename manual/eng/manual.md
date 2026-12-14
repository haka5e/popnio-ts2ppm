# popnio ts2ppm rev.4 assembly and setup manual

How to order the home-made I/O boards for the pnm HD cabinet (the **main pcb** and the optional **extend pcb**), put them in the cabinet and use them with the game.

- The cabinet harness is **never cut or modified.** The plugs taken off the original I/O box are used as they are.
- No soldering. Crimping is only needed if you make the two main ↔ extend cables yourself.
- Anything marked **[unverified]** has only been designed, calculated or tested in an emulator and has **not yet been checked on real hardware.** Most of what is new in rev.4 (the whole extend pcb, the LED bus, the protection circuits, the cases) falls under this. Go slowly through those steps and measure as you go.
- All file paths are paths inside this repository.

## Contents

1. [The boards](#1-the-boards)
2. [What you need](#2-what-you-need)
3. [Ordering the boards](#3-ordering-the-boards)
4. [When the boards arrive: checks before power](#4-when-the-boards-arrive-checks-before-power)
5. [Power](#5-power)
6. [Flashing the firmware](#6-flashing-the-firmware)
7. [Main pcb case](#7-main-pcb-case)
8. [Connecting the cabinet harness](#8-connecting-the-cabinet-harness)
9. [The extend pcb](#9-the-extend-pcb)
10. [spice2x setup](#10-spice2x-setup)
11. [LED strip settings page](#11-led-strip-settings-page)
12. [Game region and strips D4 to D7](#12-game-region-and-strips-d4-to-d7)
13. [Keyboard mode](#13-keyboard-mode)
14. [I/O check](#14-io-check)
15. [Troubleshooting](#15-troubleshooting)
16. [Safety](#16-safety)
17. [Appendix: serial commands](#17-appendix-serial-commands)

---

## 1. The boards

| | main pcb | extend pcb (optional) |
|---|---|---|
| Size | 140 × 95 mm, 4 layers | 140 × 95 mm, 4 layers |
| Where it goes | cabinet floor (near where the original I/O box sits) | under the control panel |
| What it does | takes the cabinet harness (M3, M4, M6, M7, M9, M10, M11, 12V OUT) and appears on the PC as a USB HID device | drives 9 RGB buttons (D0) and 7 addressable 12 V LED strips (D1 to D7) |
| MCU | RP2040 | none (no firmware: the main pcb controls everything) |
| Power | 24 V in; makes its own 12 V and 5 V. Logic runs from USB | makes two 12 V rails from the 24 V the main pcb passes on |

![main pcb, front](../../kicad_main/ts2ppm-r4-main_render_top.png)

*Main pcb, front (connector side). Top edge: M3, M4, M9, M6. Right edge: M10, 12V OUT, M11. Bottom edge: PKL, PKR, Extend-LED, Extend-Key, M7. Left: mode switch (UPD / HID / KBD), 24 V jack, 24 V header (VL), FG hole. USB-C is on the back, at the left edge. All other parts are on the back.*

![extend pcb, front](../../kicad_extend/ts2ppm-r4-extend_render_top.png)

*Extend pcb, front. Top edge: button headers B1 to B9. Left edge: D1 PK L, D3 TOP, D5 MON. Right edge: D2 PK R, D4 SPK, D6 PANEL. Bottom edge: D7 CAB, LED BUS, SW BUS.*

### Which setup you need

| Situation | What you need |
|---|---|
| HD cabinet as it is (DC 24 V arrives at the I/O box) | The main pcb alone. The cabinet's 24 V plug goes into the 24 V header |
| A cabinet with no DC 24 V lead | Main pcb + a 24 V adapter (24 V jack). **[unverified]** Nobody has confirmed that this cabinet's connector pinouts match the tables below, or that its button lamps are LEDs. Compare that cabinet's wiring diagram with the pin tables before plugging in |
| RGB buttons | The above + extend pcb + 9 RGB buttons |
| LED strips | The above + extend pcb + 12 V addressable LED strips |

- RGB buttons and LED strips can be used together or separately.
- With the extend pcb attached, the old button lamps (M4) and old button switches (M3) keep working. You can convert only some buttons to RGB.
- The newer cabinet with a built-in BIO3 is not supported.

---

## 2. What you need

### Tools

| Tool | Used for |
|---|---|
| Multimeter (diode range, DC V, continuity) | checks before power, cable checks |
| Phillips screwdriver | M3 screws |
| PC + USB-C **data** cable (1 m or longer) | firmware, connection to the game PC |
| 3D printer (PLA) | cases |
| Superglue | lid magnets |
| Labels and a pen | cable and connector names |
| (if you make the extend cables) ratchet crimper | JST PHD contacts |
| (optional) bench supply with current limit | protection circuit test |

### To buy: main pcb

| Part | Qty | Notes |
|---|---|---|
| main pcb (JLCPCB assembled) | 1 | see chapter 3 |
| Ready-made cable, XH 2.54 female to single Dupont male pins (about 15 cm) | one each of 12P, 11P, 9P, 7P, 5P, 3P, 2P | for M3, M4, M9, M10, M6, M11, M7. The Dupont male pins go into the holes of the cabinet plugs (XM) |
| JST YL 6P pigtail (YLR receptacle side, 6 wires) | 1 | for 12V OUT. The cabinet's DC 12 V plug (YLP) plugs straight into it |
| XH 2P plug with wires (one end) | 2 | to plug the pop-kun switches into PKL / PKR on the main pcb |
| 24 V adapter (5.5 × 2.1 mm, centre positive) | 1 | only if the cabinet has no 24 V lead. 3 A without LEDs, 5 A if the extend pcb carries a full set of strips |
| M3×10 pan-head screws | 10 | board 6 + legs 4 |
| Neodymium magnets Ø6 × 3 mm | 8 | 4 pairs for the lid |
| Rubber pads Ø10 | 4 | leg ends |

### To buy: extend pcb (only if you use it)

| Part | Qty | Notes |
|---|---|---|
| extend pcb (JLCPCB assembled) | 1 | see chapter 3 |
| JST PHD 2×10 (20-pin) cable with both ends, 1:1 | 1 | Extend-LED ↔ LED BUS. 24 AWG |
| JST PHD 2×6 (12-pin) cable with both ends, 1:1 | 1 | Extend-Key ↔ SW BUS |
| Sanwa OBSA-LHS7F2-LED-7-12V | up to 9 | RGB buttons. **[unverified]** Whether it fits the HD panel as it is, and whether it is bright enough, has not been checked on a real unit. Buy one first and try it |
| JST PH 6-pin cable with both ends (PHR-6 to PHR-6, 1:1) | one per button | button ↔ extend B1 to B9 |
| 12 V addressable LED strip (WS2815, 60 LED/m) | as needed | **12 V strips only.** A 5 V strip (WS2812B etc.) will burn |
| Hook-up wire 20 to 22 AWG | | bare strip wire ends go straight into the push-in terminals |
| M3×10 pan-head screws | 6 | board |
| Neodymium magnets Ø6 × 3 mm | 8 | 4 pairs for the lid |
| Double-sided tape or hook-and-loop | | fixing under the control panel |

The run from the floor to the control panel is 2 to 3 m. Ready-made PHD cables of that length are hard to find, so the two cables are crimped by hand from PHD housings, contacts and 24 AWG stranded wire (chapter 9). If a ready-made 1:1 cable reaches, use that.

### Printed parts

| File | Contents |
|---|---|
| `enclosure_main/print/8_r4_main.3mf` (sliced for a Bambu P1S: `.gcode.3mf`) | main tray + lid + switch knob + 4 legs |
| `enclosure_extend/print/9_r4_extend.3mf` | extend tray + lid |
| `enclosure_main/stl/`, `enclosure_extend/stl/` | single parts as STL |

PLA, 3 walls, 20 % infill, no supports. The tray prints with its floor on the bed; the lid prints **upside down, top face on the bed.**

**[unverified]** The cases have been designed and collision-checked only. The fit of real prints, the magnet force, and whether the 24 V plug and the USB-C plug fit their notches have not been checked.

---

## 3. Ordering the boards

Both boards are ordered as JLCPCB PCBA (assembled). They arrive with every connector fitted.

| | main pcb | extend pcb |
|---|---|---|
| Gerber | `kicad_main/ts2ppm-r4-main_gerber.zip` | `kicad_extend/ts2ppm-r4-extend_gerber.zip` |
| BOM | `kicad_main/ts2ppm-r4-main_bom.csv` | `kicad_extend/ts2ppm-r4-extend_bom.csv` |
| CPL | `kicad_main/ts2ppm-r4-main_cpl.csv` | `kicad_extend/ts2ppm-r4-extend_cpl.csv` |

Order options:

| Item | Value |
|---|---|
| Layers, size | 4 layers, 140 × 95 mm, single PCB |
| Thickness | 1.6 mm |
| Surface finish | ENIG |
| Via covering | Plugged (the 4-layer default) |
| Assembly | Standard, **both sides** |
| Edge rails, fiducials | added by JLCPCB |
| Confirm Production file / Confirm Parts Placement | Yes for both: check the pictures the factory sends before approving |

Points to watch:

- **Do not accept substitute parts.** The rotations in the CPL are tied to the part numbers. If a part is short, stop the order. The buffers on the extend pcb must be 74**HCT**14 (HC will not work).
- The edge rails of the main pcb must go **on the top and bottom long edges only.** USB-C overhangs the left edge. Say so in the order remark.
- The Extend-LED (20-pin) and Extend-Key (12-pin) headers on the main pcb **face opposite ways on purpose.** Do not "correct" this in the placement review.
- The 24 V header (VL) on the main pcb has its lock frame toward the board centre. The push-in terminals on the extend pcb have their wire entries toward the board edge.
- Inner layer order (main pcb): Inner 1 = the plane split horizontally, Inner 2 = solid GND.

When the boards arrive, snap the rails off the long edges by hand along the V-groove.

---

## 4. When the boards arrive: checks before power

Touch something metal first and hold the board by its edges. Nothing is plugged in for these checks.

### 4.1 By eye

- Connectors, switch and jack all fitted; no missing or rotated parts on the back.
- 24 V header (VL) on the main pcb: lock frame toward the board centre, the "24V" text fully visible.
- Solder of the Extend-LED and M7 headers on the main pcb not touching the back-side parts right next to them.
- The 7 push-in terminals on the extend pcb: all wire entries face the board edge.

### 4.2 With a multimeter (main pcb, diode range)

Pin numbers are not printed on the board. On **12V OUT** the three positions marked "+" on the silkscreen (toward M11; the bottom one is pin 1) are pins 1 to 3, and the three marked "−" (toward M10) are pins 4 to 6. On **M10**, pin 1 is the end next to 12V OUT.

| Red probe | Black probe | Good | Stop if |
|---|---|---|---|
| 24 V header "+" | 24 V header "−" | OL after 1 to 3 s | a value under 1 V stays |
| 24 V header "−" | 24 V header "+" | OL | a value under 1 V stays |
| 12V OUT "−" (pin 4) | a corner pin of Extend-LED | 0.4 to 0.8 V; OL with the probes swapped | it reads the other way round |
| 12V OUT "−" (pin 4) | 12V OUT "+" (pin 1) | 0.1 to 0.3 V | |
| 12V OUT "+" (pin 1) | 12V OUT "−" (pin 4) | (must not stay low) | a low value stays |
| USB metal shell | 12V OUT "−" (pin 4) | 0 Ω (resistance range) | |

If any line is wrong, do not apply power.

### 4.3 With a multimeter (extend pcb, no power)

- LED BUS pins 1, 2, 19, 20 (+24 V) to GND: not shorted.
- +12V to GND on each strip terminal: not shorted.

### 4.4 (Optional) protection circuit test, if you have a bench supply

The main pcb has over-voltage cut-offs on its 12 V and on the M10 5 V. **[unverified]** These circuits have not been tested on a real board, so if you have a current-limited supply it is worth checking one board before it goes into the cabinet. 24 V and USB unplugged, nothing in the connectors, voltages read with the multimeter. Always switch the output off and reset the voltage before moving a lead.

M10 5 V (do this first):

1. Set the supply to 5.0 V, current limit at minimum (0.03 to 0.05 A), output off.
2. Connect + to the **TP 5V** pad on the front (between Extend-Key and M7) and − to a 12V OUT "−" position, then switch on. M10 pins 1 and 2 read about 5.0 V.
3. Raise the voltage slowly. **Between 5.5 and 5.8 V the M10 +5 V must drop to about 0 V.** **Never go above 5.9 V.** If it has not dropped by 5.8 V the board is faulty.
4. If the current jumps or the voltage will not rise, switch off at once. Do not raise the current limit.
5. Lowering the voltage brings the output back at about 5.3 V.

12 V:

1. Set the supply to 12.0 V, current limit 0.2 A, output off. Connect + to the **TP 12V** pad on the front (not a 12V OUT terminal hole) and switch on.
2. 12V OUT pin 1 reads about 9 to 10.3 V (2 to 3 V low is normal in this test).
3. Raise the voltage slowly. **With TP 12V between 14.1 and 15.0 V, 12V OUT must drop to 0.3 to 0.6 V.** If it has not dropped at 15.5 V, stop there: faulty.
4. Lowering the voltage brings the output back at about 13.2 V.

The test sequence for the extend pcb (rail voltage 10.9 to 11.6 V, cut-off at 12.5 to 13.35 V) is in `kicad_extend/src/README.md`, section "Bring-up".

---

## 5. Power

### 5.1 What is powered from where

| Part | Supply |
|---|---|
| Logic (RP2040, USB, button inputs) | **USB 5 V only** |
| 12 V (button lamps M4, woofer M9, counter M7, M11, 12V OUT) | 24 V in → the board's 12 V converter (3 A) |
| 5 V for the top LED unit on M10 | 24 V in → 12 V → 5 V converter |
| 12 V rails A and B on the extend pcb | 24 V passed on through Extend-LED → two converters on the extend pcb. **On only while the main pcb has USB power** |

With USB alone, button input and firmware update work, but no lamps light.

### 5.2 24 V input

Use **one** of the two inputs (plugging in both does no damage).

| Input | When |
|---|---|
| **24V header (JST VL 2-pin, bottom left)** | The cabinet's DC 24 V plug (VLP-02V) goes straight in. It is keyed and cannot go in backwards |
| **24V IN jack (5.5 × 2.1 mm, centre positive, left edge)** | A 24 V adapter, for a cabinet with no 24 V lead |

- Use a 24 V adapter. A regulated 19 V adapter also works.
- **Do not feed 12 to 17 V continuously under load.** The 12 V cut-off switch then sits half on and gets hot.
- **Do not plug in an adapter above 36 V.** The protection device fails short to block it (the board then needs repair).
- Adapter size: 24 V 3 A without LEDs, 24 V 5 A with a full set of strips on the extend pcb. Do not run the maximum LED setup from a 19 V adapter.

### 5.3 12V OUT terminal (push-in, 6 positions, right edge)

This is the 12 V for the cabinet's IC card reader, door fan and title LED (2 A self-resetting fuse).

| Position | Net | Silkscreen | YL pigtail (YLR) wire |
|---|---|---|---|
| 1 (bottom, toward M11) | +12 V | + | 1 |
| 2 | +12 V | + | 2 |
| 3 | +12 V | + | 3 |
| 4 | GND | − | 4 |
| 5 | GND | − | 5 |
| 6 (top, toward M10) | GND | − | 6 |

- Same order as the 12V OUT of the original I/O box (1 to 3 = +, 4 to 6 = GND).
- Strip 8 to 9 mm of each pigtail wire and push it into its hole (18 to 22 AWG). To release, hold down the lever on top of the terminal and pull.
- Plug the cabinet's DC 12 V plug (YLP) into the YLR of the pigtail.
- **Never feed an external 12 V supply into 12V OUT or the cabinet's 12 V lines.** Use the board's own 12 V only.
- The lid hides the + / − silkscreen. Fit the wires before the lid goes on, or use the table above.

### 5.4 First power

1. Put the bare board on an insulating surface (cardboard, wood). No USB, harness, M10 cable or FG wire.
2. With the cabinet off, plug in the 24 V plug (VL). Use the **keyed plug**, not clip leads.
3. Switch the cabinet on and measure.

| Where | Good |
|---|---|
| 12V OUT pin 1 to pin 4 | about 12.1 V |
| M10 pin 1 (+5 V) to M10 pin 3 (GND) | about 5.0 V |

4. Switch 24 V off and connect the rest. For the very first USB connection, a current-limited charger or hub is safer than the PC.

### 5.5 Fuses and limits

- The cabinet 12 V (M4, M7, M9, M11) sits behind a 2 A self-resetting fuse. **The button lamps must be LED bulbs.** Nine incandescent bulbs can exceed 2 A.
- The fuses trip earlier when hot. Once tripped they recover by themselves after cooling.
- If a 12 V output is shorted, the fuse takes 2 to 40 s to trip. **If all lamps go out, switch 24 V off at once** and look for the cause.
- Plug and unplug 12V OUT, M10 and Extend-LED **with 24 V off.**

---

## 6. Flashing the firmware

Firmware file: `firmware/uf2/popnio-ts2ppm-r4-main-1214a.uf2`. The extend pcb has no firmware.

1. Move the mode switch to **UPD**.
2. Connect the board to a PC with the USB-C cable (USB alone is enough). A drive named `RPI-RP2` appears.
3. Copy the `.uf2` file onto that drive.
4. Move the switch to **HID**. The board resets by itself and runs the firmware.

Device Manager should show **popnio-ts2ppm** (HID game controller), a HID keyboard device and **TinyUSB Serial** (a COM port). No driver is needed.

### Mode switch

| Position | Function | Status LED |
|---|---|---|
| UPD | firmware update (bootloader) | blinking red |
| HID | gamepad + light outputs (normal use) | green |
| KBD | keyboard mode (chapter 13) | blue |

- HID ↔ KBD changes at once, without a restart. The nine button lamps confirm it: KBD = three short flashes, HID = one long flash.
- Moving the switch to UPD while the firmware is running makes it switch off the lamps, the top unit and the LED bus after 0.5 s and enter the bootloader. **[unverified]** If that does not happen, leave the switch on UPD and replug USB.
- With the extend pcb attached, update with the switch, not with the Arduino IDE "Upload" button (the LEDs would freeze on their last colour).

### Status LED

| LED | Meaning |
|---|---|
| steady green / blue | normal (green = HID, blue = KBD) |
| fast blink in that colour (4 Hz) | USB not configured by the PC, or the output chip (PCA9685) not answering |
| slow blink in that colour (1 Hz) | top LED unit (M10) not answering. This is normal when the unit is not connected |
| blinking red | switch is on UPD |
| off | no firmware, or no USB power |

Building from source is described in `firmware/README.md`.

---

## 7. Main pcb case

![main tray](../../enclosure_main/img/r4_main_tray.png)

*The tray: six screw bosses and plain support posts, vent slots along the two long sides, magnet posts in the four corners.*

1. **Legs**: hold the four legs under the tray and screw them on **from inside the tray** with M3×10 (before the board goes in). Stick the rubber pads on the leg ends. The harness passes under the tray between the legs.
2. **Magnets**: glue a magnet into each of the four corner pockets of the tray. Let a fresh magnet snap onto each one, mark its top face with a pen, and glue it into the lid corner with the marked face toward the bottom of the pocket. That gets the polarity right without thinking. Let the glue dry fully before closing the lid.
3. **Board**: connector side up, USB-C toward the notch in the left rim of the tray. Fit M3×10 screws in the six holes. They cut their own thread the first time, so go slowly and do not overtighten.

![before the lid](../../enclosure_main/img/r4_main_off.png)

*The board fixed in the tray (plugs drawn only to show their positions).*

4. **Switch knob**: push the knob onto the lever of the mode switch.
5. **Lid**: **put the lid on before plugging anything in.** Each connector has its own window and the plugs go in through the windows. To open the lid, unplug everything first.

![lid on](../../enclosure_main/img/r4_main_on.png)

*Lid on, plugs through the windows. The 24 V jack plug and USB-C come in from the left.*

![lid from below](../../enclosure_main/img/r4_main_under.png)

*The lid from below: connector windows, vent slots, magnet seats in the four corners.*

- The 24 V jack plug enters through a notch in the left wall of the lid; USB-C enters through a notch in the left rim of the tray.
- The **FG hole** at the bottom left is a plated hole tied to board ground. The lid's 24 V window extends over it so a ring terminal and its wire can come out.
- **The top of the lid carries no text.** With the lid on, the connector names are hidden, so label them. Tell the three 2-pin headers apart in particular: **PK L and PK R are the two at the left of the bottom row, M7 is at the right end of the bottom row.**

---

## 8. Connecting the cabinet harness

Work with the **cabinet switched off and USB unplugged.**

### 8.1 Method

The cabinet's harness plugs (XM) do not fit the headers on the main pcb (XH) directly. **XH to Dupont-male cables** go in between.

1. Unplug the harness plugs (M3, M4, M6, M7, M9, M10, M11, DC 24 V, DC 12 V) from the original I/O box. Do not cut anything. Keep the I/O box.
2. Plug the XH end of each cable into the header of the same name on the main pcb.
3. Push the Dupont male pins at the other end into the **front holes** of the cabinet plug (the side opposite the wires), fully in, one by one starting at pin 1. **Hole n of the cabinet plug ↔ XH pin n, always 1:1.**
4. Find pin 1 of a cabinet plug by its **wire colours** (tables below), not by markings on the plug body or the latch direction. If the colours differ from the tables, check the pin numbers against that cabinet's wiring diagram.
5. Secure each bundle so the Dupont pins cannot pull out, and leave slack so nothing pulls on the wires. A printed holder that wraps the plug and the Dupont housings (guide + C-clip per connector) is in `enclosure_adapter/`.

Pin 1 of the main pcb headers: **on the top edge (M3, M4, M9, M6) and the bottom edge (PKL, PKR, M7) it is the left end when the text reads upright; on the right edge (M10, M11) it is the bottom end.**

### 8.2 Order of connection

| Step | Do |
|---|---|
| 1 | DC 24 V plug → 24V header |
| 2 | M3 → M4 → M9 → M6 → M11 → M7 → M10 |
| 3 | DC 12 V plug (YLP) → the YL pigtail on 12V OUT |
| 4 | pop-kun L / R |
| 5 | USB-C → game PC. Switch on HID |
| 6 | Switch the cabinet on → status LED green |

Switch off at once if there is smoke or a smell, if all lamps light, or if the status LED goes out.

### 8.3 M3: buttons 1 to 9 (12 pins)

| Pin | Signal | Cabinet wire colour (reference) |
|---|---|---|
| 1 | button 1 | green |
| 2 | button 2 | blue |
| 3 | button 3 | purple |
| 4 | button 4 | grey |
| 5 | button 5 | white |
| 6 | button 6 | green |
| 7 | button 7 | blue |
| 8 | button 8 | purple |
| 9 | button 9 | grey |
| 10 | GND | black |
| 11 | GND | black |
| 12 | (not connected) | |

A pressed button connects its pin to GND. Pin 1 is the green wire at the end opposite black, black, empty.

### 8.4 M4: button lamps 1 to 9 (11 pins)

| Pin | Signal | Cabinet wire colour (reference) |
|---|---|---|
| 1 | +12 V (lamp common) | yellow |
| 2 | (not connected) | |
| 3 | lamp 1 − | green |
| 4 | lamp 2 − | blue |
| 5 | lamp 3 − | purple |
| 6 | lamp 4 − | grey |
| 7 | lamp 5 − | white |
| 8 | lamp 6 − | green |
| 9 | lamp 7 − | blue |
| 10 | lamp 8 − | purple |
| 11 | lamp 9 − | grey |

The board pulls the − side of each lamp to GND. Pin 1 is the yellow wire (the empty position is next to it). LED bulbs are polarised: if a single lamp stays dark, turn the bulb 180° in its holder.

### 8.5 M6: TEST, SERVICE, COIN (5 pins)

| Pin | Signal | Cabinet wire colour (reference) |
|---|---|---|
| 1 | TEST | purple |
| 2 | SERVICE | grey |
| 3 | coin switch | green |
| 4 | GND | black |
| 5 | GND | black |

### 8.6 M7: coin counter (2 pins)

| Pin | Signal | Cabinet wire colour (reference) |
|---|---|---|
| 1 | +12 V | yellow |
| 2 | counter − | white |

The board gives a 50 ms pulse for every coin switch closure.

**Pin 1 of M7 is +12 V. A pop-kun plug (also 2 pins) plugged into M7 shorts 12 V when the pop-kun is pressed.** Label the headers.

### 8.7 M9: woofer RGB (9 pins)

| Pin | Signal | Cabinet wire colour (reference) |
|---|---|---|
| 1 | +12 V | yellow |
| 2 | (not connected) | |
| 3 | woofer R − | purple |
| 4 | woofer G − | green |
| 5 | woofer B − | blue |
| 6 to 9 | (not connected) | |

### 8.8 M10: top LED unit (7 pins)

| Pin | Signal | Cabinet wire colour (reference) |
|---|---|---|
| 1 | +5 V | red |
| 2 | +5 V | red |
| 3 | GND | black |
| 4 | GND | black |
| 5 | unit TXD (unit → board) | blue |
| 6 | unit RXD (board → unit) | green |
| 7 | GND | black |

The serial link is at RS-232 levels and the level converter is on the board; there is nothing to select. Pin 1 is at the red, red end. **Plug and unplug M10 with 24 V off.** When the unit answers, the 1 Hz blink of the status LED stops (first attempt 2 s after power-up, then a retry every 60 s).

### 8.9 M11: coin door (3 pins)

| Pin | Signal | Cabinet wire colour (reference) |
|---|---|---|
| 1 | blocker channel output (−) | blue |
| 2 | +12 V (always on) | yellow |
| 3 | +12 V (always on) | yellow |

### 8.10 Pop-kun L / R (PKL, PKR, 2 pins)

| Pin | Signal |
|---|---|
| 1 | pop-kun switch (GND when pressed) |
| 2 | GND |

- **Switch only.** These headers have no LED outputs and no 12 V.
- An XH 2P plug goes straight onto the board, with no Dupont cable in between.
- Pop-kun lighting is a 12 V addressable strip on the D1 PK L / D2 PK R terminals of the extend pcb. Those terminals also have switch holes, so with the extend pcb all the wires of a pop-kun can go there instead (chapter 9).

### 8.11 Other

- The card reader (with its keypad) is separate from this board. It connects directly to a serial port of the game PC.

---

## 9. The extend pcb

### 9.1 The two cables to the main pcb

| main pcb | extend pcb | Cable | Carries |
|---|---|---|---|
| Extend-LED | LED BUS | JST PHD 2×10 (20-pin) | +24 V, GND, data D0 to D7, EN |
| Extend-Key | SW BUS | JST PHD 2×6 (12-pin) | buttons 1 to 9, pop-kun L / R switches, GND (no power pins) |

The 20-pin and 12-pin connectors differ in size and cannot be swapped. **Both cables must be wired 1:1, same number to same number.** A flipped cable does no damage, but the LEDs stay off or one button reads as held down.

**Extend-LED / LED BUS pinout**

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | +24 V | 2 | +24 V |
| 3 | GND | 4 | GND |
| 5 | D0 | 6 | D1 |
| 7 | GND | 8 | EN |
| 9 | D2 | 10 | D3 |
| 11 | D4 | 12 | D5 |
| 13 | GND | 14 | GND |
| 15 | D6 | 16 | D7 |
| 17 | GND | 18 | GND |
| 19 | +24 V | 20 | +24 V |

**Extend-Key / SW BUS pinout**

| Pin | Signal |
|---|---|
| 1 to 9 | buttons 1 to 9 |
| 10 | pop-kun L |
| 11 | pop-kun R |
| 12 | GND |

**If you make the cables yourself**

- 24 AWG stranded wire. Red for +24 V (pins 1, 2, 19, 20) and black for GND makes checking easy.
- Use a ratchet crimper; practise on a few contacts first and pull-test them.
- Wire it 1:1 by pin number.

**Before plugging in for the first time (do not skip)**

1. Continuity: each pin connects to the same number at the other end. The +24 V pins (1, 2, 19, 20) connect to no other pin.
2. The triangle mark on the PHD plug sits at the same end as the triangle on the silkscreen.
3. Plug the 20-pin cable into the **main pcb only**, then apply 24 V and USB. At the free end: pins 1, 2, 19, 20 = 24 V, pin 8 (EN) = about 4.4 to 4.9 V, data pins near 0 V. A data pin must never show 5 V or 24 V.
4. Switch off and plug into the extend pcb. **Plug and unplug Extend-LED with the power off.**

### 9.2 Power rails

| | Rail A | Rail B |
|---|---|---|
| Feeds | buttons B1 to B9, D1 PK L, D3 TOP, D5 MON, D7 CAB | D2 PK R, D4 SPK, D6 PANEL |
| Voltage | about 11.2 V | about 11.2 V |
| Limit | 3 A | 3 A |
| Indicator LED (front) | 12V A | 12V B |

- Each terminal has its own self-resetting fuse: 1.5 A per strip terminal, 0.75 A for the button supply (all nine together).
- A rail disconnects itself above about 12.8 V (over-voltage cut-off).
- **The 12 V rails are on only while the main pcb has USB power.** When USB is unplugged or the PC is off, the LED supply is off too.
- The firmware estimates the current and dims everything automatically when a limit would be exceeded. The limits are rail A ≤ 3 A, rail B ≤ 3 A, and the total on the 24 V side ≤ the budget (default 2 A).
- **[unverified]** The 24 V budget can be set up to 2.6 A, but do not raise it above 2 A before the temperature of the LED bus diodes on the main pcb has been measured. The current factor (25 mA per LED) is an estimate, not a measurement.

### 9.3 First checks (before buttons and strips go on)

**[unverified]** The extend pcb and the LED bus firmware have not been run on real hardware yet. Follow this order and connect the expensive parts last.

1. Connect the two cables to the main pcb and apply 24 V. With USB plugged in, **both the 12V A and 12V B LEDs light** and +12V to GND on a strip terminal reads **10.9 to 11.6 V**. With USB unplugged they must go off.
2. Check the channels with one cheap 12 V strip. Start the "Strips in turn R·G·B" test on the settings page (chapter 11) and move the strip from D1 to D7 **one terminal at a time**: it must light only on its own turn, red → green → blue. If red and green come out swapped, set that strip's Colour order to RGB.
3. Check that things go dark: HID mode without the game = off; KBD = pattern; UPD = off; USB unplugged = off.
4. Connect **one** RGB button and check colour, brightness and switch.
5. If all is well, connect the rest.

### 9.4 RGB buttons: D0, headers B1 to B9 (JST PH 6-pin)

| Pin | Signal |
|---|---|
| 1 | GND (switch common) |
| 2 | switch |
| 3 | +12 V (LED common) |
| 4 | LED R |
| 5 | LED G |
| 6 | LED B |

- Same pin order as the Sanwa OBSA-LHS7F2-LED-7-12V. A PHR-6 to PHR-6 1:1 cable joins button and header. Pin 1 is at the left of each header.
- B1 to B9 = buttons 1 to 9. The switch signals return to the main pcb through the SW BUS cable and are in parallel with the same buttons on M3.
- Where a button is replaced by an RGB one, **unplug the old harness plug and tie it out of the way; do not cut it.**
- The colour is the game's `Button n R/G/B`. A game that only sends on/off lights the button white.
- Whether the button light goes to the old lamps (M4), the RGB buttons or both is chosen with the serial command `lg btn=` (chapter 17).

### 9.5 Strip terminals D1 to D7 (push-in)

| Terminal | Silkscreen | For | Rail | Default LED count |
|---|---|---|---|---|
| D1 | D1 PK L | pop-kun left | A | 16 |
| D2 | D2 PK R | pop-kun right | B | 16 |
| D3 | D3 TOP | title (top) | A | 44 |
| D4 | D4 SPK | speakers | B | 40 |
| D5 | D5 MON | monitor | A | 18 |
| D6 | D6 PANEL | control panel | B | 28 |
| D7 | D7 CAB | cabinet | A | 22 |

The default counts equal the number of LEDs the game drives on each strip. A strip cut to that length needs no setting. Other lengths (1 to 180) are set on the settings page; the game pattern is stretched or shrunk to the configured count.

Hole order (printed on the board):

| Hole | Connect |
|---|---|
| +12V | strip + |
| DI | strip data in |
| BI | strip backup data in (WS2815). Tied to GND on the board. Leave empty for 3-wire strips |
| GND | strip GND |
| SW, SW | (D1 and D2 only) the two wires of the pop-kun switch |

- Position of hole 1 (+12V): at the **top** on the left-edge terminals (D1, D3, D5), at the **bottom** on the right-edge terminals (D2, D4, D6), at the **left** on D7. Always go by the silkscreen.
- **The lid hides the hole names.** Fit the wires with the lid off, reading the silkscreen, or label the hole order.
- **12 V strips only (silkscreen "12V ONLY").** A 5 V strip will burn.
- **Swapping + and GND can damage the strip.**
- **Connect one strip, test it, then connect the next.** One data hole survives a +12 V wire pushed in by mistake, but two at once can damage a buffer chip.
- Several strips on one terminal: a Y cable (same picture on both) or in series (end of one strip → next strip).
- Without pop-kuns, D1 and D2 can be used as ordinary strip terminals (leave the switch holes empty).
- Wire 20 to 22 AWG, stripped and pushed in.

### 9.6 Extend case

![extend before the lid](../../enclosure_extend/img/r4_ext_off.png)

*The extend pcb fixed in its tray. The row at the top is the button cables; the strip wires leave at both sides.*

![extend lid on](../../enclosure_extend/img/r4_ext_on.png)

*Lid on. The strip wires leave the push-in terminals at an angle, over the lid.*

1. Glue the 8 magnets into tray and lid the same way as for the main case.
2. Fix the board in the tray with six M3×10 screws.
3. Put the lid on first, then fit plugs and wires through the windows.
4. There are no legs; the bottom is flat. Fix it under the control panel with double-sided tape or hook-and-loop. No holes are drilled in the cabinet.

- All mounting holes of the extend pcb are isolated. Its ground reaches the main pcb through the cables only. Do not ground it separately to the panel metal.
- **[unverified]** With the bottom stuck to the panel, heat can leave only through the side slots and the lid slots. The converter temperature has not been checked. On first use, run it bright for a while and feel how warm it gets.

---

## 10. spice2x setup

The device name is **popnio-ts2ppm**. It is bound directly in spicecfg; no helper program is needed.

### 10.1 Buttons

With the preset, in one go:

1. Run `firmware/src/spice2x-preset/install_preset.bat`. (It adds the presets to spice2x's user preset file and keeps the previous file as `.bak`.)
2. spicecfg → Pop'n Music → **Buttons** → **Presets** → **"popnio-ts2ppm (HID)"**
3. In the "popnio-ts2ppm" row of the table choose the popnio-ts2ppm device and press **Apply**.

That binds 14 inputs: Button 1 to 9, Test, Service, Coin Mech, Red Pop-Kun, Blue Pop-Kun. The preset for keyboard mode is **"popnio-ts2ppm (Keyboard)"**.

By hand: click an entry, then press that button on the cabinet. **Red Pop-Kun = left pop-kun, Blue Pop-Kun = right pop-kun.**

### 10.2 Lights

Press **Lights → Auto Match Lights** once. The following names are bound to the popnio-ts2ppm outputs of the same name.

| spice2x light | Board output |
|---|---|
| `Button 1` to `9` | button lamps (M4), RGB buttons |
| `Button n R/G/B` | RGB buttons (D0) |
| `Top LED 1` to `32`, `Top LED R/G/B` | top LED unit (M10); the "From Top LED" colour of the strips |
| `Woofer LED R/G/B` | woofer (M9) |
| `Red / Blue Pop-Kun R/G/B` | pop-kun strips (D1, D2) |
| `Speakers`, `Monitor`, `Control Panel`, `Cabinet R/G/B` | colour sources for the strips (D4 to D7) |

- Leave the rest (SD Hi / Left / Right Lamp, IC Card) empty.
- After changing to this firmware from a different build, press Auto Match once more.
- If every name shows as "Output …", Windows has remembered old device information. Remove popnio-ts2ppm in Device Manager (tick "delete the driver") and plug it in again.

### 10.3 What works without the patch / the per-LED strip patch

The game sends the strip LEDs one by one, but stock spice2x reduces that to **one colour per strip.**

| | Stock spice2x (no patch) | spice2x with the per-LED patch |
|---|---|---|
| Buttons, lamps, woofer, counter | work | work |
| RGB buttons (D0) | game colour | game colour |
| Top LED unit (M10) | a "rail": the single colour from the game travels from cell 1 to cell 32 | the game's title-strip pattern, reduced to 32 cells and 7 colours |
| Pop-kun strips (D1, D2) | pop-kun colour, solid | the game's per-LED pattern |
| Strips D3 to D7 | the Top LED colour flowing along the strip ("From Top LED") | the game's per-LED pattern (for D4 to D7 see chapter 12) |

The patch is in `firmware/src/spice2x-popnio/`.

1. Put `popnio_tape.cpp` and `popnio_tape.h` into `games/popn/` of the spice2x source.
2. Apply `spice2x.patch`.
3. Build spice2x (64-bit).

The patch sends the unreduced per-LED data to the board separately. It does not touch the existing light entries, so the setup of 10.1 and 10.2 stays the same. When the game sends no per-LED data for 500 ms, that strip goes back to the firmware's own effect.

**[unverified]** The patched spice2x has only been built. It has not been run with the game or tested against a board.

---

## 11. LED strip settings page

Open `firmware/html/ledbus-config.html` in **Chrome or Edge** (it uses Web Serial; other browsers will not work), on a PC connected to the board by USB.

**[unverified]** This page has not been tested against a real board.

1. **Connect board** → choose the board's serial port. Once connected, the page reads the board's current settings.
2. Change values. Changed rows are highlighted.
3. **Send** = apply at once (lost at power-off). **Save** = keep over power-off. **Read from board** = read the board's values again.

### Per strip

| Item | Meaning |
|---|---|
| LED count | number of LEDs on the strip (1 to 180). Defaults 16, 16, 44, 40, 18, 28, 22 |
| Direction | Forward / Reverse: change it if the pattern runs the wrong way |
| Effect, Colour (Keyboard mode) | what the strip shows in keyboard mode when no game is running. Off / Solid colour / Breathe / Rainbow flow / React to buttons (dim, bright while held: D1 follows the red pop-kun, D2 the blue one, the others any of the nine buttons). The colour field is used by Solid colour, Breathe and React. Defaults: D1, D2 = React (red / blue), D3 to D7 = Rainbow flow |
| From Top LED | on: when the game sends no pattern for the strip, it follows the Top LED colour, flowing along the strip. Off: dark in that case (D1, D2: their pop-kun colour). A strip the game sends a pattern for shows the pattern either way |
| Max brightness | 0 to 255 (default 128 = 50 %) |
| Colour order | GRB (WS2815, default) / RGB: change it if red and green look swapped |
| Gamma | Off / 2.2: evens out the dark end |

The first row, **Top LED (top unit)**, is the cabinet's own top LED unit (M10, fixed at 32 cells). Only its direction can be changed.

### Current limits

| Item | Range | Default |
|---|---|---|
| Current budget at 24 V (mA) | 100 to 2600 | 2000 |
| Rail A limit (mA) | 100 to 3000 | 3000 |
| Rail B limit (mA) | 100 to 3000 | 3000 |
| Current per LED, white (µA) | 1000 to 30000 | 25000 |
| Current per LED, off (µA) | 0 to 5000 | 1000 |
| Input voltage (V) | 19 to 24 | 24 |

- With a 19 V adapter set Input voltage to 19. With a small adapter lower the budget.
- Do not raise the budget above 2000 (see 9.2).

### Test

| Button | Does |
|---|---|
| Strips in turn R·G·B | RGB buttons → D1 → … → D7 in turn, 3 s per strip (red, green, blue, 1 s each). One round takes 24 s |
| All white | everything white (only the current limit applies) |
| All off | everything off |
| End test | ends the test |

A test keeps running until you press "End test", and no game pattern is shown meanwhile.

---

## 12. Game region and strips D4 to D7

What the game sends to the strips depends on its region.

| Strip | Region U | Region not U |
|---|---|---|
| D1 PK L, D2 PK R, D3 TOP, top LED unit | game pattern | game pattern |
| **D4 SPK, D5 MON, D6 PANEL, D7 CAB** | game pattern | **the game sends nothing** |

- When the region is not U, D4 to D7 get no pattern from the game. To light them, **leave From Top LED on** on the settings page (it is on by default). They then follow the Top LED colour.
- The rows marked **U** on the settings page are these four strips.
- The game's region is the dest value in `prop/ea3-config.xml`.
- The per-LED game pattern itself reaches the board only through a spice2x with the patch of 10.3.

---

## 13. Keyboard mode

With the switch on **KBD** the board sends keys as a keyboard on the same USB device (status LED blue). This is for programs that cannot use a gamepad. There is no limit on simultaneous keys.

| Input | Key |
|---|---|
| buttons 1, 3, 5, 7, 9 (lower row) | Z, X, C, V, B |
| buttons 2, 4, 6, 8 (upper row) | S, D, F, G |
| TEST | F1 |
| SERVICE | F2 |
| coin | F3 |
| left (red) pop-kun | Q |
| right (blue) pop-kun | T |

Lights in keyboard mode:

| | Behaviour |
|---|---|
| Button lamps, woofer | the game output if there is one; otherwise the pressed buttons light |
| Top LED unit | the position of each pressed button lights, with a new colour on every press (one colour for the whole unit) |
| RGB buttons (D0) **[unverified]** | lit in their own colours (white, yellow, green, blue, red, blue, green, yellow, white), brighter when pressed |
| Pop-kun strips (D1, D2) **[unverified]** | default: dim red / blue, brighter when pressed |
| Strips D3 to D7 **[unverified]** | default: a flowing pattern of sky blue → purple → pink → pale yellow |

What each strip shows in keyboard mode can be changed per strip in the Keyboard mode columns (Effect, Colour) of the settings page (chapter 11). It is independent of the game-side setting (From Top LED), so a strip can be lit in one mode only. The dim level is Idle brightness.

In spicecfg use the "popnio-ts2ppm (Keyboard)" preset.

---

## 14. I/O check

Check each item in the game's test menu (I/O CHECK).

| | Item | Check | If not |
|---|---|---|---|
| 1 | Buttons 1 to 9 | the right number shows for each press | wrong order = Dupont order in the plug. None work = GND on M3 pins 10, 11 |
| 2 | TEST, SERVICE, COIN | M6 pins 1, 2, 3. Coin → credit +1 and the counter clicks (M7) | |
| 3 | Lamps 1 to 9 | all nine, in order | +12 V on M4 pin 1; bulb polarity |
| 4 | Woofer RGB | red, green, blue | M9 pins 3, 4, 5 |
| 5 | Pop-kun L / R | Red / Blue Pop-Kun under Buttons | which header the PKL / PKR plugs are in |
| 6 | Top LED unit | lights up and the status LED stops its 1 Hz blink | M10 cable, order of pins 5 and 6 |
| 7 | Status LED | steady green during the game | table in chapter 6 |
| 8 | (extend) RGB buttons, strips | test patterns on the settings page | 9.3 |

To check without the game, move the switch to KBD: the lamp of each pressed button lights, and the counter moves when the coin switch closes (24 V must be present for the lamps).

---

## 15. Troubleshooting

| Symptom | Look at (in this order) |
|---|---|
| Status LED off | On UPD, blinking red is normal. On HID / KBD and off = no firmware (flash the UF2 again) or no USB power |
| Fast blink (4 Hz) | Is the USB cable a data cable; does the PC see the device |
| Slow blink (1 Hz) | Top LED unit not answering: M10 cable, is 24 V present |
| `RPI-RP2` does not appear | Switch on UPD? Data cable? Leave the switch on UPD and replug USB |
| Still in the bootloader after updating | Normal while the switch is on UPD. Move it to HID and the board resets |
| Buttons give the wrong numbers | Order of the Dupont pins in the cabinet plug (plug hole n ↔ XH pin n) |
| One button reads as held down | (extend) the SW BUS cable is not 1:1 |
| No lamp lights | Is 24 V present → is there +12 V on M4 pin 1 → if the fuse has tripped, switch off, let it cool, find the short |
| One lamp does not light | LED bulb polarity (turn it 180°) → is that pin's Dupont fully in |
| No 12V OUT (title LED, fan) | wire not fully in the terminal, + / − order, fuse |
| One connector drops out now and then | a Dupont pin not fully in the plug, wires under tension |
| All outputs suddenly off | a fuse tripped or the over-voltage cut-off acted. Switch 24 V off and find the short on that line |
| spicecfg shows only "Output …" names | remove popnio-ts2ppm in Device Manager (delete the driver) and replug |
| (extend) 12V A / 12V B LEDs stay off | USB plugged into the main pcb? 24 V present? Is the 20-pin cable 1:1 (flipped, EN meets GND and nothing switches on) |
| (extend) a strip stays dark | Does the game send that strip a pattern (chapter 12)? From Top LED, LED count, is it a 12 V strip, the DI hole |
| (extend) red and green swapped | set Colour order to RGB on the settings page |
| (extend) strips dim down | the current limit is acting. Reduce LED count or Max brightness |
| (extend) LEDs freeze lit | The PC's motherboard may keep USB 5 V on when it shuts down. Unplugging USB switches them off |
| Buttons stop responding during a game | try another USB cable or port. The firmware has a USB self-recovery, but it is **[unverified]** |

---

## 16. Safety

- **Never plug or unplug a connector with power on.** Switch the cabinet off and unplug USB first. This matters most for 12V OUT, M10 and Extend-LED: 24 V off.
- **Do not cut or modify the cabinet harness.**
- Only 24 V (or regulated 19 V) into the 24 V input. Never 12 to 17 V, never above 36 V.
- No external 12 V into 12V OUT or the cabinet's 12 V lines.
- LED bulbs only in the button lamps.
- 12 V strips only on the extend pcb's strip terminals. Connect and test one strip at a time.
- Never put a pop-kun plug into M7 (M7 pin 1 is +12 V).
- Do not touch the back (component side) of a powered board with probes or metal, and do not rest the board on metal.
- If all lamps go out, or there is smoke or a smell, switch 24 V off at once.
- On first power follow chapter 4 and section 5.4 in order, and move on only when a step checks out.
- Stay with the machine the first time you use anything marked [unverified].

---

## 17. Appendix: serial commands

Open the board's COM port (TinyUSB Serial) in a terminal (any baud rate; DTR must be on to see replies). Commands that start with `l` run only when **ended with Enter**. Everything the settings page does can also be done with these commands.

| Command | Does |
|---|---|
| `?` | current settings and help |
| `l` | LED bus settings, current estimate, status |
| `l<1-7> src= n= fx= max= ord= gam= rev= col= kfx= kcol=` | strip settings (only the ones you need). Example: `l3 n=44 max=128` |
| | `src` colour source: 0 off, 1 Top, 2 Speakers, 3 Monitor, 4 Control Panel, 5 Cabinet, 6 Red Pop-Kun, 7 Blue Pop-Kun, 8 fixed colour (`col=rrggbb`) |
| | `n` LED count 1 to 180; `fx` 0 solid, 1 flowing, 2 breathing; `max` 0 to 255; `ord` 0 GRB, 1 RGB; `gam` 1 = gamma 2.2; `rev` 1 = reversed |
| | `kfx` keyboard mode effect: 0 off, 1 solid, 2 breathing, 3 rainbow flow, 4 react to buttons; `kcol=rrggbb` its colour |
| `l0 max= ord= gam=` | RGB buttons (D0) |
| `lg budget= raila= railb= led= ledq= vin= idle= loop= btn= topflip=` | global settings. `idle` = idle brightness in keyboard mode, 0 to 255; `loop` = flow time in ms (100 to 4000) |
| | `btn` button light: 0 = old lamps (M4) + RGB buttons, 1 = M4 only, 2 = RGB buttons only |
| | `topflip` 1 = the game pattern on the top LED unit is flipped left to right |
| `ls` | save (kept over power-off) |
| `ld` | back to defaults (save with `ls`) |
| `lt<0-3>` | test pattern: 0 end, 1 all off, 2 red / green / blue in turn, 3 all white |
| `l?` | LED bus help |
| `r<0\|1> [ms]` | rail on the top LED unit: 0 = one colour, 1 = colour per cell (default). The number is the step interval, 10 to 500 ms (default 30). Not saved |
| `b<0-127>` | brightness of the rail on the top LED unit. Not saved |

A line with an out-of-range value or an unknown item is ignored as a whole, and the reason is printed.
