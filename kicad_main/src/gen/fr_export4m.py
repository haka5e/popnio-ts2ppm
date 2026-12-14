# -*- coding: utf-8 -*-
"""board -> work/fr/main.dsn for Freerouting (KiCad python).   fr_export4m.py [board.kicad_pcb] [--lockall]
Locked (the DSN marks it "fix", Freerouting leaves it alone): power nets, GND, +3V3, USB, crystal, flash, buck nodes, the hand-routed
LED stubs. Every other track is left free: with everything locked Freerouting stalls (51 of 134 connections open), because the
old signal tracks wall the new pins in and it may not move them. work/fr/unlocked.json = the free nets that have copper.
In2 is declared a power layer (solid GND plane, no signal goes there) ; In1 stays routable.
"""
import os, sys, json, pcbnew
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model4m
A = [x for x in sys.argv[1:] if not x.startswith("--")]
src = A[0] if A else os.path.join(ROOT, "work", "stage1.kicad_pcb"); out = os.path.join(ROOT, "work", "fr", "main.dsn")
os.makedirs(os.path.dirname(out), exist_ok=True)
KEEP = {"/" + n for n in list(model4m.NETS_MAIN) + list(model4m.NETS_12V)} | {"/GND", "/+3V3", "/+1V1", "/+5V", "/+5V_M10", "/VBUS", "/VBUS_F", "/RUN"}
def keep(n):
    return (n in KEEP or n.startswith(("/USB_DP_C", "/USB_DM_C", "/XIN", "/XOUT", "/QSPI_", "/BK", "/LBR", "/CC")) or "--lockall" in sys.argv)
b = pcbnew.LoadBoard(src)
n = 0; free = set()
for t in b.GetTracks():
    if keep(t.GetNetname()): t.SetLocked(True); n += 1
    else: t.SetLocked(False); free.add(t.GetNetname())
b.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
b.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_MIXED)
pcbnew.SaveBoard(os.path.join(ROOT, "work", "fr", "locked.kicad_pcb"), b)
ok = pcbnew.ExportSpecctraDSN(b, out)
json.dump(sorted(free), open(os.path.join(ROOT, "work", "fr", "unlocked.json"), "w"))
print("locked", n, "tracks ; free nets with copper", len(free), "; DSN", ok, out)
