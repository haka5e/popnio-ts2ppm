"""상판 LED 유닛 호스트(acio2.cpp) 실행 시험 — 빌드한 펌웨어 ELF 의 실제 기계어를 Unicorn(Cortex-M 에뮬레이터)으로 돌린다.

    python -I -X utf8 firmware/popnio-ts2ppm/test_acio_emu.py        (pip install unicorn pyelftools 필요)

기판에 올라갈 바로 그 AcioHost::begin / poll / setTopLed 를 부른다. 하드웨어로 들어가는 함수는 파이썬 대역으로 바꾼다:
  millis → 시험이 정한 시각, SerialUART::write/read/available/availableForWrite → 가짜 직렬선, uart_set_break → 브레이크 기록, UARTFR → "송신 끝",
  memset/memcpy(부트 ROM 함수) · 나눗셈(SIO 하드웨어 나눗셈기) → 파이썬.
직렬선 반대쪽에는 유닛 모형을 둔다. 모형이 따르는 것은 게임(libacio.dll 1.25.0)이 유닛에게 기대하는 것뿐이다 (참고자료/re/hdxs_protocol.md):
  0xAA 묶음 → 0xAA 에코, 번호 배정(주소 0, cmd 0x0001) → 노드 수 +1 해서 회신, 그 밖의 명령 → 주소|0x80 으로 회신.
실물 유닛의 펌웨어는 본 적이 없다. 이 시험이 확인하는 것은 "펌웨어가 게임과 같은 바이트를 같은 순서·간격으로 내보내는가" 이고,
"유닛이 그 바이트에 대답하는가" 는 캐비닛에서만 확인된다.
"""
import os, struct, sys
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE, UcError
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC)

HERE = os.path.dirname(os.path.abspath(__file__))
ELF = os.path.join(HERE, "build", "rp2040.rp2040.rpipico", "popnio-ts2ppm.ino.elf")

FLASH, FLASH_SZ = 0x10000000, 0x200000
RAM, RAM_SZ = 0x20000000, 0x42000
SCR, SCR_SZ = 0x30000000, 0x10000
UART1 = 0x40038000                           # uart1 레지스터 (FR = +0x18: bit7 TXFE, bit3 BUSY)
RET, STACK = SCR + 0x100, SCR + SCR_SZ - 0x100

sym, size_of, image = {}, {}, []
with open(ELF, "rb") as f:
    elf = ELFFile(f)
    for s in elf.iter_sections():
        if s["sh_type"] == "SHT_PROGBITS" and (s["sh_flags"] & 2) and s["sh_size"]: image.append((s["sh_addr"], s.data()))
    for s in elf.get_section_by_name(".symtab").iter_symbols():
        if s.name: sym[s.name] = s["st_value"]; size_of[s.name] = s["st_size"]
src_newer = any(os.path.getmtime(os.path.join(HERE, n)) > os.path.getmtime(ELF) for n in os.listdir(HERE) if n.endswith((".ino", ".cpp", ".h")))
def S(name): return sym[name] & ~1

BEGIN, POLL, SET_LED = "_ZN8AcioHost5beginER10SerialUARTP9uart_insthh", "_ZN8AcioHost4pollEv", "_ZN8AcioHost9setTopLedEmhhh"
ACIO, SERIAL2 = S("Acio"), S("Serial2")

class Sim:
    """에뮬레이터 하나 + 가짜 직렬선 + 유닛 모형. 시험마다 새로 만든다 (RAM 이 처음 상태로 돌아간다)"""
    def __init__(self, unit=None):
        uc = self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        for base, size in ((FLASH, FLASH_SZ), (RAM, RAM_SZ), (SCR, SCR_SZ), (UART1, 0x4000)): uc.mem_map(base, size)
        for addr, data in image: uc.mem_write(addr, data)
        uc.mem_write(UART1 + 0x18, struct.pack("<I", 0x90))                    # FR: TXFE | RXFE, BUSY 아님
        uc.mem_write(SERIAL2, struct.pack("<I", sym["_ZTV10SerialUART"] + 8))    # 전역 생성자를 돌리지 않으므로 가상 함수 표만 직접 넣는다
        self.now = 0                         # millis
        self.tx = []                         # (시각, 바이트) — 펌웨어가 내보낸 것
        self.rx = []                         # 펌웨어가 읽을 바이트
        self.brk = []                        # (시각, 켬/끔)
        self.unit = unit
        self.max_insn = 0
        self.stubs = {
            S("millis"): lambda: self.now,
            S("_ZN10SerialUART5setTXEh"): lambda: 1, S("_ZN10SerialUART5setRXEh"): lambda: 1, S("_ZN10SerialUART11setFIFOSizeEj"): lambda: 1,
            S("_ZN10SerialUART5beginEm"): lambda: 0, S("_ZN10SerialUART5beginEmt"): lambda: 0,
            S("_ZN10SerialUART9availableEv"): lambda: len(self.rx),
            S("_ZN10SerialUART4readEv"): lambda: self.rx.pop(0) if self.rx else 0xFFFFFFFF,
            S("_ZN10SerialUART17availableForWriteEv"): lambda: 1,
            S("_ZN10SerialUART5writeEh"): self._write,
            S("uart_set_break"): self._break,
            S("__wrap_memset"): self._memset, S("__wrap_memcpy"): self._memcpy,      # 원래는 부트 ROM 의 함수로 간다
            S("__wrap___aeabi_uidivmod"): self._udivmod,                             # 원래는 SIO 의 하드웨어 나눗셈기 (base-254 인코딩이 쓴다)
        }
        for a in self.stubs: uc.hook_add(UC_HOOK_CODE, self._on_code, begin=a, end=a)
        self.call(BEGIN, ACIO, SERIAL2, UART1, 20, 21)
    def r(self, n): return self.uc.reg_read((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)[n])
    def _write(self):
        b = self.r(1) & 0xFF
        self.tx.append((self.now, b))
        if self.unit: self.rx.extend(self.unit.on_byte(self.now, b))
        return 1
    def _memset(self):
        self.uc.mem_write(self.r(0), bytes([self.r(1) & 0xFF]) * self.r(2)); return self.r(0)
    def _memcpy(self):
        self.uc.mem_write(self.r(0), bytes(self.uc.mem_read(self.r(1), self.r(2)))); return self.r(0)
    def _udivmod(self):
        a, b = self.r(0), self.r(1)
        self.uc.reg_write(UC_ARM_REG_R1, a % b); return a // b
    def _break(self):
        self.brk.append((self.now, self.r(1) & 1))
        if self.unit: self.unit.on_break(self.now, self.r(1) & 1)
        return 0
    def _on_code(self, u, addr, size, _):
        h = self.stubs.get(addr)
        if h is not None:
            u.reg_write(UC_ARM_REG_R0, h() & 0xFFFFFFFF)
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR) | 1)
    def call(self, name, *args):
        uc = self.uc
        for i, a in enumerate(args[:4]): uc.reg_write((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)[i], a & 0xFFFFFFFF)
        sp = STACK - 4 * len(args[4:])
        for i, a in enumerate(args[4:]): uc.mem_write(sp + 4 * i, struct.pack("<I", a & 0xFFFFFFFF))
        uc.reg_write(UC_ARM_REG_SP, sp); uc.reg_write(UC_ARM_REG_LR, RET | 1)
        try: uc.emu_start(S(name) | 1, RET, count=100000)      # poll() 한 번이 10만 명령을 넘으면 블로킹으로 본다
        except UcError as e: raise RuntimeError("%s: %s at pc=%08X" % (name, e, uc.reg_read(UC_ARM_REG_PC)))
        if (uc.reg_read(UC_ARM_REG_PC) & ~1) != RET: raise RuntimeError(name + ": 돌아오지 않음 (블로킹?) t=%d" % self.now)
        return uc.reg_read(UC_ARM_REG_R0)
    def run(self, ms, until=None):
        """1 ms 마다 poll() (실제 루프는 250 µs 마다 — 더 촘촘할 뿐 순서는 같다)"""
        for _ in range(ms):
            self.now += 1
            self.call(POLL, ACIO)
            if until and until(): return True
        return False
    # AcioHost 의 멤버는 들여다보지 않는다. 겉으로 드러나는 것(직렬선에 나간 바이트·브레이크)만 본다

# ---------------------------------------------------------------- 유닛 모형
def frame(addr, cmd, seq, payload):
    body = bytes([addr, cmd >> 8, cmd & 0xFF, seq, len(payload)]) + bytes(payload)
    out = bytearray([0xAA])
    for b in body + bytes([sum(body) & 0xFF]):
        out += bytes([0xFF, ~b & 0xFF]) if b in (0xAA, 0xFF) else bytes([b])
    return bytes(out)

class Unit:
    """게임이 기대하는 대로 움직이는 유닛. need = 에코를 시작하려면 틈 없이 이어 받아야 하는 0xAA 수 (1 이면 하나씩 와도 에코),
    ready_at = 이 시각 전에는 벙어리 (리셋 뒤 부팅 시간), led_type = LED 명령 회신의 cmd 윗바이트, addr_flag = 회신 주소에 세울 비트"""
    def __init__(self, need=1, ready_at=0, led_type=0x01, addr_flag=0x80, echo_requests=False):
        self.need, self.ready_at, self.led_type, self.addr_flag, self.echo_requests = need, ready_at, led_type, addr_flag, echo_requests
        self.run_len, self.last_t, self.synced = 0, -999, False
        self.buf, self.esc, self.in_frame = bytearray(), False, False
        self.frames = []                     # 받은 요청 (시각, addr, cmd, seq, payload)
        self.breaks = 0
    def on_break(self, t, on):
        if on: self.breaks += 1; self.synced = False; self.run_len = 0
    def on_byte(self, t, b):
        if t < self.ready_at: return b""
        out = b""
        if b == 0xAA:
            self.run_len = self.run_len + 1 if t - self.last_t <= 1 else 1      # 같은 묶음 = 1 ms 안에 이어진 것
            self.last_t = t
            if not self.synced and self.run_len >= self.need: self.synced = True
            if self.synced and not self.frames: out = b"\xAA"                   # 동기 단계: 0xAA 에코 (번호 배정을 받은 뒤로는 에코하지 않는다)
            self.buf, self.esc, self.in_frame = bytearray(), False, True
            return out
        self.run_len = 0
        if not self.synced or not self.in_frame: return b""
        if b == 0xFF and not self.esc: self.esc = True; return b""
        if self.esc: b = ~b & 0xFF; self.esc = False
        self.buf.append(b)
        if len(self.buf) >= 5 and len(self.buf) == 5 + self.buf[4] + 1:
            addr, cmd, seq, pl = self.buf[0], self.buf[1] << 8 | self.buf[2], self.buf[3], bytes(self.buf[5:-1])
            ok = (sum(self.buf[:-1]) & 0xFF) == self.buf[-1]
            self.in_frame = False
            if not ok: return b""
            self.frames.append((t, addr, cmd, seq, pl))
            if self.echo_requests: out += frame(addr, cmd, seq, pl)             # 요청을 그대로 되돌리는 선(루프백 성분)
            if addr == 0 and cmd == 0x0001: return out + frame(0, 0x0001, seq, bytes([pl[0] + 1]))
            if addr != 1: return out
            a = 1 | self.addr_flag
            if cmd == 0x0002:
                ver = struct.pack(">I", 0x06000000) + bytes([0, 1, 2, 3]) + b"HDXS" + b"Jan 01 2011".ljust(16, b"\0") + b"12:00:00".ljust(16, b"\0")
                return out + frame(a, cmd, seq, ver)
            if cmd == 0x0003: return out + frame(a, cmd, seq, b"\0")
            if cmd == 0x0112: return out + frame(a, self.led_type << 8 | 0x12, seq, b"\0")
        return out

# ---------------------------------------------------------------- 시험
bad = []
def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + (("  — " + str(detail)) if detail and not ok else ""))
    if not ok: bad.append(name)

def bursts(tx, t_from=0):
    """0xAA 가 같은 ms 에 이어 나간 덩어리들 → [(시각, 개수)]"""
    out = []
    for t, b in tx:
        if t < t_from or b != 0xAA: continue
        if out and out[-1][0] == t: out[-1][1] += 1
        else: out.append([t, 1])
    return out
def led_frames(unit): return [f for f in unit.frames if f[2] == 0x0112]

print("ELF:", os.path.relpath(ELF, HERE))
check("빌드가 소스보다 새것", not src_newer)

print("1. 유닛이 없을 때: 리셋 절차와 동기 묶음 (libacio 0x100095d0 · 0x10009780 · 0x10009960 과 같은 수치)")
s = Sim()
s.run(1999); check("부팅 2 s 전에는 아무것도 보내지 않는다", not s.tx and not s.brk)
s.run(60000)
zeros = [t for t, b in s.tx if b == 0 and t < 2200]
check("0x00 이 525 개", len(zeros) == 525, len(zeros))
check("브레이크 켬 1번 · 끔 1번", [on for _, on in s.brk] == [1, 0], s.brk)
t_on, t_off = s.brk[0][0], s.brk[1][0]
check("브레이크는 0x00 이 다 나간 뒤에 건다", t_on >= zeros[-1])
check("브레이크 길이 1450 ms", t_off - t_on == 1450, t_off - t_on)
bs = bursts(s.tx, t_off)
check("브레이크를 풀고 1200 ms 뒤 첫 0xAA (다음 poll 에 나가므로 +1 ms 까지)", bs[0][0] - t_off in (1200, 1201), bs[0][0] - t_off)
check("브레이크와 첫 묶음 사이에는 아무것도 안 보낸다", not [1 for t, b in s.tx if t_on < t < bs[0][0]])
check("묶음마다 0xAA 가 틈 없이 20 개", all(n == 20 for _, n in bs), sorted(set(n for _, n in bs)))
gaps = sorted(set(b[0] - a[0] for a, b in zip(bs, bs[1:])))
check("묶음 간격 100 ms", gaps == [100], gaps)
span = bs[-1][0] - bs[0][0]
check("동기 시도는 16 s × 3회 = 48 s (리셋은 다시 하지 않는다)", 47800 <= span <= 48000 and len(s.brk) == 2, span)
check("동기 구간에 0xAA 말고는 안 나간다", all(b == 0xAA for t, b in s.tx if t >= bs[0][0]))
n_before = len(s.tx); s.run(5000)
check("실패한 뒤에는 조용하다 (60 s 뒤 재시도)", len(s.tx) == n_before)
s.run(56000)
check("60 s 뒤 처음부터 다시 (0x00 → 브레이크)", len(s.brk) >= 3 and sum(1 for t, b in s.tx[n_before:] if b == 0) == 525)
check("poll() 은 한 번도 블로킹하지 않았다", True)

print("2. 게임 방식에만 답하는 유닛 (0xAA 가 10 개 넘게 이어져야 에코) — rev 5 첫 빌드의 '20 ms 마다 하나씩' 으로는 영영 안 되던 경우")
u = Unit(need=10); s = Sim(u)
s.run(8000)
assign = [f for f in u.frames if f[2] == 0x0001]
check("동기 뒤 번호 배정: 주소 0, cmd 0x0001, payload 00", len(assign) == 1 and assign[0][1] == 0 and assign[0][4] == b"\0", assign)
first_burst = bursts(s.tx, s.brk[1][0])[0][0]
check("첫 묶음에서 바로 동기 → 번호 배정까지 0.2 s 이내", assign and assign[0][0] - first_burst <= 200, assign and assign[0][0] - first_burst)
check("번호 배정 뒤로는 0xAA 묶음을 더 보내지 않는다", not [1 for t, n in bursts(s.tx, assign[0][0] + 1) if n > 1])
order = [(f[1], f[2]) for f in u.frames[:3]]
check("순서: 번호 배정 → 노드 1 GET_VERSION(0x0002) → 노드 1 START_UP(0x0003)", order == [(0, 1), (1, 2), (1, 3)], order)
check("프레임마다 seq 가 1 씩 오른다", [f[3] for f in u.frames[:3]] == [u.frames[0][3] + i for i in range(3)], [f[3] for f in u.frames[:3]])
leds = led_frames(u)
check("기동 뒤 LED 명령(0x0112, 주소 1, 10 B)이 나간다", leds and leds[0][1] == 1 and len(leds[0][4]) == 10, leds[:1])
s.call(SET_LED, ACIO, 1, 255, 0, 0); s.run(200)
check("Top LED 1 · 빨강 최대 → libacio 와 같은 payload 44 68 D0 32 27 D9 F5 23 A6 C1",
      led_frames(u)[-1][4] == bytes.fromhex("4468D03227D9F523A6C1"), led_frames(u)[-1][4].hex())
n = len(led_frames(u)); s.run(5000); k = len(led_frames(u)) - n
check("패턴이 그대로면 1 s 마다 한 번만 다시 보낸다 (회신을 받아 '끊김' 으로 보지 않는다)", 4 <= k <= 6 and len(s.brk) == 2, (k, len(s.brk)))

print("3. 회신 형식이 달라도 (실물에서 본 적 없는 부분)")
for led_type, label in ((0x00, "LED 회신의 cmd 윗바이트가 00"), (0x01, "LED 회신의 cmd 윗바이트가 01")):
    u = Unit(need=10, led_type=led_type); s = Sim(u); s.run(8000); n = len(led_frames(u)); s.run(5000)
    check(label + " → 끊김으로 보지 않는다", n >= 1 and 4 <= len(led_frames(u)) - n <= 6 and len(s.brk) == 2, (n, len(led_frames(u)) - n, len(s.brk)))
u = Unit(need=10, echo_requests=True); s = Sim(u); s.run(8000)
check("우리 요청이 그대로 되돌아오는 선이 섞여도 기동한다 (주소 bit7 없는 프레임은 버림)", len(led_frames(u)) >= 1 and [f[2] for f in u.frames[:3]] == [1, 2, 3])
u = Unit(need=10, addr_flag=0); s = Sim(u); s.run(8000)
check("주소 bit7 이 없는 회신은 응답으로 치지 않는다 (게임과 같은 규칙) → 기동하지 않음", not led_frames(u))

print("4. 리셋 뒤 한참 있다가 깨는 유닛")
u = Unit(need=10, ready_at=2000 + 100 + 1450 + 1200 + 9000); s = Sim(u); s.run(20000)
check("브레이크 뒤 9 s 만에 깨도 첫 회(16 s) 안에 잡는다", len(led_frames(u)) >= 1 and len(s.brk) == 2)
u = Unit(need=10, ready_at=2000 + 100 + 1450 + 1200 + 30000); s = Sim(u); s.run(45000)
check("30 s 만에 깨도 둘째 회에서 잡는다 (리셋 없이)", len(led_frames(u)) >= 1 and len(s.brk) == 2)

print("5. 동기가 아닌 것을 동기로 착각하지 않는다")
class Noise(Unit):                           # 0xAA 를 9 개까지만 돌려주고 다른 바이트를 끼운다
    def on_byte(self, t, b):
        if b != 0xAA: return b""
        self.run_len = self.run_len + 1 if t - self.last_t <= 1 else 1; self.last_t = t
        return b"\xAA" if self.run_len <= 9 else (b"\x55" if self.run_len == 10 else b"")
u = Noise(); s = Sim(u); s.run(20000)
check("0xAA 9 개 + 다른 바이트의 반복으로는 번호 배정으로 넘어가지 않는다", not [1 for t, b in s.tx if b not in (0, 0xAA)])
class Loop(Unit):                            # M10 5↔6 점퍼: 보낸 것이 그대로 돌아온다
    def on_byte(self, t, b): return bytes([b])
    def on_break(self, t, on): pass
u = Loop(); s = Sim(u); s.run(8000)
sent = bytes(b for t, b in s.tx if t > s.brk[1][0])
rest = sent.replace(bytes([0xAA]) * 20, b"")                                             # 동기 묶음을 걷어 낸 나머지
check("5↔6 점퍼(루프백): 동기는 통과하고 번호 배정에서 멈춘다 (노드 0개)", rest[:4] == bytes([0xAA, 0x00, 0x00, 0x01]) and len(rest) == 8, rest.hex(" "))

print("6. 원시 프레임 큐 (레일 mode 1 · 실험용): raw 10 B → base-254 → cmd 0x0112, 회신을 받는 대로 이어 보냄")
def enc254(raw):                             # libacio sub_10019180 과 같은 계산 (큰 정수로)
    n = int.from_bytes(bytes(raw), "big"); out = [0] * 10
    for i in range(10):
        d = n % 254; n //= 254
        out[9 - i] = d + 1 if d >= 0xAA else d
    return bytes(out)
RAW_MODE, RAW_QUEUE = "_ZN8AcioHost10setRawModeEb", "_ZN8AcioHost8rawQueueEPKh"
RAWS = [bytes.fromhex("3FFFFFFFFFFFFF000000"),      # set_pattern 흰색 32칸
        bytes.fromhex("4C0000FF000000000000"),      # set_rgb_mask flag 1 mask 4, 칸 1~8
        bytes.fromhex("4A000000FF0000000000"),      # mask 2, 칸 9~16
        bytes.fromhex("490000FFFFFFFF000000")]      # mask 1, 칸 1~32 (0xFF 가 든 raw — 인코딩 뒤엔 0xAA·0xFF 가 없어야 한다)
u = Unit(need=10); s = Sim(u); s.run(8000)
check("준비: 유닛 기동", len(led_frames(u)) >= 1)
def qraw(sim, raw):
    sim.uc.mem_write(SCR + 0x2000, bytes(raw)); return sim.call(RAW_QUEUE, ACIO, SCR + 0x2000) & 0xFF
check("원시 모드가 아니면 큐에 안 들어간다", qraw(s, RAWS[0]) == 0)
s.call(RAW_MODE, ACIO, 1)
n0 = len(led_frames(u)); s.run(3000)
check("원시 모드에서는 평소 패턴·킵얼라이브가 안 나간다", len(led_frames(u)) == n0, len(led_frames(u)) - n0)
check("큐에 4개 들어간다", [qraw(s, r) for r in RAWS] == [1, 1, 1, 1])
s.run(60)
got = led_frames(u)[n0:]
check("4개가 넣은 순서대로, 인코딩된 payload 로 나갔다", [f[4] for f in got] == [enc254(r) for r in RAWS], [f[4].hex() for f in got])
check("payload 에 0xAA · 0xFF 가 없다", all(b not in (0xAA, 0xFF) for f in got for b in f[4]))
gaps = [b[0] - a[0] for a, b in zip(got, got[1:])]
check("회신을 받는 대로 이어 보낸다 (프레임 간격 5 ms 이하)", gaps and max(gaps) <= 5, gaps)
check("큐는 8개까지", [qraw(s, RAWS[0]) for _ in range(9)] == [1] * 8 + [0])
s.run(200); n1 = len(led_frames(u))
check("8개 다 나감", n1 - n0 == 12, n1 - n0)
s.call(RAW_MODE, ACIO, 0); s.run(100)
check("원시 모드를 끄면 평소 패턴을 바로 다시 보낸다", len(led_frames(u)) > n1)
class Mute(Unit):                            # LED 명령에 회신하지 않는 유닛
    def on_byte(self, t, b):
        out = Unit.on_byte(self, t, b)
        return b"" if (self.mute and self.frames and self.frames[-1][2] == 0x0112 and len(out) > 1) else out
u = Mute(need=10); u.mute = False; s = Sim(u); s.run(8000)
s.call(RAW_MODE, ACIO, 1); u.mute = True
for _ in range(3): qraw(s, RAWS[1])
s.run(100)
fr = [f for f in u.frames if f[4] == enc254(RAWS[1])]
gaps = [b[0] - a[0] for a, b in zip(fr, fr[1:])]
check("회신이 없으면 30 ms 기다렸다가 다음 프레임 (서두르지 않는다)", len(fr) == 3 and min(gaps) >= 30, gaps)

print()
if bad:
    print("실패 %d 건: %s" % (len(bad), ", ".join(bad))); sys.exit(1)
print("전부 통과")
