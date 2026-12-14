# -*- coding: utf-8 -*-
"""ts2ppm rev.4 main pcb - board model = rev 4 (kicad4/gen/model4.py) + the changes of docs/spec-rev4.md (2026-11-19).

  1. pop-kun connectors PKL / PKR: 6 pins -> XH 2 pins (switch + GND). The analog RGB outputs go: U_PCA2, 6 MOSFET cells, F4.
  2. LED bus to the extend pcb, J_LEDBUS1 (JST PHD 2x10): 8 data lines GP22..29 -> 74AHCT541 (5 V, fed from USB through D_BUF1)
     -> (long run) -> USBLC6 clamp -> 100R -> connector ; +24 V x4 (own diodes + PTC, not through F1 / D_RP1) ; EN (logic alive) ; GND x7
  3. switch bus from the extend pcb, J_SWBUS1 (JST PHD 2x6): SW1..9, JOYL, JOYR in parallel with M3 / PKL / PKR, GND. No power pins.
  4. 24 V barrel jack J_DCIN1 (old AC-type cabinets): own PTC + diode, OR-ed with the VL input.
  5. top LED unit protection: PTC in the 5 V buck feed + TVS on +5V_M10 (a failed buck must not put 12 V on the unit).
  6. M3 holes in the four corners + the middle of the short sides ; H1 (bottom left) = cabinet FG.
Pin order of the two PHD connectors is provisional until the bought cables are checked (1:1 or mirrored).
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "kicad2", "gen")); sys.path.insert(0, os.path.join(REPO, "kicad4", "gen"))
import model2 as m2, model4 as m4
from model2 import Part, R, C, lcsc, all_nets, IN_CH

V5M, V12B = m4.V5M, m4.V12B
NLED = 8
CONN_MAP = dict(m4.CONN_MAP); CONN_MAP["PKL"] = ["JOYL", "GND"]; CONN_MAP["PKR"] = ["JOYR", "GND"]
CONN_INFO = dict(m2.CONN_INFO); CONN_INFO["J_PKL1"] = ("PKL", 2); CONN_INFO["J_PKR1"] = ("PKR", 2)
OUT_CH = [o for o in m2.OUT_CH if not o[0].startswith("PK")]
# net classes for the PCB: main 1.0 mm (24 V / 12 V trunks), v12 0.5 mm, the rest 0.2 mm
# 11-20 review: +12V_OUT (12 V OUT terminal, 2 A fuse) and the top LED 5 V (+5V / +5V_M10, buck up to 2 A) were in the 0.5 mm class -> 1.0 mm
TO_MAIN = ["+12V_OUT", "+5V", "+5V_M10"]
NETS_MAIN = list(m4.NETS_MAIN) + ["+24V_JK", "+24V_JF", "+24V_LB", "+24V_BUS"] + TO_MAIN + ["+5V_PRE", "+12V_P"]     # 11-20: the two cut-off switch inputs / outputs
# 11-20 round 4: the trunks that carry several amps are routed 2.0 mm wide (Freerouting class pwr, gen/fr_prep4m.py)
PWR_ROUTE = ["+24V_RAW", "+24V_F", "+24V", "+24V_JK", "+24V_JF", "+12V", "+12V_P", "+12V_CAB"]
NETS_12V = [n for n in m4.NETS_12V if not n.startswith("PK") and n != m2.V12_PK and n not in TO_MAIN] + ["+12V_F5", "VBUS_TOP"]
FP = dict(m4.FP)
FP.update({
    "PHD20": "Connector_JST:JST_PHD_B20B-PHDSS_2x10_P2.00mm_Vertical",
    "PHD12": "Connector_JST:JST_PHD_B12B-PHDSS_2x06_P2.00mm_Vertical",
    "JACK":  "popnio-ts2ppm:BarrelJack_XKB_DC-005-5A-2.0",       # 11-20: KiCad BarrelJack_Horizontal with the XKB pin spacing (5.9) and slots (1.0 x 3.5)
    "TSSOP20": "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm",
    "SMC":   "Diode_SMD:D_SMC",
})
# LCSC numbers: kicad2/gen/lcsc2.py (11-20: none left TBD) ; a key that is not there prints "TBD" in the BOM
REMOVED = {"F4", "U_PCA2", "C_PCA2"} | {p + str(i) for p in ("Q", "RD", "RG") for i in range(15, 21)}
PK_NETS = {"PKL_R", "PKL_G", "PKL_B", "PKR_R", "PKR_G", "PKR_B", m2.V12_PK}
# M3 holes: four corners + middle of the short sides. H1 = cabinet FG (plated GND ring)
BOARD_W, BOARD_H = 140.0, 95.0          # 11-20: 120 x 80 -> 140 x 95
HOLE_XY = {"H1": (3.5, BOARD_H - 3.7),      # 11-21: H1 (plated FG ring 6.4 mm) 0.2 mm up: 0.5 mm copper to the bottom edge (JLC V-cut rule 0.4 ; rails go on the long edges)
            "H2": (BOARD_W - 3.5, BOARD_H - 3.5), "H3": (3.5, 38.0), "H4": (BOARD_W - 3.5, 38.0), "H5": (3.5, 3.5), "H6": (BOARD_W - 3.5, 3.5)}
KEEP_F, KEEP_IN = 3.25, 2.4
KEEP_B = {h: 3.75 for h in HOLE_XY}
KEEP_OUTER = {h: max(KEEP_F, KEEP_B[h]) for h in HOLE_XY}
# connectors nudged to free the corners (board mm): ref -> dx
SHIFT_X = {"SW_MODE1": +2.7, "J_M4": -1.0, "J_M9": -4.8, "J_PWR24": +4.1}
# pins 1..20, PHD odd row 1,3..19 / even row 2,4..20 ; column c = pins 2c-1, 2c. 11-20: laid out so that any double-ended cable is safe:
# straight, rows swapped, ends swapped or both -> +24 V only ever meets +24 V (columns 1 and 10), GND guards both (columns 2 and 9),
# data only meets data (pairs D0/1, D2/3, D4/5, D6/7 share a column ; columns 3<->8 and 5<->6 are mirrors), EN only meets GND (through 1k)
LEDBUS = ["+24V_BUS", "+24V_BUS", "GND", "GND", "LBR0", "LBR1", "GND", "LB_EN", "LBR2", "LBR3",
          "LBR4", "LBR5", "GND", "GND", "LBR6", "LBR7", "GND", "GND", "+24V_BUS", "+24V_BUS"]
SWBUS = [f"SW{i}" for i in range(1, 10)] + ["JOYL", "JOYR", "GND"]                                              # pins 1..12

def build():
    P = [p for p in m4.build() if p.ref not in REMOVED]
    by = {p.ref: p for p in P}
    for p in P:
        assert not (set(v for v in p.pins.values() if v) & PK_NETS) or p.ref in ("J_PKL1", "J_PKR1"), p.ref
    # --- 1. pop-kun: switch only
    for ref, sw in (("J_PKL1", "JOYL"), ("J_PKR1", "JOYR")):
        j = by[ref]; j.sym = "Conn_01x02"; j.fp = m2.fp_xh(2); j.pins = {"1": sw, "2": "GND"}; j.lcsc_key = "JST_XH_B2B"
        j.value = "PK " + ref[4]; j.note = "pop-kun switch only (no LED outputs). Plug straight in, no adapter cable"
    # --- 2. LED bus
    u1 = by["U1"]
    for i in range(NLED):
        k = str(22 + i + 12); assert u1.pins[k] is None, k
        u1.pins[k] = f"LD{i}"
    P.append(Part("D_BUF1", "Device", "D_Schottky", "SS14", FP["SMA"], {"1": "+5V_BUF", "2": "VBUS_F"}, "led",
                  "buffer supply from USB 5 V ; a fault on the LED cable cannot push current back into VBUS", "SS14"))
    P.append(Part("DZ_BUF1", "Device", "D_Zener", "BZT52C5V6", FP["SOD123"], {"1": "+5V_BUF", "2": "GND"}, "led", "+5V_BUF clamp", "BZT52C5V6"))
    P.append(C("C_BUF1", "100n", "+5V_BUF", "GND", "led", "74AHCT541 VCC")); P.append(C("C_BUF2", "1u", "+5V_BUF", "GND", "led", "buffer supply"))
    pins = {"1": "GND", "19": "GND", "10": "GND", "20": "+5V_BUF"}
    # channel order reversed in the package (A1 = LD7 ... A8 = LD0): on the back side the input pins then run LD0..LD7 top to bottom like
    # MCU pins 34..41, and the outputs LB0..LB7 top to bottom like the 100R row left to right (no crossing). A buffer channel is a buffer channel.
    for i in range(NLED): pins[str(2 + i)] = f"LD{7 - i}"; pins[str(18 - i)] = f"LB{7 - i}"
    P.append(Part("U_LB1", "74xx", "74AHCT541", "74AHCT541PW", FP["TSSOP20"], pins, "led", "3.3 V -> 5 V, 8 LED data lines (enables tied low)", "74AHCT541PW"))
    for i in range(NLED):
        P.append(R(f"R_LB{i}", "100", f"LB{i}", f"LBR{i}", "led", f"LED data {i} series (edge rate ; fuses on a 24 V short)"))
    for k in range(NLED // 2):
        a, b_ = f"LBR{2 * k}", f"LBR{2 * k + 1}"
        P.append(Part(f"U_ESD{k + 2}", "Power_Protection", "USBLC6-2SC6", "USBLC6-2SC6", FP["SOT236"],
                      {"1": a, "6": a, "3": b_, "4": b_, "2": "GND", "5": "+5V_BUF"}, "led", f"clamp LED data {2 * k} / {2 * k + 1}", "USBLC6-2SC6"))
    P.append(R("R_EN1", "1k", "+5V_BUF", "LB_EN", "led", "EN to the extend pcb: its 12 V converter runs only while the logic of this board is alive"))
    P.append(Part("J_LEDBUS1", "Connector_Generic", "Conn_02x10_Odd_Even", "LED BUS", FP["PHD20"], {str(i + 1): n for i, n in enumerate(LEDBUS)},
                  "led", "to the extend pcb (PHD 2x10). Pin order provisional", "JST_PHD_B20B"))
    # +24 V for the extend pcb: straight from the inputs, own diodes and fuse (F1 / D_RP1 keep carrying only this board)
    P.append(Part("D_LB1", "Device", "D_Schottky", "SS56C", FP["SMC"], {"1": "+24V_LB", "2": "+24V_RAW"}, "led", "LED bus feed from the VL input", "SS56_SMC"))
    P.append(Part("D_LB2", "Device", "D_Schottky", "SS56C", FP["SMC"], {"1": "+24V_LB", "2": "+24V_JK"}, "led", "LED bus feed from the jack", "SS56_SMC"))
    P.append(Part("F_LB1", "Device", "Polyfuse", "PTC 3.3A/24V", FP["F2920"], {"1": "+24V_LB", "2": "+24V_BUS"}, "led", "LED bus fuse", "PTC_24V_3A"))
    P.append(Part("D_TVS3", "Device", "D_Zener", "SMBJ33A", FP["SMB"], {"1": "+24V_BUS", "2": "GND"}, "led", "LED bus clamp (K=+24V_BUS)", "SMBJ33A"))
    P.append(C("C_LBP1", "100n", "+24V_BUS", "GND", "led", "at the connector"))
    # --- 3. switch bus (connector side of the 1k / zener input network, like M3)
    P.append(Part("J_SWBUS1", "Connector_Generic", "Conn_02x06_Odd_Even", "SW BUS", FP["PHD12"], {str(i + 1): n for i, n in enumerate(SWBUS)},
                  "led", "from the extend pcb (PHD 2x6): RGB button + pop-kun switches. No power pins", "JST_PHD_B12B"))
    # --- 4. 24 V jack
    P.append(Part("J_DCIN1", "Connector", "Barrel_Jack_Switch", "24V IN 5.5x2.1", FP["JACK"], {"1": "+24V_JK", "2": "GND", "3": "GND"}, "pwr",
                  "24 V adapter for cabinets without the DC 24 V plug (centre +)", "DCJACK_5A"))
    P.append(Part("F5", "Device", "Polyfuse", "PTC 3.3A/24V", FP["F2920"], {"1": "+24V_JK", "2": "+24V_JF"}, "pwr", "jack input", "PTC_24V_3A"))
    P.append(Part("D_RP2", "Device", "D_Schottky", "SS54", FP["SMA"], {"1": "+24V", "2": "+24V_JF"}, "pwr", "jack: reverse polarity + OR with the VL input", "SS54"))
    # --- 5. top LED unit over-voltage
    P.append(Part("F6", "Device", "Polyfuse", "PTC 2A", FP["F1812"], {"1": "+12V", "2": "+12V_F5"}, "pwr", "5 V buck feed: opens when D_TVS5 clamps", "PTC_12V_2A"))
    by["D_IN2"].pins["2"] = "+12V_F5"
    P.append(Part("D_TVS5", "Device", "D_Zener", "SMBJ5.0A", FP["SMB"], {"1": V5M, "2": "GND"}, "pwr", "M10 5 V clamp: a failed buck cannot put 12 V on the top LED unit", "SMBJ5.0A"))
    # --- 6. holes: all six stay as refs, new places (derive4m) ; H1 keeps the FG ring
    # --- 7. ratings (11-20 review). The 12 V side must survive "12 V buck failed -> 24 V on the 12 V rail" (spec 6): its PTCs then trip at up
    #        to 24 V + the SMBJ15A clamp -> 30 V+ parts (were 16 V). The 24 V side Schottkys see the SMBJ33A clamp (~53 V) in a surge -> 60 V
    #        (were 40 V). Values shown as the real parts (the 2920 part was always the 30 V / 3 A one, its label said 3.3A/24V).
    by = {p.ref: p for p in P}
    for r in ("F1", "F5", "F_LB1"): by[r].value = "PTC 3A/30V"
    for r in ("F2", "F6"): by[r].value = "PTC 2A/33V"; by[r].lcsc_key = "PTC_12V_2A_33V"
    by["F3"].value = "PTC 3A/30V"; by["F3"].fp = FP["F2920"]; by["F3"].lcsc_key = "PTC_24V_3A"
    for r in ("D_RP1", "D_RP2", "D_CAT1"): by[r].value = "SS56"; by[r].lcsc_key = "SS56_SMA"
    # (input zeners stay on the r0.3 part C2891407: proven in this exact circuit ; a cheaper preferred part's leakage at 3.3 V is unknown)
    # 11-20 independent review:
    #  - LED bus: the clamps sat on the connector side of the 100R, so 24 V on a data pin (a hand-crimped cable) went straight into +5V_BUF.
    #    Now connector -> 100R -> clamp -> buffer (the 100R sits at the connector and is the fuse, ~0.18 A until it opens), and the
    #    +5V_BUF clamp is a 600 W TVS (was a 0.5 W zener) so it outlasts the resistor.
    for k in range(NLED // 2):
        u = by[f"U_ESD{k + 2}"]; a, b_ = f"LB{2 * k}", f"LB{2 * k + 1}"
        u.pins.update({"1": a, "6": a, "3": b_, "4": b_}); u.note = f"clamp LED data {2 * k} / {2 * k + 1} (buffer side of the 100R)"
    for i in range(NLED): by[f"R_LB{i}"].note = f"LED data {i}: at the connector, before the clamp (limits / fuses a 24 V fault ; cable-end series termination)"
    z = by["DZ_BUF1"]; z.value = "SMBJ5.0A"; z.fp = FP["SMB"]; z.lcsc_key = "SMBJ5.0A"
    #  - NE555 ~RESET can source up to 1 mA (TI NE555, reset threshold min 0.3 V): the 1k pull-down could leave it running in HID / KBD -> 220R
    r = by["R_UPD1"]; r.value = "220"; r.lcsc_key = "R0603_220"
    #  - F_LB1: 3 A hold at 25 C derates ~20 % in a warm cabinet against up to ~2.6 A of extend load -> 4 A hold, 30 V, same 2920
    f = by["F_LB1"]; f.value = "PTC 4A/30V"; f.lcsc_key = "PTC_24V_4A"
    #  - top LED unit (M10) over-voltage cut-off. If the 5 V buck fails with its high side shorted, 12 V reaches
    #    its output: D_TVS5 clamps that side (7-9 V) until F6 opens, which takes seconds. A P-MOSFET between the buck (after FB2) and M10 now
    #    opens within microseconds once that side passes about 5.5-5.9 V: PNP Q_OVP2 is held off by R_OVPBE1 ; above zener (5.6 V, at ~70 uA
    #    about 5.0-5.3 V) + Vbe it conducts and lifts the gate of Q_OVP1 to its source. Normal: Vgs -5 V, 60 mOhm. D_TOP1 (USB fallback)
    #    stays on the M10 side.
    for p in P:
        for k, v in list(p.pins.items()):
            if v == "+5V_M10" and p.ref in ("FB2", "D_TVS5", "C_5V3"): p.pins[k] = "+5V_PRE"
    P.append(Part("Q_OVP1", "Transistor_FET", "AO3401A", "AO3401A", FP["SOT23"], {"1": "OVP_G", "2": "+5V_PRE", "3": "+5V_M10"}, "pwr",
                  "M10 over-voltage cut-off switch (S = buck side, D = M10)", "AO3401A"))
    P.append(R("R_OVPG1", "10k", "OVP_G", "GND", "pwr", "gate pull-down: switch on"))
    P.append(Part("Q_OVP2", "Transistor_BJT", "MMBT3906", "MMBT5401", FP["SOT23"], {"1": "OVP_B", "2": "+5V_PRE", "3": "OVP_G"}, "pwr",
                  "over-voltage sense: pulls the gate to the source", "MMBT5401"))
    P.append(R("R_OVPBE1", "10k", "OVP_B", "+5V_PRE", "pwr", "keeps Q_OVP2 off below the threshold"))
    P.append(Part("DZ_OVP1", "Device", "D_Zener", "BZT52C5V6", FP["SOD123"], {"1": "OVP_B", "2": "OVP_Z"}, "pwr", "threshold", "BZT52C5V6"))
    P.append(R("R_OVPZ1", "1k", "OVP_Z", "GND", "pwr", "zener current limit in a fault"))
    #  - 12 V buck under-voltage lock-out (11-20): EN was left open (internal pull-up), so the buck ran on a sagging 24 V and the 12 V rail
    #    (lamps, 5 V buck, extend) sagged with it. EN divider 470k / 33k with the TPS54560 EN threshold 1.2 V / 1.17 V, 1.2 uA + 3.4 uA:
    #    on above ~17.7 V, off below ~15.7 V.
    by["U_BK1"].pins["3"] = "BK1_EN"
    P.append(R("R_UV1", "470k", "+24V", "BK1_EN", "pwr", "UVLO top: on ~17.7 V, off ~15.7 V"))
    P.append(R("R_UV2", "33k", "BK1_EN", "GND", "pwr", "UVLO bottom"))
    by["J_LEDBUS1"].note = "to the extend pcb (PHD 2x10). Pin table safe against any double-ended cable (spec 2.2)"
    by = {p.ref: p for p in P}
    # 11-20 fault review (round 4):
    #  - 12 V OUT terminal in the order of the original I/O box (Korean manual p66-68: 12VOUT pins 1-3 +, 4-6 GND), was + / GND alternating:
    #    wires moved over from the original box one-to-one land on the right polarity
    by["J_12V1"].pins = {"1": "+12V_OUT", "2": "+12V_OUT", "3": "+12V_OUT", "4": "GND", "5": "GND", "6": "GND"}
    by["J_12V1"].note = "12 V OUT push-in 6P: 1-3 +12 V, 4-6 GND (same order as the original I/O box 12VOUT)"
    #  - EN to the extend pcb: 1k let a shorted / mis-crimped EN wire pull 5 mA from +5V_BUF -> 10k (the extend side input is a logic gate)
    by["R_EN1"].value = "10k"; by["R_EN1"].lcsc_key = "R0603_10k"
    #  - USB fallback for M10 (D_TOP1) had no current limit: a short at M10 with the 5 V buck off pulled from the PC port through the diode.
    #    0.5 A hold PTC in front of it (the PC port itself is 0.5-0.9 A)
    P.append(Part("F_TOP1", "Device", "Polyfuse", "PTC 0.5A/6V", "Fuse:Fuse_1206_3216Metric", {"1": "VBUS", "2": "VBUS_TOP"}, "pwr",
                  "USB fallback for M10: current limit", "PTC_6V_0A5"))
    by["D_TOP1"].pins["2"] = "VBUS_TOP"
    #  - M10 cut-off threshold: 10k let the zener run at ~70 uA (soft knee, threshold anywhere 5.0-5.3 V). 470R -> Q_OVP2 turns on at
    #    ~1.3 mA of zener current: about 5.8 V (BZT52C5V6 at 1.3 mA ~5.2 V + Vbe 0.6 V), the 5 V rail is 5.0-5.1 V
    by["R_OVPBE1"].value = "470"; by["R_OVPBE1"].lcsc_key = "R0603_470"
    #    ... and the zener's series resistor 1k -> 100R: at the 1.3 mA trip current 1k alone added 1.3 V (trip ~7 V). 100R: trip
    #    0.6 + 4.9..5.7 + 0.13 = ~5.6-6.4 V ; in a fault (SMBJ5.0A holds that side at 7-9 V until F6 opens) the zener sees <= ~30 mA, 0.17 W
    by["R_OVPZ1"].value = "100"; by["R_OVPZ1"].lcsc_key = "R0603_100"
    #  - 12 V over-voltage cut-off. If the 12 V buck fails with its high side shorted, 24 V reaches the 12 V rail: D_TVS2 (SMBJ15A) clamps
    #    until F1 / F5 open, seconds later, and meanwhile every 12 V load (lamps, cabinet, 5 V buck, 12 V OUT) sees up to ~24 V.
    #    A P-MOSFET between the buck output and the three 12 V fuses (F2 / F3 / F6) opens within microseconds above ~15.0-16.6 V:
    #    PNP Q_OVP4 off through R_OVP12BE1 ; above zener (BZT52C15) + Vbe it conducts and pulls the gate to the source.
    #    Normal: Vgs -12 V (DZ_OVP12G1 keeps it inside +-20 V in any transient), AO4407A ~14 mOhm, 7 A worst case -> ~0.7 W.
    for r in ("F2", "F3", "F6"): by[r].pins["1"] = "+12V_P"
    P.append(Part("Q_OVP3", "Transistor_FET", "FDS9435A", "AO4407A", FP["SOIC8"],
                  {"1": "+12V", "2": "+12V", "3": "+12V", "4": "OVP12_G", "5": "+12V_P", "6": "+12V_P", "7": "+12V_P", "8": "+12V_P"}, "pwr",
                  "12 V over-voltage cut-off switch (S = buck side, D = the three 12 V fuses)", "AO4407A"))
    P.append(R("R_OVP12G1", "10k", "OVP12_G", "GND", "pwr", "gate pull-down: switch on"))
    P.append(Part("DZ_OVP12G1", "Device", "D_Zener", "BZT52C15", FP["SOD123"], {"1": "+12V", "2": "OVP12_G"}, "pwr",
                  "gate-source clamp: Vgs stays inside -15 V", "BZT52C15"))
    P.append(Part("Q_OVP4", "Transistor_BJT", "MMBT3906", "MMBT5401", FP["SOT23"], {"1": "OVP12_B", "2": "+12V", "3": "OVP12_G"}, "pwr",
                  "12 V over-voltage sense: pulls the gate to the source", "MMBT5401"))
    P.append(R("R_OVP12BE1", "470", "OVP12_B", "+12V", "pwr", "keeps Q_OVP4 off below the threshold"))
    P.append(Part("DZ_OVP12", "Device", "D_Zener", "BZT52C15", FP["SOD123"], {"1": "OVP12_B", "2": "OVP12_Z"}, "pwr", "12 V cut-off threshold", "BZT52C15"))
    P.append(R("R_OVP12Z1", "330", "OVP12_Z", "GND", "pwr", "zener current limit in a fault: trip 0.6 + 14.0..15.6 + 0.43 = ~15.0-16.6 V ; "
               "24 V on the buck side (SMBJ15A clamps it ~18-24 V) -> <= 25 mA, 0.4 W in the 0.5 W zener until F1 opens"))
    P.append(C("C_12VP1", "100n", "+12V_P", "GND", "pwr", "after the 12 V cut-off switch"))
    #    sense side on its own net through a 0R link at D_TVS2 (routing: the 2 mm power class could not reach the small sense pads)
    by2 = {p.ref: p for p in P}
    by2["Q_OVP4"].pins["2"] = "+12V_S"; by2["R_OVP12BE1"].pins["2"] = "+12V_S"; by2["DZ_OVP12G1"].pins["1"] = "+12V_S"
    P.append(R("R_SNS12", "0", "+12V", "+12V_S", "pwr", "12 V cut-off sense link (0R at D_TVS2's +12V pad)"))
    # 11-20 round 5 (independent fault review):
    #  - the zener sense chains burnt out in a long-lasting fault (buck FB fault inside its current limit, or a TVS failed open):
    #    +5V_PRE at 11.5 V put 0.26 W into the 100R (0603, 0.1 W) ; +12V at 25 V put ~0.3 W into the 330R and the zener at its rating.
    #    When that resistor opens the PNP lets go and the switch turns back ON. The soft zener knee also left the M10 trip 5.4-6.7 V
    #    (too close to the 5.0 V rail) and the 12 V trip 14.9-16.8 V (into the SMBJ15A).
    #    -> TL431 (CJ431, 0.5 %) comparator on a 1 % divider, PNP base driven through a resistor: milliwatts at any fault voltage,
    #       trip within ~2 %, and a resistor from the gate node back to REF gives hysteresis (no half-on switch on a slow drift).
    #    12 V: 47k / 10k, 470k from OVP12_G: trips at ~14.5 V, lets go below ~13.2 V ; base 10k -> 1.2 mA at the trip, 2.3 mA / 0.05 W at 26 V.
    #    M10 : 13k / 10k, 220k from OVP_G : trips at ~5.9 V, lets go below ~5.55 V ; base 2.2k -> 1.2 mA at the trip, 4.3 mA at 12.5 V.
    by3 = {p.ref: p for p in P}
    P[:] = [p for p in P if p.ref not in ("DZ_OVP1", "DZ_OVP12")]
    r = by3["R_OVPBE1"]; r.value = "10k"; r.lcsc_key = "R0603_10k"; r.note = "keeps Q_OVP2 off while the TL431 is off"
    r = by3["R_OVPZ1"]; r.value = "2.2k"; r.lcsc_key = "R0603_2.2k"; r.pins = {"1": "OVP_B", "2": "OVP_K"}; r.note = "Q_OVP2 base drive from the TL431"
    P.append(Part("U_OVP1", "Reference_Voltage", "TL431DBZ", "CJ431", FP["SOT23"], {"1": "OVP_K", "2": "OVP_R", "3": "GND"}, "pwr",
                  "M10 over-voltage comparator (2.495 V ref)", "CJ431"))
    P.append(R("R_OVPT1", "13k", "+5V_PRE", "OVP_R", "pwr", "M10 trip divider top"))
    P.append(R("R_OVPD1", "10k", "OVP_R", "GND", "pwr", "M10 trip divider bottom"))
    P.append(R("R_OVPH1", "220k", "OVP_G", "OVP_R", "pwr", "hysteresis: a tripped switch stays off until +5V_PRE < ~5.55 V"))
    P.append(Part("DZ_OVPG1", "Device", "D_Zener", "BZT52C8V2", FP["SOD123"], {"1": "+5V_PRE", "2": "OVP_G"}, "pwr",
                  "Q_OVP1 gate-source clamp (AO3401A Vgs max 12 V)", "BZT52C8V2"))
    r = by3["R_OVP12BE1"]; r.value = "10k"; r.lcsc_key = "R0603_10k"; r.note = "keeps Q_OVP4 off while the TL431 is off"
    r = by3["R_OVP12Z1"]; r.value = "10k"; r.lcsc_key = "R0603_10k"; r.pins = {"1": "OVP12_B", "2": "OVP12_K"}; r.note = "Q_OVP4 base drive from the TL431"
    P.append(Part("U_OVP12", "Reference_Voltage", "TL431DBZ", "CJ431", FP["SOT23"], {"1": "OVP12_K", "2": "OVP12_R", "3": "GND"}, "pwr",
                  "12 V over-voltage comparator (2.495 V ref)", "CJ431"))
    P.append(R("R_OVP12T1", "47k", "+12V_S", "OVP12_R", "pwr", "12 V trip divider top"))
    P.append(R("R_OVP12D1", "10k", "OVP12_R", "GND", "pwr", "12 V trip divider bottom"))
    P.append(R("R_OVP12H1", "470k", "OVP12_G", "OVP12_R", "pwr", "hysteresis: a tripped switch stays off until +12V < ~13.2 V"))
    #  - opening a switch under load lets the cable inductance swing its output negative: a Schottky clamp to GND after each switch
    P.append(Part("D_FW12", "Device", "D_Schottky", "SS34", FP["SMA"], {"1": "+12V_P", "2": "GND"}, "pwr", "+12V_P negative clamp (switch opening under load)", "SS34"))
    P.append(Part("D_FW5", "Device", "D_Schottky", "SS14", FP["SMA"], {"1": "+5V_M10", "2": "GND"}, "pwr", "+5V_M10 negative clamp (switch opening under load)", "SS14"))
    #  - both cut-offs can be tried on the bench before the board goes in (lab supply into these pads, see README)
    P.append(Part("TP_12V", "Connector", "TestPoint", "TP 12V", "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm", {"1": "+12V_S"}, "pwr",
                  "12 V cut-off test: lab supply in here, watch 12V OUT", nobom=True))
    P.append(Part("TP_5V", "Connector", "TestPoint", "TP 5V", "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm", {"1": "+5V_PRE"}, "pwr",
                  "M10 cut-off test: lab supply in here, watch M10 pin 1", nobom=True))
    #  - UVLO (TPS54560 EN 1.1-1.3 V, 0.58-1.8 uA + 2.2-4.5 uA): with 33k a worst-case part started only at 19.5 V, above a 19 V
    #    adapter's ~18.5 V. 39k: start 15.1 V (13.5-16.7), stop 13.5 V (11.4-15.6)
    r = by3["R_UV2"]; r.value = "39k"; r.lcsc_key = "R0603_39k"; r.note = "UVLO bottom: on ~15.1 V (13.5-16.7), off ~13.5 V (11.4-15.6)"
    by3["R_UV1"].note = "UVLO top (with R_UV2 39k)"
    #  - USB fallback fuse 0.5 A -> 1.1 A: in the documented fallback (5 V buck neck cut) M10 runs from USB alone, as on r0.3
    f = by3["F_TOP1"]; f.value = "PTC 1.1A/8V"; f.lcsc_key = "PTC_8V_1A1"
    # 11-20 round 5 (independent layout review):
    #  - LED lines: each clamp takes its odd line on pins 1 / 6 and its even line on pins 3 / 4, so clamp pin -> 100R never cross
    #    (USBLC6-2 I/O1 / I/O2 are the same flow-through channel)
    for k in range(NLED // 2):
        u = by3[f"U_ESD{k + 2}"]; a, b_ = f"LB{2 * k}", f"LB{2 * k + 1}"
        u.pins.update({"1": b_, "6": b_, "3": a, "4": a})
    #  - 12 V buck: a 100n right at VIN (pin 2) / GND for the high-frequency part of the input loop (was 2 x 10u only)
    P.append(C("C_IN0", "100n", "+24V", "GND", "pwr", "TPS54560 VIN high-frequency bypass, at pin 2"))
    #  - the input OR diodes and the catch diode pass ~2.5-3 A (SS56 ~0.5 V: 1.2-1.5 W): SMA ran ~85-130 C over ambient -> SMB (same SS56)
    for r_ in ("D_RP1", "D_RP2", "D_CAT1"): by3[r_].fp = FP["SMB"]; by3[r_].lcsc_key = "SS56_SMB"; by3[r_].value = "SS56B"
    #  - M10 sense side on its own net through a 0R at C_5V3 (as +12V_S): the sense parts sit away from the switch, the 1 mm power class
    #    cannot reach them
    by4 = {p.ref: p for p in P}
    by4["Q_OVP2"].pins["2"] = "+5V_S"; by4["R_OVPBE1"].pins["2"] = "+5V_S"; by4["R_OVPT1"].pins["1"] = "+5V_S"; by4["DZ_OVPG1"].pins["1"] = "+5V_S"
    by4["TP_5V"].pins["1"] = "+5V_S"
    P.append(R("R_SNS5", "0", "+5V_PRE", "+5V_S", "pwr", "M10 cut-off sense link (0R at C_5V3)"))
    # 11-21 round 6 (final audit: 36 independent reviewers + adversarial verification ; findings in kicad4m/README.md)
    b6 = {p.ref: p for p in P}
    #  CJ431 (LCSC C3113, JSCJ) in SOT-23 is 1 = REFERENCE, 2 = CATHODE, 3 = ANODE (datasheet picture ; the JLC symbol agrees). The TI
    #  TL431DBZ order (1 = K, 2 = REF) was wired: both switches would have been off for ever. KiCad symbol TL432DBZ has the right order.
    for r_, pre in (("U_OVP1", "OVP"), ("U_OVP12", "OVP12")):
        b6[r_].sym = "TL432DBZ"; b6[r_].pins = {"1": pre + "_R", "2": pre + "_K", "3": "GND"}
    #  A 431 draws 30-500 uA from its cathode BELOW the threshold (the 1 uA figure holds at Vref = 0 only ; CJ431 Imin 0.45 typ / 1 mA
    #  max): 10k base-emitter resistors let the PNP conduct at ~60 uA -> cut-off at normal voltage. 470R needs 1.4 mA, which the 431
    #  sinks only at its real threshold ; the base resistor gives that plus base drive at the trip and < 0.1 W in a permanent fault.
    b6["R_OVP12BE1"].value = "470"; b6["R_OVP12BE1"].lcsc_key = "R0603_470"
    b6["R_OVP12Z1"].value = "6.8k"; b6["R_OVP12Z1"].lcsc_key = "R0603_6.8k"        # 1.74 mA at 14.5 V ; 82 mW at 26.4 V
    b6["R_OVPBE1"].value = "470"; b6["R_OVPBE1"].lcsc_key = "R0603_470"
    b6["R_OVPZ1"].value = "1.2k"; b6["R_OVPZ1"].lcsc_key = "R0603_1.2k"            # 2.5 mA at 5.6 V ; 81 mW at 12.5 V
    #  The M10 trip of 5.9 V sat at the AP63205 FB pin's 6.0 V absolute maximum (the bench test feeds that pin): 12k / 10k / 220k ->
    #  trips at ~5.63 V (5.5-5.75), lets go below ~5.33 V ; the 5 V rail is 5.0-5.15 V
    b6["R_OVPT1"].value = "12k"; b6["R_OVPT1"].lcsc_key = "R0603_12k"
    #  100 pF at each REF node (LED data and a switch node run nearby) : ~1 us of delay
    P.append(C("C_OVPR1", "100p", "OVP_R", "GND", "pwr", "M10 cut-off REF filter"))
    P.append(C("C_OVP12R1", "100p", "OVP12_R", "GND", "pwr", "12 V cut-off REF filter"))
    #  12 V switch: the P-MOSFET's gate drive was the rail itself, so a shorted 12 V output (the buck is a 5-7 A current source without
    #  hiccup) left it half on at 13-22 W until a PTC opened seconds later. Now an N-MOSFET (drain = +12V, source = +12V_P) whose gate is
    #  pulled up from +24V (the buck's own input: in the bench test it is back-fed through the TPS54560 body diode, so the test works
    #  without 24 V) through 47k with a 15 V gate-source clamp: Vgs = min(V24 - Vout, 15 V),
    #  i.e. ~11 V in normal use and 15 V with the output shorted -> fully on (10 mOhm) whenever the input is >= ~16.6 V ; a short behaves as on r0.3.
    #  (11-22 re-audit: between the buck's UVLO stop, 13.5 V typ, and ~16.6 V the switch is a source follower at 1-6 W: the supply must be
    #   24 V or a regulated 19 V adapter, never 12-17 V with loads on.)
    #  Cut-off: 431 -> PNP Q_OVP4 (collector node OVP12_T) -> NPN Q_OVP5 pulls the gate to GND through the 0R link R_OVP12X1.
    #  Crushing that 0R with cutters disables the cut-off (the switch then stays on, as r0.3) without soldering.
    q = b6["Q_OVP3"]; q.sym = "FDS6630A"; q.value = "AO4406A"; q.lcsc_key = "AO4406A"
    q.pins = {"1": "+12V_P", "2": "+12V_P", "3": "+12V_P", "4": "OVP12_G", "5": "+12V", "6": "+12V", "7": "+12V", "8": "+12V"}
    q.note = "12 V over-voltage cut-off switch, N-MOSFET (D = buck side, S = the three 12 V fuses), gate from 24 V"
    g = b6["R_OVP12G1"]; g.value = "47k"; g.lcsc_key = "R0603_47k"; g.pins = {"1": "+24V", "2": "OVP12_G"}; g.note = "gate pull-up from +24V (the buck input): switch on"
    z = b6["DZ_OVP12G1"]; z.pins = {"1": "OVP12_G", "2": "+12V_P"}; z.note = "gate-source clamp 15 V (K = gate)"
    b6["Q_OVP4"].pins["3"] = "OVP12_T"; b6["Q_OVP4"].note = "12 V over-voltage sense: drives the NPN that pulls the gate low"
    b6["R_OVP12H1"].pins = {"1": "OVP12_T", "2": "OVP12_R"}; b6["R_OVP12H1"].note = "hysteresis: a tripped switch stays off until +12V < ~13.2 V"
    P.append(R("R_OVP12N1", "22k", "OVP12_T", "OVP12_NB", "pwr", "NPN base drive"))
    P.append(R("R_OVP12N2", "10k", "OVP12_NB", "GND", "pwr", "keeps Q_OVP5 off ; pulls OVP12_T low"))
    P.append(Part("Q_OVP5", "Transistor_BJT", "MMBT3904", "MMBT3904", FP["SOT23"], {"1": "OVP12_NB", "2": "GND", "3": "OVP12_X"}, "pwr",
                  "pulls the 12 V switch gate to GND on over-voltage", "MMBT3904"))
    P.append(R("R_OVP12X1", "1k", "OVP12_X", "OVP12_G", "pwr", "CUT LINK X12: crush this resistor to disable the 12 V cut-off (the switch then stays on). 1k, not 0R "
               "(11-22 re-audit): when tripped the gate clamp is forward biased, and with the load side held up (external 12 V) 0R left only Q_OVP5's gain as the limit (0.5-2.4 W) ; 1k -> 14 mA"))
    #  The M10 switch stays a P-MOSFET (the AP63205 hiccups into a short: 2 ms on / 16 ms off) ; same kind of cut link in its gate drive
    b6["Q_OVP2"].pins["3"] = "OVP_T"
    P.append(R("R_OVPX1", "0", "OVP_T", "OVP_G", "pwr", "CUT LINK: crush this 0R to disable the M10 cut-off (the switch then stays on)"))
    #  F3 (cabinet 12 V): the 3 A / 6 A-trip part may never open on the buck's 4.6-7 A short current -> 2 A hold / 4 A trip, same 2920
    b6["F3"].value = "PTC 2A/33V"; b6["F3"].lcsc_key = "PTC_12V_2A_2920"
    #  D_TOP1 (1 A SS14) was the weakest part behind the 1.1 A / 2.2 A-trip F_TOP1 -> SS34 (3 A, same SMA)
    b6["D_TOP1"].value = "SS34"; b6["D_TOP1"].lcsc_key = "SS34"
    #  NE555 reset current is up to 1.5 mA (NE555DR ; 1 mA was the SE555 figure): 220R -> 150R keeps ~RESET < 0.3 V
    b6["R_UPD1"].value = "150"; b6["R_UPD1"].lcsc_key = "R0603_150"
    #  test pads: references must end in a digit (KiCad annotation) ; the front labels "TP 12V" / "TP 5V" are added by fresh4m
    for old_, new_ in (("TP_12V", "TP1"), ("TP_5V", "TP2")): b6[old_].ref = new_
    return P

if __name__ == "__main__":
    ps = build(); refs = [p.ref for p in ps]; assert len(refs) == len(set(refs))
    old = {p.ref: p for p in m4.build()}; new = {p.ref: p for p in ps}
    print(len(ps), "parts;", len(all_nets(ps)), "nets")
    print("added", sorted(set(new) - set(old))); print("removed", sorted(set(old) - set(new)))
    print("changed", sorted(r for r in new if r in old and (new[r].pins != old[r].pins or new[r].fp != old[r].fp)))
    print("no LCSC number yet:", sorted({p.lcsc_key for p in ps if p.lcsc_key and lcsc(p.lcsc_key)[0] == "TBD"}))
    left = [n for n in all_nets(ps) if n in PK_NETS or ("PK" in n and "_DRV" in n)]; print("pop-kun output nets left:", left)
