# -*- coding: utf-8 -*-
"""[router4m: generated from kicad2/gen/router2.py by the patch in kicad4m - do not edit by hand]
간이 격자 A* 자동 배선기 (Freerouting 대체). 시스템 python(numpy + scipy)으로 실행.

  python router2.py <geom.json> <tracks.json> [--grid 0.1] [--skip GND]

- 0.1 mm 격자, 2층(F/B), 8방향 이동 + 비아. 넷클래스별 트랙 폭/비아: main 1.0/0.8-0.4, v12 0.5/0.6-0.3, 나머지 0.2/0.6-0.3
- 간격 0.15 mm (+0.02 여유), 보드 가장자리 0.3 mm. 장애물 = 다른 넷의 패드(둥근 팽창)·트랙·비아.
- 같은 넷의 패드 안쪽 셀은 항상 허용(패드 안에 트랙 중심이 있으면 패드 밖으로 안 나감).
- 넷마다 패드들을 최소신장트리 순서로 잇는다(출발 = 이미 깔린 그 넷의 트랙·패드 전체 → 슈타이너식 합류).
- GND 는 배선하지 않음(양면 존 + fix_gnd2.py).
- 순서: main → v12 → 신호(짧은 것부터). 실패한 연결은 unrouted 로 보고.
"""
import sys, json, math, heapq, time
import numpy as np
from scipy import ndimage

args = sys.argv[1:]
NOINNER = "--noinner" in args
F_ONLY = False
OUTER_ONLY = False      # 11-20 round 4: set per net - power nets never go onto In1 (it would cut the plane and carry amps on thin inner copper)
GEOM, OUTJ = args[0], args[1]
G = float(args[args.index("--grid") + 1]) if "--grid" in args else 0.1
SKIP = {"/GND"}
CLR = 0.15            # DRC 는 실제 형상으로 재니 bbox 근사가 보수적 → 여유 없이
EDGE = 0.3
W = {"main": 1.0, "v12": 0.5, "sig": 0.15, "thin": 0.3}     # thin: sense line of a power net (0.3 mm, power clearance)
STUB_W = 0.15         # 미세 피치 패드 탈출 스텁 폭
VIA = {"main": (0.8, 0.4), "v12": (0.6, 0.3), "sig": (0.6, 0.3), "thin": (0.6, 0.3)}
if "--cw" in sys.argv:          # 11-20: --cw main=0.6 : narrower class width for a last single connection (widen4m grows it back where there is room)
    _k, _v = sys.argv[sys.argv.index("--cw") + 1].split("="); W[_k] = float(_v)
VIA_COST = 25.0          # 셀 단위
VIA_LATTICE = 4          # 비아는 0.8 mm 격자점에만 → 어떤 두 비아도 0.8 ≥ 0.6 + 홀간격 → hole_to_hole 원천 차단
WRONG_DIR = 0.35         # F 층 세로 / B 층 가로 이동 추가 비용 (층별 방향 선호)

d = json.load(open(GEOM))
X0, Y0, BW, BH = d["x0"], d["y0"], d["w"], d["h"]
NX, NY = int(round(BW / G)), int(round(BH / G))
LAY = {"F": 0, "B": 1, "I": 2}; NL = 3     # router4m: In1 is a third routing layer (In2 stays a solid GND plane)
THIN = set("/" + x.lstrip("/") for x in args[args.index("--thin") + 1].split(",")) if "--thin" in args else set()   # sense lines of a power net: signal width for this run
def cls_of(net): return "thin" if net in THIN else d["netclass"].get(net, "sig")
def cells(v): return int(math.ceil(v / G))
def c2mm(ix, iy): return (X0 + (ix + 0.5) * G, Y0 + (iy + 0.5) * G)
def mm2c(x, y): return (int((x - X0) / G), int((y - Y0) / G))

def disk(rf):
    """반지름 rf (셀 단위, 소수 허용) 원판. ceil 로 올리면 0.225→0.3 처럼 0.4 피치 통로가 닫히므로 소수 그대로"""
    rc = int(math.ceil(rf))
    y, x = np.ogrid[-rc:rc + 1, -rc:rc + 1]
    return (x * x + y * y) <= rf * rf + 1e-6

# ---- 카운트 배열: cnt_t[c][L] (트랙 반경 팽창), cnt_v[c][L] (비아 반경 팽창)
cnt_t = {c: [np.zeros((NY, NX), np.int16) for _ in range(NL)] for c in W}
cnt_v = {c: [np.zeros((NY, NX), np.int16) for _ in range(NL)] for c in W}
r_t = {c: (0.3 if c in ("main", "thin") else 0.2 if c == "v12" else CLR) + W[c] / 2 for c in W}     # 11-20: power class keeps 0.3 mm
r_v = {c: (0.3 if c in ("main", "thin") else 0.2 if c == "v12" else CLR) + VIA[c][0] / 2 for c in W}
# 11-20 round 5: an obstacle of a wider-clearance class keeps ITS clearance too (a signal via came 0.18 mm from a power track)
CLC = {"main": 0.3, "thin": 0.3, "v12": 0.2, "sig": CLR}
def exclr(net, c): return max(0.0, CLC.get(d["netclass"].get(net, "sig"), CLR) - CLC[c]) if net else 0.0
disks = {}
def get_disk(r):
    rf = round(r / G, 3); rc = int(math.ceil(rf))
    if rf not in disks: disks[rf] = disk(rf)
    return rc, disks[rf]

def stamp_rect(arr, x0, y0, x1, y1, r, val):
    """사각형 [x0..x1]×[y0..y1] 을 r 만큼 둥글게 팽창해 arr 에 val 더함"""
    rc, dk = get_disk(r)
    ix0, iy0 = mm2c(x0, y0); ix1, iy1 = mm2c(x1, y1)
    ix0 = max(ix0, 0); iy0 = max(iy0, 0); ix1 = min(ix1, NX - 1); iy1 = min(iy1, NY - 1)
    if ix1 < ix0 or iy1 < iy0: return
    wx0, wy0 = max(ix0 - rc, 0), max(iy0 - rc, 0); wx1, wy1 = min(ix1 + rc, NX - 1), min(iy1 + rc, NY - 1)
    m = np.zeros((wy1 - wy0 + 1, wx1 - wx0 + 1), bool)
    m[iy0 - wy0:iy1 - wy0 + 1, ix0 - wx0:ix1 - wx0 + 1] = True
    m = ndimage.binary_dilation(m, structure=dk)
    arr[wy0:wy1 + 1, wx0:wx1 + 1] += m.astype(np.int16) * val

def stamp_path(arr, pts, r, val):
    """셀 좌표 목록(연속 경로)을 r 로 팽창해 더함"""
    rc, dk = get_disk(r)
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    wx0, wy0 = max(min(xs) - rc, 0), max(min(ys) - rc, 0); wx1, wy1 = min(max(xs) + rc, NX - 1), min(max(ys) + rc, NY - 1)
    m = np.zeros((wy1 - wy0 + 1, wx1 - wx0 + 1), bool)
    for x, y in pts: m[y - wy0, x - wx0] = True
    m = ndimage.binary_dilation(m, structure=dk)
    arr[wy0:wy1 + 1, wx0:wx1 + 1] += m.astype(np.int16) * val

# ---- 패드/비아/기존 트랙 → 장애물
pads_by_net = {}
npth = [p for p in d["pads"] if p.get("npth")]
d["pads"] = [p for p in d["pads"] if not p.get("npth")]
for p in d["pads"]:
    if p["net"]: pads_by_net.setdefault(p["net"], []).append(p)

# ---- 미세 피치(≤0.7 mm) SMD 패드 탈출 스텁: 패드 중심에서 풋프린트 바깥쪽으로 곧게 (정확 좌표, 격자 무관).
#      길이는 변의 끝에서 가운데로 갈수록 길게(부채꼴) → 바깥 핀이 꺾어도 안쪽 핀의 직진 통로가 막히지 않는다.
stubs = {}     # (ref,num) -> {"net", "L", "x0","y0" (패드 중심), "x1","y1" (스텁 끝), "cell": (L,ix,iy)}
by_ref = {}
for p in d["pads"]:
    if p["drill"] == 0 and p["num"] and p["net"]: by_ref.setdefault(p["ref"], []).append(p)
for ref, ps in by_ref.items():
    ps = [p for p in ps if min(p["x1"] - p["x0"], p["y1"] - p["y0"]) <= 0.6]   # EP(노출 패드) 제외
    if len(ps) < 6: continue
    pitch = min(math.hypot(a["cx"] - b["cx"], a["cy"] - b["cy"]) for i, a in enumerate(ps) for b in ps[i + 1:])
    if pitch > 0.7: continue
    fcx, fcy = ps[0]["fx"], ps[0]["fy"]
    groups = {}
    for p in ps:
        # 열 방향 = 가장 가까운 이웃 패드 방향, 탈출 = 그 수직, 부호 = 풋프린트 원점에서 바깥쪽
        nb = min((q for q in ps if q is not p), key=lambda q: math.hypot(q["cx"] - p["cx"], q["cy"] - p["cy"]))
        row_x = abs(nb["cx"] - p["cx"]) >= abs(nb["cy"] - p["cy"])
        if row_x: key = ("y", 1 if p["cy"] - fcy > 0 else -1); perp = p["cx"]
        else:     key = ("x", 1 if p["cx"] - fcx > 0 else -1); perp = p["cy"]
        groups.setdefault(key, []).append((perp, p))
    for (axis, sgn), lst in groups.items():
        lst.sort(key=lambda t: t[0]); n = len(lst)
        for i, (_, p) in enumerate(lst):
            rank = min(i, n - 1 - i); length = 0.8 + 0.3 * rank    # 0.3 = 트랙 0.15 + 간격 0.15 (L 턴이 겹치지 않는 최소 계단)
            if axis == "x":
                half = (p["x1"] - p["x0"]) / 2; ex, ey = p["cx"] + sgn * (half + length), p["cy"]
            else:
                half = (p["y1"] - p["y0"]) / 2; ex, ey = p["cx"], p["cy"] + sgn * (half + length)
            L = LAY[p["layers"][0]]
            stubs[(p["ref"], p["num"])] = {"net": p["net"], "L": L, "x0": p["cx"], "y0": p["cy"], "x1": ex, "y1": ey, "cell": (L,) + mm2c(ex, ey),
                                           "axis": axis, "sgn": sgn, "half": half, "length": length}
print("escape stubs:", len(stubs))
def stub_rect(st):
    return (min(st["x0"], st["x1"]) - STUB_W / 2, min(st["y0"], st["y1"]) - STUB_W / 2, max(st["x0"], st["x1"]) + STUB_W / 2, max(st["y0"], st["y1"]) + STUB_W / 2)
def stamp_pad(p, val, nets_cnt_t=cnt_t, nets_cnt_v=cnt_v):
    for c in W:
        for L in p["layers"]:
            stamp_rect(nets_cnt_t[c][LAY[L]], p["x0"], p["y0"], p["x1"], p["y1"], r_t[c] + exclr(p.get("net"), c), val)
            stamp_rect(nets_cnt_v[c][LAY[L]], p["x0"], p["y0"], p["x1"], p["y1"], r_v[c] + exclr(p.get("net"), c), val)
def stamp_via(v, val, ct=cnt_t, cv=cnt_v):
    for c in W:
        for L in range(NL):
            stamp_rect(ct[c][L], v["x"] - v["d"] / 2, v["y"] - v["d"] / 2, v["x"] + v["d"] / 2, v["y"] + v["d"] / 2, r_t[c] + exclr(v.get("net"), c), val)
            stamp_rect(cv[c][L], v["x"] - v["d"] / 2, v["y"] - v["d"] / 2, v["x"] + v["d"] / 2, v["y"] + v["d"] / 2, r_v[c] + exclr(v.get("net"), c), val)
def stamp_track(t, val, ct=cnt_t, cv=cnt_v):
    """트랙(셀 경로 pts, 폭 w, 층 L)"""
    for c in W:
        stamp_path(ct[c][t["L"]], t["pts"], r_t[c] + t["w"] / 2 + exclr(t.get("net"), c), val)
        stamp_path(cv[c][t["L"]], t["pts"], r_v[c] + t["w"] / 2 + exclr(t.get("net"), c), val)

t0 = time.time()
for p in d["pads"]: stamp_pad(p, 1)
for p in npth:
    for c in W:
        for L in range(NL):
            stamp_rect(cnt_t[c][L], p["x0"], p["y0"], p["x1"], p["y1"], 0.25 + W[c] / 2, 100)
            stamp_rect(cnt_v[c][L], p["x0"], p["y0"], p["x1"], p["y1"], 0.25 + VIA[c][0] / 2, 100)
for v in d["vias"]: stamp_via(v, 1)
# ---- router4m: extra obstacles (screw keep-outs, inner-layer tracks under vias)
def _seg_cells0(x1, y1, x2, y2):
    n = max(int(math.hypot(x2 - x1, y2 - y1) / (G / 2)), 1)
    cs = {mm2c(x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n) for i in range(n + 1)}
    return sorted((min(max(ix, 0), NX - 1), min(max(iy, 0), NY - 1)) for ix, iy in cs)
for bk in d.get("block", []):
    pts = _seg_cells0(bk["x1"], bk["y1"], bk["x2"], bk["y2"])
    for c in W:
        if bk["kind"] == "v":
            for L in range(NL): stamp_path(cnt_v[c][L], pts, bk["r"] + VIA[c][0] / 2, 100)
        else:
            stamp_path(cnt_t[c][LAY[bk["kind"][1]]], pts, bk["r"] + W[c] / 2, 100)
def seg_cells(x1, y1, x2, y2):
    """mm 선분 → 격자 셀 목록 (G/2 간격 샘플)"""
    n = max(int(math.hypot(x2 - x1, y2 - y1) / (G / 2)), 1)
    cs = {mm2c(x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n) for i in range(n + 1)}
    return sorted((min(max(ix, 0), NX - 1), min(max(iy, 0), NY - 1)) for ix, iy in cs)
trk_blk = [np.zeros((NY, NX), np.int16) for _ in range(NL)]   # 기존 트랙(넷 무관) 이 차지한 셀 (+간격) — 스텁 검증용
for t in d.get("tracks", []):   # 보드에 이미 있는 트랙(--only 재배선·GND 탈출 때) 도 장애물
    L = LAY[t["layer"]]; pts = seg_cells(t["x1"], t["y1"], t["x2"], t["y2"])
    for c in W:
        stamp_path(cnt_t[c][L], pts, r_t[c] + t["w"] / 2 + exclr(t.get("net"), c), 1); stamp_path(cnt_v[c][L], pts, r_v[c] + t["w"] / 2 + exclr(t.get("net"), c), 1)
    stamp_path(trk_blk[L], pts, CLR + t["w"] / 2 + STUB_W / 2, 1)
if d.get("tracks"):
    def stub_blocked(st):
        x0, y0, x1, y1 = stub_rect(st); ix0, iy0 = mm2c(x0, y0); ix1, iy1 = mm2c(x1, y1)
        ix0, iy0 = max(ix0, 0), max(iy0, 0); ix1, iy1 = min(ix1, NX - 1), min(iy1, NY - 1)
        if ix1 < ix0 or iy1 < iy0: return True
        # 같은 넷 트랙은 무시 못 하므로(trk_blk 는 넷 무관) 보수적으로: 셀 중 하나라도 다른 트랙 영역이면 막힘
        return bool(trk_blk[st["L"]][iy0:iy1 + 1, ix0:ix1 + 1].any())
    flipped = dropped = 0
    for key, st in list(stubs.items()):
        if not stub_blocked(st): continue
        sgn = -st["sgn"]; ex, ey = (st["x0"] + sgn * (st["half"] + st["length"]), st["y0"]) if st["axis"] == "x" else (st["x0"], st["y0"] + sgn * (st["half"] + st["length"]))
        st2 = dict(st, x1=ex, y1=ey, sgn=sgn, cell=(st["L"],) + mm2c(ex, ey))
        if not stub_blocked(st2): stubs[key] = st2; flipped += 1
        else: del stubs[key]; dropped += 1
    print("stubs vs existing tracks: flipped", flipped, "dropped", dropped)
for st in stubs.values():
    x0, y0, x1, y1 = stub_rect(st)
    for c in W:
        stamp_rect(cnt_t[c][st["L"]], x0, y0, x1, y1, r_t[c], 1); stamp_rect(cnt_v[c][st["L"]], x0, y0, x1, y1, r_v[c], 1)
# 보드 가장자리
for c in W:
    e = cells(EDGE + W[c] / 2)
    for L in range(NL):
        a = cnt_t[c][L]; a[:e, :] += 100; a[-e:, :] += 100; a[:, :e] += 100; a[:, -e:] += 100
    e = cells(EDGE + VIA[c][0] / 2)
    for L in range(NL):
        a = cnt_v[c][L]; a[:e, :] += 100; a[-e:, :] += 100; a[:, :e] += 100; a[:, -e:] += 100
print("obstacles stamped %.1fs" % (time.time() - t0))

# ---- 넷별 라우팅 대상
routed = {}           # net -> {"tracks": [{L, w, pts}], "vias": [...]}
def pad_cells(p, c):
    """패드 내부 셀 (트랙 중심이 들어갈 수 있는 곳). 작은 패드는 중심 셀만"""
    st = stubs.get((p["ref"], p["num"]))
    if st: return {st["cell"]}
    # 패드 안쪽 내접원 (둥근 THT 패드의 bbox 모서리엔 동박이 없으므로 원으로 제한)
    rad = min(p["x1"] - p["x0"], p["y1"] - p["y0"]) / 2 - min(W[c] / 2, 0.08)
    cx, cy = mm2c(p["cx"], p["cy"]); rc = max(int(rad / G), 0)
    out = set()
    for L in p["layers"]:
        for iy in range(cy - rc, cy + rc + 1):
            for ix in range(cx - rc, cx + rc + 1):
                if 0 <= ix < NX and 0 <= iy < NY and (ix - cx) ** 2 + (iy - cy) ** 2 <= rc * rc: out.add((LAY[L], ix, iy))
    return out

jobs = []
for net, ps in pads_by_net.items():
    if net in SKIP or len(ps) < 2: continue
    c = cls_of(net)
    # MST (Prim)
    n = len(ps); inT = [0]; rest = list(range(1, n)); edges = []
    while rest:
        best = None
        for i in inT:
            for j in rest:
                dd = abs(ps[i]["cx"] - ps[j]["cx"]) + abs(ps[i]["cy"] - ps[j]["cy"])
                if best is None or dd < best[0]: best = (dd, i, j)
        edges.append(best); inT.append(best[2]); rest.remove(best[2])
    total = sum(e[0] for e in edges)
    jobs.append((c, total, net, ps, edges))   # Prim 순서 유지 (길이순 정렬하면 트리 밖 패드에서 출발해 빈 경로가 됨)
order = {"main": 0, "v12": 2, "sig": 3, "thin": 3}
def job_key(j):
    c, total, net, ps, edges = j
    fine = len(ps) <= 8 and any((p["ref"], p["num"]) in stubs for p in ps)   # +3V3 처럼 큰 넷은 뒤로 (먼저 깔면 보드를 가로질러 막음)
    return (0 if c == "main" else (1 if fine else order[c]), total)
SEED = int(args[args.index("--seed") + 1]) if "--seed" in args else 0
if SEED:
    import random
    rng = random.Random(SEED)
    jobs.sort(key=lambda j: (job_key(j)[0], job_key(j)[1] * rng.uniform(0.4, 1.6)))   # 같은 우선순위 안에서 순서를 흔듦 (best-of-N)
else:
    jobs.sort(key=job_key)
FULLSET = set(d.get("full", []))
jobs = [j for j in jobs if j[2] in FULLSET]
print("full nets to route:", len(jobs))

NB8 = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]

def astar(allowed, via_ok, sources, targets, tcx, tcy, box, via_cost=VIA_COST):
    """allowed[L] 2D bool (전체 보드), via_ok 2D bool. sources/targets: set of (L,ix,iy). box=(x0,y0,x1,y1) 셀 범위"""
    bx0, by0, bx1, by1 = box
    WB, HB = bx1 - bx0 + 1, by1 - by0 + 1
    al = [allowed[q][by0:by1 + 1, bx0:bx1 + 1].ravel() for q in range(NL)]
    vo = via_ok[by0:by1 + 1, bx0:bx1 + 1].ravel()
    tgt = np.zeros(NL * HB * WB, bool)
    for (L, ix, iy) in targets:
        if bx0 <= ix <= bx1 and by0 <= iy <= by1: tgt[L * HB * WB + (iy - by0) * WB + (ix - bx0)] = True
    if not tgt.any(): return None
    N = HB * WB
    gs = np.full(NL * N, np.inf, np.float32); par = np.full(NL * N, -1, np.int32)
    heap = []
    tx, ty = tcx - bx0, tcy - by0
    def h(ix, iy):
        dx, dy = abs(ix - tx), abs(iy - ty); return (max(dx, dy) + 0.4142 * min(dx, dy)) * 1.0
    for (L, ix, iy) in sources:
        if bx0 <= ix <= bx1 and by0 <= iy <= by1:
            i = L * N + (iy - by0) * WB + (ix - bx0); gs[i] = 0; par[i] = -2
            heapq.heappush(heap, (h(ix - bx0, iy - by0), i))
    while heap:
        f, i = heapq.heappop(heap)
        gi = gs[i]
        if f - h((i % N) % WB, (i % N) // WB) > gi + 1e-6: continue   # stale
        if tgt[i]:
            path = []
            while i >= 0: path.append(i); i = par[i]
            path.reverse()
            return [(p // N, bx0 + (p % N) % WB, by0 + (p % N) // WB) for p in path]
        L = i // N; k = i - L * N; iy, ix = divmod(k, WB)
        a = al[L]
        for dx, dy, cst in NB8:
            nx, ny = ix + dx, iy + dy
            if nx < 0 or ny < 0 or nx >= WB or ny >= HB: continue
            j = ny * WB + nx
            if not a[j]: continue
            if dx and dy and not (a[iy * WB + nx] and a[ny * WB + ix]): continue
            c = cst
            if (L == 0 and dy and not dx) or (L == 1 and dx and not dy): c += WRONG_DIR
            if dx and dy: c += WRONG_DIR * 0.5
            if F_ONLY and L == 1: continue      # LED lines: no track on the back
            if L == 2:
                if NOINNER or OUTER_ONLY or F_ONLY: continue             # --noinner: outer layers only (In1 stays a whole +3V3 plane)
                c += 0.6 * cst            # inner layer costs more: used only where the outer layers are full
            ng = gi + c; jj = L * N + j
            if ng < gs[jj]:
                gs[jj] = ng; par[jj] = i; heapq.heappush(heap, (ng + h(nx, ny), jj))
        # 비아 (격자점에서만)
        if vo[k] and (ix + bx0) % VIA_LATTICE == 0 and (iy + by0) % VIA_LATTICE == 0:
            if all(al[q][k] for q in range(NL)):
                for L2 in range(NL):
                    if L2 == L or ((NOINNER or OUTER_ONLY or F_ONLY) and L2 == 2) or (F_ONLY and L2 == 1): continue
                    jj = L2 * N + k
                    ng = gi + via_cost
                    if ng < gs[jj]:
                        gs[jj] = ng; par[jj] = i; heapq.heappush(heap, (ng + h(ix, iy), jj))
    return None

def own_arrays(net, c):
    ot = [np.zeros((NY, NX), np.int16) for _ in range(NL)]; ov = [np.zeros((NY, NX), np.int16) for _ in range(NL)]
    one_t = {c: ot}; one_v = {c: ov}
    Wsave = dict(W)
    for p in pads_by_net.get(net, []):
        for L in p["layers"]:
            stamp_rect(ot[LAY[L]], p["x0"], p["y0"], p["x1"], p["y1"], r_t[c], 1)
            if p["drill"] == 0: stamp_rect(ov[LAY[L]], p["x0"], p["y0"], p["x1"], p["y1"], r_v[c], 1)
    for t in d.get("tracks", []):
        if t["net"] == net:
            pts = seg_cells(t["x1"], t["y1"], t["x2"], t["y2"])
            stamp_path(ot[LAY[t["layer"]]], pts, r_t[c] + t["w"] / 2, 1); stamp_path(ov[LAY[t["layer"]]], pts, r_v[c] + t["w"] / 2, 1)
    for v in d["vias"]:
        if v["net"] == net:
            for L in range(NL):   # 같은 넷 비아: 트랙은 붙어도 되지만 비아끼리는 홀 간격 → ov 에는 안 넣음
                stamp_rect(ot[L], v["x"] - v["d"] / 2, v["y"] - v["d"] / 2, v["x"] + v["d"] / 2, v["y"] + v["d"] / 2, r_t[c], 1)
    for st in stubs.values():
        if st["net"] == net:
            x0, y0, x1, y1 = stub_rect(st)
            stamp_rect(ot[st["L"]], x0, y0, x1, y1, r_t[c], 1); stamp_rect(ov[st["L"]], x0, y0, x1, y1, r_v[c], 1)
    for t in routed.get(net, {}).get("tracks", []):
        stamp_path(ot[t["L"]], t["pts"], r_t[c] + t["w"] / 2, 1); stamp_path(ov[t["L"]], t["pts"], r_v[c] + t["w"] / 2, 1)
    for v in routed.get(net, {}).get("vias", []):
        for L in range(NL):
            stamp_rect(ot[L], v["x"] - v["d"] / 2, v["y"] - v["d"] / 2, v["x"] + v["d"] / 2, v["y"] + v["d"] / 2, r_t[c], 1)
    return ot, ov

def path_to_segments(path):
    """(L,ix,iy) 경로 → 트랙(층별 폴리라인 셀 목록)과 비아 위치"""
    tracks = []; vias = []; cur = [(path[0][1], path[0][2])]
    for a, b in zip(path, path[1:]):
        if a[0] != b[0]:
            vias.append((a[1], a[2]))
            if len(cur) > 1: tracks.append((a[0], cur))
            cur = [(b[1], b[2])]
        else:
            cur.append((b[1], b[2]))
    if len(cur) > 1: tracks.append((path[-1][0], cur))
    return tracks, vias

if "--diag" in args:
    ref, num = args[args.index("--diag") + 1].split(".")
    p = next(q for q in d["pads"] if q["ref"] == ref and q["num"] == num); net = p["net"]; c = cls_of(net)
    ot, ov = own_arrays(net, c)
    allowed = [(cnt_t[c][L] - ot[L]) <= 0 for L in range(NL)]
    via_ok = sum((cnt_v[c][q] - ov[q]) for q in range(NL)) <= 0
    st = stubs.get((ref, num)); print("pad", p, "stub", st)
    cx, cy = mm2c(p["cx"], p["cy"]); R = 40
    for L in range(NL):
        print("layer", "FBI"[L], "(. allowed, # blocked, S stub end, P pad center, v via ok)")
        for iy in range(cy - R, cy + R + 1):
            row = ""
            for ix in range(cx - R, cx + R + 1):
                ch = "." if allowed[L][iy, ix] else "#"
                if ch == "." and via_ok[iy, ix]: ch = "v"
                if st and (L, ix, iy) == st["cell"]: ch = "S"
                if (ix, iy) == (cx, cy): ch = "P"
                row += ch
            print(row)
    sys.exit(0)

unrouted = []; nfail = 0; ndone = 0
t0 = time.time()
for (c, total, net, ps, edges) in jobs:
    w = W[c]; vd, vdr = VIA[c]
    ot, ov = own_arrays(net, c)
    connected = set()
    for (dd, i, j) in edges:
        pa, pb = ps[i], ps[j]
        allowed = [(cnt_t[c][L] - ot[L]) <= 0 for L in range(NL)]
        # 같은 넷 패드 내부는 무조건 허용
        for p in ps:
            for (L, ix, iy) in pad_cells(p, c): allowed[L][iy, ix] = True
        via_ok = sum((cnt_v[c][q] - ov[q]) for q in range(NL)) <= 0
        sources = set()
        for q in [pa] + [ps[k] for k in connected]: sources |= pad_cells(q, c)
        for t in routed.get(net, {}).get("tracks", []):
            for (ix, iy) in t["pts"]: sources.add((t["L"], ix, iy))
        for (L, ix, iy) in sources: allowed[L][iy, ix] = True
        targets = pad_cells(pb, c)
        tcx, tcy = mm2c(pb["cx"], pb["cy"])
        acx, acy = mm2c(pa["cx"], pa["cy"])
        path = None
        for margin in (int(15 / G), None):
            if margin is None: box = (0, 0, NX - 1, NY - 1)
            else:
                xs = [acx, tcx] + [ix for (_, ix, _) in sources]; ys = [acy, tcy] + [iy for (_, _, iy) in sources]
                box = (max(min(xs) - margin, 0), max(min(ys) - margin, 0), min(max(xs) + margin, NX - 1), min(max(ys) + margin, NY - 1))
            vc = VIA_COST
            for attempt in range(5):   # 같은 경로 안의 비아 둘이 홀 간격(0.25) 안쪽이면 비아 비용 올려 다시, 끝내 안 되면 실패 처리
                path = astar(allowed, via_ok, sources, targets, tcx, tcy, box, vc)
                if not path: break
                vs_ = [(ix, iy) for (L0, ix, iy), (L1, _, _) in zip(path, path[1:]) if L0 != L1]
                if all(math.hypot(a[0] - b[0], a[1] - b[1]) * G >= vd + 0.26 for i, a in enumerate(vs_) for b in vs_[i + 1:]): break
                vc *= 4; path = None
            if path: break
        if not path:
            nfail += 1; unrouted.append((net, pa["ref"] + "." + pa["num"], pb["ref"] + "." + pb["num"]))
            print(f"  FAIL {net} {pa['ref']}.{pa['num']} -> {pb['ref']}.{pb['num']}")
            connected.add(j); continue
        trs, vs = path_to_segments(path)
        if "--only" in args: print("  edge", pa["ref"], pa["num"], "->", pb["ref"], pb["num"], "path", len(path), "src", len(sources), "tgt", len(targets), "trs", [(L, len(p)) for L, p in trs], "vias", vs)
        R = routed.setdefault(net, {"tracks": [], "vias": []})
        for (L, pts) in trs:
            t = {"L": L, "w": w, "pts": pts}; R["tracks"].append(t); stamp_track(t, 1)
            stamp_path(ot[L], pts, r_t[c] + w / 2, 1); stamp_path(ov[L], pts, r_v[c] + w / 2, 1)
        for (ix, iy) in vs:
            x, y = c2mm(ix, iy); v = {"net": net, "x": x, "y": y, "d": vd, "drill": vdr}; R["vias"].append(v); stamp_via(v, 1)
            for L in range(NL):
                stamp_rect(ot[L], x - vd / 2, y - vd / 2, x + vd / 2, y + vd / 2, r_t[c], 1)
        connected.add(i); connected.add(j); ndone += 1
    print(f"{net:14s} {c:4s} edges {len(edges)} done, elapsed {time.time()-t0:.0f}s", flush=True)

# ---- router4m: partial jobs - join every separated component of a net to its base (comp 0)
padidx = {(p["ref"] + "." + p["num"]): p for p in d["pads"]}
order = {"main": 0, "v12": 1, "sig": 2, "thin": 2}
SEEDP = int(args[args.index("--pseed") + 1]) if "--pseed" in args else 0
import random as _rnd
_r = _rnd.Random(SEEDP)
def _stublen(n):      # fine-pitch pins: the ones with the longest escape stub (the inner pins of a row) go first, or the outer ones wall them in
    return max([st["length"] for (k, st) in stubs.items() if st["net"] == n] + [0.0])
FIRST = json.load(open(args[args.index("--first") + 1])) if "--first" in args else []     # nets that failed in earlier rounds go first (latest failures at the very front)
_fi = {n: i for i, n in enumerate(FIRST)}
netlist = sorted(d.get("partial", {}), key=lambda n: (order[cls_of(n)], _fi.get(n, 10 ** 6), -_stublen(n), len(d["partial"][n]), (_r.random() if SEEDP else 0), n))
ONLY = set("/" + x.lstrip("/") for x in args[args.index("--only") + 1].split(",")) if "--only" in args else None
for net in netlist:
    if ONLY is not None and net not in ONLY: continue
    jl = d["partial"][net]
    c = cls_of(net); w = W[c]; vd, vdr = VIA[c]
    OUTER_ONLY = c in ("main", "thin")
    F_ONLY = net in ["/LB%d" % _k for _k in range(8)]      # 11-20 round 5: LED lines on the front only
    ot, ov = own_arrays(net, c)
    ps = pads_by_net.get(net, []); joined = {0}
    tcells = {}
    for t in d.get("tracks", []):
        if t["net"] == net:
            for (ix, iy) in seg_cells(t["x1"], t["y1"], t["x2"], t["y2"]): tcells.setdefault(t.get("comp", 0), set()).add((LAY[t["layer"]], ix, iy))
    for v in d["vias"]:
        if v["net"] == net:
            ix, iy = mm2c(v["x"], v["y"]); tcells.setdefault(v.get("comp", 0), set()).update({(q, ix, iy) for q in range(NL)})
    base_has = any(p.get("comp", 0) == 0 for p in ps) or bool(tcells.get(0))
    for jn, job in enumerate(jl):
        pb = padidx.get(job["pad"])
        if pb is None: print("  partial: no pad", job["pad"]); continue
        if not base_has and jn == 0:
            joined.add(job["comp"]); base_has = True; continue        # a net without any base: the first component becomes the base
        allowed = [(cnt_t[c][L] - ot[L]) <= 0 for L in range(NL)]
        for p in ps:
            for (L, ix, iy) in pad_cells(p, c): allowed[L][iy, ix] = True
        via_ok = sum((cnt_v[c][q] - ov[q]) for q in range(NL)) <= 0
        sources = set()
        for k in joined: sources |= tcells.get(k, set())
        for p in ps:
            if p.get("comp", 0) in joined: sources |= pad_cells(p, c)
        for t in routed.get(net, {}).get("tracks", []):
            for (ix, iy) in t["pts"]: sources.add((t["L"], ix, iy))
        targets = set()
        for p in ps:
            if p.get("comp", 0) == job["comp"]: targets |= pad_cells(p, c)
        targets |= tcells.get(job["comp"], set())
        if not sources or not targets: print("  partial: nothing to join", net, job["pad"]); unrouted.append((net, job["pad"], "-")); continue
        for (L, ix, iy) in sources | targets: allowed[L][iy, ix] = True
        tcx, tcy = mm2c(pb["cx"], pb["cy"])
        path = astar(allowed, via_ok, sources, targets, tcx, tcy, (0, 0, NX - 1, NY - 1))
        if not path:
            nfail += 1; unrouted.append((net, "base", job["pad"])); print(f"  FAIL {net} -> {job['pad']}"); continue
        trs, vs = path_to_segments(path)
        R = routed.setdefault(net, {"tracks": [], "vias": []})
        for (L, pts) in trs:
            t = {"L": L, "w": w, "pts": pts}; R["tracks"].append(t); stamp_track(t, 1)
            stamp_path(ot[L], pts, r_t[c] + w / 2, 1); stamp_path(ov[L], pts, r_v[c] + w / 2, 1)
        for (ix, iy) in vs:
            x, y = c2mm(ix, iy); v = {"net": net, "x": x, "y": y, "d": vd, "drill": vdr}; R["vias"].append(v); stamp_via(v, 1)
            for L in range(NL): stamp_rect(ot[L], x - vd / 2, y - vd / 2, x + vd / 2, y + vd / 2, r_t[c], 1)
        joined.add(job["comp"]); ndone += 1
    print(f"{net:14s} {c:4s} joins {len(jl)}", flush=True)

# ---- GND SMD 패드 비아 탈출: 윗면 존이 못 닿는 패드를 위해 패드 → (비아) → B 층 짧은 경로. 실패하면 존에 맡김
gnd_ok = gnd_fail = 0
GND = "/GND"
GND_PADS = set(args[args.index("--gnd-pads") + 1].split(",")) if "--gnd-pads" in args else None
GND_SPOTS = json.load(open(args[args.index("--gnd-spots") + 1])) if "--gnd-spots" in args else None   # "REF.NUM,..." 만 탈출 (fix_gnd3 가 못 붙인 조각의 패드)
run_gnd = False   # router4m: GND pads are left to the pours   # --only 모드에선 요청한 패드만
if run_gnd:
    c = "sig"; w = W[c]; vd, vdr = VIA[c]
    ot, ov = own_arrays(GND, c)
    for p in pads_by_net[GND]:
        if p["drill"] != 0 or "B" in p["layers"]: continue
        if GND_PADS is not None and (p["ref"] + "." + p["num"]) not in GND_PADS: continue
        allowed = [(cnt_t[c][L] - ot[L]) <= 0 for L in range(NL)]
        for (L, ix, iy) in pad_cells(p, c): allowed[L][iy, ix] = True
        via_ok = sum((cnt_v[c][q] - ov[q]) for q in range(NL)) <= 0
        cx, cy = mm2c(p["cx"], p["cy"]); m = int(1.5 / G)
        box = (max(cx - m, 0), max(cy - m, 0), min(cx + m, NX - 1), min(cy + m, NY - 1))
        key = p["ref"] + "." + p["num"]; spot_via = {}
        if GND_SPOTS and key in GND_SPOTS:   # fix_gnd3 가 준 후보 지점으로: F 트랙 → (비아) → 메인 GND
            targets = set(); xs = [cx]; ys = [cy]
            for sx, sy, needs_via in GND_SPOTS[key]:
                ix, iy = mm2c(sx, sy)
                if not (0 <= ix < NX and 0 <= iy < NY) or not allowed[0][iy, ix]: continue
                if needs_via and not via_ok[iy, ix]: continue
                targets.add((0, ix, iy)); spot_via[(ix, iy)] = needs_via; xs.append(ix); ys.append(iy)
            m2 = int(1.0 / G); box = (max(min(xs) - m2, 0), max(min(ys) - m2, 0), min(max(xs) + m2, NX - 1), min(max(ys) + m2, NY - 1))
            allowed_f_only = [allowed[0], np.zeros_like(allowed[1])]   # F 층만 (B 로 내려가면 다른 넷 트랙 사이라 의미 없음)
            path = astar(allowed_f_only, via_ok, pad_cells(p, c), targets, cx, cy, box) if targets else None
        else:
            targets = {(1, ix, iy) for iy in range(box[1], box[3] + 1) for ix in range(box[0], box[2] + 1)
                       if allowed[1][iy, ix] and via_ok[iy, ix] and ix % VIA_LATTICE == 0 and iy % VIA_LATTICE == 0}
            path = astar(allowed, via_ok, pad_cells(p, c), targets, cx, cy, box) if targets else None
        if not path: gnd_fail += 1; print("  GND escape FAIL", key); continue
        trs, vs = path_to_segments(path)
        if spot_via and spot_via.get((path[-1][1], path[-1][2])): vs = list(vs) + [(path[-1][1], path[-1][2])]   # 끝점에 비아 → B 메인 GND
        R = routed.setdefault(GND, {"tracks": [], "vias": []})
        for (L, pts) in trs:
            t = {"L": L, "w": w, "pts": pts}; R["tracks"].append(t); stamp_track(t, 1)
            stamp_path(ot[L], pts, r_t[c] + w / 2, 1); stamp_path(ov[L], pts, r_v[c] + w / 2, 1)
        for (ix, iy) in vs:
            x, y = c2mm(ix, iy); v = {"net": GND, "x": x, "y": y, "d": vd, "drill": vdr}; R["vias"].append(v); stamp_via(v, 1)
            for L in range(NL): stamp_rect(ot[L], x - vd / 2, y - vd / 2, x + vd / 2, y + vd / 2, r_t[c], 1)
        gnd_ok += 1
print("GND pad via escapes:", gnd_ok, "failed", gnd_fail)

# ---- 출력: 셀 경로 → 직선 구간 병합
out = {"tracks": [], "vias": []}
for net, R in routed.items():
    for t in R["tracks"]:
        pts = t["pts"]; L = "FBI"[t["L"]]
        segs = []; s = pts[0]; prev = pts[0]; dirn = None
        for p in pts[1:]:
            dn = (p[0] - prev[0], p[1] - prev[1])
            if dirn is not None and dn != dirn:
                segs.append((s, prev)); s = prev
            dirn = dn; prev = p
        segs.append((s, prev))
        for a, b in segs:
            x1, y1 = c2mm(*a); x2, y2 = c2mm(*b)
            out["tracks"].append({"net": net, "layer": L, "w": t["w"], "x1": round(x1, 3), "y1": round(y1, 3), "x2": round(x2, 3), "y2": round(y2, 3)})
    out["vias"] += [{"net": v["net"], "x": round(v["x"], 3), "y": round(v["y"], 3), "d": v["d"], "drill": v["drill"]} for v in R["vias"]]
# 스텁 (정확 좌표) + 스텁 끝 ↔ 격자 셀 연결 조각 (라우팅된 트랙이 그 셀에 닿은 경우만)
used = set()
for net, R in routed.items():
    for t in R["tracks"]:
        for pt in t["pts"]: used.add((t["L"],) + tuple(pt))
nstub = 0
for st in stubs.values():
    L = "FBI"[st["L"]]
    if st["cell"] in used:   # 안 쓰인 스텁(미배선·다른 경로)은 내지 않음 → dangling 방지
        out["tracks"].append({"net": st["net"], "layer": L, "w": STUB_W, "x1": round(st["x0"], 3), "y1": round(st["y0"], 3), "x2": round(st["x1"], 3), "y2": round(st["y1"], 3)})
        cx, cy = c2mm(st["cell"][1], st["cell"][2])
        if abs(cx - st["x1"]) > 1e-6 or abs(cy - st["y1"]) > 1e-6:
            out["tracks"].append({"net": st["net"], "layer": L, "w": STUB_W, "x1": round(st["x1"], 3), "y1": round(st["y1"], 3), "x2": round(cx, 3), "y2": round(cy, 3)})
        nstub += 1
print("stubs used:", nstub, "of", len(stubs))
out["unrouted"] = unrouted
json.dump(out, open(OUTJ, "w"))
print(f"routed {ndone} connections, failed {nfail}; tracks {len(out['tracks'])} vias {len(out['vias'])}; {time.time()-t0:.0f}s")
