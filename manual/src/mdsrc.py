# -*- coding: utf-8 -*-
"""Reads the two text manuals (manual/kor/manual.md, manual/eng/manual.md of the public repository) into addressable blocks,
so that the illustrated manual takes its facts from them instead of repeating them by hand.

Section ids:  "0" = the lines before the contents list, "N.0" = chapter N before its first sub-heading,
              "N.k" = the k-th "###" sub-heading of chapter N (numbered or not).
Blocks of a section, in order (pictures, rules and the contents list are skipped):
  p (paragraph), ul, ol, table (first row = head), cap (an italic picture caption)
"""
import html, io, re

# One correction to the text (seen on the real board): in UPD the status light is white, steady, with red blinking over it.
# And one wording change so that a word reserved for notes does not appear.  Every pair must match exactly once.
FIX = {
    "kor": [("| UPD | 펌웨어 업데이트 (부트로더) | 빨강 깜빡임 |", "| UPD | 펌웨어 업데이트 (부트로더) | 흰색이 켜진 채 빨강이 깜빡임 |"),
            ("| 빨강 깜빡 | 스위치가 UPD 칸 |", "| 흰색이 켜진 채 빨강이 깜빡 | 스위치가 UPD 칸 |"),
            ("스위치가 UPD 면 빨강 깜빡임이 정상.", "스위치가 UPD 면 흰색이 켜진 채 빨강이 깜빡이는 것이 정상."),
            ("spice2x 의 \uc0ac\uc6a9\uc790 프리셋 파일에", "spice2x 의 프리셋 파일에")],
    "eng": [("| UPD | firmware update (bootloader) | blinking red |", "| UPD | firmware update (bootloader) | white stays on while red blinks |"),
            ("| blinking red | switch is on UPD |", "| white stays on while red blinks | switch is on UPD |"),
            ("On UPD, blinking red is normal.", "On UPD, white staying on while red blinks is normal.")],
}
UV = {"kor": "[미확인]", "eng": "[unverified]"}


def inline(t, lang):
    t = html.escape(t.replace("\\|", "|"), quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\[([^\]]+)\]\(#[^)]*\)", r"\1", t)
    u = html.escape(UV[lang])
    t = t.replace("<b>%s</b>" % u, '<span class="uv">%s</span>' % u)
    return t


def cells(line):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def parse(path, lang):
    src = io.open(path, encoding="utf-8").read()
    for a, b in FIX[lang]:
        if src.count(a) != 1:
            raise SystemExit("correction does not match once: " + a)
        src = src.replace(a, b)
    sec = "0"; S = {"0": []}; T = {}; ch = 0; sub = 0; skip = False
    for blk in re.split(r"\n\s*\n", src):
        blk = blk.strip("\n")
        if not blk or blk.strip() == "---":
            continue
        ls = blk.split("\n")
        if ls[0].startswith("# "):
            T["0"] = ls[0][2:].strip(); ls = ls[1:]
            if not ls: continue
        if ls[0].startswith("## "):
            m = re.match(r"## (\d+)\. (.*)", ls[0])
            if not m:
                skip = True; continue          # the contents list
            skip = False; ch = int(m.group(1)); sub = 0; sec = "%d.0" % ch; S[sec] = []; T[sec] = m.group(2).strip(); continue
        if ls[0].startswith("### "):
            sub += 1; sec = "%d.%d" % (ch, sub); S[sec] = []; T[sec] = re.sub(r"^\d+\.\d+\s+", "", ls[0][4:].strip()); continue
        if skip or ls[0].startswith("!["):
            continue
        if ls[0].startswith("|"):
            rows = [cells(l) for l in ls if not re.match(r"^\|[\s\-|]+\|$", l)]
            S[sec].append({"type": "table", "rows": rows})
        elif ls[0].startswith("- "):
            S[sec].append({"type": "ul", "items": [l[2:] for l in ls]})
        elif re.match(r"\d+\. ", ls[0]):
            S[sec].append({"type": "ol", "items": [re.sub(r"^\d+\. ", "", l) for l in ls]})
        elif ls[0].startswith("*") and not ls[0].startswith("**") and blk.rstrip().endswith("*"):
            S[sec].append({"type": "cap", "text": blk.strip()[1:-1]})
        else:
            S[sec].append({"type": "p", "text": " ".join(ls)})
    return S, T


def render(b, lang, opt=()):
    f = lambda t: inline(t, lang)
    if b["type"] in ("p", "cap"):
        return '<p class="%s">%s</p>' % ("mdp note" if "note" in opt else "mdp", f(b["text"]))
    if b["type"] in ("ul", "ol"):
        return '<%s class="mdl">%s</%s>' % (b["type"], "".join("<li>%s</li>" % f(i) for i in b["items"]), b["type"])
    rows = b["rows"]; chk = "chk" in opt
    h = ['<div class="tblwrap"><table class="tbl%s"><thead><tr>' % (" cmd" if "cmd" in opt else "")]
    h += ["<th>%s</th>" % f(c) for c in rows[0]] + (["<th>✓</th>"] if chk else []) + ["</tr></thead><tbody>"]
    for r in rows[1:]:
        h.append("<tr>" + "".join('<td%s>%s</td>' % (' class="p"' if i == 0 and "num" in opt else "", f(c)) for i, c in enumerate(r))
                 + ('<td><span class="chk"></span></td>' if chk else "") + "</tr>")
    h.append("</tbody></table></div>")
    return "".join(h)


if __name__ == "__main__":      # list of the blocks (to write the page template against); also checks that both languages have the same shape
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from paths import MD
    K, KT = parse(MD["kor"], "kor"); E, ET = parse(MD["eng"], "eng")
    assert list(K) == list(E), "sections differ"
    for s in K:
        assert [b["type"] for b in K[s]] == [b["type"] for b in E[s]], "blocks differ in " + s
        print("== %s  %s" % (s, ET.get(s, "")))
        for i, b in enumerate(E[s]):
            n = len(b.get("rows", b.get("items", [])))
            t = b.get("text") or (" | ".join(b["rows"][0]) if b["type"] == "table" else b["items"][0])
            assert b["type"] != "table" or (len(K[s][i]["rows"]) == n and len(K[s][i]["rows"][0]) == len(b["rows"][0])), "table shape differs in %s:%d" % (s, i)
            assert b["type"] not in ("ul", "ol") or len(K[s][i]["items"]) == n, "list length differs in %s:%d" % (s, i)
            print("   %d %-5s %s %s" % (i, b["type"], ("(%d)" % n) if n else "", t[:70]))
