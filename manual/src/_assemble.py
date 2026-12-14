# -*- coding: utf-8 -*-
"""index_kor.html / index_eng.html = _head.html + _body.html (placeholders filled) + tail;  with --pdf also the two PDFs.

run:  python -I -X utf8 docs/manual4/_assemble.py [--pdf]

_body.html is one template for both languages.  Text written in the template itself is a pair  ⟪Korean¦English⟫ ;
everything else is taken from a source, never typed:
  {{MD:<sec>:<i>[:opts]}}        block i of section <sec> of the text manual (mdsrc.py lists them). opts: chk num note cmd
  {{MDI:<sec>:<i>:<k>}}          item k of a list block, inline        {{MDC:<sec>:<i>:<row>:<col>}}  one table cell, inline
  {{MDT:<sec>}}  {{MDP:<sec>:<i>}} title of a section;  a paragraph block inline
  {{INV:<sec>:<i>:<icons>}}      parts table as tiles (icon ids, comma separated, one per row)
  {{TOOLS:<sec>:<i>:<icons>}}    tools table as icon tiles
  {{PIN:<name>}}                 pin table from the board models (kicad4m/gen/model4m.py, kicad4e/gen/model4e.py),
                                 every pin compared with the pad nets of the board files (board_*.json)
                                 name: M3 M4 M6 M7 M9 M10 M11 PKL PKR 12V LEDBUS SWBUS BTN STRIP TERMS
  {{CAB:<name>}}                 cable drawing (M3 ... M11: cabinet plug <- Dupont pins <-> XH, 1:1;  PK, 12V, BUS)
  {{OV:<picture>:<set>}}         board top view with marks at pad / courtyard coordinates (place measured by render.py)
  {{IMG:<picture>|<alt>|<max height>}}   line drawing
  {{UI:ledcfg}}                  sketch of the settings page, column heads read from firmware/html/ledbus-config.html
  {{PG:<sheet id>}} {{TOC}}      page number of a sheet, contents list
  <div class="n">#</div>         step number (1, 2, 3 ... in order)      <span class="pg"></span>   page number
Check dump: _tables_check.txt (see check_tables.py for the comparison with the text manual).
"""
import html, io, json, os, re, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import HERE, PUBLIC, MD, PDF, GEN, EDGE
import mdsrc
for _g in GEN:
    sys.path.insert(0, _g)
import model4m as mm                      # noqa: E402   main pcb model
import model4e as me                      # noqa: E402   extend pcb model
from PIL import Image                     # noqa: E402

rd = lambda n: io.open(os.path.join(HERE, n), encoding="utf-8").read()
BJ = {n: json.load(open(os.path.join(HERE, "board_%s.json" % n), encoding="utf-8")) for n in ("main", "ext")}
FP = {n: {f["ref"]: f for f in BJ[n]["fps"]} for n in BJ}
CROP = json.load(open(os.path.join(HERE, "img", "_crop.json")))
PARTS = {"main": {p.ref: p for p in mm.build()}, "ext": {p.ref: p for p in me.build()}}
LANG = "kor"
T = lambda ko, en: ko if LANG == "kor" else en
check = []

# ------------------------------------------------------------------ words for nets (as the text manual writes them)
REF = {"M3": "J_M3", "M4": "J_M4", "M6": "J_M6", "M7": "J_M7", "M9": "J_M9", "M10": "J_M10", "M11": "J_M11", "PKL": "J_PKL1", "PKR": "J_PKR1"}
# cabinet wire colours (reference): from the tables of the earlier manual and the text manual, pin 1 first
COLOR = {"M3": ["초", "파", "보라", "회", "흰", "초", "파", "보라", "회", "검", "검", "—"],
         "M4": ["노", "—", "초", "파", "보라", "회", "흰", "초", "파", "보라", "회"],
         "M6": ["보라", "회", "초", "검", "검"], "M7": ["노", "흰"], "M9": ["노", "—", "보라", "초", "파", "—", "—", "—", "—"],
         "M11": ["파", "노", "노"], "M10": ["빨", "빨", "검", "검", "파", "초", "검"]}
CHEX = {"초": "#2ca02c", "파": "#1f77b4", "보라": "#9467bd", "회": "#8a8a8a", "흰": "#ffffff", "검": "#111111", "노": "#e8b800", "빨": "#d62728"}
CNAME = {"초": ("초록", "green"), "파": ("파랑", "blue"), "보라": ("보라", "purple"), "회": ("회색", "grey"), "흰": ("흰색", "white"),
         "검": ("검정", "black"), "노": ("노랑", "yellow"), "빨": ("빨강", "red")}


def mean(net, conn=""):
    """signal name of a net, in the words of the text manual"""
    if net is None: return T("(비어 있음)", "(not connected)")
    m = re.fullmatch(r"SW(\d)", net)
    if m: return T("버튼 %s", "button %s") % m.group(1)
    m = re.fullmatch(r"LAMP(\d)", net)
    if m: return T("램프 %s −", "lamp %s −") % m.group(1)
    m = re.fullmatch(r"WOOFER_([RGB])", net)
    if m: return T("우퍼 %s −", "woofer %s −") % m.group(1)
    if net == "+12V_CAB":
        return {"M4": T("+12 V (램프 공통)", "+12 V (lamp common)"), "M11": T("+12 V (상시)", "+12 V (always on)")}.get(conn, "+12 V")
    d = {"GND": ("GND", "GND"), "TEST": ("TEST", "TEST"), "SERVICE": ("SERVICE", "SERVICE"), "COIN_SW": ("코인 스위치", "coin switch"),
         "COUNTER": ("카운터 −", "counter −"), "+5V_M10": ("+5 V", "+5 V"), "UNIT_TXD": ("유닛 TXD (유닛 → 기판)", "unit TXD (unit → board)"),
         "UNIT_RXD": ("유닛 RXD (기판 → 유닛)", "unit RXD (board → unit)"), "BLOCKER": ("블로커 채널 출력 (−)", "blocker channel output (−)"),
         "JOYL": ("팝군 스위치 (눌리면 GND)", "pop-kun switch (GND when pressed)"), "JOYR": ("팝군 스위치 (눌리면 GND)", "pop-kun switch (GND when pressed)"),
         "+12V_OUT": ("+12 V", "+12 V")}
    return T(*d[net])


def pcb_net(board, ref, pin):
    p = [q["net"].lstrip("/") for q in FP[board][ref]["pads"] if q["n"] == str(pin)]
    return p[0] if p else "?"


def same(model, pcb):
    return (model is None and (pcb == "" or pcb.startswith("unconnected"))) or (model is not None and model == pcb)


def pad(board, ref, n):
    p = [p for p in FP[board][ref]["pads"] if p["n"] == str(n)][0]
    return p["x"], p["y"]


def cls(net):
    return "nc" if net is None else "gnd" if net == "GND" else "pwr" if net.startswith("+") else ""


def tbl(head, rows, extra=""):
    h = ['<div class="tblwrap"><table class="tbl %s"><thead><tr>' % extra] + ["<th>%s</th>" % c for c in head] + ["</tr></thead><tbody>"]
    for c, r in rows:
        h.append('<tr class="%s">' % c + "".join("<td%s>%s</td>" % (' class="p"' if i == 0 else "", v) for i, v in enumerate(r)) + "</tr>")
    return "".join(h) + "</tbody></table></div>"


def colour_cell(c):
    if c in CHEX:
        return '<span class="sw" style="background:%s"></span>%s' % (CHEX[c], T(*CNAME[c]))
    return '<span style="color:#9a9a9a">—</span>'


# ------------------------------------------------------------------ pin tables
def pin_cabinet(name):
    nets = mm.CONN_MAP[name]; ref = REF[name]; cols = COLOR.get(name)
    assert PARTS["main"][ref].pins == {str(i + 1): n for i, n in enumerate(nets)}, name
    check.append("\n%s  (%s, %d pins)   model = model4m.CONN_MAP, pcb = pads of the public board file" % (ref, name, len(nets)))
    rows = []
    for i, net in enumerate(nets, 1):
        pcb = pcb_net("main", ref, i); ok = same(net, pcb)
        r = [str(i), html.escape(mean(net, name)), "<code>%s</code>" % html.escape(net or "—")]
        if cols: r.append(colour_cell(cols[i - 1]))
        rows.append((cls(net), r))
        check.append("  %2d  %-10s pcb=%-22s %-3s %s%s" % (i, net or "-", pcb, cols[i - 1] if cols else "", mean(net, name), "" if ok else "   <-- MISMATCH"))
    head = [T("핀", "Pin"), T("신호", "Signal"), T("넷", "Net")] + ([T("캐비닛 선 색 (참고)", "Cabinet wire colour (reference)")] if cols else [])
    return tbl(head, rows)


def silk_near(board, x, y, texts, r=6.0):
    best = None
    for t in BJ[board]["silk"]:
        if t["side"] == "F" and t["t"] in texts:
            d = abs(t["x"] - x) + abs(t["y"] - y)
            if abs(t["y"] - y) < 1.0 or abs(t["x"] - x) < 1.0:
                if d < r and (best is None or d < best[0]): best = (d, t["t"])
    return best[1] if best else "?"


def pin_12v():
    p = PARTS["main"]["J_12V1"].pins; ys = [pad("main", "J_12V1", i)[1] for i in range(1, 7)]
    check.append("\nJ_12V1  (12V OUT, 6 positions)   silk = the + / - text beside each position on the board")
    rows = []
    for i in range(1, 7):
        net = p[str(i)]; pcb = pcb_net("main", "J_12V1", i); x, y = pad("main", "J_12V1", i)
        mark = silk_near("main", x, y, ("+", "-"), 12.0).replace("-", "−")
        where = ""
        if y == max(ys): where = T(" (맨 아래, M11 쪽)", " (bottom, toward M11)")
        if y == min(ys): where = T(" (맨 위, M10 쪽)", " (top, toward M10)")
        ok = same(net, pcb) and mark == ("+" if net.startswith("+") else "−")
        rows.append((cls(net), ["%d<small style=\"white-space:nowrap\">%s</small>" % (i, where), mean(net), "<code>%s</code>" % net, "<b>%s</b>" % mark, str(i)]))
        check.append("  %d  %-9s pcb=%-9s silk=%s  y=%.2f%s" % (i, net, pcb, mark, y, "" if ok else "   <-- MISMATCH"))
    return tbl([T("단자", "Position"), T("신호", "Signal"), T("넷", "Net"), T("실크", "Silkscreen"), T("YL 피그테일(YLR) 선", "YL pigtail (YLR) wire")], rows)


def bus_name(n):
    m = re.fullmatch(r"(?:LBR|DI)(\d)", n)
    return "D" + m.group(1) if m else {"+24V_BUS": "+24 V", "+24V_IN": "+24 V", "LB_EN": "EN"}.get(n, n)


def pin_ledbus():
    a = PARTS["main"]["J_LEDBUS1"].pins; b = PARTS["ext"]["J_BUS1"].pins
    check.append("\nJ_LEDBUS1 (main, Extend-LED)  <->  J_BUS1 (extend, LED BUS), 20 pins, 1:1")
    cell = {}
    for i in range(1, 21):
        na, nb = a[str(i)], b[str(i)]; pa, pb = pcb_net("main", "J_LEDBUS1", i), pcb_net("ext", "J_BUS1", i)
        ok = same(na, pa) and same(nb, pb) and bus_name(na) == bus_name(nb)
        cell[i] = (bus_name(na), cls(na))
        check.append("  %2d  %-6s main=%-9s pcb=%-9s extend=%-8s pcb=%-8s%s" % (i, bus_name(na), na, pa, nb, pb, "" if ok else "   <-- MISMATCH"))
    h = ['<div class="tblwrap"><table class="tbl"><thead><tr>'] + ["<th>%s</th>" % c for c in (T("핀", "Pin"), T("신호", "Signal")) * 2] + ["</tr></thead><tbody>"]
    for i in range(1, 21, 2):
        h.append("<tr>" + "".join('<td class="p">%d</td><td class="%s">%s</td>' % (k, "", ("<b>%s</b>" if cell[k][1] == "pwr" else "%s") % cell[k][0]) for k in (i, i + 1)) + "</tr>")
    return "".join(h) + "</tbody></table></div>"


def pin_swbus():
    a = PARTS["main"]["J_SWBUS1"].pins; b = PARTS["ext"]["J_SWOUT1"].pins
    check.append("\nJ_SWBUS1 (main, Extend-Key)  <->  J_SWOUT1 (extend, SW BUS), 12 pins, 1:1")
    rows = []
    for i in range(1, 13):
        na, nb = a[str(i)], b[str(i)]; pa, pb = pcb_net("main", "J_SWBUS1", i), pcb_net("ext", "J_SWOUT1", i)
        ok = same(na, pa) and same(nb, pb) and na == nb
        nm = {"JOYL": T("팝군 L", "pop-kun L"), "JOYR": T("팝군 R", "pop-kun R")}.get(na) or mean(na)
        rows.append((cls(na), [str(i), nm, "<code>%s</code>" % na]))
        check.append("  %2d  main=%-5s pcb=%-5s extend=%-5s pcb=%-5s%s" % (i, na, pa, nb, pb, "" if ok else "   <-- MISMATCH"))
    return tbl([T("핀", "Pin"), T("신호", "Signal"), T("넷", "Net")], rows)


def pin_btn():
    word = {"GND": T("GND (스위치 공통)", "GND (switch common)"), "SW": T("스위치", "switch"), "+12V_BTN": T("+12 V (LED 공통)", "+12 V (LED common)"),
            "R": "LED R", "G": "LED G", "B": "LED B"}
    check.append("\nJ_B1 .. J_B9 (extend, B1 .. B9), JST PH 6 pins")
    rows = []
    for i in range(1, 7):
        kinds = set()
        for k in range(1, 10):
            net = PARTS["ext"]["J_B%d" % k].pins[str(i)]; pcb = pcb_net("ext", "J_B%d" % k, i)
            kind = re.sub(r"^B%d_" % k, "", net); kind = "SW" if kind == "SW%d" % k else kind
            kinds.add(kind)
            if not same(net, pcb): check.append("  J_B%d pin %d model=%s pcb=%s   <-- MISMATCH" % (k, i, net, pcb))
        assert len(kinds) == 1, kinds
        kind = kinds.pop()
        rows.append(("gnd" if kind == "GND" else "pwr" if kind.startswith("+") else "", [str(i), word[kind],
                     "<code>%s</code>" % {"SW": "SWn", "R": "Bn_R", "G": "Bn_G", "B": "Bn_B"}.get(kind, kind)]))
        check.append("  %d  %-9s (the same on all nine, n = button number)" % (i, kind))
    return tbl([T("핀", "Pin"), T("신호", "Signal"), T("넷 (n = 버튼 번호)", "Net (n = button number)")], rows)


SILK_HOLE = ("+12V", "DI", "BI", "GND", "SW")


def pin_strip():
    """hole order of the push-in terminals: the 6-position ones (D1, D2) and the 4-position ones (D3 .. D7)"""
    word = {"+12V": T("띠의 +", "strip +"), "DI": T("띠의 데이터 입력", "strip data in"),
            "BI": T("띠의 백업 데이터 입력 (WS2815). 기판에서 GND 에 묶여 있음. 3선 띠는 비워 둠", "strip backup data in (WS2815). Tied to GND on the board. Leave empty for 3-wire strips"),
            "GND": T("띠의 GND", "strip GND"), "SW": T("(D1 · D2 만) 팝군 스위치 2선", "(D1 and D2 only) the two wires of the pop-kun switch")}
    check.append("\nstrip terminals (extend): hole = pad number, silk = text beside the hole on the board")
    seq = {}
    for ch, (ref, nm, rail) in sorted(me.TERM.items()):
        pins = PARTS["ext"][ref].pins; s = []
        for i in range(1, len(pins) + 1):
            net = pins[str(i)]; pcb = pcb_net("ext", ref, i); x, y = pad("ext", ref, i)
            sk = silk_near("ext", x, y, SILK_HOLE, 14.0)
            want = "+12V" if net.startswith("+12V") else "DI" if net.startswith("DO") else "SW" if i >= 5 else "BI" if i == 3 else "GND"
            ok = same(net, pcb) and sk == want
            s.append((sk, net))
            check.append("  D%d %-7s hole %d  model=%-9s pcb=%-9s silk=%-4s%s" % (ch, ref, i, net, pcb, sk, "" if ok else "   <-- MISMATCH"))
        seq[ch] = s
    assert all([a for a, _ in seq[c]] == ["+12V", "DI", "BI", "GND"] for c in (3, 4, 5, 6, 7)) and all([a for a, _ in seq[c]] == ["+12V", "DI", "BI", "GND", "SW", "SW"] for c in (1, 2))
    rows = []
    for i, (sk, net) in enumerate(seq[1], 1):
        n = {"+12V": "+12V_…", "DI": "DOn"}.get(sk, "JOYL / JOYR" if net.startswith("JOY") else net)
        rows.append(("pwr" if sk == "+12V" else "", [str(i), "<b>%s</b>" % sk, word[sk] if not (sk == "SW" and i == 6) else word[sk], "<code>%s</code>" % n]))
    return tbl([T("구멍", "Hole"), T("실크", "Silkscreen"), T("연결", "Connect"), T("넷", "Net")], rows)


def hole1_side(ref):
    xs = [p["x"] for p in FP["ext"][ref]["pads"] if p["n"]]; ys = [p["y"] for p in FP["ext"][ref]["pads"] if p["n"]]
    x, y = pad("ext", ref, 1)
    if max(ys) - min(ys) > max(xs) - min(xs):
        return T("위", "top") if y == min(ys) else T("아래", "bottom")
    return T("왼쪽", "left") if x == min(xs) else T("오른쪽", "right")


def pin_terms():
    """D1 .. D7: silkscreen name and rail from the extend model, default LED count and use from the text manual (section 9.5)"""
    md = SEC["9.5"][0]["rows"]
    check.append("\nstrip terminals D1 .. D7: rail from model4e.TERM, name from the board silkscreen, hole 1 side from the pad coordinates")
    rows = []
    for ch, (ref, nm, rail) in sorted(me.TERM.items()):
        r = md[ch]; name = "D%d %s" % (ch, nm)
        on_silk = any(t["t"] == name for t in BJ["ext"]["silk"])
        feed = pcb_net("ext", ref, 1)
        ok = r[0] == "D%d" % ch and r[1] == name and r[3] == rail and on_silk
        rows.append(("", ["D%d" % ch, "<b>%s</b>" % name, mdsrc.inline(r[2], LANG), rail, r[4], hole1_side(ref)]))
        check.append("  D%d  %-9s rail %s  pad 1 net %-9s hole 1 at %-6s text manual: %s%s" % (ch, name, rail, feed, hole1_side(ref), " | ".join(r), "" if ok else "   <-- MISMATCH"))
    return tbl([mdsrc.inline(c, LANG) for c in md[0]] + [T("1번 구멍 (+12V)", "Hole 1 (+12V)")], rows)


# ------------------------------------------------------------------ cable drawings
def svg_open(w, h, label):
    return ['<svg class="wire" viewBox="0 0 %d %d" role="img" aria-label="%s">' % (w, h, html.escape(label))]


def cable_svg(name):
    nets = mm.CONN_MAP[name]; n = len(nets); cols = COLOR.get(name, ["검"] * n)
    rowh = 16; top = 34; H = top + n * rowh + 30; W = 380
    o = svg_open(W, H, T("%s 케이블: 왼쪽 듀폰 수 핀 (캐비닛 플러그 구멍에 꽂음), 오른쪽 XH %d핀, 같은 번호끼리 1:1", "%s cable: Dupont male pins on the left (into the holes of the cabinet plug), XH %d-pin on the right, 1:1 by number") % (name, n))
    o.append('<g fill="#fff" stroke="#1b1b1b" stroke-width="1.8" stroke-linejoin="round">')
    o.append('<rect x="20" y="%d" width="46" height="%d"/><rect x="14" y="%d" width="6" height="%d"/>' % (top - 6, n * rowh + 12, top + 4, max(n * rowh - 8, 6)))
    o.append('<rect x="312" y="%d" width="40" height="%d"/>' % (top - 6, n * rowh + 12))
    o.append('</g><g stroke="#1b1b1b" stroke-width="1.6" fill="none">')
    for i in range(n):
        y = top + 6 + i * rowh
        if nets[i] is None and cols[i] == "—":
            continue
        o.append('<path d="M66 %d C150 %d 230 %d 312 %d"/>' % (y, y, y, y))
    o.append('</g>')
    for i in range(n):
        y = top + 6 + i * rowh
        o.append('<text x="43" y="%d" text-anchor="middle" class="m">%d</text>' % (y + 4, i + 1))
        o.append('<text x="332" y="%d" text-anchor="middle" class="m">%d</text>' % (y + 4, i + 1))
        if cols[i] in CHEX:
            o.append('<rect x="74" y="%.1f" width="11" height="9" fill="%s" stroke="#1b1b1b" stroke-width="1"/>' % (y - 4.5, CHEX[cols[i]]))
        o.append('<text x="190" y="%.1f" text-anchor="middle" class="m" style="font-size:9.5px">%s</text>' % (y - 2.5, html.escape(nets[i] or "—")))
    o.append('<text x="43" y="%d" text-anchor="middle" class="s">%s</text>' % (top - 12, T("캐비닛 플러그 %s", "cabinet plug %s") % name))
    o.append('<text x="332" y="%d" text-anchor="middle" class="s">XH %dP</text>' % (top - 12, n))
    o.append('<text x="20" y="%d" class="s">%s</text>' % (H - 8, T("듀폰 수 핀 → 플러그 앞면 구멍", "Dupont male pins → front holes of the plug")))
    o.append('<text x="352" y="%d" text-anchor="end" class="s">main pcb %s</text>' % (H - 8, name))
    return "".join(o) + "</svg>"


def pk_svg():
    o = svg_open(380, 120, T("팝군 스위치의 두 선이 XH 2핀 플러그로 main pcb 의 PKL 또는 PKR 에 바로 꽂힘", "the two wires of a pop-kun switch go straight to PKL or PKR on the main pcb through an XH 2-pin plug"))
    nets = mm.CONN_MAP["PKL"]
    o.append('<g fill="#fff" stroke="#1b1b1b" stroke-width="1.8" stroke-linejoin="round"><rect x="300" y="34" width="46" height="44"/><rect x="20" y="30" width="70" height="52" rx="26"/></g>')
    o.append('<g stroke="#1b1b1b" stroke-width="1.6" fill="none"><path d="M90 46 C170 46 220 46 300 46"/><path d="M90 66 C170 66 220 66 300 66"/></g>')
    for i, y in ((0, 46), (1, 66)):
        o.append('<text x="323" y="%d" text-anchor="middle" class="m">%d</text>' % (y + 4, i + 1))
        o.append('<text x="195" y="%d" text-anchor="middle" class="m" style="font-size:9.5px">%s</text>' % (y - 3, T("JOYL / JOYR", "JOYL / JOYR") if i == 0 else nets[1]))
    o.append('<text x="55" y="60" text-anchor="middle" class="s">%s</text>' % T("팝군", "pop-kun"))
    o.append('<text x="323" y="24" text-anchor="middle" class="s">XH 2P</text>')
    o.append('<text x="346" y="100" text-anchor="end" class="s">main pcb PKL / PKR</text>')
    return "".join(o) + "</svg>"


def v12_svg():
    p = PARTS["main"]["J_12V1"].pins
    o = svg_open(380, 170, T("12V OUT: YL 피그테일 1, 2, 3번 선은 단자 1, 2, 3 (+12 V), 4, 5, 6번 선은 단자 4, 5, 6 (GND)", "12V OUT: pigtail wires 1, 2, 3 to positions 1, 2, 3 (+12 V), wires 4, 5, 6 to positions 4, 5, 6 (GND)"))
    o.append('<g fill="#fff" stroke="#1b1b1b" stroke-width="1.8" stroke-linejoin="round"><rect x="16" y="30" width="62" height="110"/><rect x="302" y="24" width="56" height="122" fill="#e6e6e6"/></g>')
    o.append('<g fill="none" stroke="#1b1b1b" stroke-width="1.8">')
    for i in range(6):          # terminal drawn as on the board: position 1 at the bottom
        y0 = 44 + i * 17; y1 = 135 - i * 20
        o.append('<path d="M78 %d C190 %d 200 %d 302 %d"%s/>' % (y0, y0, y1, y1, "" if p[str(i + 1)].startswith("+") else ' stroke-dasharray="6 3"'))
    o.append('</g><g font-family="IBM Plex Mono" font-size="11">')
    for i in range(6):
        o.append('<text x="42" y="%d">%d</text>' % (48 + i * 17, i + 1))
        o.append('<text x="318" y="%d">%d %s</text>' % (139 - i * 20, i + 1, "+" if p[str(i + 1)].startswith("+") else "−"))
    o.append('</g><text x="16" y="18" class="s">%s</text><text x="358" y="164" text-anchor="end" class="s">main pcb 12V OUT</text>' % T("YL 피그테일 (YLR)", "YL pigtail (YLR)"))
    o.append('<text x="100" y="160" class="s">%s</text>' % T("실선 +12 V · 점선 GND", "solid +12 V · dashed GND"))
    return "".join(o) + "</svg>"


def bus_svg():
    o = svg_open(700, 150, T("main pcb 의 Extend-LED 와 extend pcb 의 LED BUS 를 20핀 케이블로, Extend-Key 와 SW BUS 를 12핀 케이블로 잇는다", "a 20-pin cable joins Extend-LED on the main pcb to LED BUS on the extend pcb, a 12-pin cable joins Extend-Key to SW BUS"))
    o.append('<g fill="#fff" stroke="#1b1b1b" stroke-width="1.8" stroke-linejoin="round"><rect x="10" y="14" width="200" height="122" fill="#f1f1f1"/><rect x="490" y="14" width="200" height="122" fill="#f1f1f1"/>')
    o.append('<rect x="120" y="34" width="90" height="30"/><rect x="120" y="88" width="90" height="30"/><rect x="490" y="34" width="90" height="30"/><rect x="490" y="88" width="90" height="30"/></g>')
    o.append('<g fill="none" stroke="#1b1b1b"><path d="M210 49H490" stroke-width="7"/><path d="M210 49H490" stroke="#fff" stroke-width="3.6"/><path d="M210 103H490" stroke-width="5"/><path d="M210 103H490" stroke="#fff" stroke-width="2"/></g>')
    o.append('<text x="18" y="30" class="h" style="font-weight:700">main pcb</text><text x="682" y="30" text-anchor="end" style="font-weight:700">extend pcb</text>')
    o.append('<text x="165" y="53" text-anchor="middle" class="m">Extend-LED</text><text x="165" y="107" text-anchor="middle" class="m">Extend-Key</text>')
    o.append('<text x="535" y="53" text-anchor="middle" class="m">LED BUS</text><text x="535" y="107" text-anchor="middle" class="m">SW BUS</text>')
    c = SEC["9.1"][0]["rows"]
    o.append('<text x="350" y="40" text-anchor="middle" class="s">%s</text><text x="350" y="66" text-anchor="middle" class="s">%s</text>' % (html.escape(c[1][2]), html.escape(c[1][3])))
    o.append('<text x="350" y="94" text-anchor="middle" class="s">%s</text><text x="350" y="120" text-anchor="middle" class="s">%s</text>' % (html.escape(c[2][2]), html.escape(re.sub(r"\s*\(.*\)$", "", c[2][3]))))
    o.append('<text x="222" y="80" class="s">1</text><text x="478" y="80" text-anchor="end" class="s">1</text><text x="350" y="80" text-anchor="middle" class="s">1 : 1</text>')
    return "".join(o) + "</svg>"


# ------------------------------------------------------------------ marks over a board top view
def fp_mid(board, ref):
    b = FP[board][ref]["crt"]
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def silk_xy(board, text):
    t = [t for t in BJ[board]["silk"] if t["t"] == text and t["side"] == "F"]
    assert len(t) == 1, text
    return t[0]["x"], t[0]["y"]


def ov(img, which):
    """Top view (b_top = main, e_top = extend): the frame box of the bare board outline was measured by render.py with the
    same camera (_cal_*), so a KiCad coordinate (x right, y down) maps straight onto the picture."""
    board = "main" if img == "b_top" else "ext"
    c = CROP[img]; k = CROP["_cal_main" if board == "main" else "_cal_ext"]
    e = BJ[board]["edge"]; bw = e[2] - e[0]
    s = (k[2] - k[0] - 24) / bw
    assert abs(s - (k[3] - k[1] - 24) / (e[3] - e[1])) < 0.02 * s, "calibration is not square"
    W, H = c[2] - c[0], c[3] - c[1]
    P = lambda x, y: (100 * (k[0] + 12 + (x - e[0]) * s - c[0]) / W, 100 * (k[1] + 12 + (y - e[1]) * s - c[1]) / H)
    im = Image.open(os.path.join(HERE, "img", img + ".png"))
    alt = T("%s pcb 앞면 (커넥터 면), 위에서 본 모습", "%s pcb, front (connector side), seen from above") % ("main" if board == "main" else "extend")
    out = ['<div class="ov"><img src="img/%s.png" alt="%s" width="%d" height="%d">' % (img, alt, im.width, im.height)]

    def mk(x, y, t, c=""):
        a, b = P(x, y)
        out.append('<span class="mk %s" style="left:%.2f%%;top:%.2f%%">%s</span>' % (c, a, b, t))

    def dot(x, y):
        a, b = P(x, y)
        out.append('<span class="dot" style="left:%.2f%%;top:%.2f%%"></span>' % (a, b))

    if which == "names":            # the name of every connector, on the connector itself
        if board == "main":
            for ref, t in (("J_M3", "M3"), ("J_M4", "M4"), ("J_M9", "M9"), ("J_M6", "M6"), ("J_M10", "M10"), ("J_12V1", "12V OUT"), ("J_M11", "M11"),
                           ("J_PKL1", "PKL"), ("J_PKR1", "PKR"), ("J_LEDBUS1", "Extend-LED"), ("J_SWBUS1", "Extend-Key"), ("J_M7", "M7"),
                           ("J_DCIN1", "24V IN"), ("J_PWR24", "24V"), ("SW_MODE1", "UPD · HID · KBD")):
                x, y = fp_mid(board, ref); mk(x, y, t, "t")
            x, y = fp_mid(board, "D_RGB1"); mk(x + 7, y, T("상태 LED", "status LED"), "t w")
            x, y = fp_mid(board, "J_USB1"); mk(x + 7, y, T("USB-C (뒷면)", "USB-C (on the back)"), "t w")
            x, y = pad("main", "H1", 1) if FP["main"].get("H1") and FP["main"]["H1"]["pads"] else silk_xy("main", "FG"); mk(x + 1.5, y - 5.5, "FG", "t w")
            for tp in ("TP 12V", "TP 5V"):
                x, y = silk_xy("main", tp); mk(x, y + 3.2, tp, "t w")
        else:
            for i in range(1, 10):
                x, y = fp_mid(board, "J_B%d" % i); mk(x, y, "B%d" % i, "t")
            for ch, (ref, nm, rail) in sorted(me.TERM.items()):
                x, y = fp_mid(board, ref); mk(x + (9 if x < 20 else -9 if x > 120 else 0), y - (0 if ch < 7 else 9), "D%d %s" % (ch, nm), "t")
            for ref, t in (("J_BUS1", "LED BUS"), ("J_SWOUT1", "SW BUS")):
                x, y = fp_mid(board, ref); mk(x, y, t, "t")
            for ref, t in (("D_PA1", "12V A"), ("D_PB1", "12V B")):
                x, y = fp_mid(board, ref); mk(x, y - 4, t, "t w")
    elif which == "pin1":           # pin 1 of every header
        refs = [r for r in FP[board] if r.startswith("J_") and r not in ("J_USB1", "J_DCIN1")]
        for r in sorted(refs):
            x, y = pad(board, r, 1); dot(x, y)
            cx, cy = fp_mid(board, r)
            dx, dy = (0, 4.5) if cy < 20 else (0, -4.5) if cy > 80 else (-5, 0) if cx > 100 else (5, 0)
            if board == "main" and r == "J_PWR24": dx, dy = 0, -6.5
            if board == "main" and r == "J_M11": dx, dy = 3.9, 0                      # clear of the mark of M7
            if board == "ext" and r in [v[0] for v in me.TERM.values()]:              # outward, over the terminal body: the hole names on the silkscreen stay readable
                dx, dy = (0, 5) if cy > 80 else (5, 0) if cx > 100 else (-5, 0)
            mk(x + dx, y + dy, "1")
    elif which in ("probes", "power"):
        pts = {"A": ("J_PWR24", 1), "B": ("J_PWR24", 2), "C": ("J_12V1", 1), "D": ("J_12V1", 4), "E": ("J_LEDBUS1", 1), "H": ("J_M10", 1), "I": ("J_M10", 3)}
        off = {"A": (-4.5, -4.5), "B": (4.5, -4.5), "C": (-7, 0), "D": (-7, 0), "E": (0, -6.5), "F": (0, -4), "G": (0, -4), "H": (-6, 0), "I": (-6, 0)}
        for t in ("ABCDEFGHI" if which == "probes" else "CDHI"):
            if t in pts: x, y = pad("main", *pts[t])
            else: x, y = pad("main", "TP2" if t == "F" else "TP1", 1)
            dot(x, y); mk(x + off[t][0], y + off[t][1], t)
    else:
        raise SystemExit("unknown mark set " + which)
    out.append('</div>')
    return "".join(out)


OVCHECK = []


def ov_dump():
    """what each lettered mark points at (pad, net): written to the check file"""
    for t, (ref, n) in (("A", ("J_PWR24", 1)), ("B", ("J_PWR24", 2)), ("C", ("J_12V1", 1)), ("D", ("J_12V1", 4)), ("E", ("J_LEDBUS1", 1)),
                        ("F", ("TP2", 1)), ("G", ("TP1", 1)), ("H", ("J_M10", 1)), ("I", ("J_M10", 3))):
        x, y = pad("main", ref, n)
        OVCHECK.append("  %s = %s pad %s  net %-10s (%.2f, %.2f)  model: %s %s" % (t, ref, n, pcb_net("main", ref, n), x, y, PARTS["main"][ref].value, PARTS["main"][ref].pins[str(n)]))


def img_tag(arg):
    name, alt, mh = (arg.split("|") + ["", ""])[:3]
    p = os.path.join(HERE, "img", name + ".png")
    if not os.path.exists(p):
        raise SystemExit("picture missing: " + p)
    im = Image.open(p)
    st = ' style="max-height:%spx"' % mh if mh else ""
    return '<img src="img/%s.png" alt="%s" width="%d" height="%d"%s>' % (name, html.escape(alt), im.width, im.height, st)


# ------------------------------------------------------------------ tiles from the text manual's tables
def inv(sec, i, icons):
    rows = SEC[sec][int(i)]["rows"][1:]; ic = icons.split(",")
    assert len(ic) == len(rows), (sec, len(rows))
    o = []
    for r, k in zip(rows, ic):
        q = mdsrc.inline(r[1], LANG)
        o.append('<div><div class="pic"><svg><use href="#%s"/></svg></div><div class="c%s">%s</div><div class="l"><b>%s</b>%s</div></div>'
                 % (k, " s" if len(r[1]) > 5 else "", q if r[1] not in ("—", "") else "", mdsrc.inline(r[0], LANG), (" — " + mdsrc.inline(r[2], LANG)) if r[2] else ""))
    return "".join(o)


def tools(sec, i, icons):
    rows = SEC[sec][int(i)]["rows"][1:]; ic = icons.split(",")
    assert len(ic) == len(rows), (sec, len(rows))
    return "".join('<div><svg><use href="#%s"/></svg>%s<br><small>%s</small></div>' % (k, mdsrc.inline(r[0], LANG), mdsrc.inline(r[1], LANG)) for r, k in zip(rows, ic))


def ui_ledcfg():
    """sketch of the settings page: group and column heads and the button texts are read from the page itself"""
    src = io.open(os.path.join(PUBLIC, "firmware", "html", "ledbus-config.html"), encoding="utf-8").read()
    grp = re.findall(r'<th[^>]*class="grp[^"]*"[^>]*>([^<]*)</th>', src)
    span = [int(x or 1) for x in re.findall(r'<th(?: colspan="(\d)")? class="grp', src)]
    cols = re.findall(r'<th(?: class="(?:hid|kbd)")?>([^<]*)</th>', src); first = re.search(r'<th rowspan="2">([^<]*)</th>', src).group(1)
    btn = re.findall(r'<button[^>]*>([^<]*)</button>', src)
    assert grp == ["Strip", "HID mode (game)", "Keyboard mode"] and span == [5, 1, 2] and len(cols) == 8, (grp, span, cols)
    md = SEC["9.5"][0]["rows"][1:]
    names = ["Top LED (top unit)"] + ["%s" % r[1] for r in md]; counts = ["32"] + [r[4] for r in md]
    xs = [8, 124, 178, 238, 310, 378, 420, 516, 624, 700]; y0 = 62; rh = 17
    o = ['<svg class="ui" viewBox="0 0 708 %d" role="img" aria-label="%s">' % (y0 + 34 + rh * 8 + 40, T("LED 띠 설정 페이지의 모습: 띠마다 한 줄, 칸은 띠 / HID 모드 / 키보드 모드 세 묶음", "the LED strip settings page: one row per strip, columns in three groups: strip, HID mode, keyboard mode"))]
    o.append('<rect x="1" y="1" width="706" height="%d" rx="4" fill="#fff" stroke="#1b1b1b" stroke-width="1.6"/>' % (y0 + 32 + rh * 8 + 38))
    o.append('<text x="10" y="20" class="h" style="font-size:13px">LED strip settings</text>')
    bx = 10
    for b in btn[:2]:
        w = 8 + 6.2 * len(b); o.append('<rect x="%d" y="28" width="%.0f" height="18" rx="3" fill="%s" stroke="#1b1b1b"/><text x="%.0f" y="41" text-anchor="middle">%s</text>' % (bx, w, "#e6e6e6" if b == btn[0] else "#fff", bx + w / 2, b)); bx += w + 8
    gx = [(xs[1], xs[6]), (xs[6], xs[7]), (xs[7], xs[9])]
    for (a, b), g, f in zip(gx, grp, ("#f1f1f1", "#dcdcdc", "#c8c8c8")):
        o.append('<rect x="%d" y="%d" width="%d" height="16" fill="%s" stroke="#1b1b1b"/><text x="%.0f" y="%d" text-anchor="middle" class="h" style="font-size:10px">%s</text>' % (a, y0, b - a, f, (a + b) / 2, y0 + 12, g))
    o.append('<rect x="%d" y="%d" width="%d" height="32" fill="#f1f1f1" stroke="#1b1b1b"/><text x="%d" y="%d" class="h">%s</text>' % (xs[0], y0, xs[1] - xs[0], xs[0] + 6, y0 + 20, first))
    for i, cname in enumerate(cols):
        a, b = xs[1 + i], xs[2 + i]
        o.append('<rect x="%d" y="%d" width="%d" height="16" fill="#fff" stroke="#1b1b1b"/><text x="%.0f" y="%d" text-anchor="middle" style="font-size:9px">%s</text>' % (a, y0 + 16, b - a, (a + b) / 2, y0 + 28, cname))
    for r, (nm, cnt) in enumerate(zip(names, counts)):
        y = y0 + 32 + r * rh
        o.append('<rect x="%d" y="%d" width="%d" height="%d" fill="#fff" stroke="#cfcfcf"/>' % (xs[0], y, xs[9] - xs[0], rh))
        o.append('<text x="%d" y="%d" class="m">%s</text>' % (xs[0] + 6, y + 12, nm))
        if r >= 4:
            o.append('<rect x="%d" y="%d" width="11" height="11" rx="2" fill="#1b1b1b"/><text x="%.1f" y="%d" text-anchor="middle" style="fill:#fff;font-size:8.5px;font-weight:700">U</text>' % (xs[1] - 16, y + 3, xs[1] - 10.5, y + 12))
        vals = [cnt, "Forward", "128", "GRB", "Off", "on", "React to buttons" if r in (1, 2) else "Rainbow flow", "■"] if r else [cnt, "Forward", "—", "—", "—", "—", "—", "—"]
        for i, v in enumerate(vals):
            o.append('<text x="%.0f" y="%d" text-anchor="middle" class="m" style="font-size:8.5px">%s</text>' % ((xs[1 + i] + xs[2 + i]) / 2, y + 12, v))
    y = y0 + 32 + rh * 8 + 10
    bx = 10
    for b in btn[2:5]:
        w = 8 + 6.2 * len(b); o.append('<rect x="%d" y="%d" width="%.0f" height="18" rx="3" fill="%s" stroke="#1b1b1b"/><text x="%.0f" y="%d" text-anchor="middle">%s</text>' % (bx, y, w, "#e6e6e6" if b == "Send" else "#fff", bx + w / 2, y + 13, b)); bx += w + 8
    bx += 40
    for b in btn[5:]:
        w = 8 + 6.0 * len(b); o.append('<rect x="%d" y="%d" width="%.0f" height="18" rx="3" fill="#fff" stroke="#1b1b1b"/><text x="%.0f" y="%d" text-anchor="middle">%s</text>' % (bx, y, w, bx + w / 2, y + 13, b)); bx += w + 6
    check.append("\nsettings page sketch: groups %s, columns %s, buttons %s (read from firmware/html/ledbus-config.html)" % (grp, cols, btn))
    return "".join(o) + "</svg>"


# ------------------------------------------------------------------ assemble
def pick(body):
    k = 0 if LANG == "kor" else 1
    return re.sub(r"⟪(.*?)⟫", lambda m: m.group(1).split("¦")[k] if m.group(1).count("¦") == 1 else (_ for _ in ()).throw(SystemExit("bad pair: " + m.group(1)[:60])), body, flags=re.S)


def build(lang):
    global LANG, SEC, TTL, check
    LANG = lang; check = []
    SEC, TTL = mdsrc.parse(MD[lang], lang)
    head = rd("_head.html").replace("{{TITLE}}", T("popnio ts2ppm rev.4 조립 · 설치 설명서", "popnio ts2ppm rev.4 assembly and setup manual"))
    body = pick(rd("_body.html"))
    ids = re.findall(r'<section class="sheet[^"]*" id="([^"]+)"', body)
    PG = {k: i + 1 for i, k in enumerate(ids)}
    cnt = iter(range(1, 999))
    body = re.sub(r'<span class="pg"></span>', lambda m: '<span class="pg">%d</span>' % next(cnt), body)
    sn = iter(range(1, 999))
    body = re.sub(r'<div class="n">#</div>', lambda m: '<div class="n">%d</div>' % next(sn), body)

    def rep(m):
        kind, arg = m.group(1), m.group(2)
        a = arg.split(":")
        if kind == "PG":
            if arg not in PG: raise SystemExit("no such sheet: " + arg)
            return str(PG[arg])
        if kind == "MD": return mdsrc.render(SEC[a[0]][int(a[1])], lang, a[2].split(",") if len(a) > 2 else ())
        if kind == "MDP": return mdsrc.inline(SEC[a[0]][int(a[1])]["text"], lang).rstrip(":")
        if kind == "MDI": return mdsrc.inline(SEC[a[0]][int(a[1])]["items"][int(a[2])], lang)
        if kind == "MDC": return mdsrc.inline(SEC[a[0]][int(a[1])]["rows"][int(a[2])][int(a[3])], lang)
        if kind == "MDT": return mdsrc.inline(TTL[arg], lang)
        if kind == "INV": return inv(*a)
        if kind == "TOOLS": return tools(*a)
        if kind == "PIN":
            return {"12V": pin_12v, "LEDBUS": pin_ledbus, "SWBUS": pin_swbus, "BTN": pin_btn, "STRIP": pin_strip, "TERMS": pin_terms}.get(arg, lambda: pin_cabinet(arg))()
        if kind == "CAB": return {"PK": pk_svg, "12V": v12_svg, "BUS": bus_svg}.get(arg, lambda: cable_svg(arg))()
        if kind == "OV": return ov(a[0], a[1])
        if kind == "IMG": return img_tag(arg)
        if kind == "UI": return ui_ledcfg()
        if kind == "TOC": return "{{TOC:}}"
        raise SystemExit("unknown placeholder " + kind)
    body = re.sub(r"\{\{([A-Z]+):([^}]*)\}\}", rep, body)
    titles = {}
    for k in ids:
        m = re.search(r'id="%s".*?<h2>(.*?)</h2>' % re.escape(k), body, re.S)
        if m:
            t = re.match(r"(.*?)<b>(.*)</b>", m.group(1), re.S)
            titles[k] = (t.group(1).strip(), re.sub(r"<[^>]+>", "", t.group(2)).strip())
    toc = ['<ol class="toc">']
    for k in ids:
        if k in ("cover", "toc"): continue
        tag, ttl = titles.get(k, (k, ""))
        toc.append('<li><span class="tn">%d</span><span class="ts"><a href="#%s">%s</a></span><span class="tg">%s</span></li>' % (PG[k], k, ttl, tag))
    body = body.replace("{{TOC:}}", "".join(toc) + "</ol>")
    left = re.findall(r"\{\{[^}]*\}\}|⟪|⟫", body)
    if left:
        raise SystemExit("left over: %s" % left[:5])
    foot = '''
</main>
<script>
/* print / PDF: one sheet = one A4 page; a sheet that is too long is scaled down in proportion (no effect on screen) */
(function () {
  var PW = 794, PH = 1122;   // A4 at 96 dpi
  function fit() {
    document.body.classList.add('pdf');
    document.querySelectorAll('.sheet').forEach(function (s) {
      s.style.zoom = ''; s.style.height = 'auto'; s.style.width = PW + 'px'; s.style.margin = '0 auto';
      var z = Math.min(1, PH / s.scrollHeight);
      s.style.zoom = z;
      s.style.height = (PH / z) + 'px';
      s.setAttribute('data-zoom', z.toFixed(3));
    });
  }
  function unfit() {
    document.body.classList.remove('pdf');
    document.querySelectorAll('.sheet').forEach(function (s) { s.style.zoom = ''; s.style.width = ''; s.style.height = ''; s.style.margin = ''; });
  }
  window.addEventListener('beforeprint', fit);
  window.addEventListener('afterprint', unfit);
  if (/[?&]pdf/.test(location.search)) { window.addEventListener('load', fit); }
})();
</script>
'''
    out = "<!doctype html>\n<html lang=\"%s\">\n<head>\n" % T("ko", "en") + head + "\n</head>\n<body>\n" + body + foot + "</body>\n</html>\n"
    io.open(os.path.join(HERE, "index_%s.html" % lang), "w", encoding="utf-8").write(out)
    bad = [l for l in check if "MISMATCH" in l]
    print("index_%s.html" % lang, len(out), "sheets", len(ids), "steps", next(sn) - 1, "mismatch", len(bad))
    return ids, check


def pdf(lang):
    src = os.path.join(HERE, "index_%s.html" % lang).replace("\\", "/")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([EDGE, "--headless", "--disable-gpu", "--no-pdf-header-footer", "--user-data-dir=" + tmp, "--virtual-time-budget=20000",
                        "--print-to-pdf=" + PDF[lang], "file:///" + src + "?pdf"], capture_output=True, timeout=300)
    try:                                    # no creation time or browser name in the file (needs PyMuPDF; skipped without it)
        import fitz
        d = fitz.open(PDF[lang]); m = d.metadata
        d.set_metadata({"title": m.get("title", ""), "creator": "", "producer": "", "creationDate": "", "modDate": ""}); d.del_xml_metadata()
        d.save(PDF[lang] + ".tmp", garbage=3, deflate=True); d.close(); os.replace(PDF[lang] + ".tmp", PDF[lang])
    except ImportError:
        pass
    print(PDF[lang].replace(PUBLIC, "<public>"), os.path.getsize(PDF[lang]))


def main():
    dump = ["# pin tables of the rev.4 manual (_assemble.py): model = kicad4m/gen/model4m.py, kicad4e/gen/model4e.py ; pcb = pad nets of the public board files"]
    for lang in ("kor", "eng"):
        ids, chk = build(lang)
        if lang == "eng":
            ov_dump()
            dump += ["\npages: " + ", ".join("%d %s" % (i + 1, k) for i, k in enumerate(ids)), "\nlettered marks on the main pcb top view:"] + OVCHECK + chk
    io.open(os.path.join(HERE, "_tables_check.txt"), "w", encoding="utf-8").write("\n".join(dump) + "\n")
    if "--pdf" in sys.argv:
        for lang in ("kor", "eng"):
            pdf(lang)


if __name__ == "__main__":
    main()
