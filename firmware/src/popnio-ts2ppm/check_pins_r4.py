"""펌웨어의 핀 · 채널 표를 rev.4 기판 파일과 대조한다 (기판 파일이 기준).

    python -I -X utf8 firmware/popnio-ts2ppm/check_pins_r4.py

읽는 것:
  펌웨어   popnio-ts2ppm.ino (PIN_* · CH_* · PCA_ADDR), ledbus.h (LB_PIN_BASE), ledbus.cpp (lb_rail_of · 색 순서 기본값)
  main     kicad4m/ts2ppm-r4-main.kicad_pcb     RP2040 핀 → 넷, LED 버스 (버퍼 · 100 R · 단자), PCA9685
  extend   kicad4e/ts2ppm-r4-extend.kicad_pcb   버스 단자 → 채널별 출력 단자, 버튼 드라이버 사슬, 12 V 레일
  사양서   docs/spec-rev4.md 2.2 의 LED 버스 핀 표 (아래 BUS_PINS 에 옮겨 적음)
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
MAIN = os.path.join(REPO, "kicad4m", "ts2ppm-r4-main.kicad_pcb")
EXT = os.path.join(REPO, "kicad4e", "ts2ppm-r4-extend.kicad_pcb")

def read(name): return open(os.path.join(HERE, name), encoding="utf-8").read()

def load_board(path):
    """{참조: {패드 번호: 넷}} - 풋프린트마다 괄호 짝을 맞춰 잘라 낸다"""
    t = open(path, encoding="utf-8").read()
    out = {}
    for m in re.finditer(r'\(footprint "', t):
        depth, j = 0, m.start()
        while True:
            ch = t[j]
            if ch == "(": depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0: break
            j += 1
        fp = t[m.start():j + 1]
        ref = re.search(r'\(property "Reference" "([^"]+)"', fp).group(1)
        pads = {}
        for pm in re.finditer(r'\(pad "([^"]*)"', fp):
            d, k = 0, pm.start()
            while True:
                ch = fp[k]
                if ch == "(": d += 1
                elif ch == ")":
                    d -= 1
                    if d == 0: break
                k += 1
            nm = re.search(r'\(net (?:\d+ )?"([^"]*)"\)', fp[pm.start():k + 1])
            if nm and pm.group(1): pads.setdefault(pm.group(1), nm.group(1).lstrip("/"))
        out[ref] = pads
    return out

bad = []
def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + (("  -- " + str(detail)) if detail != "" and not ok else ""))
    if not ok: bad.append(name)

# ---------------------------------------------------------------- 펌웨어 쪽 표
ino, lbh, lbc = read("popnio-ts2ppm.ino"), read("ledbus.h"), read("ledbus.cpp")
def const(name, text=ino):
    m = re.search(r"\b%s\s*=\s*([^;]+);" % re.escape(name), text)
    v = m.group(1).strip()
    if v.startswith("{"): return [int(x, 0) for x in re.findall(r"0x[0-9A-Fa-f]+|\d+", v)]
    return int(v, 0) if re.fullmatch(r"0x[0-9A-Fa-f]+|\d+", v) else v
LB_PIN_BASE = int(re.search(r"#define\s+LB_PIN_BASE\s+(\d+)", lbh).group(1))
RAIL_OF = [int(x) for x in re.search(r"lb_rail_of\[LB_NCH\]\s*=\s*\{([^}]+)\}", lbc).group(1).split(",")]
FW = {}                                                  # GPIO → 기판 넷 이름으로 기대하는 것
for i, gp in enumerate(const("PIN_PB_SW[9]")): FW[gp] = "SW%d_IN" % (i + 1)
FW[const("PIN_TEST")] = "TEST_IN"; FW[const("PIN_SERVICE")] = "SERVICE_IN"; FW[const("PIN_COIN_SW")] = "COIN_SW_IN"
FW[const("PIN_LED_G")] = "LED_G"; FW[const("PIN_LED_B")] = "LED_B"
FW[const("PIN_SW_HID")] = "SW_HID"; FW[const("PIN_SW_KBD")] = "SW_KBD"
FW[const("PIN_JOYL")] = "JOYL_IN"; FW[const("PIN_JOYR")] = "JOYR_IN"
FW[const("PIN_I2C_SDA")] = "SDA"; FW[const("PIN_I2C_SCL")] = "SCL"
FW[const("PIN_ACIO_TX")] = "TTL_TX"; FW[const("PIN_ACIO_RX")] = "TTL_RX"
for k in range(8): FW[LB_PIN_BASE + k] = "LD%d" % k
# RP2040 QFN-56 (데이터시트 핀 배치): GPIO n → 패드 번호
def qfn(gp): return gp + 2 if gp <= 7 else gp + 3 if gp <= 15 else gp + 11 if gp <= 21 else gp + 12
# 사양서 2.2 의 LED 버스 핀 표 (PHD 2x10)
BUS_PINS = {1: "+24V", 2: "+24V", 3: "GND", 4: "GND", 5: "D0", 6: "D1", 7: "GND", 8: "EN", 9: "D2", 10: "D3",
            11: "D4", 12: "D5", 13: "GND", 14: "GND", 15: "D6", 16: "D7", 17: "GND", 18: "GND", 19: "+24V", 20: "+24V"}

# ---------------------------------------------------------------- main pcb
print("main pcb:", os.path.relpath(MAIN, REPO))
B = load_board(MAIN)
u1 = B["U1"]
got = {gp: u1.get(str(qfn(gp))) for gp in FW}
check("RP2040 GPIO %d 개: 펌웨어가 쓰는 핀의 넷이 전부 맞다 (입력 14 · 상태 LED 2 · 스위치 2 · I2C · UART · LD0~7)" % len(FW),
      got == FW, {gp: (FW[gp], got[gp]) for gp in FW if got[gp] != FW[gp]})
used = set(qfn(gp) for gp in FW)
other = {p: n for p, n in u1.items() if p.isdigit() and int(p) in (set(range(2, 19)) | set(range(27, 42))) - {10, 33}
         and int(p) not in used and not n.startswith("unconnected")}
check("펌웨어가 모르는 GPIO 에 이어진 넷은 없다", not other, other)
check("LED 버스 데이터 = GP22~29 (연속 8핀, PIO 하나로 같이 낸다)", LB_PIN_BASE == 22)
ulb = B["U_LB1"]
check("버퍼 74AHCT541: 전원 +5V_BUF (USB 5 V), GND, 두 ~OE (1 · 19번) 는 GND = 늘 켜짐",
      (ulb["20"], ulb["10"], ulb["1"], ulb["19"]) == ("+5V_BUF", "GND", "GND", "GND"), ulb)
j = B["J_LEDBUS1"]
chain_ok, detail = True, []
for k in range(8):
    a = [p for p, n in ulb.items() if n == "LD%d" % k]
    y = str(20 - int(a[0])) if len(a) == 1 else None          # 541: A_i = 1 + i 번, Y_i = 19 - i 번
    r = B.get("R_LB%d" % k, {})
    pin = [p for p, n in j.items() if n == "LBR%d" % k]
    ok = (y and ulb.get(y) == "LB%d" % k and sorted(r.values()) == sorted(["LB%d" % k, "LBR%d" % k])
          and len(pin) == 1 and BUS_PINS[int(pin[0])] == "D%d" % k)
    if not ok: chain_ok = False; detail.append((k, a, y, r, pin))
check("GP22+k -> LDk -> 버퍼 -> LBk -> 100 R -> LBRk -> 단자의 Dk 핀 (5 · 6 · 9 · 10 · 11 · 12 · 15 · 16번), k = 0~7", chain_ok, detail)
rest = {int(p): n for p, n in j.items()}
want = {p: {"+24V": "+24V_BUS", "GND": "GND", "EN": "LB_EN"}.get(s) for p, s in BUS_PINS.items() if s[0] != "D"}
check("단자의 나머지 핀: +24 V 1 · 2 · 19 · 20, EN 8, GND 7개 (사양서 2.2 표)", all(rest[p] == n for p, n in want.items()),
      {p: (n, rest[p]) for p, n in want.items() if rest[p] != n})
en = sorted((ref, p) for ref, pads in B.items() for p, n in pads.items() if n == "LB_EN")
check("EN 은 GPIO 가 아니다: LB_EN 에 붙은 것은 R_EN1 과 단자 8번뿐, R_EN1 의 반대쪽은 +5V_BUF",
      en == [("J_LEDBUS1", "8"), ("R_EN1", "2")] and B["R_EN1"]["1"] == "+5V_BUF", en)
check("둘째 PCA9685 (U_PCA2) 는 이 기판에 없다 -> 펌웨어가 부팅 때 0x41 무응답으로 rev4-main 을 알아본다", "U_PCA2" not in B and "U_PCA1" in B)
pca = B["U_PCA1"]
addr = 0x40 | sum((1 << i) for i, p in enumerate(("1", "2", "3", "4", "5", "24")) if pca[p] != "GND")
check("PCA9685 주소 0x40 (A0~A5 전부 GND), SDA · SCL", addr == const("PCA_ADDR[2]")[0] and pca["27"] == "SDA" and pca["26"] == "SCL", hex(addr))
led_pin = lambda ch: str(6 + ch if ch <= 7 else 7 + ch)       # TSSOP-28: LED0~7 = 6~13번, LED8~15 = 15~22번
exp = {ch: "LAMP%d_DRV" % (i + 1) for i, ch in enumerate(const("CH_PB_LAMP[9]"))}
exp.update({ch: "WOOFER_%s_DRV" % c for ch, c in zip(const("CH_WOOFER[3]"), "RGB")})
exp[const("CH_COIN_COUNTER")] = "COUNTER_DRV"; exp[const("CH_COIN_BLOCKER")] = "BLOCKER_DRV"
gotp = {ch: pca[led_pin(ch)] for ch in exp}
check("PCA9685 채널: 램프 1~9 · 우퍼 R/G/B · 카운터 · 블로커", gotp == exp, {ch: (exp[ch], gotp[ch]) for ch in exp if gotp[ch] != exp[ch]})
lamp = pca[led_pin(const("CH_COIN_LAMP"))]
print("       (참고: 펌웨어의 코인 램프 채널 %d 은 기판에서 %s - r0.3 과 같음)" % (const("CH_COIN_LAMP"), "미연결" if lamp.startswith("unconnected") else lamp))

# ---------------------------------------------------------------- extend pcb
print("extend pcb:", os.path.relpath(EXT, REPO))
X = load_board(EXT)
jb = {int(p): n for p, n in X["J_BUS1"].items()}
m2x = {"+24V": "+24V_IN", "GND": "GND", "EN": "LB_EN"}
want = {p: m2x.get(s, "DI" + s[1:]) for p, s in BUS_PINS.items()}
check("J_BUS1 이 main 의 단자와 1:1 (같은 번호 = 같은 신호)", jb == want, {p: (want[p], jb[p]) for p in want if jb[p] != want[p]})
def through(net):
    """DIk -> (직렬 저항) DSk -> (74HCT14 한 번) DMk -> (두 번째, 2개 병렬) DBk -> (직렬 저항) 출력 넷"""
    k = net[2:]
    rs, ro = X["R_S" + k], X["R_O" + k]
    if sorted(rs.values()) != sorted(["DI" + k, "DS" + k]) or "DB" + k not in ro.values(): return None
    gates = [pads for ref, pads in X.items() if ref.startswith("U_H") and "DS" + k in pads.values()]
    if len(gates) != 1 or "DM" + k not in gates[0].values() or "DB" + k not in gates[0].values(): return None
    return [n for n in ro.values() if n != "DB" + k][0]
outs = {k: through("DI%d" % k) for k in range(8)}
TERM = {1: "J_PKL1", 2: "J_PKR1", 3: "J_T3", 4: "J_T4", 5: "J_T5", 6: "J_T6", 7: "J_T7"}
check("D1~D7: 버스 -> 슈미트 버퍼 두 단 (뒤집히지 않음) -> 띠 단자의 DI 구멍 (D1 PK L · D2 PK R · D3~D7)",
      all(outs[k] == "DO%d" % k and X[TERM[k]]["2"] == "DO%d" % k for k in TERM), outs)
chain, net = [], outs[0]
for n in range(1, 10):
    w = X["U_W%d" % n]                                       # WS2811: 1 OUTR · 2 OUTG · 3 OUTB · 5 DO · 6 DIN
    jn = X["J_B%d" % n]
    chain.append(w["6"] == net and (w["1"], w["2"], w["3"]) == ("B%d_R" % n, "B%d_G" % n, "B%d_B" % n)
                 and (jn["4"], jn["5"], jn["6"]) == (w["1"], w["2"], w["3"]) and jn["2"] == "SW%d" % n)
    net = w["5"]
check("D0: WS2811 9개가 버튼 1 -> 9 순서로 이어지고, 드라이버 n 의 R · G · B 출력이 J_Bn 의 4 · 5 · 6번", outs[0] == "BD1" and all(chain), chain)
ord0 = re.search(r"c->ch\[0\]\.order\s*=\s*(\w+)", lbc).group(1)
ordn = re.search(r"k\.max = 128; k\.order = (\w+)", lbc).group(1)
check("색 순서 기본값: D0 = RGB (WS2811 은 R 출력이 첫 바이트), 띠 = GRB (WS2815)", (ord0, ordn) == ("LB_ORDER_RGB", "LB_ORDER_GRB"), (ord0, ordn))
FUSE = {0: "F_BTN1", 1: "F_PKL1", 2: "F_PKR1", 3: "F_T3", 4: "F_T4", 5: "F_T5", 6: "F_T6", 7: "F_T7"}
rails = []
for ch in range(8):
    nets = set(X[FUSE[ch]].values())
    rails.append(0 if "+12V_A" in nets else 1 if "+12V_B" in nets else None)
check("12 V 레일 배정 (전류 제한이 쓰는 표 lb_rail_of): A = 버튼 · D1 · D3 · D5 · D7, B = D2 · D4 · D6", rails == RAIL_OF, (rails, RAIL_OF))
check("띠 단자의 +12 V 구멍은 그 채널의 퓨즈 뒤", all(X[TERM[k]]["1"] in X[FUSE[k]].values() for k in TERM))

print()
if bad:
    print("실패 %d 건: %s" % (len(bad), ", ".join(bad))); sys.exit(1)
print("전부 통과")
