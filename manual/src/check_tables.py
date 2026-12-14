# Compares the pin tables the manual generates (board models + pad nets of the public board files)
# with the tables of the text manual (manual/kor/manual.md, manual/eng/manual.md).  Prints every row that differs.
#   python -I -X utf8 check_tables.py
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _assemble as A
import mdsrc
from paths import MD

SECT = {"M3": "8.3", "M4": "8.4", "M6": "8.5", "M7": "8.6", "M9": "8.7", "M10": "8.8", "M11": "8.9"}
bad = 0; n = 0


def cmp(what, a, b):
    global bad, n
    n += 1
    if a != b:
        bad += 1; print("  DIFFERENT  %s: generated %r, text manual %r" % (what, a, b))


def plain(s):
    return re.sub(r"[*`]", "", s).strip()


for lang in ("kor", "eng"):
    A.LANG = lang
    S, _ = mdsrc.parse(MD[lang], lang)
    print("== %s" % lang)
    for name, sec in SECT.items():
        rows = [b for b in S[sec] if b["type"] == "table"][0]["rows"][1:]
        nets = A.mm.CONN_MAP[name]
        cmp("%s pin count" % name, len(nets), len(rows))
        for i, (net, r) in enumerate(zip(nets, rows), 1):
            cmp("%s pin %d number" % (name, i), str(i), plain(r[0]))
            cmp("%s pin %d signal" % (name, i), A.mean(net, name), plain(r[1]))
            c = A.COLOR[name][i - 1]
            want = A.T(*A.CNAME[c]) if c in A.CNAME else ""
            cmp("%s pin %d colour" % (name, i), want, plain(r[2]).replace("—", ""))
            cmp("%s pin %d pcb" % (name, i), True, A.same(net, A.pcb_net("main", A.REF[name], i)))
    rows = [b for b in S["8.10"] if b["type"] == "table"][0]["rows"][1:]
    for ref in ("PKL", "PKR"):
        nets = A.mm.CONN_MAP[ref]
        for i, (net, r) in enumerate(zip(nets, rows), 1):
            cmp("%s pin %d signal" % (ref, i), A.mean(net, ref), plain(r[1]))
    rows = [b for b in S["5.3"] if b["type"] == "table"][0]["rows"][1:]
    pins = A.PARTS["main"]["J_12V1"].pins
    for i, r in enumerate(rows, 1):
        net = pins[str(i)]
        cmp("12V OUT position %d number" % i, str(i), plain(r[0]).split(" ")[0])
        cmp("12V OUT position %d net" % i, {"+12V_OUT": "+12 V", "GND": "GND"}[net], plain(r[1]))
        x, y = A.pad("main", "J_12V1", i)
        cmp("12V OUT position %d silkscreen" % i, A.silk_near("main", x, y, ("+", "-"), 12.0), plain(r[2]).replace("−", "-"))
        cmp("12V OUT position %d pigtail wire" % i, str(i), plain(r[3]))
    ys = [A.pad("main", "J_12V1", i)[1] for i in range(1, 7)]
    cmp("12V OUT position 1 is the lowest on the board (largest KiCad y)", ys[0], max(ys))
    cmp("M11 is below 12V OUT, M10 above", True, A.pad("main", "J_M11", 1)[1] > max(ys) and A.pad("main", "J_M10", 1)[1] < min(ys))
    t = [b for b in S["9.1"] if b["type"] == "table"]
    a = A.PARTS["main"]["J_LEDBUS1"].pins; b2 = A.PARTS["ext"]["J_BUS1"].pins
    for r in t[1]["rows"][1:]:
        for k in (0, 2):
            p = plain(r[k]); cmp("LED bus pin %s (main)" % p, A.bus_name(a[p]), plain(r[k + 1])); cmp("LED bus pin %s (extend)" % p, A.bus_name(b2[p]), plain(r[k + 1]))
    sw = A.PARTS["main"]["J_SWBUS1"].pins; so = A.PARTS["ext"]["J_SWOUT1"].pins
    cmp("SW bus: main and extend nets", sw, so)
    cmp("SW bus nets", [sw[str(i)] for i in range(1, 13)], ["SW%d" % i for i in range(1, 10)] + ["JOYL", "JOYR", "GND"])
    cmp("SW bus rows of the text manual (pins)", [plain(r[0]) for r in t[2]["rows"][1:]], [A.T("1~9", "1 to 9"), "10", "11", "12"])
    rows = [b for b in S["9.4"] if b["type"] == "table"][0]["rows"][1:]
    want = ["GND", "SW", "+12V_BTN", "R", "G", "B"]
    for k in range(1, 10):
        p = A.PARTS["ext"]["J_B%d" % k].pins
        got = [re.sub(r"^B%d_" % k, "", p[str(i)]) for i in range(1, 7)]; got[1] = "SW" if got[1] == "SW%d" % k else got[1]
        cmp("B%d pin order" % k, got, want)
        for i in range(1, 7): cmp("B%d pin %d pcb" % (k, i), True, A.same(p[str(i)], A.pcb_net("ext", "J_B%d" % k, i)))
    key = [("GND",), (A.T("스위치", "switch"),), ("+12 V",), ("LED R",), ("LED G",), ("LED B",)]
    for i, (r, k) in enumerate(zip(rows, key), 1):
        cmp("B1..B9 pin %d: text manual says %s" % (i, k[0]), True, plain(r[1]).startswith(k[0]))
    rows = [b for b in S["9.5"] if b["type"] == "table"][1]["rows"][1:]
    cmp("strip terminal hole order (text manual)", [plain(r[0]) for r in rows][:4], ["+12V", "DI", "BI", "GND"])
    for ch, (ref, nm, rail) in sorted(A.me.TERM.items()):
        pins = A.PARTS["ext"][ref].pins
        sk = [A.silk_near("ext", *A.pad("ext", ref, i), A.SILK_HOLE, 14.0) for i in range(1, len(pins) + 1)]
        cmp("D%d silkscreen beside holes 1.." % ch, sk, ["+12V", "DI", "BI", "GND", "SW", "SW"][:len(pins)])
        r = [b for b in S["9.5"] if b["type"] == "table"][0]["rows"][ch]
        cmp("D%d silkscreen name" % ch, "D%d %s" % (ch, nm), plain(r[1])); cmp("D%d rail" % ch, rail, plain(r[3]))
        cmp("D%d pad 1 is +12 V of rail %s" % (ch, rail), True, pins["1"].startswith("+12V") and A.same(pins["1"], A.pcb_net("ext", ref, 1)))
print("%d comparisons, %d different" % (n, bad))
