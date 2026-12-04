#!/bin/sh
# Hardening test H5 (2026-12-04): provoke every kind of hang/fault we can build and check the system recovers.
# usage: hangs.sh DIR   (DIR holds hFragPbe/hFragUsc/hGeomUsc/hLoop/sW40000 .rpl, /usr/share/j81/s2.rpl is the recovery check)
D=${1:-/tmp}
chk() {   # recovery check: a normal render must be correct again
  r=$(timeout 60 a8-gpu-drm compute /usr/share/j81/s2.rpl 2>&1 | grep -E 'jobs ended|word 255' | tr '\n' ' ')
  echo "   recovery: $r"
}
one() {   # name file [frames]
  dmesg -c > /dev/null
  s=$(date +%s)
  out=$(timeout 90 a8-gpu-drm compute $2 $3 2>&1 | grep -E 'RESULT|FAIL|refused|stream|jobs ended' | tail -3 | tr '\n' ' ')
  rc=$?
  echo "== $1 ($(( $(date +%s) - s )) s): $out"
  dmesg | grep -iE 'timed out|fault|reset|hang: firmware|hang: EVENT|not submitted|error' | cut -c1-140 | head -6
  chk
}
one fragment-PBE-target-unmapped $D/hFragPbe.rpl
one fragment-USC-unmapped $D/hFragUsc.rpl
one geometry-USC-unmapped $D/hGeomUsc.rpl
one hang-in-loop-frame10-of-20 $D/hLoop.rpl 20
one geometry-PM-exhaustion $D/sW40000.rpl
echo "== repeated: 3 geometry hangs back to back"
for i in 1 2 3; do one rep$i $D/sW40000.rpl; done
echo "dmesg tail:"; dmesg | tail -3 | cut -c1-140
