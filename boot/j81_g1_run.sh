#!/bin/bash
# usage: j81_g1_run.sh LOG_SUFFIX   (G1, request 43/45: the PM set + CMD_PM + one empty TA job on the TA lane (MTS 0x10); module h78; blob f3a-blob-20261128lib-g1gfx = store1 compute job + the g1-empty-ta.gfx pages)
set -u
cd /Users/martinp/Work/Sandbox/ipadlinux/ipad-nixos
SUF=$1
MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h78}
BLOB=${BLOB:-g1gfx}
LOG=artifacts/live/private/j81-gpu-run-20261128-g1-$SUF
steps="f3alloc f3upload f3load w1 w2a h0 h1 h2 h3pb h4 h5 h6 h7f2 h8 h9 h10 h11 f3poll f3poll f3poll f3poll f3trc f3drn f3sum f3ctl f3dcE f3dcp f3dcp f3dcS f3dcp f3dcp f3dcp f3dcp f3ctl f3x1a g0r g1pm g1ta"
for i in $(seq 1 12); do steps="$steps g1p"; done
steps="$steps g0r f3x1a f3x1c f3ctl f3bif f3pc f3trc f3sum f3fltA f3fltB"
W=(); for s in $steps; do W+=(--write $s); done
/opt/homebrew/bin/python3 boot/j81_gpu_run.py $LOG --module $MOD/j81-gpu.ko \
  --supervisor artifacts/live/gcroot-gpu-watchdog-supervisor-j81/bin/gpu-watchdog-supervisor \
  --f3a-blob artifacts/live/private/f3a-blob-20261128lib-$BLOB/j81-f3a.blob "${W[@]}" > /dev/null 2>&1
echo "run rc=$? log=$LOG"; grep -c INCOMPLETE $LOG/result.txt
echo "g1pm (PM ctl +0x14, +0x18, +0x20, +0x24, rec +0xb8, list entry, free list 0):"; grep -o ' mKl=[0-9a-f,]*' $LOG/console.log | uniq
echo "g1ta (lane cons, prod, stamp +0x1840, +0x1844):"; grep -o ' mKm=[0-9a-f,]*' $LOG/console.log | uniq
echo "g1p (lane cons, prod, stamp0, stamp1, ch47+0x72c, rgn nonzero/320, tpc nonzero/512, PM +0x20):"; grep -o ' mKn=[0-9a-f,]*' $LOG/console.log | uniq | tail -4
echo "g0r:"; grep -o ' mKk=[0-9a-f,]*' $LOG/console.log | uniq | tail -2
grep -o 'mKf=[0-9a-f,]*' $LOG/console.log | tail -1; grep -o 'mFA=[0-9a-f,]*' $LOG/console.log | tail -1
