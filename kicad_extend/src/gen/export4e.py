# -*- coding: utf-8 -*-
"""JLCPCB order files of the rev4 extend pcb (KiCad python):   "C:/Program Files/KiCad/10.0/bin/python.exe" gen/export4e.py
 -> ts2ppm-r4-extend_bom.csv      Comment, Designator, Footprint, LCSC Part #        (one line per LCSC number ; holes and test pads left out)
    ts2ppm-r4-extend_cpl.csv      Designator, Mid X, Mid Y, Layer, Rotation
    ts2ppm-r4-extend_bom_full.csv every part with value / footprint / LCSC / tier / note (for reading, not for upload)
    ts2ppm-r4-extend_gerber.zip   4 copper layers + paste / silk / mask / edge + PTH / NPTH drill (and the same files in gerber/)

Same method as the main pcb (../kicad4m/gen/export4m.py, read its header): the CPL convention the r0.3 order was built with,
    front:  rotation = KiCad angle + fix          back:  rotation = 180 - KiCad angle + fix          Mid Y = -y
    position = footprint origin ; for through-hole parts the centre of the pad field
and a rotation fix per LCSC part number:
    "seen"  that LCSC part on that footprint was assembled correctly on r0.3
    "main"  not on r0.3 ; the value the main pcb order files use for the same part (derived there by the pad fit and reviewed)
    "fit"   new on this board: derived by laying the pads of JLC's own footprint onto the board pads
Every run re-does that fit as a self-check: each placed part's JLC footprint (gen/jlc_fp_ext.json for the parts new here,
../kicad4m/gen/jlc_fp.json for the rest), put at the CPL position and rotation, must land on the board pads, and for a polarised
part no other quarter turn may fit as well. A part number without pad data, or a polarised part without a ROT entry, stops the export.
"""
import os, sys, csv, json, math, subprocess, zipfile, shutil, glob, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REPO = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(REPO, "kicad2", "gen")); sys.path.insert(0, HERE)
import pcbnew, model4e, model2
N = "ts2ppm-r4-extend"; KCLI = r"C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
PCB = os.path.join(ROOT, N + ".kicad_pcb")

# ---- rotation fix per LCSC number: (fix, basis, what it is)
ROT = {
    # as on the main pcb
    "C31966":    (-90, "seen", "TPS54560 HSOP-8"),
    "C2944312":  (-90, "main", "AO4406A SOIC-8"),
    "C3113":     (180, "main", "CJ431 SOT-23"),
    "C20526":    (180, "seen", "MMBT3904"),
    "C8326":     (180, "main", "MMBT5401"),
    "C3338":     (180, "seen", "electrolytic 6.3 mm"),
    "C3352":     (0,   "seen", "electrolytic 8 mm"),
    "C435842":   (0,   "seen", "SMBJ33A TVS"),
    "C435932":   (0,   "seen", "SMBJ15A TVS"),
    "C8678":     (0,   "main", "SS34 SMA"),
    "C18199180": (0,   "main", "SS56B SMB"),
    "C19077412": (0,   "main", "BZT52C15 SOD-123"),
    "C158017":   (180, "main", "PHD 2x10 (LED BUS)"),
    "C158030":   (180, "main", "PHD 2x6 (SW BUS)"),
    "C475158":   (0,   "seen", "terminal block 6P (D1 / D2)"),
    # new on this board
    "C114581":   (-90, "fit",  "WS2811 SOP-8 (button drivers)"),
    "C6769":     (-90, "fit",  "SN74HCT14 SOIC-14"),
    "C2079":     (180, "fit",  "CJ78L05 SOT-89"),
    "C36220":    (0,   "fit",  "AOD409 TO-252"),
    "C47546":    (180, "fit",  "BAT54S SOT-23"),
    "C68978":    (180, "fit",  "BAV70 SOT-23"),
    "C397931":   (0,   "fit",  "BZT52C6V2 SOD-123 (JLC symbol only numbers the pins ; pad 1 = cathode by the footprint drawing)"),
    "C2297":     (0,   "fit",  "green LED 0805 (JLC numbers the anode 1 ; matched by pin name)"),
    "C131342":   (180, "fit",  "JST PH 6P (B1..B9)"),
    "C475156":   (0,   "fit",  "terminal block 4P (same series and pattern as the 6P seen on r0.3)"),
}
KEEP = {}                                     # LCSC -> the angle the fit alone would add (none here)
ORIGIN_KEEP = {}                              # ref -> largest distance (mm) allowed between the CPL point and the JLC origin (none here)
# Parts whose JLC footprint origin is not where the KiCad footprint has its origin (leads on one side, a big tab on the other): the CPL
# point is moved so that JLC's footprint lands with these pads on the board pads. LCSC -> pad numbers used for it.
#   CJ78L05 SOT-89: the two outer leads (the tab pad is drawn with another centre in each library)   AOD409 TO-252: both leads and the tab
ORIGIN_FIT = {"C2079": ("1", "3"), "C36220": ("1", "2", "3")}
TOL = 0.80                                    # mm, worst pad-group distance allowed between the JLC footprint and the board pads

JLC = json.load(open(os.path.join(REPO, "kicad4m", "gen", "jlc_fp.json"), encoding="utf-8"))["parts"]
_new = json.load(open(os.path.join(HERE, "jlc_fp_ext.json"), encoding="utf-8"))["parts"]
assert not (set(JLC) & set(_new)), sorted(set(JLC) & set(_new))
JLC.update(_new)
b = pcbnew.LoadBoard(PCB)
ao = b.GetDesignSettings().GetAuxOrigin()
assert (ao.x, ao.y) == (0, 0), "a drill / place origin is set on the board: gerbers (plotted with it) would shift against the drill files and the CPL"
parts = {p.ref: p for p in model4e.build()}

def rccw(v, deg):                             # y down, counter-clockwise as seen on the board side the part sits on
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return (v[0] * c + v[1] * s, -v[0] * s + v[1] * c)
def cent(pts):
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
def fit_err(f, lc, x, y, rot, front):
    """worst distance (mm) between board pads and the JLC footprint put at (x, y) with CPL rotation rot ; pads matched by number"""
    bp = collections.defaultdict(list); ep = collections.defaultdict(list)
    only = ORIGIN_FIT.get(lc)
    for p in f.Pads():
        if p.GetNumber() != "" and (only is None or p.GetNumber() in only): bp[p.GetNumber()].append((p.GetPosition().x / 1e6, p.GetPosition().y / 1e6))
    for num, ex, ey in JLC[lc]["pads"]:
        if only is not None and num not in only: continue
        v = rccw((ex, ey), rot)
        if not front: v = (-v[0], v[1])
        ep[num].append((x + v[0], y + v[1]))
    common = sorted(set(bp) & set(ep))
    assert len(common) >= 2, (f.GetReference(), lc, "fewer than 2 pad numbers in common", sorted(bp), sorted(ep))
    return max(math.hypot(cent(bp[k])[0] - cent(ep[k])[0], cent(bp[k])[1] - cent(ep[k])[1]) for k in common), len(common)

rows = {}; vals = {}; fpn = {}; cpl = []; full = []; worst = []; errs = []; seen_refs = set(); shifts = []
for f in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
    ref = f.GetReference(); p = parts.get(ref)
    assert p, "footprint not in the model: " + ref
    assert ref not in seen_refs, "duplicate reference " + ref
    seen_refs.add(ref)
    lc, tier, note = model2.lcsc(p.lcsc_key) if p.lcsc_key else ("", "", "")
    fpname = p.fp.split(":")[1]
    full.append([ref, p.value, fpname, lc, tier, note, "no" if (p.dnp or p.nobom) else "yes"])
    if f.GetFPIDAsString() != p.fp: errs.append("%s: board footprint %s, model %s" % (ref, f.GetFPIDAsString(), p.fp))
    if f.GetValue() != p.value: errs.append("%s: board value %s, model %s" % (ref, f.GetValue(), p.value))
    excl = bool(f.GetAttributes() & (pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES))
    if p.dnp or p.nobom:
        if not excl: errs.append("%s: left out by the model but not marked 'exclude from BOM / position files' on the board" % ref)
        continue
    if excl: errs.append("%s: placed by the model but excluded on the board" % ref)
    if not (lc and lc.startswith("C") and lc[1:].isdigit()): errs.append("%s: no LCSC number (%r)" % (ref, lc)); continue
    blc = f.GetFieldText("LCSC") if f.HasField("LCSC") else ""
    if blc != lc: errs.append("%s: LCSC field on the board %r, model %r" % (ref, blc, lc))
    if lc not in JLC: errs.append("%s: %s has no pad data in jlc_fp.json" % (ref, lc)); continue
    tht = bool(f.GetAttributes() & pcbnew.FP_THROUGH_HOLE); pads = list(f.Pads())
    polar = len({q.GetNumber() for q in pads if q.GetNumber() != ""}) > 2 or fpname.startswith(("D_", "CP_", "LED_")) or tht
    if polar and lc not in ROT: errs.append("%s: %s (%s) is a polarised part without a ROT entry" % (ref, lc, fpname)); continue
    fix = ROT.get(lc, (0,))[0]
    rows.setdefault(lc, []).append(ref)
    if fpn.setdefault(lc, fpname) != fpname: errs.append("%s: %s is used with two footprints (%s, %s)" % (ref, lc, fpn[lc], fpname))
    if p.value not in vals.setdefault(lc, []): vals[lc].append(p.value)
    pos = f.GetPosition()
    if tht:
        xs = [q.GetPosition().x for q in pads]; ys = [q.GetPosition().y for q in pads]
        pos = pcbnew.VECTOR2I((min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2)
    front = f.GetLayer() == pcbnew.F_Cu
    rot = ((f.GetOrientationDegrees() if front else 180.0 - f.GetOrientationDegrees()) + fix) % 360
    x, y = pos.x / 1e6, pos.y / 1e6
    if lc in ORIGIN_FIT:                      # shift onto the pads: mean of the board pads minus mean of the JLC pads at this rotation
        bq = [cent([(q.GetPosition().x / 1e6, q.GetPosition().y / 1e6) for q in pads if q.GetNumber() == k]) for k in ORIGIN_FIT[lc]]
        jq = []
        for k in ORIGIN_FIT[lc]:
            v = rccw(cent([(ex, ey) for num, ex, ey in JLC[lc]["pads"] if num == k]), rot)
            jq.append(v if front else (-v[0], v[1]))
        x0, y0 = x, y; x, y = cent(bq)[0] - cent(jq)[0], cent(bq)[1] - cent(jq)[1]
        shifts.append("%s %s: CPL point moved %.2f mm from the KiCad origin onto the JLC footprint origin" % (ref, lc, math.hypot(x - x0, y - y0)))
        if not (0.2 < math.hypot(x - x0, y - y0) < 2.5): errs.append("%s: ORIGIN_FIT shift %.2f mm is not what was expected" % (ref, math.hypot(x - x0, y - y0)))
    cpl.append([ref, "%.3f" % x, "%.3f" % (-y), "Top" if front else "Bottom", "%.1f" % rot])
    # ---- self-check: the JLC footprint at this position and rotation must sit on the board pads, and no other quarter turn may fit
    fx, fy = x, y
    if ref in ORIGIN_KEEP:                    # check the rotation about the pad-field centre, and that the kept origin is as far off as recorded
        xs = [q.GetPosition().x for q in pads]; ys = [q.GetPosition().y for q in pads]
        fx, fy = (min(xs) + max(xs)) / 2e6, (min(ys) + max(ys)) / 2e6
        if not (1.0 < math.hypot(fx - x, fy - y) < ORIGIN_KEEP[ref]): errs.append("%s: ORIGIN_KEEP no longer describes the footprint (%.2f mm)" % (ref, math.hypot(fx - x, fy - y)))
    e = {r: fit_err(f, lc, fx, fy, (rot + r) % 360, front)[0] for r in (0, 90, 180, 270)}
    want = KEEP.get(lc, 0)
    if lc in KEEP:
        if not (e[want] <= TOL and e[0] > TOL): errs.append("%s: KEEP entry no longer describes the fit %s" % (ref, e))
    else:
        if e[0] > TOL: errs.append("%s (%s, %s): JLC footprint is %.2f mm off the board pads at CPL rotation %s ; quarter turns %s" % (ref, lc, fpname, e[0], rot, {k: round(v, 2) for k, v in e.items()}))
        if polar and min(e[r] for r in (90, 180, 270)) < e[0] + 0.3: errs.append("%s (%s): another rotation fits as well as the chosen one %s" % (ref, lc, {k: round(v, 2) for k, v in e.items()}))
    worst.append((e[want], ref, lc))

for lc in ROT:
    if lc not in rows: errs.append("ROT entry %s (%s) is not on the board any more" % (lc, ROT[lc][2]))
if errs:
    print("EXPORT STOPPED:"); [print("  " + e) for e in errs]; sys.exit(1)

def wcsv(name, head, data):
    with open(os.path.join(ROOT, name), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); w.writerow(head); w.writerows(data)
bom = [[" / ".join(vals[k]), ",".join(sorted(r)), fpn[k], k] for k, r in sorted(rows.items(), key=lambda kv: sorted(kv[1])[0])]
wcsv(N + "_bom.csv", ["Comment", "Designator", "Footprint", "LCSC Part #"], bom)
wcsv(N + "_cpl.csv", ["Designator", "Mid X", "Mid Y", "Layer", "Rotation"], sorted(cpl))
wcsv(N + "_bom_full.csv", ["Ref", "Value", "Footprint", "LCSC", "Tier", "Note", "Placed"], sorted(full))
nb = sum(len(r) for r in rows.values())
assert nb == len(cpl) == len({r[0] for r in cpl}), (nb, len(cpl))
worst.sort(reverse=True)
print("BOM lines %d, parts %d ; CPL %d (Top %d, Bottom %d) ; not placed (holes, test pads): %s" % (
    len(rows), nb, len(cpl), sum(1 for r in cpl if r[3] == "Top"), sum(1 for r in cpl if r[3] == "Bottom"), ",".join(r[0] for r in sorted(full) if r[6] == "no")))
print("self-check: JLC footprint on board pads, worst %.2f mm (%s %s), limit %.2f ; all %d parts pass" % (worst[0][0], worst[0][1], worst[0][2], TOL, len(worst)))
for t in shifts: print(t)
for basis in ("fit", "main"):
    lst = sorted(k for k in rows if ROT.get(k, (0, "seen"))[1] == basis)
    print("rotation by '%s' (look at these in the JLC preview):" % basis, " ; ".join("%s %s x%d (%s)" % (k, ROT[k][2], len(rows[k]), sorted(rows[k])[0]) for k in lst))

OUT = os.path.join(ROOT, "gerber"); ZIP = os.path.join(ROOT, N + "_gerber.zip")
shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
subprocess.run([KCLI, "pcb", "export", "gerbers", "--output", OUT, "--layers", "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts",
                "--subtract-soldermask", "--no-x2", "--use-drill-file-origin", PCB], check=True, stdout=subprocess.DEVNULL)
subprocess.run([KCLI, "pcb", "export", "drill", "--output", OUT + "/", "--format", "excellon", "--excellon-units", "mm", "--excellon-separate-th",
                "--generate-map", "--map-format", "gerberx2", PCB], check=True, stdout=subprocess.DEVNULL)
if os.path.exists(ZIP): os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    for fn in sorted(glob.glob(OUT + "/*")):
        if not fn.endswith(("-drl_map.gbr", ".gbrjob")): z.write(fn, os.path.basename(fn))       # the maps and the job file stay in gerber/ only
print("wrote", ZIP, "with", len(zipfile.ZipFile(ZIP).namelist()), "files ;", len(os.listdir(OUT)), "files in gerber/")
