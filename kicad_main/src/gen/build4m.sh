#!/bin/bash
# ts2ppm rev.4 main pcb: schematic -> ERC -> netlist -> placement (gen/place4m.py, every part anew) -> GND / +3V3 fan-out vias ->
# routing on F.Cu / B.Cu only (In1 = whole +3V3 plane, In2 = whole GND plane) -> fill -> DRC
# usage: bash gen/build4m.sh [--skip-route]     (run from kicad4m/)
# needs in work/ (git-ignored): java_dl/jdk-*/bin/java.exe (Temurin JRE 25) and frjar/freerouting-2.5.0.jar
set -e
K="/c/Program Files/KiCad/10.0/bin/kicad-cli.exe"; KPY="/c/Program Files/KiCad/10.0/bin/python.exe"; N=ts2ppm-r4-main
cd "$(dirname "$0")/.."
J=$(ls -d "$PWD"/work/java_dl/jdk-*/bin/java.exe | head -1)
mkdir -p work/fr
q() { grep -v "duplicate image\|memory leak\|^$" || true; }
if [ "$1" != "--skip-route" ]; then
  python gen/gen_sch4m.py | tail -1
  "$K" sch erc --output erc.rpt --severity-all $N.kicad_sch | tail -2 | head -1
  "$K" sch export netlist --format kicadxml --output $N.xml $N.kicad_sch > /dev/null
  "$KPY" gen/derive4m.py --fresh 2>&1 | q | grep "saved" | tail -1
  "$KPY" gen/fresh4m.py 2>&1 | q | tail -3
  "$KPY" gen/fanout4m.py 2>&1 | q | tail -1
  "$KPY" gen/fr_export4m.py work/stage1b.kicad_pcb --lockall 2>&1 | q | tail -1
  python -X utf8 gen/fr_prep4m.py --java --noin1 $FRFLAGS | head -1
  "$KPY" gen/dump_b4m.py 2>&1 | q | tail -1
  rm -f work/fr/main.ses
  (cd work/fr && "$J" -jar ../frjar/freerouting-2.5.0.jar -de main_prep.dsn -do main.ses -mp ${FRPASSES-40} -l en --gui.enabled=false > fr_run.log 2>&1) || true
  grep "stage completed" work/fr/fr_run.log | tail -1 | cut -c60-200
fi
python gen/fr_tracks4m.py work/fr/main.ses work/geom_b.json work/tracks_fr.json work/fr/unlocked.json
"$KPY" gen/apply4m.py work/tracks_fr.json work/stage1b.kicad_pcb $N.kicad_pcb 2>&1 | q | tail -1
# finishing: what Freerouting left open (own router), dangling fan-out copper, GND pieces without a tie to the plane
# (In1 is open here: the few lines that do not fit on the outer layers go there. Round 1 at class width ; round 2 only if the
#  sense line of the 12 V feedback divider is left, at signal width)
"$KPY" gen/geom4m.py $N.kicad_pcb work/geom_fin.json 2>&1 | q | grep "join" | cut -c1-200
python gen/router4m.py work/geom_fin.json work/tracks_fin.json | grep "FAIL\|^routed"
"$KPY" gen/apply4m.py work/tracks_fin.json $N.kicad_pcb $N.kicad_pcb --nostitch 2>&1 | q | tail -1
"$KPY" gen/geom4m.py $N.kicad_pcb work/geom_fin.json 2>&1 | q | grep "join" | cut -c1-200
# power nets whose open ends are only small resistor / sense pads (FB divider, UVLO divider, the 12 V cut-off link): those pads carry
# milliamps and the power class (1-2 mm) cannot reach them -> routed thin (0.3 mm, power clearance, outer layers only)
for NN in $(python -c "import json; d=json.load(open('work/geom_fin.json'))['partial']; print(' '.join(n.lstrip('/') for n, j in d.items() if j and all(x['pad'].startswith(('R_FB', 'R_UV', 'R_SNS')) for x in j)))"); do
  python gen/router4m.py work/geom_fin.json work/tracks_fin.json --only $NN --thin $NN --noinner | grep "FAIL\|^routed"
  "$KPY" gen/apply4m.py work/tracks_fin.json $N.kicad_pcb $N.kicad_pcb --nostitch 2>&1 | q | tail -1
  "$KPY" gen/geom4m.py $N.kicad_pcb work/geom_fin.json 2>&1 | q | grep "join" | cut -c1-200
done
python gen/gen_sch4m.py --pro-only > /dev/null
"$KPY" gen/clean4m.py $N.kicad_pcb 2>&1 | q | grep "nowhere"
"$KPY" gen/gnd4m.py $N.kicad_pcb 2>&1 | q | grep "round\|GND tie" | cut -c1-300
"$KPY" gen/widen4m.py $N.kicad_pcb 2>&1 | q | cut -c1-200
# 11-20 round 4: 2-4 vias at every layer change of a power net, copper pours on the warm diode / switch pads
"$KPY" gen/powervia4m.py $N.kicad_pcb 2>&1 | q | cut -c1-200
"$KPY" gen/heat4m.py $N.kicad_pcb 2>&1 | q | cut -c1-300
"$KPY" gen/gndvia4m.py $N.kicad_pcb 2>&1 | q | cut -c1-300
# clearances a few hundredths short (Freerouting) are pushed out ; then the tiny track ends DRC calls dangling go, but only
# if nothing opens because of it (the board from before is kept and put back otherwise)
unc() { grep -c "^\[unconnected_items\]" drc.rpt || true; }
for i in 1 2 3 4 5 6 7 8; do
  "$K" pcb drc --output drc.rpt --severity-all $N.kicad_pcb > /dev/null
  grep -q "^\[clearance\]" drc.rpt || break
  "$KPY" gen/fix_clr4m.py $N.kicad_pcb drc.rpt 2>&1 | q | grep "clearance entries\|left:" | cut -c1-200
done
# track ends DRC calls dangling: taken out one by one, each kept only if no connection opens
K_=0
for i in $(seq 1 30); do
  "$K" pcb drc --output drc.rpt --severity-all $N.kicad_pcb > /dev/null; U0=$(unc)
  ND=$(grep -c "^\[track_dangling\]\|^\[via_dangling\]" drc.rpt || true)
  [ "$K_" -ge "$ND" ] && break
  cp $N.kicad_pcb work/before_dots.kicad_pcb
  "$KPY" gen/clean4m.py $N.kicad_pcb --dots drc.rpt --index $K_ > /dev/null 2>&1
  "$K" pcb drc --output work/dots.rpt --severity-all $N.kicad_pcb > /dev/null; U1=$(grep -c "^\[unconnected_items\]" work/dots.rpt || true)
  if [ "$U1" -gt "$U0" ]; then cp work/before_dots.kicad_pcb $N.kicad_pcb; K_=$((K_+1)); fi
done
echo "dangling ends: $ND left that carry a connection (kept)"
# track ends onto via centres ; kept only if DRC stays without clearance / crossing errors (otherwise the board from before comes back)
cp $N.kicad_pcb work/before_snap.kicad_pcb
"$KPY" gen/snap4m.py $N.kicad_pcb 2>&1 | q | tail -1
"$K" pcb drc --output work/snap.rpt --severity-all $N.kicad_pcb > /dev/null
if grep -q "^\[clearance\]\|^\[tracks_crossing\]\|^\[shorting_items\]" work/snap.rpt; then cp work/before_snap.kicad_pcb $N.kicad_pcb; echo "snap undone (it broke a clearance)"; fi
"$KPY" gen/silkfit4m.py $N.kicad_pcb 2>&1 | q | tail -1
python gen/gen_sch4m.py --pro-only > /dev/null
"$K" pcb drc --output drc.rpt --severity-all --schematic-parity $N.kicad_pcb | tail -3
python gen/gen_sch4m.py --pro-only > /dev/null
grep -E "^\s*\[" drc.rpt | sed -E 's/^\s*\[([a-z_]+)\].*/\1/' | sort | uniq -c | sort -rn
