# -*- coding: utf-8 -*-
"""ts2ppm-r4-extend.kicad_sch + .kicad_pro - the r0.3 schematic generator (kicad2/gen/gen_sch2.py) run with the extend pcb model.
  python gen_sch4e.py [--pro-only]
"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "kicad2", "gen")); sys.path.insert(0, HERE)
import model4e
import gen_sch2 as g
g.model = model4e
NAME = "ts2ppm-r4-extend"
g.PROJECT = NAME
g.OUT = os.path.join(ROOT, NAME + ".kicad_sch"); g.PRO = os.path.join(ROOT, NAME + ".kicad_pro")

# multi-unit symbols (74HCT14: six gates + the supply unit): gen_sch2 sizes a cell from unit 1 only and puts the other units 30.48 mm
# apart to the right, on top of the next parts. Here every unit gets its own column of UNIT_DX and the cell is as wide as all of them.
UNIT_DX = 38.1
_ext0 = g.Sch.extents
def _extents(self, part):
    L, R_, T, B = _ext0(self, part)
    key = self.ensure_sym(part.lib, part.sym); units = g.unit_pins(self.geo[key])
    if len(units) > 1:
        R_ += UNIT_DX * (len(units) - 1)
        for u, geo in units[1:]:
            for num, (px, py, ang) in geo.items():
                dx, dy = g.OUTWARD[int(ang) % 360]; ext = g.STUB + (g.label_len(part.pins.get(num)) if part.pins.get(num) else 0) + 1.0
                if dy < 0: T = max(T, py + ext + 6.0)
                if dy > 0: B = max(B, -py + ext)
    return L, R_, T, B
def _place(self, part, x, y):
    x, y = g.snap(x), g.snap(y)
    key = self.ensure_sym(part.lib, part.sym)
    for unit, geo in g.unit_pins(self.geo[key]):
        self._place_unit(part, key, unit, geo, x, y); x += UNIT_DX
g.Sch.extents = _extents; g.Sch.place = _place

def write_project():
    g.write_project()
    pro = json.load(open(g.PRO, encoding="utf-8"))
    pro["meta"]["filename"] = NAME + ".kicad_pro"
    sev = pro["board"]["design_settings"]["rule_severities"]
    for k in ("silk_overlap", "silk_over_copper", "track_not_centered_on_via"): sev[k] = "warning"
    for c in pro["net_settings"]["classes"]:                 # as on the main pcb: 0.3 mm around the power nets, 0.2 mm around the 12 V branches
        if c["name"] == "main": c["clearance"] = 0.3
        if c["name"] == "v12": c["clearance"] = 0.2
    json.dump(pro, open(g.PRO, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

def main():
    if "--pro-only" in sys.argv: write_project(); print("wrote", g.PRO); return
    parts = model4e.build(); by = {}
    for p in parts: by.setdefault(p.group, []).append(p)
    sch = g.Sch()
    sch.text("ts2ppm rev.4 extend pcb (2026-11-22) - LED board under the control panel: 24 V in -> two 12 V rails, 9 RGB button drivers, 7 strip terminals. No MCU", 15, 15, 3.0)
    y = sch.flow(by["in"], 15, 30, 330, "input : LED bus PHD 2x10 from the main pcb (24 V x4, data D0..7, EN) -> TVS -> soft-start P-MOSFET -> 100 uF ; switch bus PHD 2x6 back")
    y = sch.flow(by["en"], 15, y + 8, 330, "EN : main logic alive (5 V through 10k) -> Q_EN1 -> releases both buck EN pins ; EN low / cable open -> both 12 V rails off")
    y = sch.flow(by["log"], 15, y + 8, 330, "5 V logic rail : either 12 V rail -> BAV70 -> 78L05 ; 6.2 V zener takes clamp currents")
    y = sch.flow(by["buf"], 15, y + 8, 330, "data : 100k pull-down, 4.7k -> 74HCT14 Schmitt -> 2 gates in parallel -> 330R (2512) -> terminal ; BAT54S clamp at the buffer ; D0 -> button drivers")
    y_left = y
    x1 = 365
    y = sch.flow(by["pwrA"], x1, 30, 380, "rail A : TPS54560 24 V -> 12 V (as the main pcb) -> 12 V cut-off (N-MOSFET + 431, trip ~13.3 V) -> +12V_A : buttons, PK L, T3, T5, T7")
    y = sch.flow(by["pwrB"], x1, y + 8, 380, "rail B : the same -> +12V_B : PK R, T4, T6")
    fx = x1
    for net in ["GND", "+24V_IN", "+24V_E", "+12V_AR", "+12V_BR", "+12V_A", "+12V_B", "V5_IN", "+12V_BTN"] + ["WV%d" % n for n in range(1, 10)]:
        sch.pwr_flag(net, fx, y + 12); fx += 20
    y_mid = y + 24
    x2 = 765
    y = sch.flow(by["btn"], x2, 30, 400, "buttons : D0 -> 9 x WS2811 in a chain (VDD 5 V via 150R) -> JST PH 6P (1 SW COM = GND, 2 SW NO, 3 +12 V, 4 R, 5 G, 6 B)")
    y = sch.flow(by["term"] + by["hole"], x2, y + 8, 400, "strip terminals (push-in) : +12 V via PTC 1.5 A, DI, BI = GND, GND ; PK L / PK R also carry the pop-kun switch ; M3 holes")
    maxx, maxy = sch.maxx + 10, max(y_left, y_mid, y) + 10
    assert maxx <= 1189 and maxy <= 841, (maxx, maxy)
    open(g.OUT, "w", encoding="utf-8").write(sch.dump(paper="A0", title="ts2ppm rev.4 extend pcb"))
    write_project()
    print("wrote", g.OUT, "parts", len(parts), "extent %.0f x %.0f" % (maxx, maxy))

if __name__ == "__main__":
    main()
