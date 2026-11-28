#!/bin/bash
# usage: j81_lib_run.sh NAME [MODULE_DIR] [LOG_SUFFIX]  (the log dir must not exist: pass a suffix for a retry)   (one hardware shot per boot; read-only readback of the output page afterwards)
set -u
cd /Users/martinp/Work/Sandbox/ipadlinux/ipad-nixos
N=$1
MOD=${2:-artifacts/live/gcroot-j81-gpu-h75}
P=artifacts/live/private/lib36/payloads/$N.payload.expect
RW=$(awk '$1=="read_words"{print $2}' $P)
Q=$(( (RW + 7) / 8 ))
steps="f3alloc f3upload f3load w1 w2a h0 h1 h2 h3pb h4 h5 h6 h7f2 h8 h9 h10 h11 f3poll f3poll f3poll f3poll f3trc f3drn f3sum f3ctl f3dcE f3dcp f3dcp f3dcS f3dcp f3dcp f3dcp f3dcp f3ctl f3x1a f3trc f3drn f3j1 f3n2 f3n1 f3j1p f3j1p f3j1p f3j1p f3j1p f3j1p f3j1p f3j1p f3j1p f3j1p f3j1p f3j1p f3trc f3dcK f3j1p f3j1p f3j1p f3j1p f3j2r"
for i in $(seq 1 $Q); do steps="$steps f3j2q"; done
steps="$steps f3j2z f3x1a f3x1c f3ctl f3bif f3pc f3trc f3sum f3fltA f3fltB"
W=()
for s in $steps; do W+=(--write $s); done
LOG=artifacts/live/private/j81-gpu-run-20261128-lib-$N${3:+-$3}
/opt/homebrew/bin/python3 boot/j81_gpu_run.py $LOG \
  --module $MOD/j81-gpu.ko \
  --supervisor artifacts/live/gcroot-gpu-watchdog-supervisor-j81/bin/gpu-watchdog-supervisor \
  --f3a-blob artifacts/live/private/f3a-blob-20261128lib-$N/j81-f3a.blob "${W[@]}" > /dev/null 2>&1
echo "run rc=$? log=$LOG"; grep -c INCOMPLETE $LOG/result.txt
/opt/homebrew/bin/python3 boot/j81_lib_check.py $LOG $P
