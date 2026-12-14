"""LED 버스(ledbus.cpp) 실행 시험 - 빌드한 펌웨어 ELF 의 실제 기계어를 Unicorn(Cortex-M 에뮬레이터)으로 돌린다.

    python -I -X utf8 firmware/popnio-ts2ppm/test_ledbus_emu.py        (pip install unicorn pyelftools 필요)

기판에 올라갈 바로 그 lb_* 함수(순수 계산)를 부르고, 결과를 파이썬으로 따로 계산한 값과 견준다:
  1. 비트 타이밍    PIO 프로그램을 파이썬 PIO 모형으로 돌려 선에 나가는 파형의 길이를 재고, 두 칩의 허용 범위와 견준다
  2. 프레임 배치    lb_pack 이 만든 버퍼 → PIO 모형 → 선마다 받는 칩처럼 풀어서 → 넣은 색과 같은가
  3. 전류 제한      lb_limit 가 낮춘 프레임의 전류를 유리수로 다시 계산 → 레일 · 24 V 예산 이하인가
  4. 모드별 그림    lb_render (HID / 게임 꺼짐 / 키보드 / 알림 / 끔 / 시험 무늬)
  5. 설정 · 명령    기본값, CRC, COM 명령 해석
  6. 프레임 간격    lb_sched (리셋 시간, 60 Hz)
  7. HID            출력 리포트 길이와 램프 이름 (spice2x 와 글자까지 같은가)
PIO · DMA · 플래시 · 두 코어 사이 전달은 에뮬레이터에 없다. 그 부분과 실제 LED 는 기판에서만 확인된다 (README).
"""
import os, random, struct, sys
from fractions import Fraction
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE, UcError
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
                               UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC)

HERE = os.path.dirname(os.path.abspath(__file__))
ELF = os.path.join(HERE, "build", "rp2040.rp2040.rpipico", "popnio-ts2ppm.ino.elf")

FLASH, FLASH_SZ = 0x10000000, 0x200000
RAM, RAM_SZ = 0x20000000, 0x42000
SCR, SCR_SZ = 0x30000000, 0x20000
RET, STACK = SCR + 0x100, SCR + SCR_SZ - 0x100
A_CFG, A_IN, A_STATS, A_SCHED, A_STR, A_PROG = SCR + 0x1000, SCR + 0x1100, SCR + 0x1200, SCR + 0x1300, SCR + 0x1400, SCR + 0x1500
A_ST, A_PX, A_OUT = SCR + 0x4000, SCR + 0x8000, SCR + 0xC000
REGS = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)

NCH, NBTN, MAXLED = 8, 9, 180
PX_BYTES = NCH * MAXLED * 3
ST_BYTES = 7 * 256 * 3 + 8
RAIL_A, RAIL_B = (0, 1, 3, 5, 7), (2, 4, 6)            # extend 기판 (kicad4e): 채널 → 12 V 레일
BTN_CH_UA, FIXED_A_UA = 18000, 60000

sym, image = {}, []
with open(ELF, "rb") as f:
    elf = ELFFile(f)
    for s in elf.iter_sections():
        if s["sh_type"] == "SHT_PROGBITS" and (s["sh_flags"] & 2) and s["sh_size"]:
            image.append((s["sh_addr"], s.data()))
    for s in elf.get_section_by_name(".symtab").iter_symbols():
        if s.name: sym[s.name] = s["st_value"]
SRC_EXT = (".ino", ".cpp", ".h")
src_newer = any(os.path.getmtime(os.path.join(HERE, n)) > os.path.getmtime(ELF)
                for n in os.listdir(HERE) if n.endswith(SRC_EXT))

def rom(name, n):
    """ELF 의 읽기 전용 자료"""
    a = sym[name]
    for base, data in image:
        if base <= a and a + n <= base + len(data): return data[a - base:a - base + n]
    raise KeyError(name)

class Emu:
    def __init__(self):
        uc = self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        for base, size in ((FLASH, FLASH_SZ), (RAM, RAM_SZ), (SCR, SCR_SZ)): uc.mem_map(base, size)
        for addr, data in image: uc.mem_write(addr, data)
        self.stubs = {}
        # 부트 ROM 함수 · SIO 하드웨어 나눗셈기로 가는 것들을 파이썬으로
        for name, fn in (("__wrap_memset", self._memset), ("__wrap_memcpy", self._memcpy),
                         ("__wrap___aeabi_uidivmod", self._udivmod), ("__wrap___aeabi_uidiv", self._udivmod),
                         ("__wrap___aeabi_idivmod", self._sdivmod), ("__wrap___aeabi_idiv", self._sdivmod),
                         ("__wrap___aeabi_uldivmod", self._uldivmod)):
            if name in sym: self.stubs[sym[name] & ~1] = fn
        for a in self.stubs: uc.hook_add(UC_HOOK_CODE, self._on_code, begin=a, end=a)
    def r(self, n): return self.uc.reg_read(REGS[n])
    def _memset(self):
        self.uc.mem_write(self.r(0), bytes([self.r(1) & 0xFF]) * self.r(2)); return self.r(0)
    def _memcpy(self):
        self.uc.mem_write(self.r(0), bytes(self.uc.mem_read(self.r(1), self.r(2)))); return self.r(0)
    def _udivmod(self):
        a, b = self.r(0), self.r(1)
        self.uc.reg_write(UC_ARM_REG_R1, a % b); return a // b
    def _sdivmod(self):
        a, b = self.r(0), self.r(1)
        a -= (a & 0x80000000) << 1; b -= (b & 0x80000000) << 1
        q = abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)
        self.uc.reg_write(UC_ARM_REG_R1, (a - q * b) & 0xFFFFFFFF); return q
    def _uldivmod(self):                              # r1:r0 / r3:r2 -> 몫 r1:r0, 나머지 r3:r2 (newlib printf 가 쓴다)
        a, b = self.r(1) << 32 | self.r(0), self.r(3) << 32 | self.r(2)
        q, m = divmod(a, b)
        self.uc.reg_write(UC_ARM_REG_R1, q >> 32); self.uc.reg_write(UC_ARM_REG_R2, m & 0xFFFFFFFF)
        self.uc.reg_write(UC_ARM_REG_R3, m >> 32); return q
    def _on_code(self, u, addr, size, _):
        h = self.stubs.get(addr)
        if h is not None:
            u.reg_write(UC_ARM_REG_R0, h() & 0xFFFFFFFF)
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR) | 1)
    def call(self, name, *args):
        uc = self.uc
        assert len(args) <= 4
        for i, a in enumerate(args): uc.reg_write(REGS[i], a & 0xFFFFFFFF)
        uc.reg_write(UC_ARM_REG_SP, STACK); uc.reg_write(UC_ARM_REG_LR, RET | 1)
        try: uc.emu_start((sym[name] & ~1) | 1, RET, count=20000000)
        except UcError as e: raise RuntimeError("%s: %s at pc=%08X" % (name, e, uc.reg_read(UC_ARM_REG_PC)))
        if (uc.reg_read(UC_ARM_REG_PC) & ~1) != RET: raise RuntimeError(name + ": 돌아오지 않음")
        return uc.reg_read(UC_ARM_REG_R0)
    def wr(self, addr, data): self.uc.mem_write(addr, bytes(data))
    def rd(self, addr, n): return bytes(self.uc.mem_read(addr, n))

E = Emu()
bad = []
def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + (("  -- " + str(detail)) if detail != "" and not ok else ""))
    if not ok: bad.append(name)

# ---------------------------------------------------------------- 구조체 (ledbus.h 와 같은 배치)
CFG_FMT = "<HBBHHHHHHBB72s8s24sH"                    # 124 B (version 2: kfx[8] kcol[8][3] after ch[])
CFG_LEN = 124
CH_KEYS = ("src", "fx", "max", "order", "gamma", "count")
def cfg_unpack(raw):
    f = struct.unpack(CFG_FMT, raw)
    c = dict(magic=f[0], ver=f[1], idle=f[2], budget=f[3], raila=f[4], railb=f[5], led=f[6], ledq=f[7],
             loop=f[8], vin=f[9], btn=f[10], crc=f[14], ch=[], kfx=list(f[12]), kcol=[tuple(f[13][i * 3:i * 3 + 3]) for i in range(NCH)])
    for i in range(NCH):
        b = f[11][i * 9:i * 9 + 9]
        d = dict(zip(CH_KEYS, b[:6])); d["col"] = tuple(b[6:9]); c["ch"].append(d)
    return c
def cfg_pack(c):
    chs = b"".join(bytes([d[k] for k in CH_KEYS]) + bytes(d["col"]) for d in c["ch"])
    return struct.pack(CFG_FMT, c["magic"], c["ver"], c["idle"], c["budget"], c["raila"], c["railb"], c["led"],
                       c["ledq"], c["loop"], c["vin"], c.get("btn", 0), chs, bytes(c["kfx"]), bytes(sum(map(list, c["kcol"]), [])), c["crc"])
def cfg_fw_default():
    E.call("lb_cfg_default", A_CFG); return cfg_unpack(E.rd(A_CFG, CFG_LEN))
def cfg_default():                                     # the tests below were written for 20 / 60 LEDs: keep them on those counts
    c = cfg_fw_default()
    for ch in range(1, NCH): c["ch"][ch]["count"] = 20 if ch <= 2 else 60
    cfg_put(c); return c
def cfg_put(c):
    E.wr(A_CFG, cfg_pack(c)); E.call("lb_cfg_seal", A_CFG)
def counts(c): return [NBTN] + [c["ch"][i]["count"] for i in range(1, NCH)]

def in_pack(kbd=0, fresh=0, blank=0, fb=0, test=0, pressed=0, lamps=0, btn=None, src=None):
    btn = btn or [0] * 27; src = src or [(0, 0, 0)] * 7
    return struct.pack("<6BHH", kbd, fresh, blank, fb, test, 0, pressed, lamps) + bytes(btn) + bytes(sum(map(list, src), []))

def px_get():
    raw = E.rd(A_PX, PX_BYTES)
    return [[tuple(raw[(ch * MAXLED + i) * 3:(ch * MAXLED + i) * 3 + 3]) for i in range(MAXLED)] for ch in range(NCH)]
def px_put(px):
    E.wr(A_PX, bytes(v for ch in px for led in ch for v in led))
def st_reset(k=1024):
    E.wr(A_ST, bytes(ST_BYTES)); E.wr(A_ST + 7 * 256 * 3 + 2, struct.pack("<H", k))
def st_k(): return struct.unpack("<H", E.rd(A_ST + 7 * 256 * 3 + 2, 2))[0]
def render(**kw):
    E.wr(A_IN, in_pack(**kw)); E.call("lb_render", A_IN, A_CFG, A_ST, A_PX); return px_get()

print("ELF:", os.path.relpath(ELF, HERE))
check("빌드가 소스보다 새것", not src_newer)

# ================================================================ 1. 비트 타이밍
print("1. 비트 타이밍 (사양서 4장: WS2811 과 WS2815B 의 공통 구간)")
E.call("lb_build_info", A_STR)
T0H, T1H, BIT, F_CPU = struct.unpack("<4I", E.rd(A_STR, 16))
check("타이밍 상수 T0H 28 · T1H 60 · 비트 128 틱", (T0H, T1H, BIT) == (28, 60, 128), (T0H, T1H, BIT))
check("PIO 프로그램 조립", E.call("lb_pio_build", T0H, T1H, BIT, A_PROG) == 1)
PROG = list(struct.unpack("<5H", E.rd(A_PROG, 10)))
check("명령 5개 = out x,8 / mov pins,!null / mov pins,x / mov pins,null / nop",
      PROG == [0x7F28, 0xBB0B, 0xBF01, 0xBF03, 0xA342], [hex(w) for w in PROG])

def pio_run(prog, words):
    """PIO 모형: OUT 핀 8개, 오른쪽으로 밀기, 자동 당김 32비트. 돌려주는 것 = [(틱, 핀 8비트)] 와 멈춘 틱.
    명령 하나는 1 + 지연 틱. 보낼 워드가 없으면 OUT 에서 멈춘다 (핀은 그대로)."""
    fifo = list(words); osr, used, x, pins, t, pc = 0, 32, 0, 0, 0, 0
    ev = [(0, 0)]
    while True:
        ins = prog[pc]; op, delay = ins >> 13, (ins >> 8) & 31
        if op == 3:                                   # OUT
            assert (ins >> 5) & 7 == 1 and (ins & 31) == 8, hex(ins)
            if used >= 32:
                if not fifo: return ev, t
                osr, used = fifo.pop(0), 0
            x = osr & 0xFF; osr >>= 8; used += 8
        elif op == 5:                                 # MOV
            dest, mop, src = (ins >> 5) & 7, (ins >> 3) & 3, ins & 7
            if dest == 0:
                v = {1: x, 3: 0}[src]
                pins = (~v if mop == 1 else v) & 0xFF
                if pins != ev[-1][1]: ev.append((t, pins))
            else: assert (dest, mop, src) == (2, 0, 2), hex(ins)       # nop
        else: raise AssertionError(hex(ins))
        t += 1 + delay; pc = (pc + 1) % len(prog)

def pin_bits(ev, end, pin):
    """핀 하나의 파형 → [(올라간 틱, HIGH 길이)]"""
    out, level, t_up = [], 0, 0
    for t, pins in ev + [(end, 0)]:
        b = (pins >> pin) & 1
        if b and not level: t_up = t
        if level and not b: out.append((t_up, t - t_up))
        level = b
    return out

# 0 과 1 이 섞인 워드 몇 개로 파형의 길이를 잰다
words = [0x00FF55AA, 0xFF00F00F, 0x12345678, 0xFFFFFFFF, 0x00000000]
ev, end = pio_run(PROG, words)
highs, periods = set(), set()
for pin in range(8):
    bits = pin_bits(ev, end, pin)
    highs |= set(h for _, h in bits)
    periods |= set(b[0] - a[0] for a, b in zip(bits, bits[1:]))
check("모든 선에서 HIGH 길이는 T0H 아니면 T1H", highs == {T0H, T1H}, highs)
check("비트 간격이 늘 같다 (워드 경계에서도)", periods == {BIT}, periods)
check("보낼 것이 없으면 선이 LOW 로 멈춘다", ev[-1][1] == 0 and len(pin_bits(ev, end, 0)) == 20)
q8 = E.call("lb_clkdiv_q8", F_CPU)
check("빌드 clk_sys 200 MHz", F_CPU == 200000000, F_CPU)
check("분주비 2.0 (소수부 0 = 틱이 고르다)", q8 == 512, q8)
ref_q8 = lambda hz: max(256, (hz // 100 * 256 + 500000) // 1000000)
check("다른 clk_sys 의 분주비", all(E.call("lb_clkdiv_q8", hz) == ref_q8(hz) for hz in (125000000, 133000000, 100000000, 50000000)))
tick = Fraction(q8, 256) * Fraction(10 ** 9, F_CPU)                    # ns
t0h, t1h, t0l, t1l = T0H * tick, T1H * tick, (BIT - T0H) * tick, (BIT - T1H) * tick
check("나가는 값: T0H 0.28 · T1H 0.60 · T0L 1.00 · T1L 0.68 us, 비트 1.28 us",
      (t0h, t1h, t0l, t1l, BIT * tick) == (280, 600, 1000, 680, 1280), (t0h, t1h, t0l, t1l))
# 칩이 보는 값: extend 의 버퍼 입력과 띠 쪽 저항 + 선 용량이 HIGH 를 늘리고 LOW 를 그만큼 줄인다 (사양서 4장)
WIN = {"WS2811 (버튼, D0)": (dict(t0h=(220, 380), t1h=(580, 1000), t0l=(580, 1000), t1l=(580, 1000)), (0, 20)),
       "WS2815B (띠, D1~D7)": (dict(t0h=(220, 380), t1h=(580, 840), t0l=(900, 5000), t1l=(600, 5000)), (20, 80))}
for chip, (w, stretch) in WIN.items():
    worst = []
    for s in stretch:
        seen = dict(t0h=t0h + s, t1h=t1h + s, t0l=t0l - s, t1l=t1l - s)
        worst += [k + ("+%d" % s) for k in seen if not (w[k][0] <= seen[k] <= w[k][1])]
    margin = min(min(v + s - w[k][0], w[k][1] - v - s) if k[1] == "1" or k[1] == "0" and k[2] == "h"
                 else min(v - s - w[k][0], w[k][1] - v + s)
                 for s in stretch for k, v in (("t0h", t0h), ("t1h", t1h), ("t0l", t0l), ("t1l", t1l)))
    check("%s: HIGH 가 %d~%d ns 늘어나도 네 값이 범위 안 (가장 좁은 여유 %d ns)" % (chip, stretch[0], stretch[1], margin),
          not worst, worst)
old = [k for k, v in (("t0l", (125 - 28) * 10 - 80), ("t1l", (125 - 60) * 10 - 80))
       if v < WIN["WS2815B (띠, D1~D7)"][0][k][0]]
check("참고: 비트 1.25 us 였다면 띠 쪽 T0L · T1L 이 범위 아래로 벗어난다 (그래서 1.28)", old == ["t0l", "t1l"], old)
check("만들 수 없는 타이밍은 거절", [E.call("lb_pio_build", *a, A_PROG) for a in
      ((0, 60, 128), (28, 28, 128), (28, 61, 128), (28, 60, 62), (28, 60, 157), (33, 60, 128))] == [0] * 6)
ok_alt = E.call("lb_pio_build", 30, 62, 125, A_PROG) == 1
alt = list(struct.unpack("<5H", E.rd(A_PROG, 10)))
ev2, end2 = pio_run(alt, [0x0000FF00])
b2 = pin_bits(ev2, end2, 3)
check("숫자 셋만 바꾸면 다른 타이밍으로 조립된다 (30 / 62 / 125)",
      ok_alt and [h for _, h in b2] == [30, 62, 30, 30] and b2[1][0] - b2[0][0] == 125)
frame_us = MAXLED * 24 * BIT * tick / 1000
check("가장 긴 프레임 (180 개) %.2f ms + 리셋 0.4 ms 가 프레임 주기 16.67 ms 안" % (frame_us / 1000), frame_us + 400 < 16667)

# ================================================================ 2. 프레임 배치
print("2. 프레임 배치 (lb_pack -> PIO 모형 -> 선마다 칩처럼 풀기)")
rnd = random.Random(1124)
def ref_pack(px, c):
    n = counts(c); nmax = max(n); out = bytearray()
    for p in range(nmax):
        for b in range(3):
            v = [px[ch][p][((1, 0, 2), (0, 1, 2))[c["ch"][ch]["order"]][b]] if p < n[ch] else 0 for ch in range(NCH)]
            for k in range(7, -1, -1): out.append(sum(((v[ch] >> k) & 1) << ch for ch in range(NCH)))
    return bytes(out), nmax * 6
def wire_decode(prog, raw):
    """버퍼를 PIO 모형에 넣고 선 8가닥을 각각 WS281x 처럼 읽는다 → 선마다 바이트 열"""
    words = struct.unpack("<%dI" % (len(raw) // 4), raw)
    ev, end = pio_run(prog, words)
    res = []
    for pin in range(8):
        bits = [1 if h > (T0H + T1H) / 2 else 0 for _, h in pin_bits(ev, end, pin)]
        assert len(bits) == len(raw), (pin, len(bits))
        res.append(bytes(int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)))
    return res
c = cfg_default()
check("기본 설정: 버튼 RGB, 띠 GRB", [d["order"] for d in c["ch"]] == [1] + [0] * 7)
px = [[tuple(rnd.randrange(256) for _ in range(3)) for _ in range(MAXLED)] for _ in range(NCH)]
px_put(px)
nw = E.call("lb_pack", A_PX, A_CFG, A_OUT)
raw = E.rd(A_OUT, nw * 4)
ref, ref_nw = ref_pack(px, c)
check("워드 수 = 가장 긴 채널 60 개 x 6", nw == 360 and nw == ref_nw, nw)
check("버퍼가 기준 계산과 같다 (비트 시간마다 1 바이트, bit c = 채널 c, MSB 먼저)", raw == ref)
wires = wire_decode(PROG, raw)
n = counts(c)
check("D0 (GP22): 버튼 9개가 R-G-B 순서로, 그 뒤는 0",
      wires[0][:27] == bytes(v for led in px[0][:9] for v in led) and not any(wires[0][27:]))
check("D1 · D2 (팝군 20개): G-R-B 순서, 그 뒤는 0",
      all(wires[ch][:60] == bytes(v for led in px[ch][:20] for v in (led[1], led[0], led[2])) and not any(wires[ch][60:])
          for ch in (1, 2)))
check("D3~D7 (띠 60개): G-R-B 순서",
      all(wires[ch] == bytes(v for led in px[ch][:60] for v in (led[1], led[0], led[2])) for ch in range(3, 8)))
ok = True
for trial in range(6):                               # LED 수 · 색 순서를 바꿔 가며
    for ch in range(1, NCH):
        c["ch"][ch]["count"] = rnd.choice((1, 2, 16, 44, 60, 119, 180)); c["ch"][ch]["order"] = rnd.randrange(2)
    c["ch"][0]["order"] = rnd.randrange(2)
    cfg_put(c)
    px = [[tuple(rnd.randrange(256) for _ in range(3)) for _ in range(MAXLED)] for _ in range(NCH)]
    px_put(px)
    nw = E.call("lb_pack", A_PX, A_CFG, A_OUT); raw = E.rd(A_OUT, nw * 4)
    ref, ref_nw = ref_pack(px, c)
    wires = wire_decode(PROG, raw) if trial < 2 else None
    n = counts(c)
    for ch in range(NCH):
        o = ((1, 0, 2), (0, 1, 2))[c["ch"][ch]["order"]]
        want = bytes(led[o[b]] for led in px[ch][:n[ch]] for b in range(3)).ljust(max(n) * 3, b"\0")
        if wires and wires[ch] != want: ok = False
    if raw != ref or nw != ref_nw or nw != max(n) * 6: ok = False
check("LED 수 1~180 · 색 순서를 섞어도 같다 (6 가지 설정)", ok)

# ================================================================ 3. 전류 제한
print("3. 전류 제한 (레일 A · B 각 3 A, 24 V 쪽 예산 2 A)")
def currents(px, c):
    """레일별 (고정분, 가변분) uA - 유리수. 펌웨어의 어림식과 같은 모형"""
    fixed, scal = [Fraction(FIXED_A_UA), Fraction(0)], [Fraction(0), Fraction(0)]
    n = counts(c)
    for ch in range(NCH):
        if ch and c["ch"][ch]["src"] == 0: continue
        r = 0 if ch in RAIL_A else 1
        s = sum(sum(led) for led in px[ch][:n[ch]])
        if ch == 0: scal[r] += Fraction(s * BTN_CH_UA, 255)
        else: scal[r] += Fraction(s * c["led"], 765); fixed[r] += n[ch] * c["ledq"]
    return fixed, scal
def limits(c):
    lim12 = Fraction(c["budget"] * 1000 * c["vin"] * 1000 * 85, 11200 * 100)
    return c["raila"] * 1000, c["railb"] * 1000, lim12
def run_limit(px, c, k0=1024):
    cfg_put(c); px_put(px); st_reset(k0)
    E.call("lb_limit", A_PX, A_CFG, A_ST, A_STATS)
    return px_get(), struct.unpack("<4I2H", E.rd(A_STATS, 20))
def within(px, c):
    fixed, scal = currents(px, c); la, lb_, lt = limits(c)
    return fixed[0] + scal[0] <= la and fixed[1] + scal[1] <= lb_ and sum(fixed) + sum(scal) <= lt
c = cfg_default()
la, lb_, lt = limits(c)
check("기본 예산: 24 V 쪽 2 A = 12 V 쪽 합 약 3.64 A (효율 85 %, 레일 11.2 V)", int(lt) == 3642857, float(lt))
check("레일 배정표가 extend 기판과 같다 (A = D0 D1 D3 D5 D7, B = D2 D4 D6)",
      list(rom("lb_rail_of", 8)) == [0 if ch in RAIL_A else 1 for ch in range(NCH)])
white = [[(255, 255, 255)] * MAXLED for _ in range(NCH)]
dark = [[(0, 0, 0)] * MAXLED for _ in range(NCH)]
out, st = run_limit(white, c)
fixed, scal = currents(white, c)
check("기본 설정 전부 흰색: 제한 없이는 12 V 합 %.2f A -> 낮춘다" % (float(sum(fixed) + sum(scal)) / 1e6),
      st[5] < 1024 and not within(white, c) and within(out, c), st)
check("  낮춘 뒤: 레일 A %.2f A · B %.2f A · 24 V 쪽 %.2f A (예산 2.00 A 이하)" % (st[0] / 1e6, st[1] / 1e6, st[2] / 1e6),
      1900000 < st[2] <= 2000000 and st[0] <= 3000000 and st[1] <= 3000000
      and abs(st[2] - (st[0] + st[1]) * 11.2 / (24 * 0.85)) < 100, st)
fo, so = currents(out, c)
check("  예산을 거의 다 쓴다 (낮춘 뒤 12 V 합이 한계의 97 % 이상)", sum(fo) + sum(so) >= lt * Fraction(97, 100),
      float((sum(fo) + sum(so)) / lt))
out, st = run_limit(dark, c)
check("전부 꺼짐: 배율 1024 (= 1.0), 값 그대로", st[4] == 1024 and st[5] == 1024 and out == dark)
light = [[(40, 40, 40)] * MAXLED for _ in range(NCH)]
out, st = run_limit(light, c)
check("한계 아래 프레임은 건드리지 않는다", within(light, c) and st[5] == 1024 and out == light)
c2 = cfg_default()
for ch in range(1, NCH): c2["ch"][ch]["count"] = 180
out, st = run_limit(white, c2)
check("띠를 180개씩 7줄 달아도 (흰색 31.5 A 분) 레일 · 예산 이하", within(out, c2) and st[5] < 160, st)
c2 = cfg_default(); c2["budget"] = 2600
for ch in (2, 4, 6): c2["ch"][ch]["src"] = 0         # 레일 B 를 비우면 레일 A 한계가 먼저 걸린다
for ch in (1, 3, 5, 7): c2["ch"][ch]["count"] = 180
out, st = run_limit(white, c2)
fo, so = currents(out, c2)
check("레일 A 만 무거우면 레일 A 3 A 가 한계 (예산이 남아도)", within(out, c2) and fo[0] + so[0] > 2900000 and st[1] == 0, (st, float(fo[0] + so[0])))
c2 = cfg_default(); c2["vin"] = 19
out19, st19 = run_limit(white, c2); out24, st24 = run_limit(white, c)
check("19 V 어댑터로 맞추면 같은 예산에서 더 어둡다", st19[5] < st24[5] and within(out19, c2), (st19[5], st24[5]))
c2 = cfg_default(); c2["budget"] = 500
out, st = run_limit(white, c2)
check("예산을 0.5 A 로 낮추면 그 안으로", within(out, c2) and 450000 < st[2] <= 500000, st)
c2 = cfg_default(); c2["budget"] = 100; c2["ledq"] = 5000
out, st = run_limit(white, c2)
check("꺼진 전류만으로 예산을 넘으면 전부 끈다 (배율 0)", st[5] == 0 and not any(v for ch in out for led in ch for v in led))
ok, worst = True, 0
for trial in range(60):
    c2 = cfg_default()
    c2["budget"] = rnd.choice((100, 300, 1000, 2000, 2600)); c2["raila"] = rnd.choice((500, 1500, 3000))
    c2["railb"] = rnd.choice((500, 1500, 3000)); c2["led"] = rnd.choice((1000, 15000, 25000, 30000))
    c2["ledq"] = rnd.choice((0, 500, 1000)); c2["vin"] = rnd.choice((19, 24))
    for ch in range(1, NCH):
        c2["ch"][ch]["count"] = rnd.choice((1, 6, 20, 60, 180)); c2["ch"][ch]["src"] = rnd.choice((0, 1, 1, 6))
    hi = rnd.choice((30, 128, 255))
    px = [[tuple(rnd.randrange(hi + 1) for _ in range(3)) for _ in range(MAXLED)] for _ in range(NCH)]
    out, st = run_limit(px, c2)
    fixed, scal = currents(px, c2); la, lb_, lt = limits(c2)
    fo, so = currents(out, c2)
    need_dim = not within(px, c2)
    can = fixed[0] <= la and fixed[1] <= lb_ and sum(fixed) <= lt
    if need_dim and can and not within(out, c2): ok = False
    if not need_dim and (out != px or st[5] != 1024): ok = False
    if any(a > b for co, ci in zip(out, px) for lo, li in zip(co, ci) for a, b in zip(lo, li)): ok = False
check("무작위 설정 · 프레임 60 가지: 넘으면 한계 이하로, 안 넘으면 그대로, 값이 커지는 일은 없다", ok)
# 올릴 때는 천천히
c = cfg_default(); cfg_put(c); st_reset(1024)
px_put(white); E.call("lb_limit", A_PX, A_CFG, A_ST, A_STATS); k_low = st_k()
ks = []
for i in range(5):
    px_put(dark); E.call("lb_limit", A_PX, A_CFG, A_ST, A_STATS); ks.append(st_k())
check("밝은 프레임 뒤: 배율은 프레임마다 16/1024 씩만 오른다 (깜빡임 방지)", ks == [k_low + 16 * (i + 1) for i in range(5)], (k_low, ks))
px_put(white); E.call("lb_limit", A_PX, A_CFG, A_ST, A_STATS)
check("다시 밝아지면 바로 낮춘다", st_k() == k_low and within(px_get(), c))

# ================================================================ 4. 모드별 그림
print("4. 모드별 그림 (사양서 4.1)")
def s8(v, m): return (v * (m + 1)) >> 8
OWN = [(255, 255, 255), (255, 200, 0), (0, 255, 0), (0, 0, 255), (255, 0, 0), (0, 0, 255), (0, 255, 0), (255, 200, 0), (255, 255, 255)]
c = cfg_default(); cfg_put(c)
zero = lambda px: not any(v for ch in px for led in ch for v in led)
btn = [rnd.randrange(1, 256) for _ in range(27)]; btn[9:12] = [0, 0, 0]; btn[12:15] = [0, 0, 0]
SRC = [(250, 10, 20), (1, 2, 3), (4, 5, 6), (7, 8, 9), (10, 11, 12), (200, 0, 0), (0, 0, 180)]
game = dict(fresh=1, btn=btn, lamps=1 << 3, src=SRC)
st_reset()
px = render(**game)
want0 = [tuple(btn[i * 3:i * 3 + 3]) for i in range(9)]; want0[3] = (255, 255, 255)
check("HID + 게임: 버튼은 Button n R/G/B 그대로", px[0][:9] == want0 and not any(sum(l) for l in px[0][9:]), px[0][:9])
check("  색 없이 Button 4 만 켜져 있으면 흰색, 색도 비트도 없는 Button 5 는 꺼짐", px[0][3] == (255,) * 3 and px[0][4] == (0, 0, 0))
check("  D1 = Red Pop-Kun 색, D2 = Blue Pop-Kun 색 (20개, 밝기 상한 50 %)",
      px[1][:20] == [tuple(s8(v, 128) for v in SRC[5])] * 20 and px[2][:20] == [tuple(s8(v, 128) for v in SRC[6])] * 20
      and px[1][20] == (0, 0, 0))
for _ in range(80): px = render(**game)
top = tuple(s8(v, 128) for v in SRC[0])
check("  D3~D7 = Top 색 (기본 출처), 60개 전부", all(px[ch][:60] == [top] * 60 and px[ch][60] == (0, 0, 0) for ch in range(3, 8)))
g2 = dict(game); g2["src"] = [(0, 255, 0)] + SRC[1:]
px = render(**g2)
new = tuple(s8(v, 128) for v in (0, 255, 0))
check("  루프: 색이 바뀌면 첫 LED 부터, 끝 LED 는 아직 옛 색", px[3][0] == new and px[3][59] == top)
edge = []
for f in range(1, 60):
    px = render(**g2); edge.append(sum(1 for led in px[3][:60] if led == new))
check("  새 색이 띠를 따라 한 방향으로 퍼져 0.96 s 뒤 끝에 닿는다", edge == sorted(edge) and edge[54] < 60 and edge[56] == 60, edge[50:])
px = render(fresh=0, btn=btn, lamps=0x1FF, src=SRC)
check("HID + 게임 출력 없음: 전 채널 끔", zero(px))
px = render(kbd=1, fresh=1, btn=btn, src=SRC, blank=1)
check("끄는 프레임 (부팅 · 모드 전환 · USB 서스펜드 · 부트로더 전): 무엇이 들어와도 전부 0", zero(px))
st_reset()
px = render(kbd=1, pressed=(1 << 4) | (1 << 9))
check("키보드 모드: 버튼은 제 색 (유휴 밝기 128), 누른 버튼 5 는 밝게",
      px[0][:9] == [tuple(s8(v, 255 if i == 4 else 128) for v in OWN[i]) for i in range(9)], px[0][:9])
check("  팝군 띠: 누른 빨강은 밝게 (128), 안 누른 파랑은 은은하게 (64)",
      px[1][:20] == [(128, 0, 0)] * 20 and px[2][:20] == [(0, 0, 64)] * 20, (px[1][0], px[2][0]))
frames = [render(kbd=1) for _ in range(121)]
strip = lambda p: [p[ch][:60] for ch in range(3, 8)]
check("  띠 5줄: 무늬가 켜져 있고 프레임마다 움직인다", all(sum(l) > 0 for l in frames[0][3][:60]) and strip(frames[0]) != strip(frames[1]))
check("  무늬는 1 s (60 프레임) 에 한 바퀴", strip(frames[0]) == strip(frames[60]) == strip(frames[120]) and strip(frames[0]) != strip(frames[30]))
PAL = [(0, 160, 255), (140, 0, 255), (255, 40, 140), (255, 220, 80)]
seen = set(l for f in frames[:60] for l in f[3][:1])
check("  한 자리에서 하늘색 · 보라 · 분홍 · 연노랑을 다 지난다", all(tuple(s8(v, 128) for v in p) in seen for p in PAL), sorted(seen)[:4])
check("  띠 하나에 무늬 3/4 바퀴 (처음과 끝 LED 의 색이 다르다)", frames[0][3][0] != frames[0][3][59])
px = render(kbd=1, fresh=1, btn=btn, lamps=1 << 3, src=SRC)
check("키보드 모드라도 게임 출력이 오면 게임 값", px[0][:9] == want0)
px = render(kbd=1, fb=2, pressed=1)
check("모드 전환 알림: 켜진 구간은 버튼 9개 흰색", px[0][:9] == [(255,) * 3] * 9)
px = render(kbd=1, fb=1, pressed=1)
check("  꺼진 구간은 버튼 9개 꺼짐 (띠는 그대로 돈다)", not any(sum(l) for l in px[0]) and sum(px[3][0]) > 0)
px = render(kbd=1, test=1)
check("시험 1: 전부 끔", zero(px))
px = render(test=3)
n = counts(c)
check("시험 3: 전 채널 흰색 최대 (밝기 상한 없이)", all(px[ch][:n[ch]] == [(255,) * 3] * n[ch] and (n[ch] == MAXLED or px[ch][n[ch]] == (0, 0, 0)) for ch in range(NCH)))
st_reset(); lit = []
for f in range(8 * 3 * 60):
    px = render(test=2)
    on = [(ch, j) for ch in range(NCH) for j in range(3) if px[ch][0][j]]
    if not lit or lit[-1] != on: lit.append(on)
check("시험 2: 채널 0 -> 7 을 차례로 빨 · 초 · 파 (한 번에 한 채널 한 색)",
      all(len(o) == 1 for o in lit) and [o[0] for o in lit][:24] in ([(ch, j) for ch in range(NCH) for j in range(3)],
      [(ch, j) for ch in range(NCH) for j in range(3)][1:] + [(0, 0)]), lit[:6])
c2 = cfg_default(); c2["ch"][3]["src"] = 0; c2["ch"][4].update(src=8, col=(10, 200, 30), fx=0, max=255)
c2["ch"][5].update(src=2, fx=0, max=255); c2["ch"][6].update(src=1, fx=0, max=255, gamma=1); c2["ch"][0]["max"] = 128
c2["ch"][7].update(src=1, fx=2, max=255)
cfg_put(c2); st_reset()
px = render(**game)
gam = rom("lb_gamma22", 256)
check("채널 설정: 끔 / 고정색 / 다른 출처 (Speakers) / 감마 / 버튼 밝기 상한",
      px[3][0] == (0, 0, 0) and px[4][:60] == [(10, 200, 30)] * 60 and px[5][0] == SRC[1]
      and px[6][0] == tuple(gam[v] for v in SRC[0]) and px[0][0] == tuple(s8(v, 128) for v in btn[:3]),
      (px[3][0], px[4][0], px[5][0], px[6][0], px[0][0]))
lv = [render(**game)[7][0][0] for _ in range(180)]
check("숨쉬기: 3 s 주기로 10 % ~ 100 % 를 오간다", min(lv) == s8(250, 26) and max(lv) == 250 and lv.count(max(lv)) <= 3, (min(lv), max(lv)))
check("감마 표 = round(255 x (v/255)^2.2)", list(gam) == [int(round(255 * (v / 255.0) ** 2.2)) for v in range(256)])

# ================================================================ 5. 설정 · 명령
print("5. 설정과 COM 명령")
c = cfg_fw_default()
check("defaults (build 1202b): pop-kun 2 = own colour solid 16 LEDs, strips 5 = Top loop with the game's counts 44 40 18 28 22, brightness 50 %",
      [(d["src"], d["fx"], d["count"], d["max"]) for d in c["ch"][1:]] == [(6, 0, 16, 128), (7, 0, 16, 128)] + [(1, 1, n, 128) for n in (44, 40, 18, 28, 22)])
check("기본값: 예산 2000 mA (24 V 쪽) · 레일 3000 / 3000 mA · 띠 LED 25 mA · 입력 24 V · 루프 960 ms",
      (c["budget"], c["raila"], c["railb"], c["led"], c["vin"], c["loop"]) == (2000, 3000, 3000, 25000, 24, 960))
check("기본 설정은 유효 (매직 · CRC · 범위)", E.call("lb_cfg_ok", A_CFG) & 0xFF == 1)
raw = bytearray(E.rd(A_CFG, CFG_LEN))
def crc16(d):
    crc = 0xFFFF
    for b in d:
        crc ^= b << 8
        for _ in range(8): crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc
check("CRC-16/CCITT covers everything before it (122 B)", crc16(raw[:122]) == c["crc"])
ok = True
for i in (0, 3, 5, 20, 60, 89, 90, 100, 121, 122):
    r2 = bytearray(raw); r2[i] ^= 0x10; E.wr(A_CFG, r2)
    if E.call("lb_cfg_ok", A_CFG) & 0xFF: ok = False
E.wr(A_CFG, bytes([0xFF]) * CFG_LEN); ok = ok and not (E.call("lb_cfg_ok", A_CFG) & 0xFF)   # 지워진 플래시
E.wr(A_CFG, bytes(CFG_LEN)); ok = ok and not (E.call("lb_cfg_ok", A_CFG) & 0xFF)
check("한 비트라도 다르거나 빈 플래시면 버린다 (기본값으로)", ok)
def cmd(text, base=None):
    cfg_put(base or cfg_default()); before = E.rd(A_CFG, CFG_LEN)
    E.wr(A_STR, text.encode() + b"\0")
    e = E.call("lb_cfg_cmd", A_CFG, A_STR)
    e -= (e & 0x80000000) << 1
    after = E.rd(A_CFG, CFG_LEN)
    return e, cfg_unpack(after), after == before
e, c, same = cmd("3 src=2 n=44 fx=0 max=200 ord=1 gam=1")
check("l3 src=2 n=44 fx=0 max=200 ord=1 gam=1", e == 0 and c["ch"][3] == dict(src=2, fx=0, max=200, order=1, gamma=1, count=44, col=(0, 0, 0)), c["ch"][3])
check("  다른 채널은 그대로, CRC 다시 계산", c["ch"][4] == cfg_default()["ch"][4] and E.call("lb_cfg_ok", A_CFG) & 0xFF == 1)
e, c, same = cmd("7 src=8 col=FF8000")
check("l7 src=8 col=FF8000 (고정색)", e == 0 and c["ch"][7]["src"] == 8 and c["ch"][7]["col"] == (255, 128, 0))
e, c, same = cmd("g budget=1500 raila=2000 railb=2500 led=15000 ledq=500 vin=19 idle=40 loop=2000")
check("lg budget=1500 raila=2000 railb=2500 led=15000 ledq=500 vin=19 idle=40 loop=2000",
      e == 0 and (c["budget"], c["raila"], c["railb"], c["led"], c["ledq"], c["vin"], c["idle"], c["loop"]) == (1500, 2000, 2500, 15000, 500, 19, 40, 2000))
e, c, same = cmd("0 max=100 ord=0")
check("l0 max=100 ord=0 (버튼)", e == 0 and c["ch"][0]["max"] == 100 and c["ch"][0]["order"] == 0 and c["ch"][0]["count"] == 9)
errs = [("g budget=2601", -2), ("g budget=99", -2), ("g raila=3001", -2), ("g vin=12", -2), ("g vin=25", -2), ("3 n=181", -2),
        ("3 n=0", -2), ("3 src=9", -2), ("3 fx=3", -2), ("3 max=256", -2), ("0 n=20", -4), ("0 src=1", -4), ("3 foo=1", -1),
        ("g n=5", -1), ("8 src=1", -3), ("3", -3), ("3 src", -1), ("3 src=", -3), ("3 col=12345", -3), ("3 max=12x", -3),
        ("g led=99999999", -2), ("3 max=200 n=999", -2)]
res = [(t, cmd(t)) for t, _ in errs]
check("틀린 명령 22 가지: 오류를 알리고 설정은 한 글자도 안 바뀐다 (예산 2600 mA · 레일 3000 mA · 180개 넘김 등)",
      all(r[0] == w and r[2] for (t, w), (_, r) in zip(errs, res)), [(t, r[0], r[2]) for (t, w), (_, r) in zip(errs, res) if r[0] != w or not r[2]])

# ================================================================ 6. 프레임 간격
print("6. 프레임 간격 (lb_sched)")
def sched_sim(frame_us, steps_us=50, total_us=200000, t0=0):
    """DMA 가 frame_us 동안 바쁜 하드웨어 모형. 돌려주는 것 = 시작 시각들, 프레임 사이에 선이 쉰 시간들"""
    E.wr(A_SCHED, bytes(12)); starts, gaps, busy_until, t = [], [], None, t0
    while t - t0 < total_us:
        idle = busy_until is None or t >= busy_until
        if E.call("lb_sched", A_SCHED, t & 0xFFFFFFFF, 1 if idle else 0) & 0xFF:
            if busy_until is not None: gaps.append(t - busy_until)
            starts.append(t); busy_until = t + frame_us
        t += steps_us
    return starts, gaps
starts, gaps = sched_sim(5530)
per = [b - a for a, b in zip(starts, starts[1:])]
check("180 개짜리 프레임 (5.5 ms): 60 Hz 로 다시 보낸다", len(starts) >= 11 and min(per) >= 16667 and max(per) <= 16767, per[:4])
check("  프레임 사이에 선이 400 us 이상 쉰다 (칩 리셋 280 us 이상)", min(gaps) >= 400, min(gaps))
starts, gaps = sched_sim(20000)
check("프레임이 주기보다 길어도 리셋 시간은 지킨다", min(gaps) >= 400 and len(starts) >= 8, (min(gaps), len(starts)))
starts, gaps = sched_sim(300, t0=0xFFFFFFFF - 50000)
per = [b - a for a, b in zip(starts, starts[1:])]
check("micros() 가 한 바퀴 돌아도 (71 분마다) 주기가 그대로", min(per) >= 16667 and max(per) <= 16767 and min(gaps) >= 400, per[:5])
starts, gaps = sched_sim(300, total_us=1000)
check("부팅 뒤 첫 프레임은 400 us 뒤에 바로", starts and starts[0] in (400, 450), starts[:1])

# ================================================================ 7. HID
print("7. HID 출력 리포트 (값 39 -> 51) 와 램프 이름")
p = E.call("popn_hid_report_desc", A_STR)
dlen = struct.unpack("<H", E.rd(A_STR, 2))[0]
desc = E.rd(p, dlen)
i, rid, size, cnt, bits, sidx, pending = 0, 0, 0, 0, {1: 0, 2: 0}, [], None
out_items = []; tape_items = []
while i < len(desc):
    b = desc[i]; n = (0, 1, 2, 4)[b & 3]; val = int.from_bytes(desc[i + 1:i + 1 + n], "little"); tag = b & 0xFC; i += 1 + n
    if tag == 0x84: rid = val
    elif tag == 0x74: size = val
    elif tag == 0x94: cnt = val
    elif tag == 0x78: pending = val
    elif tag == 0x80: bits[1] += size * cnt
    elif tag == 0x90:
        if rid == 3: tape_items.append((size, cnt))
        else: bits[2] += size * cnt; out_items.append((size, pending))
        pending = None
check("리포트 디스크립터가 끝까지 풀린다 (%d B)" % dlen, i == len(desc) and desc[-1] == 0xC0)
check("입력 리포트 3 B (버튼 16 + 패딩)", bits[1] == 24)
check("출력 리포트 57 B = on/off 48 비트 + 값 51 개", bits[2] == 57 * 8 and [s for s, _ in out_items] == [1] * 48 + [8] * 51, bits[2] / 8)
def name(idx):
    a = E.call("__wrap_tud_descriptor_string_cb", idx, 0x0409)
    hdr = struct.unpack("<H", E.rd(a, 2))[0]
    return E.rd(a + 2, (hdr & 0xFF) - 2).decode("utf-16-le")
try:
    names = [name(s) for _, s in out_items]
except RuntimeError as ex:
    names = []; print("       (이름 문자열을 에뮬레이터에서 못 읽음: %s)" % ex)
rgb = "RGB"
want = (["Button %d" % k for k in range(1, 10)] + ["Coin Blocker", "Coin Counter", "Coin Lamp"] + ["Spare Out %d" % k for k in range(1, 5)]
        + ["Top LED %d" % k for k in range(1, 33)] + ["Button %d %s" % (k, ch) for k in range(1, 10) for ch in rgb]
        + ["%s %s" % (g, ch) for g in ("Woofer LED", "Top LED", "Red Pop-Kun", "Blue Pop-Kun") for ch in rgb])
new12 = ["%s %s" % (g, ch) for g in ("Speakers", "Monitor", "Control Panel", "Cabinet") for ch in rgb]
check("앞 87 개의 이름은 rev 5 와 같다", names[:87] == want, names[:3])
check("새 12 개: Speakers / Monitor / Control Panel / Cabinet 의 R G B", names[87:] == new12, names[87:])
io_cpp = os.path.join(HERE, "..", "..", "참고자료", "spice2x.github.io-main", "src", "spice2x", "games", "popn", "io.cpp")
if os.path.exists(io_cpp):
    import re
    spice = re.findall(r'\{"[^"]+",\s*"([^"]+)"\}', open(io_cpp, encoding="utf-8").read())
    miss = [n for n in names if n not in spice and not n.startswith(("Coin", "Spare"))]
    check("이름이 spice2x (games/popn/io.cpp) 의 램프 이름과 글자까지 같다", names and not miss, miss)
else:
    print("       (참고자료/spice2x 사본이 없어 이름 대조는 건너뜀)")

check("output ID3 (per-LED tape data) is one item of 61 bytes, placed after everything else", tape_items == [(8, 61)], tape_items)

# ================================================================ 8. per-LED tape data
print("8. per-LED tape data (lb_tape_apply)")
A_TAPE = SCR + 0x6000
def tape_pack(chans):                                   # {ch: [(r, g, b), ...]}
    n = bytearray(NCH); px = bytearray(NCH * 64 * 3)
    for ch, leds in chans.items():
        n[ch] = len(leds)
        for k, e in enumerate(leds): px[(ch * 64 + k) * 3:(ch * 64 + k) * 3 + 3] = bytes(e)
    return bytes(n) + bytes(px)
def tape_run(chans, c, **kw):
    cfg_put(c); st_reset()
    px0 = render(**kw)
    E.wr(A_TAPE, tape_pack(chans)); E.call("lb_tape_apply", A_TAPE, A_IN, A_CFG, A_PX)
    return px0, px_get()
c = cfg_default()
for ch in range(1, NCH): c["ch"][ch]["gamma"] = 0; c["ch"][ch]["max"] = 255
c["ch"][3]["count"] = 44; c["ch"][1]["count"] = 16; c["ch"][2]["count"] = 30; c["ch"][4]["count"] = 10
ramp44 = [(k * 5, 255 - k * 5, (k * 37) & 255) for k in range(44)]
ramp16 = [(k * 16, 0, 255 - k * 16) for k in range(16)]
top = [[0, 0, 0] for _ in range(7)]; top[0] = [10, 20, 30]
px0, px1 = tape_run({3: ramp44, 1: ramp16, 2: ramp16, 4: ramp44}, c, fresh=1, src=top)
check("same LED count: the strip shows the game's LEDs one to one", [tuple(e) for e in px1[3][:44]] == ramp44, px1[3][:2])
check("16 LEDs on a 16 LED strip", [tuple(e) for e in px1[1][:16]] == ramp16)
check("16 -> 30 LEDs: both ends kept, values between neighbours", tuple(px1[2][0]) == ramp16[0] and tuple(px1[2][29]) == ramp16[15]
      and all(px1[2][k][0] <= px1[2][k + 1][0] for k in range(29)), (px1[2][0], px1[2][29]))
check("44 -> 10 LEDs: both ends kept", tuple(px1[4][0]) == ramp44[0] and tuple(px1[4][9]) == ramp44[43], (px1[4][0], px1[4][9]))
check("channels without tape data keep the firmware picture", px1[5] == px0[5] and px1[6] == px0[6] and px1[7] == px0[7] and px1[0] == px0[0])
check("LEDs past the configured count stay off", all(tuple(e) == (0, 0, 0) for e in px1[3][44:]) and all(tuple(e) == (0, 0, 0) for e in px1[4][10:]))
for label, kw in (("blank", dict(fresh=1, blank=1)), ("game output not alive", dict(fresh=0)), ("test pattern", dict(fresh=1, test=2)), ("keyboard mode without game output", dict(kbd=1))):
    px0, px1 = tape_run({3: ramp44}, c, src=top, **kw)
    check("not applied: " + label, px1 == px0)
c2 = cfg_default(); c2["ch"][3]["count"] = 44; c2["ch"][3]["gamma"] = 0; c2["ch"][3]["max"] = 127
px0, px1 = tape_run({3: ramp44}, c2, fresh=1, src=top)
check("brightness cap of the channel applies to tape data", all(max(e) <= 127 for e in px1[3][:44]) and px1[3][1][1] == s8(250, 127), px1[3][1])
c3 = cfg_default(); c3["ch"][3]["src"] = 0
px0, px1 = tape_run({3: ramp44}, c3, fresh=1, src=top)
check("channel switched off (src=off) stays off", all(tuple(e) == (0, 0, 0) for e in px1[3]))

# ================================================================ 9. button light target (lg btn=)
print("9. button light: M4 + extend / M4 only / extend only")
c = cfg_default()
check("default btn=0 (both)", c["btn"] == 0)
btn = [[200, 10, 30]] * 9
for b, lit in ((0, True), (2, True), (1, False)):
    c["btn"] = b; cfg_put(c); st_reset()
    px = render(fresh=1, btn=sum(btn, []))
    check("btn=%d: RGB buttons %s" % (b, "lit" if lit else "dark"), (any(max(e) for e in px[0][:9])) == lit, px[0][0])
c["btn"] = 1; cfg_put(c); E.call("lb_cfg_seal", A_CFG)
check("btn=1 survives the config check (saved configs stay valid)", E.call("lb_cfg_ok", A_CFG) & 0xFF == 1)
c["btn"] = 3; cfg_put(c)
check("btn=3 is rejected by the config check", E.call("lb_cfg_ok", A_CFG) & 0xFF == 0)
e, c, same = cmd("g btn=2")
check("lg btn=2", e == 0 and c["btn"] == 2)
e, c, same = cmd("g btn=3")
check("lg btn=3 is refused and changes nothing", e != 0 and same)

# ================================================================ 10. direction (l<ch> rev= , lg topflip=) - build 1213a
print("10. strip direction and top unit flip")
c = cfg_default(); cfg_put(c)
e, c, same = cmd("3 rev=1")
check("l3 rev=1 sets bit1 of the order byte, colour order kept", e == 0 and c["ch"][3]["order"] == 2 and E.call("lb_cfg_ok", A_CFG) & 0xFF == 1, c["ch"][3])
e, c, same = cmd("3 ord=1", c)
check("ord=1 keeps rev", e == 0 and c["ch"][3]["order"] == 3)
e, c, same = cmd("3 rev=0", c)
check("rev=0 keeps ord", e == 0 and c["ch"][3]["order"] == 1)
e, c2, same = cmd("0 rev=1")
check("l0 rev=1 is refused (buttons)", e == -4 and same)
c = cfg_default(); c["ch"][3]["order"] = 2; c["ch"][3]["count"] = 44; c["ch"][4]["count"] = 40; cfg_put(c)
px = [[tuple(rnd.randrange(256) for _ in range(3)) for _ in range(MAXLED)] for _ in range(NCH)]
px_put(px)
nw = E.call("lb_pack", A_PX, A_CFG, A_OUT); raw = E.rd(A_OUT, nw * 4)
wires = wire_decode(PROG, raw)
check("rev=1: D3 goes out last LED first (44), then zeros",
      wires[3][:132] == bytes(v for led in reversed(px[3][:44]) for v in (led[1], led[0], led[2])) and not any(wires[3][132:]))
check("  D4 next to it is unchanged", wires[4][:120] == bytes(v for led in px[4][:40] for v in (led[1], led[0], led[2])))
e, c, same = cmd("g btn=2 topflip=1")
check("lg btn=2 topflip=1 -> byte 0x82, config check passes", e == 0 and c["btn"] == 0x82 and E.call("lb_cfg_ok", A_CFG) & 0xFF == 1, c["btn"])
e, c, same = cmd("g btn=1", c)
check("btn=1 keeps topflip", e == 0 and c["btn"] == 0x81)
e, c, same = cmd("g topflip=0", c)
check("topflip=0 keeps btn", e == 0 and c["btn"] == 1)
c["btn"] = 0x81; cfg_put(c); st_reset()
px = render(fresh=1, btn=[200, 10, 30] * 9)
check("topflip set + btn=1: RGB buttons still dark", not any(max(x) for x in px[0][:9]))

# ================================================================ 11. keyboard mode: own effect and colour per strip (build 1214a)
print("11. keyboard mode settings (kfx / kcol), version 1 records")
c = cfg_fw_default()
check("defaults: pop-kun strips react in red / blue, the other five show the rainbow flow",
      c["kfx"][1:] == [4, 4, 3, 3, 3, 3, 3] and c["kcol"][1] == (255, 0, 0) and c["kcol"][2] == (0, 0, 255), (c["kfx"], c["kcol"]))
e, c, same = cmd("6 kfx=1 kcol=0a141e max=255 gam=0")
check("l6 kfx=1 kcol=0a141e accepted, config check passes", e == 0 and c["kfx"][6] == 1 and c["kcol"][6] == (10, 20, 30) and E.call("lb_cfg_ok", A_CFG) & 0xFF == 1, (e, c["kfx"], c["kcol"][6]))
e2, c2, same = cmd("6 kfx=5", c)
check("kfx=5 is refused and changes nothing", e2 != 0 and same)
e2, c2, same = cmd("0 kfx=1", c)
check("l0 kfx=1 is refused (buttons)", e2 != 0 and same)
c["kfx"][5] = 0                                  # D5 off in keyboard mode although its game-mode source is Top
c["ch"][4]["src"] = 0; c["kfx"][4] = 1; c["kcol"][4] = (200, 100, 50); c["ch"][4]["max"] = 255   # D4 off in game mode, solid in keyboard mode
c["kfx"][3] = 4; c["kcol"][3] = (255, 128, 0); c["ch"][3]["max"] = 255; c["idle"] = 127            # D3 reacts to any button
c["kfx"][7] = 2; c["kcol"][7] = (0, 200, 0); c["ch"][7]["max"] = 255
cfg_put(c); st_reset()
px = render(kbd=1, fresh=0)
check("keyboard mode: D6 solid kcol on every LED", all(x == (10, 20, 30) for x in px[6][:60]), px[6][:2])
check("  D5 (kfx=off) dark", not any(max(x) for x in px[5][:60]))
check("  D4 lit from kcol although src=off", all(x == (200, 100, 50) for x in px[4][:60]), px[4][:2])
check("  D3 react, nothing pressed: kcol at the idle level", all(x == (127, 64, 0) for x in px[3][:60]), px[3][:2])
check("  D7 breathe: one colour, green only, not brighter than kcol", len(set(px[7][:60])) == 1 and px[7][0][0] == 0 and 0 < px[7][0][1] <= 200 and px[7][0][2] == 0, px[7][:2])
check("  D1 react red at idle (pop-kun not pressed)", all(x[1] == 0 and x[2] == 0 and x[0] > 0 for x in px[1][:20]), px[1][:2])
px = render(kbd=1, fresh=0, pressed=1 << 4)
check("  button 5 pressed: D3 full kcol, D1 unchanged", all(x == (255, 128, 0) for x in px[3][:60]) and px[1][0][0] < 200, (px[3][:1], px[1][:1]))
r1 = px[1][0][0]
px = render(kbd=1, fresh=0, pressed=1 << 9)
check("  red pop-kun pressed: D1 brighter, D3 back to idle", px[1][0][0] > r1 and px[3][0] == (127, 64, 0), (px[1][:1], px[3][:1]))
px = render(kbd=0, fresh=0)
check("HID mode without game output: every strip dark", not any(max(x) for ch in range(1, NCH) for x in px[ch]))
px = render(kbd=1, fresh=1, src=[(9, 9, 9)] * 7)
check("keyboard mode with game output alive: game-mode settings apply (D4 src=off dark)", not any(max(x) for x in px[4][:60]))
# a record saved by a build before 1214a: the first 90 bytes are the same fields, then the CRC
def v1_record(cc):
    b = bytearray(cfg_pack(cc)[:90]); b[2] = 1
    return bytes(b) + struct.pack("<H", crc16(b))
old = cfg_fw_default(); old["ch"][5]["src"] = 0; old["ch"][6]["src"] = 8; old["ch"][6]["col"] = (1, 2, 3); old["ch"][6]["fx"] = 2; old["ch"][3]["count"] = 77
E.wr(A_STR, v1_record(old)); E.wr(A_CFG, bytes(CFG_LEN))
ok1 = E.call("lb_cfg_from_v1", A_STR, A_CFG) & 0xFF
m = cfg_unpack(E.rd(A_CFG, CFG_LEN))
check("version 1 record converts: settings kept, result valid", ok1 == 1 and E.call("lb_cfg_ok", A_CFG) & 0xFF == 1 and m["ch"] == old["ch"] and m["ver"] == 2, (ok1, m["ver"]))
check("  keyboard items as version 1 behaved: react / react / flow / flow / off / breathe in the fixed colour / flow",
      m["kfx"][1:] == [4, 4, 3, 3, 0, 2, 3] and m["kcol"][6] == (1, 2, 3), (m["kfx"], m["kcol"][6]))
bad1 = bytearray(v1_record(old)); bad1[20] ^= 1
E.wr(A_STR, bytes(bad1)); check("  version 1 record with a wrong CRC is refused", E.call("lb_cfg_from_v1", A_STR, A_CFG) & 0xFF == 0)
E.wr(A_STR, bytes([0xFF]) * 92); check("  erased flash is refused", E.call("lb_cfg_from_v1", A_STR, A_CFG) & 0xFF == 0)

print()
if bad:
    print("실패 %d 건: %s" % (len(bad), ", ".join(bad))); sys.exit(1)
print("전부 통과")
