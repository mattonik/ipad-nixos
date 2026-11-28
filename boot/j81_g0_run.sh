#!/bin/bash
# usage: j81_g0_run.sh LOG_SUFFIX   (G0, request 43/45: read-only look at the TA/3D lanes and channel objects after the firmware is alive; no job is submitted)
set -u
cd /Users/martinp/Work/Sandbox/ipadlinux/ipad-nixos
SUF=$1
MOD=${MOD:-artifacts/live/gcroot-j81-gpu-h77}
BLOB=${BLOB:-store1}
LOG=artifacts/live/private/j81-gpu-run-20261128-g0-$SUF
steps="f3alloc f3upload f3load w1 w2a h0 h1 h2 h3pb h4 h5 h6 h7f2 h8 h9 h10 h11 f3poll f3poll f3poll f3poll g0r f3trc f3drn f3sum f3ctl f3dcE f3dcp f3dcp f3dcS f3dcp f3dcp f3dcp f3dcp f3ctl f3x1a g0r f3poll f3poll f3poll f3poll g0r f3trc f3x1c f3ctl f3bif f3pc f3sum f3fltA f3fltB"
W=(); for s in $steps; do W+=(--write $s); done
/opt/homebrew/bin/python3 boot/j81_gpu_run.py $LOG --module $MOD/j81-gpu.ko \
  --supervisor artifacts/live/gcroot-gpu-watchdog-supervisor-j81/bin/gpu-watchdog-supervisor \
  --f3a-blob artifacts/live/private/f3a-blob-20261128lib-$BLOB/j81-f3a.blob "${W[@]}" > /dev/null 2>&1
echo "run rc=$? log=$LOG"; grep -c INCOMPLETE $LOG/result.txt
grep -o ' mKk=[0-9a-f,]*' $LOG/console.log | uniq
grep -o 'mFA=[0-9a-f,]*\|mKf=[0-9a-f,]*' $LOG/console.log | tail -2
