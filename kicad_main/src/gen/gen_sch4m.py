# -*- coding: utf-8 -*-
"""ts2ppm-r4-main.kicad_sch + .kicad_pro - the r0.3 schematic generator (kicad2/gen/gen_sch2.py) run with the main pcb model.
  python gen_sch4m.py [--pro-only]
"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "kicad2", "gen")); sys.path.insert(0, HERE)
import model4m
import gen_sch2 as g
g.model = model4m
NAME = "ts2ppm-r4-main"
g.PROJECT = NAME
g.OUT = os.path.join(ROOT, NAME + ".kicad_sch"); g.PRO = os.path.join(ROOT, NAME + ".kicad_pro")

def write_project():
    g.write_project()
    pro = json.load(open(g.PRO, encoding="utf-8"))
    pro["meta"]["filename"] = NAME + ".kicad_pro"
    # 11-20 review: silk on pads / silk on silk / track ends off a via centre were hidden ("ignore") -> shown as warnings
    sev = pro["board"]["design_settings"]["rule_severities"]
    for k in ("silk_overlap", "silk_over_copper", "track_not_centered_on_via"): sev[k] = "warning"
    # 11-20 round 4 (layout review): 24 V / 12 V copper came within 0.17 mm of logic lines -> 0.3 mm around every power net
    for c in pro["net_settings"]["classes"]:
        if c["name"] == "main": c["clearance"] = 0.3
        if c["name"] == "v12": c["clearance"] = 0.2           # 11-20 round 5: lamp / 12 V output nets 0.2 mm from the input lines (were 0.17)
    json.dump(pro, open(g.PRO, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

def main():
    if "--pro-only" in sys.argv: write_project(); print("wrote", g.PRO); return
    parts = model4m.build(); by = {}
    for p in parts: by.setdefault(p.group, []).append(p)
    sch = g.Sch()
    sch.text("ts2ppm rev.4 main pcb (2026-11-19) - rev 4 + LED bus / switch bus to the extend pcb, 24 V jack, pop-kun switch-only, corner holes", 15, 15, 3.0)
    y = sch.flow(by["in"], 15, 30, 300, "inputs 14ch : connector -> 1k -> *_IN -> GP ; 4.7k -> 3V3 ; 100n -> GND ; BZT52C3V6 clamp")
    y = sch.flow(by["out"], 15, y + 8, 300, "outputs 14ch : PCA9685 -> 100R -> G ; 10k G -> GND ; AO3400A ; COUNTER / BLOCKER flyback SS14 -> +12V_CAB")
    y_left = y
    x1 = 330
    y = sch.flow(by["mcu"], x1, 30, 330, "RP2040 + flash + 12 MHz crystal + decoupling ; GP22..29 = LED data LD0..7")
    y = sch.flow(by["usb"], x1, y + 8, 330, "USB-C ; VBUS -> FB1 -> VBUS_F -> AP2112K-3.3 -> +3V3 (the logic is powered from USB only)")
    y = sch.flow(by["pca"], x1, y + 8, 330, "PCA9685 (I2C 0x40, OE 10k pull-down)")
    y = sch.flow(by["uart"], x1, y + 8, 330, "UART1 (GP20/21) <-> M10 top LED unit : MAX3232 RS-232")
    y = sch.flow(by["mode"], x1, y + 8, 330, "mode : 3-position switch (update / HID / keyboard), auto reset, RGB LED, NE555 red blinker (VCC = VBUS_F)")
    y_mid = y
    x2 = 680
    y = sch.flow(by["pwr"], x2, 30, 330, "power : 24V (VL or jack, each PTC + SS54) -> TVS -> TPS54560 12V -> F2/F3 ; F6 -> AP63205 5V -> FB2 -> +5V_M10 (M10 only, TVS) ; D_TOP1 VBUS -> +5V_M10")
    y = sch.flow(by["led"], x2, y + 8, 330, "LED bus : GP22..29 -> 74AHCT541 (5 V from USB via D_BUF1) -> 100R -> USBLC6 -> PHD 2x10 ; +24 V via D_LB1/2 + F_LB1 ; EN ; switch bus PHD 2x6")
    fx = x2
    for net in ["GND", "+24V", "+12V", "+12V_B2", "+5V", "+5V_M10", "VBUS", "VBUS_F", "+5V_BUF", "+24V_BUS", "+24V_LB", "+12V_F5"]:
        sch.pwr_flag(net, fx, y + 12); fx += 25
    y = sch.flow(by["conn"] + by["hole"], x2, y + 24, 330, "cabinet connectors (XH, same pin order as r0.3 ; PK L / PK R are switch-only 2-pin) ; M3 holes")
    maxx, maxy = sch.maxx + 10, max(y_left, y_mid, y) + 10
    assert maxx <= 1189 and maxy <= 841, (maxx, maxy)
    open(g.OUT, "w", encoding="utf-8").write(sch.dump(paper="A0", title="ts2ppm rev.4 main pcb"))
    write_project()
    print("wrote", g.OUT, "parts", len(parts), "extent %.0f x %.0f" % (maxx, maxy))

if __name__ == "__main__":
    main()
