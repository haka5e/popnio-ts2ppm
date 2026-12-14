#!/bin/bash
# ts2ppm rev.4 extend pcb: schematic -> ERC -> netlist -> blank board (main pcb setup) -> every part placed + the two 12 V blocks of the
# main pcb with their copper -> Freerouting (F.Cu / B.Cu ; In1 and In2 are whole GND planes) -> finishing -> DRC -> gen/check4e.py
# usage: bash gen/build4e.sh [--skip-route | --keep-ses]      (run from kicad4e/)
# needs (git-ignored, shared with the main pcb): ../kicad4m/work/java_dl/jdk-*/bin/java.exe and ../kicad4m/work/frjar/freerouting-2.5.0.jar
set -e
K="/c/Program Files/KiCad/10.0/bin/kicad-cli.exe"; KPY="/c/Program Files/KiCad/10.0/bin/python.exe"; N=ts2ppm-r4-extend
cd "$(dirname "$0")/.."
J=$(ls -d "$PWD"/../kicad4m/work/java_dl/jdk-*/bin/java.exe | head -1); FR="$PWD/../kicad4m/work/frjar/freerouting-2.5.0.jar"
mkdir -p work/fr
q() { grep -v "duplicate image\|memory leak\|^$" || true; }
pro() { python -X utf8 gen/gen_sch4e.py --pro-only > /dev/null; }        # KiCad rewrites the project file (net classes) whenever it saves a board
drc() { pro; "$K" pcb drc --output $1 --severity-all --schematic-parity $N.kicad_pcb > /dev/null; pro; }
if [ "$1" != "--skip-route" ]; then
  python -X utf8 gen/gen_sch4e.py | tail -1
  "$K" sch erc --output erc.rpt --severity-all $N.kicad_sch > /dev/null
  E=$(grep -E "^\[" erc.rpt | sed -E 's/^\[([a-z_]+)\].*/\1/' | sort | uniq -c | tr '\n' ' '); echo "ERC: $E"
  # the only ERC entries allowed: the eight pairs of 74HC14 outputs tied together on purpose
  [ "$(echo $E)" = "8 pin_to_pin" ] || { echo "ERC is not the expected '8 pin_to_pin'"; exit 1; }
  "$K" sch export netlist --format kicadxml --output $N.xml $N.kicad_sch > /dev/null
  [ -f gen/block12v.json ] || "$KPY" gen/block4e.py 2>&1 | q | tail -2
  "$KPY" gen/blank4e.py 2>&1 | q | tail -1
  "$KPY" gen/gen_pcb4e.py > work/gen_pcb.log 2>&1 || { q < work/gen_pcb.log | tail -12; echo "placement check failed"; exit 1; }
  q < work/gen_pcb.log | tail -3
  pro; cp $N.kicad_pro work/placed.kicad_pro
  "$KPY" gen/fr4e.py 2>&1 | q | tail -1
  pro; cp $N.kicad_pro work/placed.kicad_pro
  python -X utf8 gen/fr_prep4e.py
  "$KPY" ../kicad4m/gen/dump_b4m.py work/placed.kicad_pcb work/geom_b.json 2>&1 | q | tail -1
  if [ "$1" != "--keep-ses" ]; then      # --keep-ses: only silk / values changed, the pads and the hand copper are where they were
    rm -f work/fr/ext.ses
    (cd work/fr && "$J" -jar "$FR" -de ext_prep.dsn -do ext.ses -mp ${FRPASSES-40} -l en --gui.enabled=false > fr_run.log 2>&1) || true
  fi
  grep "stage completed" work/fr/fr_run.log | tail -1 | cut -c60-220
fi
python -X utf8 ../kicad4m/gen/fr_tracks4m.py work/fr/ext.ses work/geom_b.json work/tracks_fr.json
"$KPY" gen/run4m.py apply4m.py work/tracks_fr.json work/placed.kicad_pcb $N.kicad_pcb 2>&1 | q | tail -1
# finishing, with the main pcb's own scripts (gen/run4m.py): GND pieces tied to the planes, stubs removed, power tracks back to
# their width, more vias at power layer changes, pours at the warm pads, GND via arrays at the pads that carry amps
"$KPY" gen/run4m.py gnd4m.py $N.kicad_pcb 2>&1 | q | grep "GND tie" | cut -c1-200
"$KPY" ../kicad4m/gen/clean4m.py $N.kicad_pcb 2>&1 | q | grep "nowhere"
"$KPY" gen/run4m.py widen4m.py $N.kicad_pcb 2>&1 | q | cut -c1-200
"$KPY" gen/run4m.py powervia4m.py $N.kicad_pcb 2>&1 | q | cut -c1-200
"$KPY" gen/run4m.py heat4m.py $N.kicad_pcb 2>&1 | q | cut -c1-300
"$KPY" gen/run4m.py gndvia4m.py $N.kicad_pcb 2>&1 | q | cut -c1-300
# no via in an SMD pad (its hole would be open under the paste)
"$KPY" gen/viapad4e.py $N.kicad_pcb 2>&1 | q | tail -1 | cut -c1-400
for i in 1 2 3 4 5 6 7 8; do
  drc drc.rpt
  grep -q "^\[clearance\]" drc.rpt || break
  "$KPY" ../kicad4m/gen/fix_clr4m.py $N.kicad_pcb drc.rpt 2>&1 | q | grep "clearance entries\|left:" | cut -c1-200
done
# what DRC calls dangling goes one by one, each kept out only if no connection opens (the board from before comes back otherwise)
unc() { grep -c "^\[unconnected_items\]" $1 || true; }
K_=0
for i in $(seq 1 30); do
  drc drc.rpt; U0=$(unc drc.rpt)
  ND=$(grep -c "^\[track_dangling\]\|^\[via_dangling\]" drc.rpt || true)
  [ "$K_" -ge "$ND" ] && break
  cp $N.kicad_pcb work/before_dots.kicad_pcb
  "$KPY" ../kicad4m/gen/clean4m.py $N.kicad_pcb --dots drc.rpt --index $K_ > /dev/null 2>&1
  drc work/dots.rpt; U1=$(unc work/dots.rpt)
  if [ "$U1" -gt "$U0" ]; then cp work/before_dots.kicad_pcb $N.kicad_pcb; K_=$((K_+1)); fi
done
echo "dangling ends: $ND left that carry a connection (kept)"
# track ends onto via centres ; kept only if DRC stays without clearance / crossing errors
cp $N.kicad_pcb work/before_snap.kicad_pcb
"$KPY" gen/run4m.py snap4m.py $N.kicad_pcb 2>&1 | q | tail -1
drc work/snap.rpt
if grep -q "^\[clearance\]\|^\[tracks_crossing\]\|^\[shorting_items\]\|^\[unconnected_items\]" work/snap.rpt; then cp work/before_snap.kicad_pcb $N.kicad_pcb; echo "snap undone (it broke something)"; fi
# the steps above can cut a piece off the back GND pour again: tie what is left, and keep the new vias out of pads
"$KPY" gen/run4m.py gnd4m.py $N.kicad_pcb 2>&1 | q | grep "GND tie" | cut -c1-200
"$KPY" gen/viapad4e.py $N.kicad_pcb 2>&1 | q | tail -1 | cut -c1-400
"$KPY" gen/silk4e.py $N.kicad_pcb 2>&1 | q | tail -1 | cut -c1-600
pro
"$K" pcb drc --output drc.rpt --severity-all --schematic-parity $N.kicad_pcb | tail -3
pro
grep -E "^\s*\[" drc.rpt | sed -E 's/^\s*\[([a-z_]+)\].*/\1/' | sort | uniq -c | sort -rn
if grep -q "; error" drc.rpt; then echo "DRC HAS ERRORS (see drc.rpt)"; fi
"$KPY" gen/check4e.py 2>&1 | q
"$KPY" gen/viapad4e.py $N.kicad_pcb --check 2>&1 | q | tail -3
"$K" pcb render --side top --width 2000 --height 1400 -o ${N}_render_top.png $N.kicad_pcb > /dev/null 2>&1 || true
"$K" pcb render --side bottom --width 2000 --height 1400 -o ${N}_render_bottom.png $N.kicad_pcb > /dev/null 2>&1 || true
pro
