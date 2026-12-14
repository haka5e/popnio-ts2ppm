# popnio ts2ppm rev.4 — specification (main pcb, extend pcb)

| Board | What it is |
|---|---|
| **ts2ppm rev.4 main pcb** ("main") | the I/O board: RP2040, cabinet switches, lamps, top LED unit, two 24 V inputs, and two bus connectors to the extend pcb. Design files and notes: this folder ([`README.md`](README.md)) |
| **ts2ppm rev.4 extend pcb** ("extend") | optional LED board under the control panel: nine RGB button drivers, two pop-kun terminals, five strip terminals, its own 24 V → 12 V converters. **No MCU, no firmware.** Design files and notes: `../../kicad_extend/src/` |

Goal: one main board covers all four use cases below; the extend pcb is added only by those who want RGB buttons or strips.

Firmware: `../../firmware/`. Enclosures: `../../enclosure_main/`, `../../enclosure_extend/`. Assembly manual: `../../manual/`.

**Nothing in this specification has been verified on assembled hardware.** Current and timing figures are estimates or datasheet calculations unless stated otherwise.

---

## 1. Use cases

| | Situation | Needs |
|---|---|---|
| **A** | HD cabinet as it is, 24 V type (the I/O box is fed with DC 24 V) | main; the cabinet's 24 V plug on the VL terminal |
| **B** | older HD cabinet, AC type (GQK39-JA; the I/O box takes AC directly, there is no DC 24 V line) | main + a 24 V adapter on the DC jack (a regulated 19 V adapter also works; 12–17 V must not be used, see the main README) |
| **C** | RGB buttons as on the newer cabinet | A or B + extend + 9 × Sanwa OBSA-LHS7F2-LED-7-12V + cables |
| **D** | LED strips | A or B + extend + 12 V addressable strips |

- C and D can be combined or used alone.
- In every case the cabinet-side connectors (M3, M4, M6, M7, M9, M10, M11, 12V OUT) stay JST XH and keep working. With an extend pcb attached, the old lamps (M4) and old switches (M3) remain live, so RGB and original buttons can be mixed. The cabinet connectors were not changed to PHD: M3 and M4 would become the same size and could be swapped.
- Only the pop-kun connectors differ from the previous revision: switch only, two pins (section 2).
- **Unverified for B**: the connector names of the AC-type I/O box are the same, but its pin tables have not been compared. Check them before plugging in. Check also whether its button lamps are incandescent: nine incandescent lamps can exceed the 12 V budget (LED bulbs solve it).
- The newer cabinet (GQZ39, built-in BIO3 board) is not a target.

---

## 2. Main pcb

Block description, pinouts, power tree and layout rules are in [`README.md`](README.md). This section states the requirements.

| Item | Requirement |
|---|---|
| Board | 4 layers, 1.6 mm, 140 × 95 mm; six M3 holes (four corners, middle of the short edges), one of them the cabinet frame-ground point |
| MCU / firmware | RP2040; GPIO assignment of the existing functions as on r0.3 so that one firmware serves both boards |
| Inputs (14) | SW1–9 (M3), TEST / SERVICE / COIN (M6), JOYL / JOYR (pop-kun switches) |
| Outputs (14) | one PCA9685: lamps 1–9 (M4), woofer R/G/B (M9), counter (M7), blocker (M11) |
| Top LED unit | M10: +5 V ×2, GND, RS-232 |
| Power | 24 V in → PTC, reverse diode, TVS → 12 V buck 3 A → 12V OUT (2 A fuse) and cabinet 12 V (2 A fuse). The 5 V buck feeds M10 only. Logic 3.3 V comes from USB only |
| 12V OUT | pins 1–3 +12 V, 4–6 GND — the order of the original I/O box (r0.3 alternated + / GND; re-order the wires when moving a harness over) |
| Other | USB-C, three-position mode switch (UPD / HID / KBD), RGB status LED, snap-off neck in the 5 V buck feed |

### 2.1 Connectors added for rev.4

| Connector | Type | Pins | Purpose |
|---|---|---|---|
| DC jack | barrel 5.5 × 2.1 mm, centre +, 5 A | +24 V, GND | use case B. In parallel with the VL terminal through one series diode per input (no back-feed, a centre-negative adapter is blocked); TVS, input capacitors and 12 V buck are shared. Both may be connected without damage; use one. A jack was chosen over a second wire terminal: an adapter plugs in without crimping, and a wire input already exists |
| Extend-LED (LED bus) | JST PHD 2×10 | D0–D7, +24 V ×4, EN, GND ×7 | to the extend pcb. Eight separate data lines, the same arrangement as LEDOUT1–8 of the newer cabinet's BIO3 board |
| Extend-Key (switch bus) | JST PHD 2×6 | SW1–9, pop-kun L, pop-kun R, GND | switches of the RGB buttons and pop-kuns coming back from the extend pcb; in parallel with M3 and PKL / PKR |
| PKL, PKR | XH 2 ×2 | switch, GND | pop-kun switches only; the pop-kun wires plug straight in. The analog RGB outputs and +12 V of the previous revision are gone, and with them the second PCA9685, six MOSFET cells and a fuse. Pop-kun LEDs move to the extend pcb as addressable strips; 12 V analog RGB pop-kun strips cannot be driven by this board |

PHD was chosen for the two buses over ribbon or XH: thicker wire (24 AWG, 2 A per pin), a locking latch, and the two sizes cannot be interchanged.

M7 is also XH 2-pin with +12 V on pin 1: a pop-kun plug in M7 shorts 12 V into the counter output when the switch closes (the opposite mistake is harmless). The only safeguards are the silk labels and distance — PKL / PKR sit at the left of the bottom edge, M7 at its right end. The enclosure lid has no lettering, so these three positions must be told apart by place or by a label of one's own.

### 2.2 LED bus

- **Data**: GP22–29 (eight consecutive GPIOs, so one PIO state machine drives all eight) → 5 V buffer (74AHCT541) → series resistor per line → connector. The buffer is powered from USB 5 V, independent of the 5 V buck, so the bus still works with the buck's neck cut.
- **The buffer is on the main pcb to contain faults**: 24 V runs in the same cable. A wiring fault costs the buffer and not the RP2040. The extend pcb conditions the signals once more (section 3).
- **Pin table**: PHD odd row 1, 3 … 19, even row 2, 4 … 20; column c holds pins 2c−1 and 2c.

| Column | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| odd pin | 1 +24V | 3 GND | 5 D0 | 7 GND | 9 D2 | 11 D4 | 13 GND | 15 D6 | 17 GND | 19 +24V |
| even pin | 2 +24V | 4 GND | 6 D1 | 8 EN | 10 D3 | 12 D5 | 14 GND | 16 D7 | 18 GND | 20 +24V |

  With any double-ended cable — straight, rows swapped, ends swapped, or both — +24 V meets only +24 V, the columns beside +24 V are GND in both rows (no diagonal contact with data either), data meets only data, and EN is exchanged at worst with GND behind its 10 kΩ. **Only the 1:1 cable works**: any mirrored cable grounds EN, so the extend pcb's 12 V does not start (nothing is damaged). A mirrored switch-bus cable moves GND and makes one button read as pressed.
- **+24 V**: the incoming 24 V is passed on unchanged; the extend pcb makes its own 12 V, so none of the main pcb's 12 V 3 A is used for LEDs. The bus has its own PTC (30 V rated) and its own diodes ahead of the main input fuse, which keeps carrying only the main board's share (about 1.7 A).
- **Cable**: 2–3 m from the cabinet floor to the panel, 24 AWG (about 84 mΩ/m). At 3 m: four +24 V wires 21 mΩ/m, seven GND wires 12 mΩ/m, about 0.1 Ω round trip → **0.3 V drop and 0.9 W in the cable at 3 A**, about 0.11 V between the two boards' grounds. 26 AWG is 1.6 times worse. Ready-made double-ended PHD cables of this length were not found, so these two cables are crimped by hand; every other cable in the system is a ready-made part.
- **Before first plugging a cable in**: continuity pin to pin with the same number at both ends; pins 1, 2, 19, 20 isolated from all others. Then plug in the main side only, power up, and check 24 V on 1, 2, 19, 20 and about 0 V on the data pins at the far end.
- **EN**: the buffer supply (USB 5 V) through a resistor — the "main logic alive" signal that enables the extend pcb's converters.
- **Signal**: WS281x single-wire, 800 kHz. A 3 m bundled cable is about 150–200 pF; with the 100 Ω series resistor the edges are about 50 ns, inside the WS281x tolerance of ±150 ns. Crosstalk is removed by the Schmitt buffer on the extend pcb.

### 2.3 Power budget (estimates, not measurements)

Main pcb 12 V (3 A), independent of the LEDs:

| Load | Estimate |
|---|---|
| 12V OUT (card reader, fan, title LED) | about 1 A |
| nine button lamps (LED bulbs), woofer, counter, blocker | around 0.5 A |

Extend pcb 12 V (rail A 3 A + rail B 3 A):

| Load | Estimate |
|---|---|
| nine RGB buttons (rail A) | up to about 0.5 A |
| WS2815 strip, white | 15–25 mA per LED |
| rail A strips: D1 (16 LEDs), D3 (44), D5 (18), D7 (22) | |
| rail B strips: D2 (16), D4 (40), D6 (28) | |

The LED counts are the game's original strip lengths. The terminal fuses of a rail add up to more than its 3 A, so the firmware's current limiter (section 4) has to keep each rail within 3 A.

On the 24 V side: the main pcb draws about 1.7 A (40 W) with its 12 V fully loaded; the extend pcb about 2.6 A (63 W) with buttons and strips fully on (this figure was estimated for 172 LEDs, with a 6-LED monitor strip); together about 4.3 A (103 W).

- Use case A: the cabinet's 24 V supply is 300 W and no longer feeds a PC, so the margin is large.
- Use case B: choose a 24 V 3 A adapter without LEDs, 24 V 5 A with a full set of strips.

---

## 3. Extend pcb

Mounted under the control panel on a printed carrier with tape or hook-and-loop; nothing on the cabinet is drilled or cut. Block description and reasons: `../../kicad_extend/src/README.md`.

### 3.1 Connectors

| Connector | Type | Contents |
|---|---|---|
| LED BUS | JST PHD 2×10 | 1:1 with the main pcb's Extend-LED. **The only power input** — there is no separate supply |
| SW BUS | JST PHD 2×6 | 1:1 with the main pcb's Extend-Key |
| B1–B9 | JST PH 6 (mates with PHR-6) | 1 switch common (GND) · 2 switch · 3 LED +12 V · 4 R · 5 G · 6 B, the order of the Sanwa OBSA-LHS7F2 |
| D1 PK L, D2 PK R | push-in terminal, 6 | +12 V · DI · BI · GND · switch · switch GND. One pop-kun's whole bundle (strip + switch) in one place; usable as a plain strip terminal |
| D3 TOP, D4 SPK, D5 MON, D6 PANEL, D7 CAB | push-in terminal, 4 | +12 V · DI · BI · GND. BI is tied to GND (recommended for the first LED of a WS2815; three-wire strips leave it empty) |

### 3.2 Channels (same numbering as the game and spice2x)

| Data | Output | What the game uses it for (spice2x light name) |
|---|---|---|
| D0 | nine WS2811 → buttons B1–B9 R/G/B | `Button 1~9 R/G/B` |
| D1 | D1 PK L | `Red Pop-Kun R/G/B` |
| D2 | D2 PK R | `Blue Pop-Kun R/G/B` |
| D3 | D3 TOP | `Top LED R/G/B` |
| D4 | D4 SPK | `Speakers R/G/B` |
| D5 | D5 MON | `Monitor R/G/B` |
| D6 | D6 PANEL | `Control Panel R/G/B` |
| D7 | D7 CAB | `Cabinet R/G/B` |

Several strips on one terminal are done in the cable: a Y cable (same picture twice) or in series.

### 3.3 Electrical

- **No MCU.** Two 12 V converters, nine WS2811, signal buffers and connectors. All behaviour is defined by the main pcb's firmware.
- **12 V converters**: 24 V from the bus → two TPS54560 bucks, rail A and rail B, 3 A each. Each is the main pcb's 12 V block reused with identical parts, values, placement and copper, so that no unproven power stage is introduced. Rail A = buttons, D1, D3, D5, D7; rail B = D2, D4, D6. Rail voltage **11.2 V**, lowered from the main pcb's 12.13 V for margin to the Sanwa lamp maximum (12.6 V) and the WS2815 maximum (13.5 V). Input: PTC, TVS, 100 µF, soft-start P-MOSFET for hot-plug inrush. The converters are on this board and not on the main pcb so that their heat stays out of the main enclosure, the main pcb's 12 V section is untouched, and the cable current is halved.
- **Signal conditioning**: each of the eight data lines passes a Schmitt-trigger buffer (5 V, 74HCT14 ×4): 100 kΩ pull-down → 4.7 kΩ → one gate → two gates in parallel → series resistor (330 Ω 2512 for strips, 100 Ω for the buttons); BAT54S clamp at the strip outputs. HCT rather than HC because the main pcb's high level can be as low as 3.8 V. The buffer's 5 V comes from either rail through a 78L05.
- **Buttons**: nine WS2811 in series on D0, VDD from the 5 V rail through 150 Ω with 1 µF (datasheet values). Colour order R-G-B, 16 mA constant current (14–18), outputs rated 20 V. Each driver's three sink outputs pull the cathodes of one button's LEDs; LED +12 V is common, behind a 0.75 A PTC.
- **Switches**: PH pin 1 = GND, pin 2 = SWn → SW BUS. The pop-kun terminals' switch holes go to JOYL / JOYR the same way. Pull-ups are on the main pcb.
- **Strip terminals**: 1.5 A PTC each (a 44-LED strip fully white holds), 330 Ω / 1 W in the data line (survives +12 V on the data hole). **12 V strips only** — silk "12V ONLY".
- **Over-voltage cut-off**: per rail, the main pcb's 12 V cut-off circuit (N-MOSFET + 431) with the threshold moved to about **12.8 V** (12.5–13.35 V).
- **EN**: three transistors hold both bucks' EN pins at GND when the bus EN line is low or the cable is out.
- One green LED per rail on the front, behind the cut-off switch.

### 3.4 Size and mounting

140 × 95 mm, 4 layers, connectors on the front and parts on the back. Six isolated mounting holes; ground comes only through the bus cables.

---

## 4. Firmware requirements

The implementation and its own notes are in `../../firmware/`; where it deviates, the firmware is authoritative. Known deviations: the bit period is 1.28 µs instead of 1.25 µs (below), and replay of a recorded attract-mode pattern (4.1) is not implemented — a built-in pattern is used instead.

| Item | Requirement |
|---|---|
| HID outputs | add `Speakers R/G/B`, `Monitor R/G/B`, `Control Panel R/G/B`, `Cabinet R/G/B` with exactly the spice2x names (39 → 51 values) so that spicecfg auto-matches them; raise bcdDevice so that the host does not reuse a cached descriptor |
| Data output | eight WS281x channels on GP22–29 from one PIO state machine with DMA, 60 frames/s or more, without disturbing USB and the top LED serial link |
| D0 (buttons) | `Button n R/G/B` as given; for games that send only `Button n`, white when lit |
| D1–D7 (strips) | per channel: colour source, LED count, effect, brightness cap, colour order |
| Defaults | pop-kun channels: the game's pop-kun colours, 16 LEDs each. Strip channels: the `Top LED` colour as a running loop (as the original game runs its strips together), LED counts 44 / 40 / 18 / 28 / 22, brightness 50 %. When the game sends per-LED data (patched spice2x, `../../firmware/`), that picture is shown instead, scaled to the configured count |
| **Current limit** | estimate the current of every frame and scale the brightness down when a budget is exceeded: **3 A per rail** (rail A = D0, D1, D3, D5, D7; rail B = D2, D4, D6) and a 24 V-side total. Default total: about 2 A on the 24 V side, because of the thermal limit of the main pcb's LED bus diodes; up to 2.6 A only after their temperature has been measured |
| Configuration | commands over USB serial, stored in flash |
| M3 / M4 | unchanged; old lamps and switches work together with the RGB buttons |
| Board detection | a second PCA9685 answering at boot means r0.3 (analog pop-kun outputs), none means rev.4 main. Whether an extend pcb is attached cannot be detected: LED data is always sent. GP22–29 are unused on r0.3 |

### 4.1 Behaviour per mode

| State | RGB buttons (D0) | Pop-kun strips (D1, D2) | Strips D3–D7 |
|---|---|---|---|
| HID, game sending | `Button n R/G/B` | `Red / Blue Pop-Kun R/G/B` | per channel setting (default: Top colour loop) |
| HID, no output (game closed) | off | off | off |
| KBD (keyboard mode; the PC sends no light data) | an idle pattern generated by the firmware; a pressed button is shown brighter on top of it | idle pattern, brighter when pressed | idle pattern |
| Mode change | white blink together with the old lamps | — | — |
| UPD (bootloader) | off | off | off |

The original intent for keyboard mode was to record the real cabinet's attract-mode lighting once (the per-LED data the game sends to the newer I/O board) and replay it, scaled to the fitted LED counts. Until such a recording exists the idle pattern is a flowing sky-blue → violet → pink → pale-yellow band on the strips with the buttons in their own colours.

**LEDs freezing on the last colour.** A WS281x keeps its last colour when the data stops. The main pcb's logic is USB-powered, so when the PC shuts down the MCU dies while the extend pcb still has 12 V. Two measures:

1. Hardware: the EN line. The extend pcb's converters run only while the main pcb's buffer supply is present, so LED power goes away with USB (and LEDs stay dark if only 24 V is present).
2. Firmware: send an all-off frame after boot, on a mode change, on USB suspend and before entering the bootloader.

**What the extend circuit requires of the firmware**

- Resend every channel periodically (also when dark): the 12 V rails come up tens of ms to 1 s after EN (soft start, buck start-up), so one frame at boot is not enough, and the WS2811 datasheet does not state its power-on output state.
- One bit timing for both chip types, since one PIO drives all eight lines: WS2811 (T0H 0.22–0.38, T1H 0.58–1.0, T0L / T1L 0.58–1.0 µs, reset ≥ 280 µs) and WS2815B (T0H 0.22–0.38, T1H 0.58–0.84, T0L 0.9–5, T1L 0.6–5 µs, reset ≥ 280 µs). The extend pcb's input network (about +0.02 µs) and the 330 Ω with wire capacitance (0 to +0.06 µs) stretch the high time and shorten the low time by the same amount. The firmware therefore sends **T0H 0.28 / T0L 1.00, T1H 0.60 / T1L 0.68 µs (bit 1.28 µs), reset ≥ 300 µs**; with a 1.25 µs bit the strip would see T1L and T0L just below their minimum. Calculated only; to be confirmed by measuring DI at a strip.
- Colour order: buttons R-G-B (WS2811), WS2815 strips G-R-B.
- With EN low the rails are at 0–0.5 V and the rail LEDs are off. In the bootloader EN stays high: 12 V is present, data is not.

---

## 5. Parts per use case

| Case | Boards | Parts and cables |
|---|---|---|
| A | main | XH adapter cables and guides for the seven cabinet connectors, 24 V pigtail, enclosure (`../../manual/`) |
| B | main | A + 24 V adapter, 5.5 × 2.1 plug, centre + |
| C | + extend | 9 × OBSA-LHS7F2-LED-7-12V, 9 × PH 6-pin double-ended cable (PHR-6 to PHR-6), one PHD 2×10 and one PHD 2×6 cable of 2–3 m (hand-crimped, 1:1) |
| D | + extend | WS2815 12 V strips; bare strip wires go straight into the push-in terminals. No extra supply |

No soldering. The only crimping is the two PHD cables. The cabinet harness is not cut; the harness plugs of buttons replaced by RGB ones are unplugged and tied back.

---

## 6. Protection and fault containment

Principle: **no single fault spreads to the expensive parts** — the RGB buttons, the cabinet's original parts, the PC. Damage stops at one inexpensive part on these boards.

### 6.1 Power input

| Situation | Provision |
|---|---|
| 24 V reversed (wires, centre-negative adapter) | series Schottky per input |
| Over-voltage adapter, surge | TVS SMBJ33A + PTC. An adapter above 36 V left connected kills the TVS short (board needs repair, everything behind it is safe). 24 V adapters only |
| 12 V adapter in the 24 V jack | below operating voltage; nothing is damaged |
| VL and jack both connected | diode OR, no back-feed |
| Short on the board | PTC 3 A per input |
| Sagging 24 V | under-voltage lock-out on the 12 V buck (470 kΩ / 39 kΩ): on above about 15.1 V, off below about 13.5 V, so lamps, 5 V buck and top unit never run from a sagging 12 V |
| M10 shorted while fed from the USB backup diode | 1.1 A PTC in the USB feed (large enough to run M10 from USB alone with the buck neck cut) |

### 6.2 A converter fails and passes its input voltage

| Fault | Protected | Provision |
|---|---|---|
| main 12 V buck → 24 V on the 12 V rail | lamps, card reader, fan | 12 V over-voltage cut-off opens the load side at about 14.5 V within microseconds (the load sees 16–22 V for tens of µs); SMBJ15A clamps the buck side until the input PTC opens |
| 5 V buck → 12 V on M10 | the cabinet's top LED unit | M10 cut-off at about 5.63 V (the unit sees 6–7.7 V for tens of µs) + SMBJ5.0A + PTC |
| extend 12 V buck → 24 V | RGB buttons, strips, drivers | per-rail cut-off at about 12.8 V (12.5–13.35 V over tolerance, temperature and reference current), never above the strips' 13.5 V. The rail is 11.2 V (10.9–11.6 V), at least 0.9 V below, and the buck's own FB over-voltage stop (about 12.3 V) acts first. Button LED current is limited separately by the WS2811's 16 mA sinks |
| high voltage towards USB 5 V | the PC | diodes block the reverse path from M10 and the 5 V buck; LED bus data lines have series resistors and clamps, and the buffer supply is separated from USB 5 V by a diode |

Each cut-off on the main pcb can be disabled by crushing a marked resistor link (X12, X5) if it misbehaves.

### 6.3 Cables and connectors

| Situation | Provision |
|---|---|
| 24 V to a data line inside the LED bus cable (main side) | connector → 100 Ω (acts as fuse) → clamp → buffer; SMBJ5.0A on the buffer rail; GND beside +24 V in the pin table |
| the same, extend side | 4.7 kΩ per line → 4 mA into the 74HCT14 input diodes, taken by the 6.2 V zener; 0.07 W in the resistor |
| LED bus 24 V shorted or overloaded | bus PTC on the main pcb |
| extend buck failure shorts its TVS | input PTC 3 A on the extend pcb opens locally |
| LED +12 V to the switch wire in a button cable (PH pins 2 and 3 are neighbours) | the main pcb's input network (1 kΩ + 3.6 V zener) takes 12 V |
| switch bus cable | carries no power pin at all |
| button LED wire shorted to +12 V | constant-current driver stops at 16 mA (18 max) |
| button +12 V to GND | 0.75 A PTC |
| strip terminal + to GND, overload | 1.5 A PTC per terminal + firmware limit of 3 A per rail |
| +12 V wire in a strip data hole | 330 Ω 1 W + BAT54S + two gates in parallel: one hole may stay shorted. **Two holes of the same buffer IC (D2 / D3, D4 / D5, D6 / D7) at once exceed its rating → connect and try strips one at a time** |
| LED bus unplugged and re-plugged quickly | bleeders re-arm the soft start in about 3 s |
| LED bus plugged in with power on | soft start limits the inrush; the rule is still to plug in with power off |
| strip connected with + and − swapped | the board is safe (PTC); **the strip may be damaged** — large + / − legends, hole order matches the strip's wire order |
| 5 V strip connected | cannot be prevented; silk "12V ONLY" |
| pop-kun plug in M7 | silk and distance (section 2.1) |
| PHD 20-pin into 12-pin, or reversed | does not fit (size, key) |
| ESD on long cables | the data clamps; USBLC6 on USB |

### 6.4 USB drop-outs with 24 V applied (seen on r0.3)

- Kept from the earlier countermeasures: logic from USB only, the 5 V buck's copper confined to a corner, solid ground planes, the snap-off neck (cutting it gives the r0.3 fallback with the top LED unit on USB), the USB backup diode.
- The additions must not become a new cause: the LED converters are on the extend pcb, not here; 24 V only passes through the main pcb as DC, routed away from USB, crystal and MCU; the 800 kHz data lines have series resistors and keep away from USB D+ / D− and the crystal.
- The extend pcb's ground joins the main pcb's only through the seven GND pins of the LED bus and the one of the switch bus; it is not bonded to panel metal or frame ground.
- **Acceptance test (not yet done)**: main pcb alone with 24 V, 5 minutes of USB monitoring without a single drop; then again with the extend pcb attached and all strips at maximum.

### 6.5 Bring-up order (expensive parts last)

1. Bus cables: pin mapping and length.
2. Main pcb alone: USB stability, existing cabinet functions.
3. Extend pcb **without buttons**: rail voltage, cut-off thresholds; then channel check with an inexpensive 12 V strip.
4. **One** RGB button: fit, brightness, switch.
5. The other eight buttons and the strips.

---

## 7. Open items (unverified)

1. AC-type cabinet (use case B): connector pin tables and lamp type.
2. Whether the OBSA-LHS7F2 fits the HD panel's buttons unchanged, and how the existing harness is attached under them.
3. LHS7F2 brightness: rated 14 / 19 / 17 mA (R / G / B) at 12 V; with 16 mA constant current and an 11.2 V rail about 10 % dimmer is expected.
4. Real current of the WS2815 strips per LED — sets the current-limit coefficients.
5. Space under the panel for a 140 × 95 mm board.
6. All thresholds, voltages, timings and temperatures in this document.

## 8. Out of scope

- **5 V strips.** The strip terminals deliver 12 V only; a 5 V strip (WS2812B and the like) is destroyed. 12 V strips were chosen even where the newer cabinet uses 5 V ones: a 5 V strip draws 2.5–4 times the current, which shifts colour over 1–2 m of wire, and the buttons need 12 V anyway.
- Emulating the BIO3 protocol; support for the newer cabinet (GQZ39) itself.

## Sources

- HD cabinet wiring diagrams (24 V type and the older AC type), the newer cabinet's wiring diagram and photos of its button LED board.
- spice2x pnm module: light names and tape-LED channels.
- Sanwa connector table for the OBSA-LHS7F2 (JST S6B-PH-K-S, mating PHR-6).
