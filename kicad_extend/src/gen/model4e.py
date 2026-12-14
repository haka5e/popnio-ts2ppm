# -*- coding: utf-8 -*-
"""ts2ppm rev.4 extend pcb - board model (docs/spec-rev4.md section 3, 2026-11-22).

No MCU. It sits under the control panel and is fed by the main pcb through two JST PHD cables:
  J_BUS1   (2x10) : +24 V x4, GND x7, 8 WS281x data lines D0..D7 (5 V, 800 kHz), EN ("main logic alive")
  J_SWOUT1 (2x6)  : SW1..9, JOYL, JOYR, GND back to the main pcb (no power pins)
What is on it
  1. 24 V input: PTC, TVS, soft-start P-MOSFET (hot-plug inrush), 100 uF bulk (damps the 3 m cable), bleeder
  2. two 12 V rails, each its own TPS54560 buck (3 A nominal) - the 12 V buck of the main pcb, part for part:
       rail A -> buttons, PK L, T3, T5, T7      rail B -> PK R, T4, T6
     Both run only while EN is high (EN low -> the strips lose power, so they cannot freeze on their last colour)
  3. behind each buck the 12 V over-voltage cut-off of the main pcb (N-MOSFET, 431 comparator), trip lowered to ~12.8 V
     and the rail itself lowered to 11.2 V (WS2815 absolute maximum 13.5 V, Sanwa LHS7F2 lamp 12.6 V)
  4. data: connector -> 100k pull-down -> 4.7k -> 74HCT14 (Schmitt) -> two 74HCT14 gates in parallel -> series resistor -> load
       D0      -> 9 x WS2811 (constant-current RGB driver) in a chain -> JST PH 6P to each button lamp
       D1 / D2 -> PK L / PK R push-in terminals (strip + pop-kun switch)
       D3..D7  -> strip terminals T3..T7
  5. 5 V logic rail: 78L05 from either 12 V rail (diode OR)
The blocks taken from the main pcb are CLONED from kicad4m/gen/model4m.py (same parts, same values, nets renamed), so every
change reviewed there is carried over ; what differs is listed in build().
"""
import os, sys, copy
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(os.path.dirname(HERE))
for _d in ("kicad2", "kicad4", "kicad4m"): sys.path.insert(0, os.path.join(REPO, _d, "gen"))
import model2 as m2, model4m as mm
from model2 import Part, R, C, lcsc, all_nets

BOARD_W, BOARD_H = 140.0, 95.0
NCH = 8
RAILS = ("A", "B")
# strip terminals: channel -> (ref, name on the silk, rail)
TERM = {1: ("J_PKL1", "PK L", "A"), 2: ("J_PKR1", "PK R", "B"), 3: ("J_T3", "TOP", "A"), 4: ("J_T4", "SPK", "B"),
        5: ("J_T5", "MON", "A"), 6: ("J_T6", "PANEL", "B"), 7: ("J_T7", "CAB", "A")}
# J_BUS1 = J_LEDBUS1 of the main pcb, pin for pin (a cable crimped 1:1)
BUS = ["+24V_IN", "+24V_IN", "GND", "GND", "DI0", "DI1", "GND", "LB_EN", "DI2", "DI3",
       "DI4", "DI5", "GND", "GND", "DI6", "DI7", "GND", "GND", "+24V_IN", "+24V_IN"]
SWOUT = [f"SW{i}" for i in range(1, 10)] + ["JOYL", "JOYR", "GND"]
assert [n.replace("LBR", "DI").replace("+24V_BUS", "+24V_IN") for n in mm.LEDBUS] == BUS and mm.SWBUS == SWOUT

FP = dict(mm.FP)
FP.update({
    "PH6":    "Connector_JST:JST_PH_B6B-PH-K_1x06_P2.00mm_Vertical",
    "DG4":    "TerminalBlock_Degson:TerminalBlock_Degson_DG250-3.5-04P_1x04_P3.50mm_45Degree",
    "DG6":    "TerminalBlock_Degson:TerminalBlock_Degson_DG250-3.5-06P_1x06_P3.50mm_45Degree",
    "SOIC14": "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
    "SOT89":  "Package_TO_SOT_SMD:SOT-89-3",
    "R2512":  "Resistor_SMD:R_2512_6332Metric",
    "LED0805": "LED_SMD:LED_0805_2012Metric",
    "DPAK":   "Package_TO_SOT_SMD:TO-252-2",
    "TPAD":   "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm",
})
# M3 holes (all unplated, nothing is tied to chassis: the only ground is the bus cable - spec 8.4)
HOLE_XY = {"H1": (3.5, BOARD_H - 3.5), "H2": (BOARD_W - 3.5, BOARD_H - 3.5), "H3": (3.5, 12.0), "H4": (BOARD_W - 3.5, 12.0),
           "H5": (60.0, 22.0), "H6": (48.0, BOARD_H - 3.5)}
KEEP_F, KEEP_IN = 3.75, 2.4          # front like the back: a 7 mm washer stays on bare board (11-22 layout review)
KEEP_B = {h: 3.75 for h in HOLE_XY}

# ---- blocks cloned from the main pcb: main ref -> extend ref ({r} = rail letter)
BUCK = {"U_BK1": "U_BK{r}1", "C_BOOT1": "C_BOOT{r}1", "R_RT1": "R_RT{r}1", "R_FB1": "R_FB{r}1", "R_FB2": "R_FB{r}2", "R_COMP1": "R_COMP{r}1",
        "C_COMP1": "C_COMP{r}1", "C_COMP2": "C_COMP{r}2", "D_CAT1": "D_CAT{r}1", "L1": "L_{r}1", "C_12V1": "C_O{r}1", "C_12V2": "C_O{r}2",
        "C_12V3": "C_O{r}3", "D_TVS2": "D_TVS{r}1", "C_IN1": "C_IN{r}1", "C_IN2": "C_IN{r}2", "C_IN0": "C_IN{r}0", "R_UV1": "R_UV{r}1", "R_UV2": "R_UV{r}2"}
OVP = {"Q_OVP3": "Q_SW{r}1", "R_OVP12G1": "R_OVG{r}1", "DZ_OVP12G1": "DZ_OVG{r}1", "Q_OVP4": "Q_OVP{r}1", "R_OVP12BE1": "R_OVBE{r}1",
       "R_OVP12Z1": "R_OVK{r}1", "U_OVP12": "U_OV{r}1", "R_OVP12T1": "R_OVT{r}1", "R_OVP12D1": "R_OVD{r}1", "R_OVP12H1": "R_OVH{r}1",
       "C_OVP12R1": "C_OVR{r}1", "R_OVP12N1": "R_OVN{r}1", "R_OVP12N2": "R_OVN{r}2", "Q_OVP5": "Q_OVN{r}1", "R_OVP12X1": "R_OVX{r}1",
       "R_SNS12": "R_SNS{r}1", "D_FW12": "D_FW{r}1", "C_12VP1": "C_OP{r}1"}
# the three PTC places of the main pcb block (F3 / F2 / F6 pad 1 = behind the cut-off switch) carry these terminal PTCs
SLOT = {"A": ("F_PKL1", "F_T3", "F_T5"), "B": ("F_PKR1", "F_T4", "F_T6")}
def netmap(r):
    m = {"GND": "GND", "+24V": "+24V_E", "+12V": f"+12V_{r}R", "+12V_P": f"+12V_{r}", "+12V_S": f"+12V_{r}S"}
    for k in ("BOOT", "EN", "RT", "FB", "COMP", "CZ", "SW"): m["BK1_" + k] = f"BK{r}_{k}"
    for k in ("G", "B", "K", "R", "T", "NB", "X"): m["OVP12_" + k] = f"OV{r}_{k}"
    return m
def clone(src, table, r):
    nm = netmap(r); out = []
    for old, new in table.items():
        p = copy.deepcopy(src[old]); p.ref = new.format(r=r)
        for k, v in p.pins.items():
            assert v in nm, (old, k, v)
            p.pins[k] = nm[v]
        p.group = "pwr" + r; p.note = (p.note + " " if p.note else "") + f"[= main pcb {old}]"
        out.append(p)
    return out

# net classes for the PCB (gen_sch2.write_project): main 1.0 mm / 0.3 mm clearance, v12 0.5 mm, the rest 0.2 mm
PWR_ROUTE = ["+24V_IN", "+24V_P", "+24V_E"] + [f"+12V_{r}{s}" for r in RAILS for s in ("R", "")]
NETS_MAIN = PWR_ROUTE + [f"BK{r}_SW" for r in RAILS] + ["+12V_PKL", "+12V_PKR"] + [f"+12V_T{k}" for k in range(3, 8)]
NETS_12V = ["+12V_BTN", "V5_IN", "+5V_L"]
NETS_BTN = ["+12V_BTN"]                 # routed 0.5 mm wide but 0.3 mm from everything else (gen/fr_prep4e.py): it runs past the 5 V rail and the switch pins

def build():
    src = {p.ref: p for p in mm.build()}
    P = []
    # ---------------------------------------------------------------- 1. 24 V input
    P.append(Part("J_BUS1", "Connector_Generic", "Conn_02x10_Odd_Even", "LED BUS", FP["PHD20"], {str(i + 1): n for i, n in enumerate(BUS)},
                  "in", "from the main pcb J_LEDBUS1 (PHD 2x10), cable 1:1", "JST_PHD_B20B"))
    # input PTC, as F1 on the main pcb: a buck that fails short kills its SMBJ15A ; the current then opens this fuse here instead of
    # running through the 3 m cable, D_LB1 and F_LB1 of the main pcb for seconds. 3 A hold at 25 C (the firmware budget is ~2 A at 24 V)
    P.append(Part("F_IN1", "Device", "Polyfuse", "PTC 3A/30V", FP["F2920"], {"1": "+24V_IN", "2": "+24V_P"}, "in", "24 V input fuse", "PTC_24V_3A"))
    P.append(Part("D_TVSI1", "Device", "D_Zener", "SMBJ33A", FP["SMB"], {"1": "+24V_P", "2": "GND"}, "in", "input clamp behind the fuse (K = +24V_P)", "SMBJ33A"))
    P.append(C("C_INP1", "100n", "+24V_P", "GND", "in", "at the clamp"))
    # soft start: hot-plugging the bus cable would otherwise charge ~140 uF through the PHD contacts with a peak of ~160 A.
    # P-MOSFET, source = connector side (body diode blocks connector -> board). Vsg = Vin * 100k / (100k + 100k) = 12 V at 24 V,
    # 15 V zener for surges. The gate-source capacitance only sets how fast Vsg rises (there is no Miller feedback), i.e. the peak
    # of the charging current: 2 x 1 uF (about 1.3 uF at 12 V bias), tau ~65 ms -> a few amps for a few ms (100 nF gave 14-28 A at
    # the edge of the AOD409 SOA, 11-22 circuit review). The bucks wait for UVLO (15 V) ; by then the FET carries more than they ask.
    P.append(Part("Q_IN1", "Transistor_FET", "Q_PMOS_GDS", "AOD409", FP["DPAK"], {"1": "IN_G", "2": "+24V_E", "3": "+24V_P"}, "in",
                  "input soft start (S = connector side, D = board)", "PMOS_60V_DPAK"))
    P.append(R("R_ING1", "100k", "+24V_P", "IN_G", "in", "gate-source"))
    P.append(R("R_ING2", "100k", "IN_G", "GND", "in", "gate to GND: on"))
    P.append(C("C_ING1", "1u", "+24V_P", "IN_G", "in", "slow turn-on (with C_ING2)")); P.append(C("C_ING2", "1u", "+24V_P", "IN_G", "in", "slow turn-on"))
    P.append(Part("DZ_ING1", "Device", "D_Zener", "BZT52C15", FP["SOD123"], {"1": "+24V_P", "2": "IN_G"}, "in", "gate-source clamp (K = source)", "BZT52C15"))
    P.append(Part("C_BULK1", "Device", "C_Polarized", "100u/50V", FP["CP8"], {"1": "+24V_E", "2": "GND"}, "in",
                  "bulk: damps the cable inductance against the buck input ceramics (TI SLUAAL8)", "CAP_EL_100U_50V_SMD"))
    # bleeder: with the cable out the input capacitors would hold their charge for ~20 s and keep the MOSFET on (no soft start on a
    # quick re-plug). 2 x 22k: empty in ~3 s, 26 mW each
    P.append(R("R_BLD1", "22k", "+24V_E", "GND", "in", "input bleeder")); P.append(R("R_BLD2", "22k", "+24V_E", "GND", "in", "input bleeder"))
    # ---------------------------------------------------------------- 2. EN: both bucks run only while the main pcb logic is alive
    # LB_EN = +5V_BUF of the main pcb through 10k (4.1-4.95 V), 0 V / open when its USB is off.
    # Q_EN1 on -> ENX low -> Q_ENA1 / Q_ENB1 off -> each buck's EN is left to its UVLO divider (470k / 39k, as on the main pcb).
    # Q_EN1 off -> ENX pulled up from +24V_E -> both EN pins held at GND. Hard logic levels: the UVLO values stay untouched.
    P.append(R("R_ENS1", "10k", "LB_EN", "EN_F", "en", "series: a mis-crimped 24 V on this pin does no harm"))
    P.append(R("R_ENPD1", "100k", "EN_F", "GND", "en", "open cable = off"))
    P.append(C("C_EN1", "100n", "EN_F", "GND", "en", "3 m of wire: ~1 ms filter"))
    P.append(R("R_ENB1", "47k", "EN_F", "EN_B", "en", "base"))
    P.append(R("R_ENBE1", "47k", "EN_B", "GND", "en", "base-emitter: switches at ~1.3 V on EN_F"))
    P.append(Part("Q_EN1", "Transistor_BJT", "MMBT3904", "MMBT3904", FP["SOT23"], {"1": "EN_B", "2": "GND", "3": "EN_X"}, "en", "EN high -> EN_X low", "MMBT3904"))
    P.append(R("R_ENX1", "220k", "+24V_E", "EN_X", "en", "pull-up: EN low or missing -> bucks off"))
    for r in RAILS:
        P.append(R(f"R_ENQ{r}1", "100k", "EN_X", f"EN_Q{r}", "en", f"base of the rail {r} EN clamp"))
        P.append(Part(f"Q_EN{r}1", "Transistor_BJT", "MMBT3904", "MMBT3904", FP["SOT23"], {"1": f"EN_Q{r}", "2": "GND", "3": f"BK{r}_EN"}, "en",
                      f"holds the rail {r} buck EN at GND while EN_X is high", "MMBT3904"))
    # ---------------------------------------------------------------- 3. two 12 V rails = main pcb 12 V buck + 12 V cut-off, cloned
    for i, r in enumerate(RAILS):
        blk = clone(src, BUCK, r) + clone(src, OVP, r); by = {p.ref: p for p in blk}
        #  The buck is the main pcb's, part for part and (gen/block4e.py) pad for pad: same 3 A rating, same SS56B catch diode.
        #  differences from the main pcb:
        #  - rail 12.13 V -> 11.24 V (10.93-11.57): FB divider top 51k -> 47k. The Sanwa lamp's absolute maximum is 12.6 V and a
        #    12.13 V rail (11.79-12.49) left 0.1 V ; WS2815 works from 9.5 V. The buck's own FB over-voltage stop is then ~12.3 V.
        fb = by[f"R_FB{r}1"]; fb.value = "47k"; fb.lcsc_key = "R0603_47k"; fb.note = "FB top (0.8 V x 50.6 / 3.6 = 11.24 V)"
        by[f"R_FB{r}2"].note = "FB bottom"
        #  - cut-off trip 14.5 V -> 12.8 V (12.47-13.35 with 0.5 % reference + drift, 1 % resistors, 0-4 uA reference current),
        #    release 12.6 V (12.24-13.10): 41.2k / 10k, hysteresis 2.2M (was 47k / 10k / 470k). Always below the WS2815 maximum 13.5 V,
        #    always 0.67 V or more above the rail (a tripped switch comes back by itself), trip >= 0.9 V above the rail
        t = by[f"R_OVT{r}1"]; t.value = "41.2k"; t.lcsc_key = "R0603_41.2k"; t.note = "12 V trip divider top (trip ~12.8 V)"
        h = by[f"R_OVH{r}1"]; h.value = "2.2M"; h.lcsc_key = "R0603_2.2M"; h.note = "hysteresis: a tripped switch stays off until the buck side < ~12.6 V"
        P += blk
        P.append(Part(f"TP{i + 1}", "Connector", "TestPoint", f"TP 12V{r}", FP["TPAD"], {"1": f"+12V_{r}S"}, "pwr" + r,
                      f"rail {r} cut-off test: lab supply in here, watch the rail LED", nobom=True))
        # the small loads of a rail (5 V regulator, rail LED) hang on a net of their own behind 10R: the 2 mm power class cannot reach
        # SOT-23 / 0603 pads (main pcb: R_SNS12), and a short there costs a 0603 resistor, not the rail
        P.append(R(f"R_LG{r}1", "10", f"+12V_{r}", f"V12{r}_L", "pwr" + r, f"rail {r}: feed of the 5 V regulator and the rail LED"))
        P.append(Part(f"D_P{r}1", "Device", "LED", "green", FP["LED0805"], {"1": f"LP{r}_K", "2": f"V12{r}_L"}, "pwr" + r, f"rail {r} on (after the cut-off switch), on the front", "LED0805_GREEN"))
        P.append(R(f"R_P{r}1", "4.7k", f"LP{r}_K", "GND", "pwr" + r, "2 mA"))
        # with EN low and 24 V present the cut-off switch's gate pull-up leaks ~0.2 mA through the gate clamp into the off rail:
        # 2.2k keeps it at 0.4 V (LED dark, strips at 0 V) and empties the output capacitors in ~1 s when EN drops
        P.append(R(f"R_BL{r}1", "2.2k", f"V12{r}_L", "GND", "pwr" + r, f"rail {r} bleeder (5 mA)"))
    # ---------------------------------------------------------------- 4. 5 V logic rail (78L05 from either rail)
    P.append(Part("D_5V1", "Diode", "BAV70", "BAV70", FP["SOT23"], {"1": "V12A_L", "2": "V12B_L", "3": "V5_IN"}, "log", "5 V rail feed: either 12 V rail", "BAV70"))
    P.append(C("C_5VI1", "1u", "V5_IN", "GND", "log", "78L05 input (50 V part)"))
    P.append(Part("U_5V1", "Regulator_Linear", "L78L05_SOT89", "78L05", FP["SOT89"], {"1": "+5V_L", "2": "GND", "3": "V5_IN"}, "log", "5 V for the buffers and the button drivers (~30 mA)", "78L05_SOT89"))
    P.append(C("C_5VO1", "1u", "+5V_L", "GND", "log", "78L05 output")); P.append(C("C_5VO2", "100n", "+5V_L", "GND", "log", "78L05 output"))
    P.append(Part("DZ_5V1", "Device", "D_Zener", "BZT52C6V2", FP["SOD123"], {"1": "+5V_L", "2": "GND"}, "log",
                  "takes the clamp current when 12 V lands on a data hole (the 78L05 cannot sink)", "BZT52C6V2"))
    # ---------------------------------------------------------------- 5. data buffers: 4 x 74HCT14 (KiCad symbol 74HC14: same pins), two channels per chip
    # per channel: gate 1 (Schmitt, inverts) -> gates 2 + 3 in parallel (invert back, double drive, share a fault current)
    GATES = [("1", "2"), ("3", "4"), ("5", "6"), ("9", "8"), ("11", "10"), ("13", "12")]
    for c in range(NCH // 2):
        pins = {"14": "+5V_L", "7": "GND"}
        for j, ch in enumerate((2 * c, 2 * c + 1)):
            g = GATES[3 * j: 3 * j + 3]
            pins[g[0][0]] = f"DS{ch}"; pins[g[0][1]] = f"DM{ch}"
            for (i_, o_) in g[1:]: pins[i_] = f"DM{ch}"; pins[o_] = f"DB{ch}"
        # 74HCT14 (TTL thresholds, VT+ <= 2.1 V): the main pcb's buffer runs from USB 5 V behind a Schottky, its high level can be 3.8 V
        # at this end of the cable - too close to a 74HC14's VT+ (up to 3.7 V)
        P.append(Part(f"U_H{c + 1}", "74xx", "74HC14", "74HCT14", FP["SOIC14"], pins, "buf", f"Schmitt buffers, data {2 * c} / {2 * c + 1}", "74HCT14D"))
        P.append(C(f"C_H{c + 1}", "100n", "+5V_L", "GND", "buf", "74HCT14 VCC"))
    for ch in range(NCH):
        P.append(R(f"R_PD{ch}", "100k", f"DI{ch}", "GND", "buf", f"data {ch}: low when the wire is open"))
        P.append(R(f"R_S{ch}", "4.7k", f"DI{ch}", f"DS{ch}", "buf", f"data {ch}: input series (24 V on the wire -> 4 mA into the input diode ; RC ~50 ns with the gate)"))
    P.append(R("R_O0", "100", "DB0", "BD1", "buf", "data 0 to the first button driver"))
    for ch in range(1, NCH):
        ref, nm_, rail = TERM[ch]
        # 12 V on the data hole (a stray strand): 330R limits it to ~35 mA, shared by two gates when low, taken by the clamp when high.
        # 0.4 W in the resistor for as long as it lasts -> 2512 (1 W). 330R with 2 m of wire (~215 pF) is ~75 ns: inside the WS2815 window.
        P.append(Part(f"R_O{ch}", "Device", "R", "330", FP["R2512"], {"1": f"DB{ch}", "2": f"DO{ch}"}, "buf", f"data {ch} series to the terminal (survives 12 V on the hole)", "R2512_330"))
        P.append(Part(f"D_CL{ch}", "Diode", "BAT54S", "BAT54S", FP["SOT23"], {"1": "GND", "2": "+5V_L", "3": f"DB{ch}"}, "buf", f"data {ch} clamp at the buffer", "BAT54S"))
    # ---------------------------------------------------------------- 6. buttons: 9 x WS2811 on D0, JST PH 6P each
    P.append(Part("F_BTN1", "Device", "Polyfuse", "PTC 0.75A", FP["F1812"], {"1": "+12V_A", "2": "+12V_BTN"}, "btn", "lamp supply of the nine buttons (9 x 50 mA)", "PTC_30V_0A75"))
    for n in range(1, 10):
        P.append(Part(f"J_B{n}", "Connector_Generic", "Conn_01x06", f"B{n}", FP["PH6"],
                      {"1": "GND", "2": f"SW{n}", "3": "+12V_BTN", "4": f"B{n}_R", "5": f"B{n}_G", "6": f"B{n}_B"}, "btn",
                      "Sanwa OBSA-LHS7F2-LED-7-12V: 1 SW COM, 2 SW NO, 3 LED +12 V, 4 R, 5 G, 6 B (cable PHR-6 to PHR-6, 1:1)", "JST_PH_B6B"))
        # WS2811 (Worldsemi, datasheet V2.2): the driver the real cabinet uses. Chosen over the SM16703P (26 V outputs) because its bit
        # timing has a common window with the WS2815 strips on the other seven lines (one PIO program drives all eight) and the
        # SM16703P lights white at power-up. Outputs 20 V (the rail is 11.2 V, cut off at 12.8 V), 16 mA (14-18).
        P.append(Part(f"U_W{n}", "Driver_LED", "WS2811", "WS2811", FP["SOIC8"],
                      {"1": f"B{n}_R", "2": f"B{n}_G", "3": f"B{n}_B", "4": "GND", "5": (f"BD{n + 1}" if n < 9 else None), "6": f"BD{n}", "7": None, "8": f"WV{n}"}, "btn",
                      f"button {n} RGB sink driver (pin 7 NC)", "WS2811"))
        P.append(R(f"R_W{n}", "150", "+5V_L", f"WV{n}", "btn", "VDD feed (datasheet: Rd 150R from 5 V)"))
        P.append(C(f"C_W{n}", "1u", f"WV{n}", "GND", "btn", "at pin 8 (datasheet: Ci 1 uF)"))
    # ---------------------------------------------------------------- 7. strip terminals (push-in), each its own PTC
    for ch in range(1, NCH):
        ref, nm_, rail = TERM[ch]
        v = "+12V_PK" + nm_[-1] if ch < 3 else f"+12V_T{ch}"
        P.append(Part("F_" + ref[2:], "Device", "Polyfuse", "PTC 1.5A", FP["F1812"], {"1": f"+12V_{rail}", "2": v}, "term", f"{nm_} (D{ch}) strip supply", "PTC_30V_1A5"))
        if ch < 3:
            sw = "JOYL" if ch == 1 else "JOYR"
            P.append(Part(ref, "Connector_Generic", "Conn_01x06", f"D{ch} {nm_}", FP["DG6"], {"1": v, "2": f"DO{ch}", "3": "GND", "4": "GND", "5": sw, "6": "GND"}, "term",
                          "push-in 6P: +12 V, DI, BI (= GND), GND, pop-kun switch, switch GND", "KF250_6P"))
        else:
            P.append(Part(ref, "Connector_Generic", "Conn_01x04", f"D{ch} {nm_}", FP["DG4"], {"1": v, "2": f"DO{ch}", "3": "GND", "4": "GND"}, "term",
                          "push-in 4P: +12 V, DI, BI (= GND), GND. 12 V strips only", "KF250_4P"))
    # ---------------------------------------------------------------- 8. switch bus back to the main pcb, holes
    P.append(Part("J_SWOUT1", "Connector_Generic", "Conn_02x06_Odd_Even", "SW BUS", FP["PHD12"], {str(i + 1): n for i, n in enumerate(SWOUT)},
                  "in", "to the main pcb J_SWBUS1 (PHD 2x6), cable 1:1. No power pins", "JST_PHD_B12B"))
    for h in HOLE_XY:
        p = copy.deepcopy(src["H2"]); p.ref = h; p.value = "M3"; P.append(p)
    refs = [p.ref for p in P]; assert len(refs) == len(set(refs)), [r for r in refs if refs.count(r) > 1]
    for p in P: assert p.ref[-1].isdigit(), p.ref
    return P

if __name__ == "__main__":
    ps = build()
    print(len(ps), "parts;", len(all_nets(ps)), "nets")
    one = {}
    for p in ps:
        for k, v in p.pins.items():
            if v: one.setdefault(v, []).append(p.ref + "." + k)
    print("nets with one pin:", sorted(n for n, v in one.items() if len(v) < 2))
    print("no LCSC number yet:", sorted({p.lcsc_key for p in ps if p.lcsc_key and lcsc(p.lcsc_key)[0] == "TBD"}))
    by = {}
    for p in ps: by.setdefault(p.group, []).append(p.ref)
    for g, v in by.items(): print(" ", g, len(v))
