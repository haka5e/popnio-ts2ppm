# -*- coding: utf-8 -*-
"""JLCPCB order files of rev4-main (KiCad python):   "C:/Program Files/KiCad/10.0/bin/python.exe" gen/export4m.py
 -> ts2ppm-r4-main_bom.csv      Comment, Designator, Footprint, LCSC Part #        (one line per LCSC number ; holes and test pads left out)
    ts2ppm-r4-main_cpl.csv      Designator, Mid X, Mid Y, Layer, Rotation
    ts2ppm-r4-main_bom_full.csv every part with value / footprint / LCSC / tier / note (for reading, not for upload)
    ts2ppm-r4-main_gerber.zip   4 copper layers + paste / silk / mask / edge + PTH / NPTH drill (and the same files in gerber/)

CPL convention (the one the r0.3 order was built with, kicad2/gen/export_jlc2.py):
    front:  rotation = KiCad angle + fix          back:  rotation = 180 - KiCad angle + fix          Mid Y = -y
    position = footprint origin ; for through-hole parts the centre of the pad field (that is where the JLC footprint has its
    origin). J_USB1 too (see ORIGIN_CENTRE).
The fix is kept per LCSC part number (JLC's 0 degree position belongs to the part's library footprint, not to the designator):
    "seen"  the same LCSC part on the same footprint was looked at in the JLC order preview of r0.3 (10-30) and those boards were
            assembled and work
    "fit"   not on r0.3: derived by laying the pads of JLC's own footprint (gen/jlc_fp.json) onto the board pads. The same fit
            reproduces every "seen" value except J_PWR24 (see KEEP below). 11-22: an independent review re-derived all of them
            from pin names against board nets, cathode bars / + marks and the JST drawings (no error found), but only the JLC
            placement preview can confirm them.
Every run re-does that fit as a self-check: each placed part's JLC footprint, put at the CPL position and rotation, must land on the
board pads. A part number that is not in jlc_fp.json, or a polarised part without a ROT entry, stops the export.
"""
import os, sys, csv, json, math, subprocess, zipfile, shutil, glob, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REPO = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(REPO, "kicad2", "gen")); sys.path.insert(0, HERE)
import pcbnew, model4m, model2
N = "ts2ppm-r4-main"; KCLI = r"C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
PCB = os.path.join(ROOT, N + ".kicad_pcb")

# ---- rotation fix per LCSC number: (fix, basis, what it is)
ROT = {
    # ICs
    "C2040":     (0,   "seen", "RP2040 QFN-56"),
    "C131025":   (-90, "seen", "W25Q16 SOIC-8 wide"),
    "C31966":    (-90, "seen", "TPS54560 HSOP-8"),
    "C2071056":  (-90, "seen", "AP63205 TSOT-23-6"),
    "C51118":    (-90, "fit",  "AP2112K SOT-23-5 (not on r0.3 ; the 11-17 rev 4 preview showed 0 was a quarter turn off, -90 itself was never seen)"),
    "C9378":     (-90, "seen", "SP3232 SOIC-16"),
    "C7593":     (-90, "seen", "NE555 SOIC-8"),
    "C92206":    (-90, "seen", "PCA9685 TSSOP-28"),
    "C7519":     (-90, "seen", "USBLC6-2SC6 SOT-23-6"),
    "C84548":    (-90, "fit",  "74AHCT541 TSSOP-20"),
    "C2944312":  (-90, "fit",  "AO4406A SOIC-8"),
    "C3113":     (180, "fit",  "CJ431 SOT-23"),
    # transistors (SOT-23)
    "C20917":    (180, "seen", "AO3400A"),
    "C20526":    (180, "seen", "MMBT3904"),
    "C8326":     (180, "fit",  "MMBT5401"),
    "C15127":    (180, "fit",  "AO3401A"),
    # crystal, LED, polarised capacitors
    "C9002":     (0,   "seen", "crystal 3225"),
    "C965848":   (180, "seen", "RGB LED XL-2012RGBC"),
    "C3338":     (180, "seen", "electrolytic 6.3 mm"),
    "C3352":     (0,   "seen", "electrolytic 8 mm"),
    # diodes: cathode = KiCad pad 1
    "C2480":     (0,   "seen", "SS14 SMA"),
    "C22452":    (0,   "seen", "SS54 SMA"),
    "C435842":   (0,   "seen", "SMBJ TVS"),
    "C435932":   (0,   "seen", "SMBJ TVS"),
    "C2891407":  (0,   "seen", "BZT52C3V6 SOD-123"),
    "C8678":     (0,   "fit",  "SS34 SMA"),
    "C18199180": (0,   "fit",  "SS56B SMB"),
    "C24138":    (0,   "fit",  "SMC diode"),
    "C19077406": (0,   "fit",  "BZT52C8V2 SOD-123"),
    "C19077412": (0,   "fit",  "BZT52C15 SOD-123"),
    "C19077558": (0,   "fit",  "SMBJ5.0A SMB"),
    # connectors and the switch
    "C165948":   (0,   "seen", "USB-C TYPE-C-31-M-12"),
    "C264985":   (0,   "seen", "JST VL B02P-VL (24 V in)"),
    "C475158":   (0,   "seen", "terminal block 6P (12V OUT)"),
    "C157966":   (0,   "seen", "XH 9P (M9)"),
    "C144398":   (0,   "seen", "XH 7P (M10)"),
    "C144394":   (0,   "seen", "XH 3P (M11)"),
    "C158027":   (180, "seen", "XH 12P (M3)"),
    "C158031":   (180, "seen", "XH 11P (M4)"),
    "C157991":   (180, "seen", "XH 5P (M6)"),
    "C158012":   (180, "seen", "XH 2P (M7 ; PKL / PKR are this part now)"),
    "C158017":   (180, "fit",  "PHD 2x10 (Extend-LED)"),
    "C158030":   (180, "fit",  "PHD 2x6 (Extend-SW)"),
    "C381116":   (0,   "fit",  "DC jack DC-005-5A-2.0"),
    "C2681578":  (0,   "fit",  "slide switch SS13D07VG4"),
}
# J_PWR24: the pad fit says JLC's footprint lies the other way round (it would want fix 180), but r0.3 was ordered with 0 for the same
# part, same side and same KiCad angle, and those boards came with the header the right way round and run on cabinet 24 V. The built
# board outranks the library drawing: 0 stays. (The header only fits its two holes either way ; the silkscreen shows the lock tab.)
KEEP = {"C264985": 180}                       # LCSC -> the angle the fit alone would add
# J_USB1: JLC's footprint has its origin at the centre of the pad field, 1.5 mm from the KiCad origin. r0.3 was ordered with the
# KiCad origin (same footprint, side and angle), looked right in the preview and was assembled correctly, so the same input is
# sent again. If the JLC preview shows the socket about 1.5 mm off its pads, the other value is the pad-field centre.
ORIGIN_KEEP = {}                              # ref -> largest distance (mm) allowed between the CPL point and the JLC origin
# 11-22, JLC preview of the rev 4 order: with the KiCad origin the socket was drawn 1.57 mm outside its pads (leads beside the pads,
# rear shell tabs not in their slots) - exactly the offset above. So the pad-field centre is sent, like for the through-hole parts.
ORIGIN_CENTRE = {"J_USB1"}
TOL = 0.80                                    # mm, worst pad-group distance allowed between the JLC footprint and the board pads

JLC = json.load(open(os.path.join(HERE, "jlc_fp.json"), encoding="utf-8"))["parts"]
b = pcbnew.LoadBoard(PCB)
ao = b.GetDesignSettings().GetAuxOrigin()
assert (ao.x, ao.y) == (0, 0), "a drill / place origin is set on the board: gerbers (plotted with it) would shift against the drill files and the CPL"
parts = {p.ref: p for p in model4m.build()}

def rccw(v, deg):                             # y down, counter-clockwise as seen on the board side the part sits on
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return (v[0] * c + v[1] * s, -v[0] * s + v[1] * c)
def cent(pts):
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
def fit_err(f, lc, x, y, rot, front):
    """worst distance (mm) between board pads and the JLC footprint put at (x, y) with CPL rotation rot ; pads matched by number"""
    bp = collections.defaultdict(list); ep = collections.defaultdict(list)
    for p in f.Pads():
        if p.GetNumber() != "": bp[p.GetNumber()].append((p.GetPosition().x / 1e6, p.GetPosition().y / 1e6))
    for num, ex, ey in JLC[lc]["pads"]:
        v = rccw((ex, ey), rot)
        if not front: v = (-v[0], v[1])
        ep[num].append((x + v[0], y + v[1]))
    common = sorted(set(bp) & set(ep))
    assert len(common) >= 2, (f.GetReference(), lc, "fewer than 2 pad numbers in common", sorted(bp), sorted(ep))
    return max(math.hypot(cent(bp[k])[0] - cent(ep[k])[0], cent(bp[k])[1] - cent(ep[k])[1]) for k in common), len(common)

rows = {}; vals = {}; fpn = {}; cpl = []; full = []; worst = []; errs = []; seen_refs = set()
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
    if tht or ref in ORIGIN_CENTRE:
        xs = [q.GetPosition().x for q in pads]; ys = [q.GetPosition().y for q in pads]
        pos = pcbnew.VECTOR2I((min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2)
    front = f.GetLayer() == pcbnew.F_Cu
    rot = ((f.GetOrientationDegrees() if front else 180.0 - f.GetOrientationDegrees()) + fix) % 360
    x, y = pos.x / 1e6, pos.y / 1e6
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
newfit = sorted(r for k, rr in rows.items() if ROT.get(k, (0, "seen"))[1] == "fit" for r in rr)
print("rotation from the pad fit only (look at these in the JLC preview):", ",".join(newfit))
print("J_PWR24 kept at the r0.3 value (fit alone would turn it 180): look at the lock tab in the JLC preview")
print("J_USB1 at the centre of its pad field (JLC's footprint origin ; 11-22 preview showed the KiCad origin 1.5 mm off): look at it in the JLC preview")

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
